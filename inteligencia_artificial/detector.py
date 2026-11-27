"""Inferência em imagem local ou frame BGR; exige pesos próprios revisados."""
import argparse
from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path

from .config import CLASSES, ROOT, InferenceConfig


def validate_names(names):
    expected = dict(enumerate(CLASSES))
    actual = dict(enumerate(names)) if isinstance(names, list) else names
    if actual != expected:
        raise ValueError(f"Classes do modelo incompatíveis. Esperado: {expected}; recebido: {actual}")


def validate_artifact(weights: Path):
    if not weights.is_file():
        raise FileNotFoundError(f"Modelo treinado ausente: {weights}. Nenhum peso será baixado.")
    if weights.suffix.lower() != ".pt":
        raise ValueError("Esta etapa aceita somente checkpoint local .pt.")
    manifest_path = weights.with_suffix(".json")
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Manifesto revisado ausente: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        raise ValueError("Manifesto deve ser um objeto JSON.")
    if manifest.get("task") != "detect" or manifest.get("classes") != list(CLASSES):
        raise ValueError("Manifesto deve declarar task=detect e as três classes, na ordem configurada.")
    if not all(isinstance(manifest.get(key), str) and manifest[key].strip()
               for key in ("training_run", "dataset_version", "sha256")):
        raise ValueError("Manifesto precisa de training_run, dataset_version e sha256 reais.")
    with weights.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    if manifest["sha256"] != digest:
        raise ValueError("SHA-256 do checkpoint difere do manifesto.")
    return manifest


@dataclass(frozen=True)
class Detection:
    class_id: int
    class_name: str
    confidence: float
    xyxy: tuple[float, float, float, float]


class RoadDamageDetector:
    def __init__(self, config: InferenceConfig | None = None):
        self.config = config or InferenceConfig()
        self.manifest = validate_artifact(self.config.weights)
        os.environ.setdefault("YOLO_CONFIG_DIR", str(ROOT / ".ultralytics"))
        from ultralytics import YOLO
        self.model = YOLO(str(self.config.weights), task="detect")
        if self.model.task != "detect":
            raise ValueError("O checkpoint não é de detecção.")
        validate_names(self.model.names)

    def detect_image(self, image_path: str | Path) -> list[Detection]:
        path = Path(image_path).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Imagem ausente: {path}")
        if path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}:
            raise ValueError("Somente imagens locais são aceitas aqui; para vídeos use processador_video.")
        import cv2
        import numpy as np
        image = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError(f"Imagem inválida ou ilegível: {path}")
        return self.detect_frame(image)

    def detect_frame(self, image) -> list[Detection]:
        """Recebe frame BGR uint8 e retorna caixas em pixels do frame original."""
        import numpy as np
        if (not isinstance(image, np.ndarray) or image.dtype != np.uint8
                or image.ndim != 3 or image.shape[2] != 3
                or image.shape[0] == 0 or image.shape[1] == 0):
            raise ValueError("Frame deve ser uma matriz BGR uint8 não vazia (H, W, 3).")
        result = self.model.predict(
            source=image, conf=self.config.confidence, iou=self.config.iou,
            imgsz=self.config.image_size, device=self.config.device,
            max_det=self.config.max_detections, save=False, verbose=False,
        )[0]
        detections = []
        if result.boxes is not None:
            for box in result.boxes:
                class_id = int(box.cls.item())
                if class_id not in range(len(CLASSES)):
                    raise ValueError(f"ID de classe inesperado: {class_id}")
                detections.append(Detection(class_id, CLASSES[class_id], float(box.conf.item()),
                                            tuple(float(v) for v in box.xyxy[0].tolist())))
        return detections


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--weights", type=Path, default=InferenceConfig().weights)
    args = parser.parse_args()
    try:
        detector = RoadDamageDetector(InferenceConfig(weights=args.weights))
        print(json.dumps([asdict(d) for d in detector.detect_image(args.image)], ensure_ascii=False))
    except (FileNotFoundError, ValueError) as exc:
        parser.exit(2, f"Detector indisponível: {exc}\n")


if __name__ == "__main__":
    main()
