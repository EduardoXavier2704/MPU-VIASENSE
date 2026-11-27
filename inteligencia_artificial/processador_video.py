"""Processamento sequencial de vídeo local com o detector de danos do projeto."""
import argparse
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import uuid

import cv2
import numpy as np

from .config import CLASSES, RESULTS, InferenceConfig
from .detector import RoadDamageDetector

COLORS = ((0, 80, 255), (0, 220, 255), (255, 180, 0))
LABELS = ("buraco", "rachadura longitudinal", "rachadura transversal")
VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".m4v"}


@dataclass(frozen=True)
class VideoResult:
    video: Path
    json: Path
    frames_processed: int
    detection_observations: int


def _checked_detections(detections, width, height):
    """Não escreve resultados numéricos inválidos ou classes inconsistentes."""
    for detection in detections:
        if (type(detection.class_id) is not int or detection.class_id not in range(len(CLASSES))
                or detection.class_name != CLASSES[detection.class_id]):
            raise ValueError("Classe inválida retornada pelo detector.")
        if not math.isfinite(detection.confidence) or not 0 <= detection.confidence <= 1:
            raise ValueError("Confiança inválida retornada pelo detector.")
        if len(detection.xyxy) != 4 or not all(math.isfinite(v) for v in detection.xyxy):
            raise ValueError("Caixa inválida retornada pelo detector.")
        x1, y1, x2, y2 = detection.xyxy
        if not (0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height):
            raise ValueError("Caixa fora dos limites do frame ou sem área positiva.")
        yield detection


