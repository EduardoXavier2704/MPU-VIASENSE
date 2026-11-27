"""Validação do relatório realmente emitido pela Etapa 3, sem inventar evidências."""
from collections import Counter
import math
import re
from pydantic import Field
from .domain import CLASSES, GPS, ImportVideo, Strict


class Stage3Upload(Strict):
    report: dict
    test_mode: bool = False
    confirm_constant_fps: bool = False
    gps: list[GPS] = Field(default_factory=list, max_length=50000)
    evidence_object: str | None = None


def adapt_report(payload, provenance, gps=(), evidence_object=None):
    if not isinstance(payload, dict) or type(payload.get('schema_version')) is not int or payload['schema_version'] != 1:
        raise ValueError('Relatório Etapa 3 exige schema_version inteiro igual a 1.')
    required = ('source_video', 'model', 'summary', 'semantics')
    if any(not isinstance(payload.get(k), dict) for k in required):
        raise ValueError('Relatório sem source_video, model, summary ou semantics válidos.')
    source, model, summary, semantics = (payload[k] for k in required)
    if summary.get('status') != 'completed':
        raise ValueError('Execução incompleta: não importar arquivos parciais.')
    frames = summary.get('frames_processed')
    if type(frames) is not int or frames < 1:
        raise ValueError('frames_processed deve ser um inteiro positivo.')
    for k in ('width', 'height'):
        if type(source.get(k)) is not int or source[k] < 1:
            raise ValueError(f'Dimensão {k} inválida.')
    fps = source.get('fps')
    if type(fps) not in (int, float) or not math.isfinite(fps) or fps <= 0:
        raise ValueError('FPS inválido.')
    if not isinstance(source.get('name'), str) or not source['name'].strip():
        raise ValueError('Nome de vídeo ausente.')
    if semantics.get('frame_index_base') != 0 or semantics.get('bbox_format') != 'xyxy_pixels_original_frame':
        raise ValueError('Semântica de frames/caixas incompatível.')
    if model.get('classes') != list(CLASSES):
        raise ValueError('Classes do relatório incompatíveis com ViaSense.')
    impl = model.get('implementation')
    sha = model.get('sha256')
    if provenance == 'real':
        if impl != 'RoadDamageDetector' or not isinstance(sha, str) or not re.fullmatch('[0-9a-f]{64}', sha):
            raise ValueError('Relatório sintético/sem checkpoint não pode ser importado como real. Use teste separado.')
        if not all(isinstance(model.get(k), str) and model[k].strip() for k in ('training_run', 'dataset_version')):
            raise ValueError('Proveniência do modelo incompleta.')
    elif provenance == 'demo':
        if impl != 'SyntheticFixtureDetector' or sha is not None:
            raise ValueError('Importação de teste aceita somente a fixture sintética identificada, sem hash fictício.')
    else:
        raise ValueError('Proveniência inválida.')
    records = payload.get('detections')
    if not isinstance(records, list) or len(records) > 50000:
        raise ValueError('detections deve ser lista com até 50000 observações.')
    if type(summary.get('detection_observations')) is not int or summary['detection_observations'] != len(records):
        raise ValueError('Contagem do resumo difere da lista de detecções.')
    fields = ('detection_id', 'video_id', 'frame_index', 'timestamp_seconds', 'damage_type', 'confidence', 'bbox_xyxy')
    converted, counts = [], Counter({name: 0 for name in CLASSES})
    for record in records:
        if not isinstance(record, dict) or any(k not in record for k in (*fields, 'frame_number', 'class_id')):
            raise ValueError('Detecção sem campos obrigatórios.')
        frame, cls = record['frame_index'], record['class_id']
        if type(frame) is not int or not 0 <= frame < frames or record['frame_number'] != frame + 1:
            raise ValueError('Índice/número do frame fora da sequência exportada.')
        if type(cls) is not int or cls not in range(3) or record['damage_type'] != CLASSES[cls]:
            raise ValueError('class_id e damage_type inconsistentes.')
        timestamp = record['timestamp_seconds']
        if type(timestamp) not in (int, float) or not math.isfinite(timestamp) or abs(timestamp - frame / fps) > 1e-6:
            raise ValueError('Tempo não corresponde ao frame/FPS declarado.')
        box = record['bbox_xyxy']
        if not isinstance(box, (list, tuple)) or len(box) != 4 or any(type(v) not in (int, float) or not math.isfinite(v) for v in box):
            raise ValueError('Caixa inválida.')
        if not (0 <= box[0] < box[2] <= source['width'] and 0 <= box[1] < box[3] <= source['height']):
            raise ValueError('Caixa fora das dimensões do vídeo.')
        counts[CLASSES[cls]] += 1
        converted.append({k: record[k] for k in fields})
    if summary.get('observations_by_class') != dict(counts):
        raise ValueError('Contagens por classe inconsistentes.')
    return ImportVideo(video_id=source.get('id'), model_sha256=sha, provenance=provenance,
        timing='constant_fps', observations=converted, gps=list(gps), evidence_object=evidence_object,
        source_video_name=source['name'], source_report_version=1,
        output_video_name=payload.get('output_video'), model_training_run=model.get('training_run'))
