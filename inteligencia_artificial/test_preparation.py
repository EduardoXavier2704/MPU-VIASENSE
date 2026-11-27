"""Testes de contratos e divisão; fixtures sintéticas não são detecções."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from .config import CLASSES, InferenceConfig, RDD_CLASSES
from .detector import RoadDamageDetector, validate_artifact, validate_names
from .split_dataset import assign_splits


class PreparationTests(unittest.TestCase):
    def test_class_mapping(self):
        self.assertEqual(dict(RDD_CLASSES), {"D40": 0, "D00": 1, "D10": 2})
        self.assertNotIn("D20", RDD_CLASSES)

    def test_invalid_thresholds(self):
        for params in ({"confidence": 0}, {"confidence": float("nan")},
                       {"iou": 2}, {"image_size": 641}, {"max_detections": 0}):
            with self.subTest(params=params), self.assertRaises(ValueError):
                InferenceConfig(**params)

    def test_generic_classes_rejected(self):
        with self.assertRaises(ValueError):
            validate_names({0: "person", 1: "car"})
        with self.assertRaises(ValueError):
            validate_names(list(reversed(CLASSES)))
        validate_names(dict(enumerate(CLASSES)))

    def test_missing_model_fails_before_load(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError):
                RoadDamageDetector(InferenceConfig(weights=Path(directory) / "missing.pt"))

    def test_manifest_and_integrity_guards(self):
        with tempfile.TemporaryDirectory() as directory:
            weights = Path(directory) / "fixture.pt"
            weights.write_bytes(b"test fixture only - not a model")
            with self.assertRaises(FileNotFoundError):
                validate_artifact(weights)
            manifest = {"task": "detect", "classes": list(CLASSES), "training_run": "fixture",
                        "dataset_version": "fixture", "sha256": "0" * 64}
            weights.with_suffix(".json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaises(ValueError):
                validate_artifact(weights)
            manifest["sha256"] = hashlib.sha256(weights.read_bytes()).hexdigest()
            weights.with_suffix(".json").write_text(json.dumps(manifest), encoding="utf-8")
            validate_artifact(weights)  # Verifica contrato/hash; NÃO carrega os bytes como pesos.

    def test_video_rejected_before_inference(self):
        with tempfile.TemporaryDirectory() as directory:
            video = Path(directory) / "fixture.mp4"
            video.touch()
            # Testa só a validação de entrada, sem modelo ou resultados inventados.
            detector = object.__new__(RoadDamageDetector)
            with self.assertRaisesRegex(ValueError, "Somente imagens locais"):
                detector.detect_image(video)

    @staticmethod
    def rows():
        return [{"image_id": f"image_{i}", "group_id": f"sequence_{i // 2}",
                 "sha256": hashlib.sha256(str(i).encode()).hexdigest()} for i in range(20)]

    def test_split_no_sequence_leak(self):
        rows = self.rows()
        output = assign_splits(rows)
        self.assertEqual(len(output), len(rows))
        self.assertEqual({r["split"] for r in output}, {"train", "val", "test"})
        for group in {r["group_id"] for r in rows}:
            self.assertEqual(len({r["split"] for r in output if r["group_id"] == group}), 1)

    def test_split_deterministic(self):
        rows = self.rows()
        self.assertEqual(assign_splits(rows), assign_splits(list(reversed(rows))))

    def test_split_rejects_duplicate_hash(self):
        rows = self.rows()
        rows[-1]["sha256"] = rows[0]["sha256"]
        with self.assertRaises(ValueError):
            assign_splits(rows)

    def test_split_rejects_duplicate_id(self):
        rows = self.rows()
        rows[-1]["image_id"] = rows[0]["image_id"]
        with self.assertRaises(ValueError):
            assign_splits(rows)

    def test_split_requires_reviewed_groups(self):
        for rows in ([], self.rows()[:2], [{**r, "group_id": ""} for r in self.rows()],
                     [{**r, "group_id": " route "} for r in self.rows()]):
            with self.subTest(rows=len(rows)), self.assertRaises(ValueError):
                assign_splits(rows)


if __name__ == "__main__":
    unittest.main()
