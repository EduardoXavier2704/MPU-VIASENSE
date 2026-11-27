"""Publica best.pt e manifesto de uma execução real, sem treinar."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import yaml
from .config import CLASSES, MODELS, ROOT
from .detector import validate_names


def publish(run, preparation, output=MODELS / "viasense.pt"):
    run, preparation, output = Path(run).resolve(), Path(preparation), Path(output).resolve()
    checkpoint = run / "weights" / "best.pt"
    if output.exists() or output.with_suffix(".json").exists():
        raise FileExistsError("Checkpoint/manifesto de destino já existe; não sobrescrever.")
    if not checkpoint.is_file() or not (run / "args.yaml").is_file():
        raise FileNotFoundError("Execução sem best.pt/args.yaml; treinamento real pendente.")
    with (run / "results.csv").open(encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    if not rows:
        raise ValueError("Sem histórico real de treinamento.")
    data = json.loads(preparation.read_text(encoding="utf-8"))
    if not data.get("inventory") or len(data.get("dataset_version", "")) != 64:
        raise ValueError("Preparação sem proveniência e versão de dados.")
    version = hashlib.sha256(json.dumps(data["inventory"], sort_keys=True).encode()).hexdigest()
    if version != data["dataset_version"]:
        raise ValueError("Inventário difere da versão registrada.")
    args = yaml.safe_load((run / "args.yaml").read_text(encoding="utf-8"))
    if Path(args.get("data", "")).resolve().parent != preparation.resolve().parent:
        raise ValueError("A execução não aponta para o dataset desta preparação.")
    os.environ.setdefault("YOLO_CONFIG_DIR", str(ROOT / ".ultralytics"))
    from ultralytics import YOLO
    model = YOLO(str(checkpoint))  # somente checkpoints locais confiáveis
    validate_names(model.names)
    if model.task != "detect":
        raise ValueError("Modelo não é de detecção.")
    with checkpoint.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    manifest = {"task": "detect", "classes": list(CLASSES), "training_run": str(run),
                "dataset_version": data["dataset_version"], "sha256": digest}
    output.parent.mkdir(parents=True, exist_ok=True)
    with checkpoint.open("rb") as source, output.open("xb") as target:
        shutil.copyfileobj(source, target)
    with output.with_suffix(".json").open("x", encoding="utf-8") as target:
        json.dump(manifest, target, indent=2, ensure_ascii=False)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("preparation", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(publish(args.run, args.preparation)))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Checkpoint não publicado: {exc}\n")


if __name__ == "__main__":
    main()
