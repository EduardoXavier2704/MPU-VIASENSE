"""Frames locais de relatórios concluídos, disponíveis somente pela API autenticada."""
import json
from pathlib import Path

import cv2


def occurrence_image(record, root):
    root = Path(root).resolve()
    videos = (root / 'videos').resolve()
    observations = record.get('observations', [])
    if not observations:
        raise FileNotFoundError('Ocorrência sem observações.')
    selected = max(observations, key=lambda item: item['confidence'])
    report = None
    for path in sorted((root / 'resultados').glob('video_*/deteccoes.json')):
        if not path.resolve().is_relative_to((root / 'resultados').resolve()):
            continue
        try:
            candidate = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if (candidate.get('source_video', {}).get('id') == record['video_id']
                and candidate.get('model', {}).get('sha256') == record['model_sha256']
                and candidate.get('summary', {}).get('status') == 'completed'):
            matches = [d for d in candidate.get('detections', [])
                       if d.get('detection_id') == selected['detection_id']]
            if any(all(d.get(key) == selected[key] for key in
                       ('frame_index', 'damage_type', 'confidence'))
                   and list(d.get('bbox_xyxy', [])) == list(selected['bbox_xyxy'])
                   for d in matches):
                report = candidate
                break
    if report is None:
        raise FileNotFoundError('Relatório local correspondente não encontrado.')
    source = report['source_video']
    video = Path(source['path']).resolve()
    if not video.is_relative_to(videos) or not video.is_file():
        name=source.get('name','')
        if not name or '/' in name or '\\' in name:
            raise FileNotFoundError('Nome de vídeo inválido.')
        video=(videos/name).resolve()
        if not video.is_relative_to(videos) or not video.is_file():
            raise FileNotFoundError('Vídeo de origem indisponível na pasta videos.')
    if video.stat().st_size != source['size_bytes']:
        raise ValueError('Vídeo alterado desde o processamento.')
    capture = cv2.VideoCapture(str(video))
    try:
        frame = None
        for _ in range(selected['frame_index'] + 1):
            ok, frame = capture.read()
            if not ok:
                raise ValueError('Não foi possível recuperar o frame da ocorrência.')
    finally:
        capture.release()
    if frame.shape[:2] != (source['height'], source['width']):
        raise ValueError('Dimensões do vídeo não correspondem ao relatório.')
    x1, y1, x2, y2 = map(int, selected['bbox_xyxy'])
    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 165, 255), 2)
    label = f"{selected['damage_type']} {selected['confidence']:.1%} - previsao IA"
    cv2.putText(frame, label, (max(0, x1), max(20, y1 - 8)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 165, 255), 2)
    ok, encoded = cv2.imencode('.jpg', frame)
    if not ok:
        raise RuntimeError('Falha ao gerar imagem de evidência.')
    return encoded.tobytes()