def _annotate(frame, detections, frame_index):
    annotated = frame.copy()
    height, width = annotated.shape[:2]
    for detection in detections:
        x1, y1, x2, y2 = detection.xyxy
        start = (min(width - 1, int(x1)), min(height - 1, int(y1)))
        end = (min(width - 1, int(x2)), min(height - 1, int(y2)))
        color = COLORS[detection.class_id]
        cv2.rectangle(annotated, start, end, color, 2)
        label = f"{LABELS[detection.class_id]} {detection.confidence:.1%}"
        scale = 0.45
        (text_width, _), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, scale, 1)
        if text_width > width - 2:
            scale *= max(1, width - 2) / text_width
            (text_width, _), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, scale, 1)
        label_x = max(0, min(start[0], width - text_width - 1))
        label_y = min(height - 1, max(15, start[1] - 6))
        cv2.putText(annotated, label, (label_x, label_y),
                    cv2.FONT_HERSHEY_SIMPLEX, scale, color, 1, cv2.LINE_AA)
    cv2.putText(annotated, f"Frame {frame_index + 1}", (8, height - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
    return annotated


def _verify_export(path, expected_count, width, height):
    """Reabre e decodifica a saída: write() sozinho não confirma a gravação."""
    capture = cv2.VideoCapture(str(path))
    try:
        if not capture.isOpened():
            raise RuntimeError("Não foi possível reabrir o MP4 exportado.")
        count = 0
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            if frame is None or frame.shape[:2] != (height, width):
                raise RuntimeError("Dimensões inválidas no MP4 exportado.")
            count += 1
        if count != expected_count:
            raise RuntimeError(f"MP4 incompleto: {count} frames exportados para {expected_count} processados.")
    finally:
        capture.release()


def process_video(video_path: str | Path, config: InferenceConfig | None = None,
                  *, output_root: str | Path = RESULTS) -> VideoResult:
    """Gera um MP4 sem áudio e JSON; falhas não publicam resultados parciais.

    Cada registro é observação em um frame, não uma ocorrência viária única.
    Tempos são estimados por índice/FPS nominal; não são PTS exatos de vídeo VFR.
    """
    source = Path(video_path).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Vídeo ausente: {source}")
    if source.suffix.lower() not in VIDEO_EXTENSIONS:
        raise ValueError("Informe um arquivo local de vídeo MP4, AVI, MOV, MKV, WEBM ou M4V.")
    if source.stat().st_size == 0:
        raise ValueError("Arquivo de vídeo vazio.")
    config = config or InferenceConfig()
    capture = cv2.VideoCapture(str(source))
    writer = None
    run_dir = None
    committed = False
    owned_files = []
    try:
        if not capture.isOpened():
            raise ValueError("OpenCV não conseguiu abrir o vídeo; arquivo inválido ou codec indisponível.")
        ok, frame = capture.read()
        if not ok or frame is None:
            raise ValueError("O vídeo não contém um primeiro frame decodificável.")
        fps = float(capture.get(cv2.CAP_PROP_FPS))
        if not math.isfinite(fps) or fps <= 0:
            raise ValueError("FPS ausente ou inválido; não será inventada uma base de tempo.")
        height, width = frame.shape[:2]
        if width < 2 or height < 2 or width % 2 or height % 2:
            raise ValueError("MP4 requer dimensões pares neste pipeline; recodifique a entrada sem corte implícito.")
        declared = float(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        expected = round(declared) if math.isfinite(declared) and declared >= 1 else None
        # O modelo é obrigatório: não existe modo de produção sem inferência.
        detector = RoadDamageDetector(config)
        run_id = uuid.uuid4().hex
        video_id = uuid.uuid4().hex
        destination = Path(output_root).expanduser().resolve()
        destination.mkdir(parents=True, exist_ok=True)
        run_dir = destination / f"video_{run_id}"
        run_dir.mkdir()  # novo diretório exclusivo; nunca sobrescreve resultado existente
        partial_video = run_dir / "marcado.partial.mp4"
        partial_json = run_dir / "deteccoes.partial.json"
        final_video = run_dir / "marcado.mp4"
        final_json = run_dir / "deteccoes.json"
        owned_files = [partial_video, partial_json, final_video, final_json]
        writer = cv2.VideoWriter(str(partial_video), cv2.VideoWriter_fourcc(*"mp4v"),
                                 fps, (width, height))
        if not writer.isOpened():
            raise RuntimeError("Não foi possível inicializar o encoder MP4/mp4v.")
        header = {
            "schema_version": 1, "run_id": run_id,
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "source_video": {"id": video_id, "name": source.name, "path": str(source),
                             "size_bytes": source.stat().st_size, "fps": fps,
                             "width": width, "height": height, "declared_frames": expected},
            "model": {"implementation": type(detector).__name__, "weights": str(config.weights),
                      "classes": list(CLASSES),
                      **{key: detector.manifest[key] for key in ("sha256", "training_run", "dataset_version")}},
            "inference": {k: v for k, v in asdict(config).items() if k != "weights"},
            "semantics": {"record_unit": "frame_detection_observation",
                          "frame_index_base": 0, "bbox_format": "xyxy_pixels_original_frame",
                          "timestamp_basis": "frame_index / nominal_fps_estimate",
                          "unique_road_occurrences": None,
                          "audio_preserved": False,
                          "note": "Observações repetidas não equivalem a danos únicos; sem rastreamento/deduplicação."},
            "output_video": final_video.name,
        }
        frames_processed, observations = 0, 0
        counts = Counter({name: 0 for name in CLASSES})
        with partial_json.open("x", encoding="utf-8") as stream:
            # A lista de observações é gravada incrementalmente, sem reter o vídeo em RAM.
            stream.write(json.dumps(header, ensure_ascii=False, allow_nan=False)[:-1])
            stream.write(', "detections": [')
            first = True
            while ok:
                if (not isinstance(frame, np.ndarray) or frame.dtype != np.uint8
                        or frame.shape != (height, width, 3)):
                    raise ValueError(f"Frame {frames_processed} inválido ou com dimensões variáveis.")
                detections = list(_checked_detections(detector.detect_frame(frame), width, height))
                writer.write(_annotate(frame, detections, frames_processed))
                for detection in detections:
                    record = {
                        "detection_id": f"{run_id}:{observations}", "video_id": video_id,
                        "frame_index": frames_processed, "frame_number": frames_processed + 1,
                        "timestamp_seconds": frames_processed / fps,
                        "class_id": detection.class_id, "damage_type": detection.class_name,
                        "confidence": detection.confidence, "bbox_xyxy": list(detection.xyxy),
                    }
                    if not first:
                        stream.write(",")
                    json.dump(record, stream, ensure_ascii=False, allow_nan=False)
                    first = False
                    observations += 1
                    counts[detection.class_name] += 1
                frames_processed += 1
                ok, frame = capture.read()
            if expected is not None and frames_processed != expected:
                raise RuntimeError(f"Leitura incompleta ou metadados inconsistentes: {frames_processed}/{expected} frames.")
            summary = {"status": "completed", "frames_processed": frames_processed,
                       "detection_observations": observations,
                       "observations_by_class": dict(counts), "unique_road_occurrences": None,
                       "input_integrity": "basic_decode_and_declared_frame_count_check",
                       "input_frame_count_verified": expected is not None}
            stream.write('], "summary": ')
            json.dump(summary, stream, ensure_ascii=False, allow_nan=False)
            stream.write("}\n")
        writer.release()
        writer = None
        capture.release()
        _verify_export(partial_video, frames_processed, width, height)
        partial_video.rename(final_video)
        partial_json.rename(final_json)
        committed = True
        return VideoResult(final_video, final_json, frames_processed, observations)
    finally:
        capture.release()
        if writer is not None:
            writer.release()
        if run_dir is not None and not committed:
            # Apenas arquivos criados nesta execução, sem remoção recursiva.
            for path in owned_files:
                path.unlink(missing_ok=True)
            run_dir.rmdir()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("--weights", type=Path, default=InferenceConfig().weights)
    args = parser.parse_args()
    try:
        result = process_video(args.video, InferenceConfig(weights=args.weights))
    except (OSError, ValueError, RuntimeError, cv2.error) as exc:
        parser.exit(2, f"Processamento não concluído: {exc}\n")
    except KeyboardInterrupt:
        parser.exit(130, "Processamento interrompido; recursos liberados e saídas parciais removidas.\n")
    print(json.dumps({"video": str(result.video), "json": str(result.json),
                      "frames_processed": result.frames_processed,
                      "detection_observations": result.detection_observations}, ensure_ascii=False))


if __name__ == "__main__":
    main()
