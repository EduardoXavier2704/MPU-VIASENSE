"""ViaSense API v1. Produção exige ativação explícita e Firebase configurado."""
import hashlib
import json
import logging
import os
from pathlib import Path
import uuid
from typing import Literal
from fastapi import FastAPI, Depends, HTTPException, Header, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from .domain import ImportVideo, Review, LocationUpdate, consolidate
from .repository import DemoRepository, FirebaseRepository
from .stage3_import import Stage3Upload, adapt_report

ROOT=Path(__file__).resolve().parent.parent
logger=logging.getLogger('viasense.auth')


def create_app(mode=None,repository=None,test_repository=None):
    mode=mode or os.getenv('VIASENSE_MODE','production')
    if mode not in ('production','demo'): raise ValueError('Modo inválido')
    app=FastAPI(title='ViaSense',version='1.0.0')
    app.state.mode=mode; app.state.repo=repository or (DemoRepository() if mode=='demo' else None)
    app.state.sessions={}; app.state.firebase=None
    app.state.test_repo=test_repository
    from .analysis_jobs import AnalysisJobs
    jobs=AnalysisJobs(ROOT)

    @app.middleware('http')
    async def limits(request:Request,call_next):
        if request.method in ('POST','PUT','PATCH') and request.url.path!='/api/v1/analysis':
            body=bytearray()
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body)>500000: return JSONResponse({'detail':'Requisição excede 500 KB'},413)
            # Reutiliza o cache de corpo da Request após limitar a leitura incremental.
            request._body=bytes(body)
        response=await call_next(request)
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Cache-Control']='no-store'
        return response

    def firebase_app():
        if os.getenv('VIASENSE_ENABLE_FIREBASE')!='true': raise HTTPException(503,'Firebase não ativado/configurado')
        if app.state.firebase is None:
            import firebase_admin
            options={'projectId':os.environ['FIREBASE_PROJECT_ID']}
            bucket=os.getenv('FIREBASE_STORAGE_BUCKET','').strip()
            if bucket: options['storageBucket']=bucket
            app.state.firebase=firebase_admin.initialize_app(options=options,name='viasense-'+uuid.uuid4().hex)
        return app.state.firebase

    def actor(authorization:str|None=Header(default=None)):
        if not authorization or not authorization.startswith('Bearer '): raise HTTPException(401,'Autenticação necessária')
        token=authorization[7:]
        if mode=='demo':
            user=app.state.sessions.get(token)
            if not user: raise HTTPException(401,'Sessão demonstrativa inválida')
            return user
        try:
            from firebase_admin import auth
            claims=auth.verify_id_token(token,app=firebase_app(),check_revoked=True)
            role=claims.get('role','member')
            if role not in ('viewer','reviewer','admin','member'): raise HTTPException(403,'Papel não autorizado')
            return {'uid':claims['uid'],'role':role,'email':claims.get('email','')}
        except HTTPException: raise
        except Exception as exc:
            # Registra somente tipos e categorias; nunca o token ou a mensagem original.
            category=type(exc).__name__
            logger.warning('Verificação Firebase falhou: %s',category)
            if category == 'ExpiredIdTokenError':
                raise HTTPException(401,'Sessão expirada. Saia e entre novamente.')
            if category in ('CertificateFetchError','TransportError','RefreshError','UnavailableError'):
                raise HTTPException(503,'Não foi possível consultar o Firebase. Verifique a conexão do servidor.')
            if category == 'RevokedIdTokenError':
                raise HTTPException(401,'Sessão revogada. Entre novamente.')
            if category == 'UserDisabledError':
                raise HTTPException(403,'Conta desativada no Firebase Authentication.')
            if category == 'InvalidIdTokenError':
                # Tokens recém-emitidos podem evidenciar relógio local dessincronizado.
                text=str(exc).lower()
                if 'too early' in text or 'future' in text:
                    logger.warning('Categoria: relogio local anterior a emissao do token')
                    raise HTTPException(401,'Relógio do computador dessincronizado. Sincronize data e hora do Windows.')
            raise HTTPException(401,'Token não pôde ser validado. Entre novamente; consulte o diagnóstico do servidor se persistir.')

    user_repos={}
    def repo(dataset='real',user=None):
        if mode=='production' and user and user['role']=='member':
            namespace='user_'+hashlib.sha256(user['uid'].encode()).hexdigest()+'_'+('test_' if dataset=='test' else '')
            if namespace not in user_repos:user_repos[namespace]=FirebaseRepository(firebase_app(),namespace=namespace)
            return user_repos[namespace]
        if dataset=='test' and mode=='production':
            if app.state.test_repo is None:
                try: app.state.test_repo=FirebaseRepository(firebase_app(),namespace='test_')
                except HTTPException: raise
                except Exception: raise HTTPException(503,'Persistência de testes indisponível')
            return app.state.test_repo
        if app.state.repo is None:
            try: app.state.repo=FirebaseRepository(firebase_app())
            except HTTPException: raise
            except Exception: raise HTTPException(503,'Persistência indisponível')
        return app.state.repo

    def reviewer(user=Depends(actor)):
        if user['role'] not in ('reviewer','admin','member'): raise HTTPException(403,'Revisão não autorizada')
        return user

    @app.exception_handler(ValueError)
    async def conflict(request,exc): return JSONResponse({'detail':str(exc)},409)

    @app.exception_handler(Exception)
    async def unavailable(request,exc): return JSONResponse({'detail':'Serviço indisponível; verificar configuração e logs locais'},503)

    @app.get('/api/v1/config')
    def config(): return {'mode':mode,'schema_version':1,'firebase_api_key':os.getenv('FIREBASE_WEB_API_KEY','') if mode=='production' else '',
                          'persistence':'Firestore' if mode=='production' else 'memória demonstrativa volátil'}

    @app.post('/api/v1/demo/login')
    def demo_login():
        if mode!='demo': raise HTTPException(404)
        token=uuid.uuid4().hex; app.state.sessions[token]={'uid':'demo-reviewer','role':'reviewer'}
        return {'token':token,'warning':'DEMONSTRAÇÃO SEM AUTENTICAÇÃO REAL; somente localhost'}

    @app.get('/api/v1/me')
    def me(user=Depends(actor)):
        if mode=='production' and user['role']=='member':
            from firebase_admin import firestore
            firestore.client(firebase_app()).collection('users_v1').document(user['uid']).set(
                {'uid':user['uid'],'email':user.get('email',''),'role':user['role']},merge=True)
        return user

    @app.post('/api/v1/analysis')
    async def analyze(request:Request,user=Depends(reviewer)):
        if mode!='production':raise HTTPException(422,'Análise real exige modo produção e checkpoint treinado.')
        return await jobs.submit(request,user)

    @app.get('/api/v1/analysis/{key}')
    def analysis_status(key:str,user=Depends(actor)):return jobs.get(key,user)

    @app.post('/api/v1/admin/users')
    async def register(request:Request,user=Depends(actor)):
        if mode!='production' or user['role']!='admin':raise HTTPException(403,'Cadastro permitido somente a administradores autorizados. Seu perfil atual não permite cadastrar contas.')
        data=await request.json()
        if (data.get('role') not in ('viewer','reviewer') or not isinstance(data.get('password'),str)
                or len(data['password'])<8 or not isinstance(data.get('email'),str)):
            raise HTTPException(422,'Informe e-mail, senha com pelo menos 8 caracteres e permissão válida.')
        from firebase_admin import auth
        try:created=auth.create_user(email=data['email'],password=data['password'],app=firebase_app())
        except Exception:raise HTTPException(422,'Não foi possível cadastrar. Confira o e-mail e se a conta já existe.')
        try:auth.set_custom_user_claims(created.uid,{'role':data['role']},app=firebase_app())
        except Exception:raise HTTPException(503,'Conta criada, mas permissão pendente. Ajuste pelo administrador antes do acesso.')
        return {'uid':created.uid,'role':data['role']}

    @app.get('/api/v1/occurrences')
    def occurrences(damage_type:str|None=None,risk:str|None=None,status:str|None=None,
                    since:float|None=None,until:float|None=None,
                    dataset:Literal['real','test']='real',user=Depends(actor)):
        rows=repo(dataset,user).list()
        return {'items':[r for r in rows if (not damage_type or r['damage_type']==damage_type)
           and (not risk or (r['final_risk'] or r['suggested_risk'])==risk)
           and (not status or r['status']==status)
           and (since is None or r['timestamp_seconds']>=since)
           and (until is None or r['timestamp_seconds']<=until)],'limit':500,'mode':mode}

    @app.get('/api/v1/occurrences/{key}')
    def detail(key:str,dataset:Literal['real','test']='real',user=Depends(actor)):
        record=repo(dataset,user).get(key)
        if not record: raise HTTPException(404,'Ocorrência não encontrada')
        return record

    def save_import(data,user,dataset='real'):
        if mode=='production' and dataset=='real' and data.provenance!='real': raise HTTPException(422,'Dados demo não entram em produção')
        if dataset=='test' and data.provenance!='demo': raise HTTPException(422,'Coleções de teste exigem identificação sintética')
        if mode=='demo' and data.provenance!='demo': raise HTTPException(422,'Demo aceita somente dados explicitamente demonstrativos')
        payload=data.model_dump(mode='json')
        for field in ('source_video_name','source_report_version','output_video_name','model_training_run'):
            if payload[field] is None: payload.pop(field)
        payload['observations']=sorted(payload['observations'],key=lambda r:(r['frame_index'],r['detection_id']))
        payload['gps']=sorted(payload['gps'],key=lambda r:(r['timestamp_seconds'],r['latitude'],r['longitude'],r['source']))
        digest=hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
        records=consolidate(data)
        key=hashlib.sha256(f'{data.video_id}:{data.model_sha256}'.encode()).hexdigest()
        ids=repo(dataset,user).ingest(key,digest,records,payload,user['uid'])
        return {'occurrence_ids':ids,'observation_count':len(data.observations),'candidate_count':len(ids),
                'dataset':dataset,
                'warning':'Candidatos consolidados não equivalem a danos confirmados'}

    @app.post('/api/v1/videos/import')
    def ingest(data:ImportVideo,user=Depends(reviewer)):
        return save_import(data,user)

    @app.post('/api/v1/videos/import-stage3')
    def ingest_stage3(data:Stage3Upload,user=Depends(reviewer)):
        if not data.confirm_constant_fps:
            raise HTTPException(422,'Confirme FPS constante antes de importar; tempos são estimados por frame/FPS.')
        try:
            parsed=adapt_report(data.report,'demo' if data.test_mode else 'real',
                                data.gps,data.evidence_object)
        except (ValueError,TypeError,KeyError) as exc:
            raise HTTPException(422,str(exc))
        return save_import(parsed,user,'test' if data.test_mode else 'real')

    @app.post('/api/v1/occurrences/{key}/reviews')
    def review(key:str,data:Review,dataset:Literal['real','test']='real',user=Depends(reviewer)):
        try: return repo(dataset,user).review(key,data,user['uid'])
        except KeyError: raise HTTPException(404,'Ocorrência não encontrada')

    @app.post('/api/v1/occurrences/{key}/location')
    def locate(key:str,data:LocationUpdate,dataset:Literal['real','test']='real',user=Depends(reviewer)):
        try:return repo(dataset,user).locate(key,data,user['uid'])
        except KeyError:raise HTTPException(404,'Ocorrência não encontrada')

    @app.get('/api/v1/occurrences/{key}/evidence')
    def evidence(key:str,dataset:Literal['real','test']='real',user=Depends(actor)):
        record=repo(dataset,user).get(key)
        if not record: raise HTTPException(404)
        if mode=='demo' or not record.get('evidence_object'): return {'url':None,'reason':'Evidência não disponível no Storage'}
        try:
            from datetime import timedelta
            from firebase_admin import storage
            blob=storage.bucket(app=firebase_app()).blob(record['evidence_object'])
            return {'url':blob.generate_signed_url(expiration=timedelta(minutes=5),method='GET')}
        except Exception: raise HTTPException(503,'Evidência indisponível')

    @app.get('/api/v1/occurrences/{key}/image')
    def image(key:str,dataset:Literal['real','test']='real',user=Depends(actor)):
        from .local_evidence import occurrence_image
        record=repo(dataset,user).get(key)
        if not record: raise HTTPException(404,'Ocorrência não encontrada')
        try:
            return Response(occurrence_image(record,ROOT),media_type='image/jpeg')
        except FileNotFoundError:
            raise HTTPException(404,'Foto indisponível: mantenha o vídeo e o relatório originais neste computador.')
        except (ValueError,RuntimeError,KeyError):
            raise HTTPException(409,'Não foi possível vincular a foto ao relatório de processamento.')

    app.mount('/',StaticFiles(directory=ROOT/'frontend',html=True),name='frontend')
    return app


app=create_app()
