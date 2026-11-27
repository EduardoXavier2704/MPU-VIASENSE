"""Testes técnicos com codecs reais e detector substituído SOMENTE nos testes.

Nenhuma fixture abaixo executa YOLO ou comprova a detecção de danos reais.
"""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import cv2
import numpy as np

from .config import InferenceConfig
from .detector import Detection, RoadDamageDetector
from . import processador_video as video


def create_fixture(path: Path, frames=6, fps=10.0):
    """Vídeo sintético explicitamente identificado, sem imagens de vias."""
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (320, 192))
    try:
        if not writer.isOpened():
            raise RuntimeError("Encoder mp4v indisponível: o teste não pode ser aprovado.")
        for index in range(frames):
            frame = np.full((192, 320, 3), 20 + index * 15, dtype=np.uint8)
            cv2.putText(frame, "SYNTHETIC - NO YOLO / ROAD", (5, 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.43, (255, 255, 255), 1, cv2.LINE_AA)
            writer.write(frame)
    finally:
        writer.release()
    video._verify_export(path, frames, 320, 192)


class SyntheticFixtureDetector:
    """Saídas determinísticas inventadas para testar I/O; NÃO é modelo YOLO."""
    def __init__(self, config):
        self.config = config
        self.manifest = {"sha256": None, "training_run": "TECHNICAL_TEST_ONLY_NO_YOLO",
                         "dataset_version": "SYNTHETIC_NO_ROAD_DATA"}
        self.frames_seen = 0

    def detect_frame(self, frame):
        self.frames_seen += 1
        if self.frames_seen % 3 == 0:
            return []
        return [Detection(0, "buraco", 0.9, (30.0, 65.0, 220.0, 160.0))]


class CaptureProxy:
    """Altera apenas metadados para testar falhas; leitura real do MP4."""
    def __init__(self, capture, *, fps=None, extra_frames=0):
        self.capture = capture
        self.fps = fps
        self.extra_frames = extra_frames
        self.released = False

    def isOpened(self):
        return self.capture.isOpened()

    def read(self):
        return self.capture.read()

    def get(self, prop):
        if prop == cv2.CAP_PROP_FPS and self.fps is not None:
            return self.fps
        value = self.capture.get(prop)
        return value + self.extra_frames if prop == cv2.CAP_PROP_FRAME_COUNT else value

    def release(self):
        self.capture.release()
        self.released = True


class VideoTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "SYNTHETIC_TEST_NO_ROAD.mp4"
        self.output = self.root / "results"
        self.config = InferenceConfig(weights=self.root / "TEST_ONLY_NO_MODEL.pt")

    def run_fixture(self):
        with patch.object(video, "RoadDamageDetector", SyntheticFixtureDetector):
            return video.process_video(self.source, self.config, output_root=self.output)

    def test_missing_input(self):
        with patch.object(video, "RoadDamageDetector") as loader:
            with self.assertRaises(FileNotFoundError):
                video.process_video(self.source, output_root=self.output)
            loader.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_empty_and_corrupt_input(self):
        self.source.touch()
        with self.assertRaises(ValueError):
            self.run_fixture()
        self.source.write_bytes(b"corrupt test fixture, not an MP4")
        with self.assertRaises(ValueError):
            self.run_fixture()
        self.assertFalse(self.output.exists())

    def test_missing_model_does_not_export(self):
        create_fixture(self.source)
        with self.assertRaisesRegex(FileNotFoundError, "Modelo treinado ausente"):
            video.process_video(self.source, self.config, output_root=self.output)
        self.assertFalse(self.output.exists())

    def test_real_codec_frames_json_and_annotations_with_stub(self):
        create_fixture(self.source)
        source_hash = hashlib.sha256(self.source.read_bytes()).hexdigest()
        result = self.run_fixture()
        data = json.loads(result.json.read_text(encoding="utf-8"))
        self.assertEqual(result.frames_processed, 6)
        self.assertEqual(result.detection_observations, 4)
        self.assertEqual(data["summary"]["frames_processed"], 6)
        self.assertEqual(data["summary"]["detection_observations"], 4)
        self.assertIsNone(data["summary"]["unique_road_occurrences"])
        self.assertEqual(data["model"]["implementation"], "SyntheticFixtureDetector")
        self.assertEqual(data["model"]["training_run"], "TECHNICAL_TEST_ONLY_NO_YOLO")
        self.assertIsNone(data["model"]["sha256"])
        records = data["detections"]
        self.assertEqual([r["frame_index"] for r in records], [0, 1, 3, 4])
        self.assertEqual([r["timestamp_seconds"] for r in records], [0, .1, .3, .4])
        self.assertEqual(len({r["detection_id"] for r in records}), 4)
        for record in records:
            self.assertEqual(record["video_id"], data["source_video"]["id"])
            self.assertEqual(record["frame_number"], record["frame_index"] + 1)
            self.assertEqual(record["damage_type"], "buraco")
            self.assertEqual(record["confidence"], .9)
            self.assertEqual(record["bbox_xyxy"], [30., 65., 220., 160.])
        self.assertEqual(data["summary"]["observations_by_class"]["buraco"], len(records))
        capture = cv2.VideoCapture(str(result.video))
        decoded = []
        try:
            while True:
                ok, frame = capture.read()
                if not ok:
                    break
                decoded.append(frame)
        finally:
            capture.release()
        self.assertEqual(len(decoded), 6)
        for index, frame in enumerate(decoded):
            # Confere caixa vermelha no frame correto, após MP4 com perdas.
            blue, green, red = frame[64:68, 75:85].mean(axis=(0, 1))
            red_box = red > green + 40 and red > blue + 60
            self.assertEqual(bool(red_box), index in {0, 1, 3, 4})
        self.assertEqual(hashlib.sha256(self.source.read_bytes()).hexdigest(), source_hash)
        self.assertFalse(list(result.video.parent.glob("*.partial.*")))

    def test_empty_detections_are_valid_after_actual_stub_calls(self):
        create_fixture(self.source)
        fixture = SyntheticFixtureDetector(self.config)
        fixture.detect_frame = Mock(return_value=[])
        with patch.object(video, "RoadDamageDetector", return_value=fixture):
            result = video.process_video(self.source, self.config, output_root=self.output)
        self.assertEqual(fixture.detect_frame.call_count, 6)
        data = json.loads(result.json.read_text(encoding="utf-8"))
        self.assertEqual(data["detections"], [])
        self.assertEqual(data["summary"]["detection_observations"], 0)
        self.assertIsNone(data["summary"]["unique_road_occurrences"])

    def test_inference_error_removes_partial_outputs(self):
        create_fixture(self.source)
        fixture = SyntheticFixtureDetector(self.config)
        fixture.detect_frame = Mock(side_effect=[[], RuntimeError("fixture inference error")])
        with patch.object(video, "RoadDamageDetector", return_value=fixture):
            with self.assertRaisesRegex(RuntimeError, "fixture inference error"):
                video.process_video(self.source, self.config, output_root=self.output)
        self.assertEqual(list(self.output.iterdir()), [])

    def test_writer_failure_releases_resources(self):
        create_fixture(self.source)
        writer = Mock()
        writer.isOpened.return_value = False
        with patch.object(video, "RoadDamageDetector", SyntheticFixtureDetector), \
             patch.object(video.cv2, "VideoWriter", return_value=writer):
            with self.assertRaisesRegex(RuntimeError, "encoder"):
                video.process_video(self.source, self.config, output_root=self.output)
        writer.release.assert_called_once()
        self.assertEqual(list(self.output.iterdir()), [])

    def test_invalid_fps_releases_capture(self):
        create_fixture(self.source)
        capture = CaptureProxy(cv2.VideoCapture(str(self.source)), fps=float("nan"))
        with patch.object(video.cv2, "VideoCapture", return_value=capture):
            with self.assertRaisesRegex(ValueError, "FPS"):
                self.run_fixture()
        self.assertTrue(capture.released)
        self.assertFalse(self.output.exists())

    def test_incomplete_input_count_is_not_success(self):
        create_fixture(self.source)
        capture = CaptureProxy(cv2.VideoCapture(str(self.source)), extra_frames=1)
        with patch.object(video.cv2, "VideoCapture", return_value=capture):
            with self.assertRaisesRegex(RuntimeError, "Leitura incompleta"):
                self.run_fixture()
        self.assertTrue(capture.released)
        self.assertEqual(list(self.output.iterdir()), [])

    def test_output_decode_failure_removes_partial_outputs(self):
        create_fixture(self.source)
        with patch.object(video, "_verify_export", side_effect=RuntimeError("export fixture error")):
            with self.assertRaisesRegex(RuntimeError, "export fixture error"):
                self.run_fixture()
        self.assertEqual(list(self.output.iterdir()), [])

    def test_separate_runs_never_overwrite(self):
        create_fixture(self.source)
        first = self.run_fixture()
        original = first.json.read_bytes()
        second = self.run_fixture()
        self.assertNotEqual(first.video.parent, second.video.parent)
        self.assertEqual(first.json.read_bytes(), original)
        self.assertTrue(second.video.is_file())

    def test_invalid_detections_are_not_exported(self):
        create_fixture(self.source)
        bad = [Detection(3, "other", .9, (1, 2, 3, 4)),
               Detection(0, "buraco", float("nan"), (1, 2, 3, 4)),
               Detection(0, "buraco", .9, (-1, 2, 3, 4))]
        for detection in bad:
            fixture = SyntheticFixtureDetector(self.config)
            fixture.detect_frame = Mock(return_value=[detection])
            with self.subTest(detection=detection), \
                 patch.object(video, "RoadDamageDetector", return_value=fixture):
                with self.assertRaises(ValueError):
                    video.process_video(self.source, self.config, output_root=self.output)
            self.assertEqual(list(self.output.iterdir()), [])

    def test_frame_adapter_uses_existing_yolo_predict(self):
        # Teste do adaptador, sem executar YOLO e sem gerar detecções.
        detector = object.__new__(RoadDamageDetector)
        detector.config = self.config
        detector.model = Mock()
        detector.model.predict.return_value = [Mock(boxes=None)]
        frame = np.zeros((32, 64, 3), dtype=np.uint8)
        self.assertEqual(detector.detect_frame(frame), [])
        self.assertIs(detector.model.predict.call_args.kwargs["source"], frame)
        self.assertFalse(detector.model.predict.call_args.kwargs["save"])
        for invalid in (None, np.zeros((0, 0, 3), np.uint8),
                        np.zeros((4, 4), np.uint8), np.zeros((4, 4, 3), np.float32)):
            with self.assertRaises(ValueError):
                detector.detect_frame(invalid)


if __name__ == "__main__":
    unittest.main()
