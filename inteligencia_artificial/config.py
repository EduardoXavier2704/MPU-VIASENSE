"""Caminhos independentes do diretório atual e parâmetros de inferência."""
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
import math

ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = ROOT.parent
VIDEOS = PROJECT_ROOT / "videos"
RESULTS = PROJECT_ROOT / "resultados"
DATASETS = ROOT / "datasets"
MODELS = ROOT / "modelos"
YOLO_DATA = DATASETS / "viasense"
CLASSES = ("buraco", "rachadura_longitudinal", "rachadura_transversal")
RDD_CLASSES = MappingProxyType({"D40": 0, "D00": 1, "D10": 2})


@dataclass(frozen=True)
class InferenceConfig:
    weights: Path = MODELS / "viasense.pt"
    confidence: float = 0.25
    iou: float = 0.45
    image_size: int = 640
    device: str = "cpu"
    max_detections: int = 100

    def __post_init__(self):
        path = Path(self.weights).expanduser()
        object.__setattr__(self, "weights", (path if path.is_absolute() else ROOT / path).resolve())
        if not (math.isfinite(self.confidence) and 0 < self.confidence <= 1):
            raise ValueError("confidence deve estar entre 0 (exclusivo) e 1.")
        if not (math.isfinite(self.iou) and 0 < self.iou <= 1):
            raise ValueError("iou deve estar entre 0 (exclusivo) e 1.")
        if type(self.image_size) is not int or self.image_size <= 0 or self.image_size % 32:
            raise ValueError("image_size deve ser um inteiro positivo múltiplo de 32.")
        if type(self.max_detections) is not int or self.max_detections < 1:
            raise ValueError("max_detections deve ser um inteiro positivo.")
