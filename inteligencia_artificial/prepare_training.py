"""Converte VOC e materializa splits REVISADOS; não baixa dados nem treina."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

import cv2
import numpy as np
import yaml

from .config import CLASSES, RDD_CLASSES


def convert_voc(annotation, width, height, origin, reviewed_negative=False):
    if origin not in (0, 1):
        raise ValueError("Informar origem VOC 0 ou 1 após conferir a fonte.")
    tree = ET.parse(annotation).getroot()
    if (int(tree.findtext("size/width")), int(tree.findtext("size/height"))) != (width, height):
        raise ValueError("Dimensões XML/imagem divergem.")
    lines, counts = [], Counter()
    for obj in tree.findall("object"):
        name = obj.findtext("name", "").strip()
        if name not in RDD_CLASSES:
            raise ValueError(f"Rótulo não mapeado {name!r}: colocar imagem em revisão, sem apagar o objeto.")
        if obj.findtext("difficult", "0") != "0":
            raise ValueError("Objeto difficult exige revisão; não será ignorado silenciosamente.")
        box = obj.find("bndbox")
        x1, y1, x2, y2 = [float(box.findtext(k)) for k in ("xmin", "ymin", "xmax", "ymax")]
        # Origem 1: intervalo VOC inclusivo -> bordas zero-based [xmin-1, xmax].
        x1, y1 = x1 - origin, y1 - origin
        if not (0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height):
            raise ValueError("Caixa inválida; corrigir na origem antes da conversão.")
        cls = RDD_CLASSES[name]
        lines.append(f"{cls} {(x1+x2)/(2*width):.8f} {(y1+y2)/(2*height):.8f} {(x2-x1)/width:.8f} {(y2-y1)/height:.8f}")
        counts[CLASSES[cls]] += 1
    if not lines and not reviewed_negative:
        raise ValueError("XML sem objetos: negativo deve ser revisado em fluxo próprio.")
    return lines, counts


def prepare(manifest, raw_root, destination, origin):
    manifest, raw_root, destination = Path(manifest), Path(raw_root).resolve(), Path(destination).resolve()
    if destination.exists():
        raise FileExistsError("Destino deve ser novo; dados existentes não serão sobrescritos.")
    with manifest.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames not in (["image", "annotation", "group_id", "split"],
                                     ["image", "annotation", "group_id", "split", "negative_reviewed"]):
            raise ValueError("Cabeçalho esperado: image,annotation,group_id,split")
        rows = list(reader)
    if not rows:
        raise ValueError("Manifesto vazio; dados reais ainda não fornecidos.")
    groups, hashes, names, prepared = {}, set(), set(), []
    counts = {split: Counter() for split in ("train", "val", "test")}
    for row in rows:
        if any(not v or v != v.strip() for v in row.values()):
            raise ValueError("Campos vazios/espaços no manifesto.")
        split, group = row["split"], row["group_id"]
        if split not in counts:
            raise ValueError("Split deve ser train, val ou test.")
        if group in groups and groups[group] != split:
            raise ValueError("Mesma sequência/rota atravessa splits.")
        groups[group] = split
        image, annotation = [(raw_root / row[key]).resolve() for key in ("image", "annotation")]
        if not all(p.is_relative_to(raw_root) and p.is_file() for p in (image, annotation)):
            raise ValueError("Arquivos ausentes ou fora da pasta raw autorizada.")
        digest = hashlib.sha256(image.read_bytes()).hexdigest()
        annotation_digest = hashlib.sha256(annotation.read_bytes()).hexdigest()
        if digest in hashes:
            raise ValueError("Imagem repetida: deduplicar antes da preparação.")
        hashes.add(digest)
        name = image.stem
        if name.casefold() in names:
            raise ValueError("Nomes-base colidem; desambiguar na origem.")
        names.add(name.casefold())
        frame = cv2.imdecode(np.fromfile(image, dtype=np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            raise ValueError(f"Imagem ilegível: {image}")
        if row.get('negative_reviewed','false') not in ('true','false'):
            raise ValueError('negative_reviewed deve ser true ou false após revisão humana')
        lines, objects = convert_voc(annotation, frame.shape[1], frame.shape[0], origin,
                                     row.get('negative_reviewed')=='true')
        counts[split].update(objects)
        prepared.append((row, image, lines, digest, annotation_digest))
    for split in counts:
        if any(counts[split][name] == 0 for name in CLASSES):
            raise ValueError(f"Split {split} não tem exemplos das três classes; revisar divisão.")
    # Toda validação acima é feita antes de criar arquivos de saída.
    destination.mkdir(parents=True)
    for split in counts:
        (destination / "images" / split).mkdir(parents=True)
        (destination / "labels" / split).mkdir(parents=True)
    provenance = []
    for row, image, lines, digest, annotation_digest in prepared:
        split = row["split"]
        shutil.copy2(image, destination / "images" / split / image.name)
        (destination / "labels" / split / (image.stem + ".txt")).write_text("\n".join(lines)+("\n" if lines else ""), encoding="utf-8")
        label_bytes=(destination / "labels" / split / (image.stem + ".txt")).read_bytes()
        provenance.append({**row, "image_sha256": digest, "annotation_sha256": annotation_digest,
                           "label_sha256": hashlib.sha256(label_bytes).hexdigest()})
    version = hashlib.sha256(json.dumps(provenance, sort_keys=True).encode()).hexdigest()
    report = {"dataset_version": version, "voc_origin": origin,
              "counts": {k: dict(v) for k, v in counts.items()}, "inventory": provenance,
              "review_required": "quase duplicatas e grupos precisam de revisão humana"}
    (destination / "preparation.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    (destination / "data.yaml").write_text(yaml.safe_dump({"path": str(destination),
        "train": "images/train", "val": "images/val", "test": "images/test",
        "names": dict(enumerate(CLASSES))}, allow_unicode=True), encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("raw_root", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--voc-origin", type=int, choices=(0, 1), required=True)
    args = parser.parse_args()
    try:
        result = prepare(args.manifest, args.raw_root, args.destination, args.voc_origin)
        print(json.dumps({k: result[k] for k in ("dataset_version", "counts")}))
    except (OSError, ValueError, TypeError, ET.ParseError) as exc:
        parser.exit(2, f"Dados não preparados: {exc}\n")


if __name__ == "__main__":
    main()
