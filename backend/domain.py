"""Contratos v1, GPS, consolidação conservadora e revisão auditável."""
from datetime import datetime, timezone
from enum import Enum
import hashlib
import json
import math
from pydantic import BaseModel, ConfigDict, Field, model_validator

CLASSES = ('buraco', 'rachadura_longitudinal', 'rachadura_transversal')


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)


class Risk(str, Enum):
    leve = 'leve'
    medio = 'medio'
    alto = 'alto'
    indeterminado = 'indeterminado'


class GPS(Strict):
    timestamp_seconds: float = Field(ge=0)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    source: str = Field(pattern='^(real|test)$')


class Observation(Strict):
    detection_id: str = Field(min_length=1,max_length=200)
    video_id: str = Field(min_length=1,max_length=200)
    frame_index: int = Field(ge=0)
    timestamp_seconds: float = Field(ge=0)
    damage_type: str
    confidence: float = Field(ge=0,le=1)
    bbox_xyxy: tuple[float,float,float,float]

    @model_validator(mode='after')
    def check(self):
        if self.damage_type not in CLASSES: raise ValueError('Classe fora da taxonomia')
        x,y,x2,y2=self.bbox_xyxy
        if not (0<=x<x2 and 0<=y<y2): raise ValueError('Caixa inválida')
        return self


class ImportVideo(Strict):
    schema_version: int = Field(default=1,ge=1,le=1)
    video_id: str = Field(pattern=r'^[A-Za-z0-9_-]{1,128}$')
    model_sha256: str | None = Field(default=None,pattern=r'^[a-f0-9]{64}$')
    provenance: str = Field(pattern='^(real|demo)$')
    timing: str = Field(pattern='^(constant_fps|variable_fps)$')
    observations: list[Observation] = Field(max_length=50000)
    gps: list[GPS] = Field(default_factory=list,max_length=50000)
    evidence_object: str | None = Field(default=None,max_length=500)
    source_video_name: str | None = Field(default=None,max_length=500)
    source_report_version: int | None = None
    output_video_name: str | None = Field(default=None,max_length=500)
    model_training_run: str | None = Field(default=None,max_length=2000)

    @model_validator(mode='after')
    def check(self):
        if self.timing!='constant_fps': raise ValueError('VFR não suportado: recodificar para FPS constante')
        if self.provenance=='real' and not self.model_sha256: raise ValueError('Modelo real exige SHA-256')
        if any(o.video_id!=self.video_id for o in self.observations): raise ValueError('Vínculo de vídeo inválido')
        if len({o.detection_id for o in self.observations})!=len(self.observations): raise ValueError('ID duplicado')
        if self.provenance=='real' and any(g.source=='test' for g in self.gps): raise ValueError('GPS de teste em vídeo real')
        if self.evidence_object and ('..' in self.evidence_object or self.evidence_object.startswith('/') or '://' in self.evidence_object):
            raise ValueError('Referência Storage inválida')
        return self


class Review(Strict):
    expected_revision: int = Field(ge=0)
    action: str = Field(pattern='^(approve|change|reject)$')
    final_risk: Risk
    justification: str = Field(min_length=10,max_length=2000)


class LocationUpdate(Strict):
    expected_revision: int = Field(ge=0)
    latitude: float = Field(ge=-90,le=90)
    longitude: float = Field(ge=-180,le=180)
    justification: str = Field(min_length=10,max_length=2000)


def apply_location(record, update, actor):
    if record['revision']!=update.expected_revision: raise ValueError('revision_conflict')
    history=list(record.get('location_history',[]))
    if len(history)>=100:raise ValueError('Limite de alterações de localização atingido.')
    location={'latitude':update.latitude,'longitude':update.longitude,
              'source':'manual','timestamp_seconds':record['timestamp_seconds']}
    history.append({'actor':actor,'at':datetime.now(timezone.utc).isoformat(),
                    'justification':update.justification,'previous':record.get('location'),
                    'location':location})
    return {**record,'location':location,'location_history':history,'revision':record['revision']+1}


def iou(a,b):
    x,y=max(a[0],b[0]),max(a[1],b[1]); x2,y2=min(a[2],b[2]),min(a[3],b[3])
    inter=max(0,x2-x)*max(0,y2-y)
    return inter/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-inter)


def consolidate(data: ImportVideo):
    tracks=[]
    for obs in sorted(data.observations,key=lambda o:(o.frame_index,o.detection_id)):
        candidates=[t for t in tracks if t[-1].damage_type==obs.damage_type
                    and 0<obs.frame_index-t[-1].frame_index<=3
                    and 0<obs.timestamp_seconds-t[-1].timestamp_seconds<=0.5
                    and iou(obs.bbox_xyxy,t[-1].bbox_xyxy)>=0.6]
        # Ambiguidade gera candidato separado; nunca junta duas caixas do mesmo frame.
        if len(candidates)==1: candidates[0].append(obs)
        else: tracks.append([obs])
    result=[]
    for track in tracks:
        first=track[0]
        identity=f'{data.video_id}:{data.model_sha256}:{first.detection_id}'
        oid=hashlib.sha256(identity.encode()).hexdigest()
        near=sorted(data.gps,key=lambda g:abs(g.timestamp_seconds-first.timestamp_seconds))
        location=near[0].model_dump() if near and abs(near[0].timestamp_seconds-first.timestamp_seconds)<=0.5 else None
        result.append({'schema_version':1,'id':oid,'video_id':data.video_id,'model_sha256':data.model_sha256,
          'provenance':data.provenance,'created_at':datetime.now(timezone.utc).isoformat(),
          'source_video_name':data.source_video_name,'source_report_version':data.source_report_version,
          'output_video_name':data.output_video_name,'model_training_run':data.model_training_run,
          'damage_type':first.damage_type,'timestamp_seconds':first.timestamp_seconds,
          'observations':[o.model_dump() for o in track], 'location':location,
          'evidence_object':data.evidence_object,'status':'pending','revision':0,
          'suggested_risk':'indeterminado','risk_rule':'v1_insufficient_physical_context',
          'risk_reason':'Sem dimensões físicas, profundidade e contexto de tráfego; requer avaliação humana.',
          'final_risk':None,'history':[]})
    return result


def apply_review(record, review: Review, actor):
    if len(record['history'])>=100: raise ValueError('Limite de revisões: exportar auditoria antes de continuar')
    if record['revision']!=review.expected_revision: raise ValueError('revision_conflict')
    event={'action':review.action,'final_risk':review.final_risk.value,'justification':review.justification,
           'actor':actor,'at':datetime.now(timezone.utc).isoformat(),'previous_revision':record['revision']}
    return {**record,'status':{'approve':'approved','change':'approved','reject':'rejected'}[review.action],
            'final_risk':None if review.action=='reject' else review.final_risk.value,
            'revision':record['revision']+1,'history':record['history']+[event]}
