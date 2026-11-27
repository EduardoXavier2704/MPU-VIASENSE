"""Smoke test real de bibliotecas, sem pesos, download de modelo ou detecção."""
import importlib.metadata
import argparse
import json
import os
from pathlib import Path
import platform
import sys

from .config import CLASSES, ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Gravar relatório JSON em arquivo novo.")
    args = parser.parse_args()
    # Evita criar configuração Ultralytics no perfil do usuário.
    os.environ.setdefault("YOLO_CONFIG_DIR", str(ROOT / ".ultralytics"))
    import cv2
    import numpy as np
    import torch
    import torchvision
    from torchvision.ops import nms
    from ultralytics import YOLO
    import yaml

    assert sys.prefix != sys.base_prefix, "Usar o Python da .venv."
    assert float((torch.tensor([1.0, 2.0]) * 2).sum()) == 6.0
    boxes = torch.tensor([[0., 0., 10., 10.], [0., 0., 10., 10.]])
    assert nms(boxes, torch.tensor([0.9, 0.8]), 0.5).tolist() == [0]
    image = np.zeros((16, 16, 3), dtype=np.uint8)
    ok, encoded = cv2.imencode(".png", image)
    assert ok and np.array_equal(cv2.imdecode(encoded, cv2.IMREAD_COLOR), image)
    config = ROOT / "data.yaml"
    resolved = yaml.safe_load(config.read_text(encoding="utf-8"))
    assert resolved["names"] == dict(enumerate(CLASSES)), "Classes do YAML e config divergem."
    for split in ("train", "val", "test"):
        expected = ROOT / "datasets" / "viasense" / "images" / split
        assert (config.parent / resolved[split]).resolve() == expected.resolve(), resolved[split]
        assert expected.is_dir(), str(expected)
        assert (ROOT / "datasets" / "viasense" / "labels" / split).is_dir()
    versions = {name: importlib.metadata.version(name) for name in
                ("ultralytics", "opencv-python", "torch", "torchvision", "numpy", "PyYAML")}
    report = {
        "python": platform.python_version(), "executable": sys.executable,
        "isolated": sys.prefix != sys.base_prefix, "versions": versions,
        "cuda_available": torch.cuda.is_available(), "torch_cuda_build": torch.version.cuda,
        "tensor_cpu": "OK", "torchvision_nms": "OK", "opencv_png_roundtrip": "OK",
        "yolo_import": YOLO.__name__, "data_yaml_paths": "OK",
        "trained_model_present": (ROOT / "modelos" / "viasense.pt").is_file(),
        "real_damage_inference_tested": False,
    }
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
