"""Planeja splits por sequência revisada, sem copiar imagens nem treinar."""
import argparse
import csv
import random
import re
from collections import Counter
from pathlib import Path

FIELDS = ("image_id", "group_id", "sha256")


def assign_splits(rows: list[dict], seed: int = 42) -> list[dict]:
    """70/15/15 aproximado por GRUPO; recusa duplicatas exatas e grupos vazios.

    group_id deve identificar toda a sequência/rota/sessão, não cada frame.
    A qualidade desse agrupamento precisa ser revisada antes do treinamento.
    """
    if not rows:
        raise ValueError("Manifesto vazio; nenhum dataset foi preparado.")
    ids, hashes, groups = set(), set(), set()
    for row in rows:
        if any(not isinstance(row.get(k), str) or not row[k].strip() for k in FIELDS):
            raise ValueError(f"Campos obrigatórios: {FIELDS}")
        if any(row[k] != row[k].strip() for k in FIELDS):
            raise ValueError("Remover espaços nas extremidades dos IDs, grupos e hashes.")
        if row["image_id"] in ids:
            raise ValueError("image_id duplicado.")
        if not re.fullmatch(r"[0-9a-f]{64}", row["sha256"]):
            raise ValueError("sha256 deve ser o hash real da imagem, hexadecimal minúsculo.")
        if row["sha256"] in hashes:
            raise ValueError("Imagem duplicada por SHA-256; deduplicar antes do split.")
        ids.add(row["image_id"])
        hashes.add(row["sha256"])
        groups.add(row["group_id"])
    if len(groups) < 3:
        raise ValueError("São necessários ao menos três grupos independentes.")
    ordered = sorted(groups)
    random.Random(seed).shuffle(ordered)
    n_test = max(1, round(len(ordered) * 0.15))
    n_val = max(1, round(len(ordered) * 0.15))
    assignments = {}
    for i, group in enumerate(ordered):
        assignments[group] = "test" if i < n_test else "val" if i < n_test + n_val else "train"
    return [{**row, "split": assignments[row["group_id"]]}
            for row in sorted(rows, key=lambda row: row["image_id"])]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    try:
        with args.manifest.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != list(FIELDS):
                raise ValueError(f"Cabeçalho deve ser {','.join(FIELDS)}")
            rows = assign_splits(list(reader), args.seed)
        with args.output.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=[*FIELDS, "split"])
            writer.writeheader()
            writer.writerows(rows)
        print(dict(Counter(row["split"] for row in rows)))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Split não gerado: {exc}\n")


if __name__ == "__main__":
    main()
