"""Uma análise local por vez; uploads limitados e sem escrita automática no banco."""
import json
import threading
import uuid
from pathlib import Path
from urllib.parse import unquote

import cv2
from fastapi import HTTPException


class AnalysisJobs:
    def __init__(self, root):
        self.root=Path(root); self.jobs={}; self.lock=threading.Lock()

    async def submit(self, request, user):
        suffix=Path(unquote(request.headers.get('X-Video-Name',''))).suffix.lower()
        if suffix not in {'.mp4','.mov','.avi','.mkv','.m4v'}:
            raise HTTPException(422,'Selecione um vídeo MP4, MOV, AVI, MKV ou M4V.')
        if not self.lock.acquire(blocking=False): raise HTTPException(429,'Outra análise está em andamento.')
        key=uuid.uuid4().hex; path=self.root/'videos'/f'upload_{key}{suffix}'
        try:
            path.parent.mkdir(exist_ok=True); size=0
            with path.open('xb') as stream:
                async for chunk in request.stream():
                    size+=len(chunk)
                    if size>50*1024*1024: raise HTTPException(413,'Limite de 50 MB. Envie um trecho curto.')
                    stream.write(chunk)
            if not size: raise HTTPException(422,'Arquivo vazio.')
            self.jobs[key]={'owner':user['uid'],'status':'running','message':'Analisando na CPU. Aguarde; pode levar vários minutos.'}
            quick=request.headers.get('X-Quick-Analysis','false')=='true'
            threading.Thread(target=self.run,args=(key,path,quick),daemon=True).start()
            return {'id':key}
        except BaseException:
            path.unlink(missing_ok=True);self.lock.release();raise

    def run(self,key,path,quick=False):
        try:
            cap=cv2.VideoCapture(str(path))
            try:
                fps=cap.get(cv2.CAP_PROP_FPS);frames=cap.get(cv2.CAP_PROP_FRAME_COUNT)
                if not cap.isOpened() or fps<=0 or frames<=0 or frames>1800 or frames/fps>30:
                    raise ValueError('Use vídeo legível de até 30 segundos e 1.800 frames. Prefira 10 segundos a 30 FPS.')
            finally:cap.release()
            if quick:
                target=path.with_name(path.stem+'_amostra_5s_5fps.mp4')
                cap=cv2.VideoCapture(str(path));writer=None;written=0
                try:
                    for index in range(min(int(frames),int(fps*5))):
                        ok,frame=cap.read()
                        if not ok:break
                        if index/fps+1e-6 < written/5:continue
                        if written>=25:break
                        h,w=frame.shape[:2]
                        if writer is None:
                            writer=cv2.VideoWriter(str(target),cv2.VideoWriter_fourcc(*'mp4v'),5,(w,h))
                            if not writer.isOpened():raise ValueError('Falha ao preparar amostra rápida.')
                        writer.write(frame);written+=1
                finally:
                    cap.release()
                    if writer is not None:writer.release()
                if not written:raise ValueError('Nenhum frame legível para amostragem.')
                path=target
                self.jobs[key]['message']=f'Analisando amostra rápida de {written} frames; não representa o vídeo completo.'
            from inteligencia_artificial.config import InferenceConfig
            from inteligencia_artificial.processador_video import process_video
            weights=self.root/'inteligencia_artificial/modelos/viasense.pt'
            if not weights.exists():weights=self.root/'resultados/inspecao_treinamento_50ep/best.pt'
            import torch
            torch.set_num_threads(1)
            result=process_video(path,InferenceConfig(weights=weights,image_size=416 if quick else 640))
            report=json.loads(result.json.read_text(encoding='utf-8'))
            report['sampling']={'quick_mode':quick,'scope':'first_5_seconds_sampled_at_5fps' if quick else 'full_video','may_miss_between_samples':quick}
            self.jobs[key].update(status='completed',message=f'Análise concluída: {result.frames_processed} frames, {result.detection_observations} observações. Modelo experimental.',report=report)
        except Exception as exc:
            message=str(exc) if isinstance(exc,ValueError) else 'Análise não concluída. Confira o formato do vídeo, o checkpoint e os logs locais.'
            self.jobs[key].update(status='failed',message=message)
        finally:self.lock.release()

    def get(self,key,user):
        job=self.jobs.get(key)
        if not job or job['owner']!=user['uid']:raise HTTPException(404,'Análise não encontrada nesta sessão do servidor.')
        return {k:v for k,v in job.items() if k!='owner'}
