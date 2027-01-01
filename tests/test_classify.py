"""Classification routing tests with generated images and stubbed face counts."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from photo_archive import vision
from photo_archive.classify import classify_library
from photo_archive.cli import main
from photo_archive.vision import VisionUnavailable
from tests.helpers import write_bytes, write_jpeg


class ClassifyTests(unittest.TestCase):
    def tearDown(self) -> None:
        vision.FACE_COUNTER = None
        vision.FACE_EMBEDDER = None
        vision.CONTENT_CLASSIFIER = None

    def test_color_routing_keeps_originals_and_pairs_video(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "library"
            output = base / "classified"
            write_jpeg(root / "2026" / "6Jun" / "IMG_5001.JPG", (20, 60, 200), "2026:06:01 12:00:00")
            write_bytes(root / "2026" / "6Jun" / "IMG_5001.MOV", b"video")
            write_jpeg(root / "2026" / "6Jun" / "IMG_5002.JPG", (210, 30, 30), "2026:06:02 12:00:00")
            report = classify_library(root, output, mode="color")
            self.assertTrue((root / "2026" / "6Jun" / "IMG_5001.JPG").is_file())
            blue_dir = output / "blue"
            deep_dir = output / "deep-blue"
            red_dir = output / "red"
            self.assertTrue(blue_dir.exists() or deep_dir.exists())
            placed_blue = list(blue_dir.glob("IMG_5001.*")) + list(deep_dir.glob("IMG_5001.*"))
            self.assertEqual({path.suffix.lower() for path in placed_blue}, {".jpg", ".mov"})
            self.assertTrue(any(red_dir.glob("IMG_5002.JPG")))
            saved = json.loads((output / "classification-report.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["mode"], "color")
            self.assertGreaterEqual(report["totals"]["classified"], 2)

    def test_face_count_routing_with_stub(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "library"
            output = base / "classified"
            none = write_jpeg(root / "IMG_NONE.JPG", (120, 120, 120))
            one = write_jpeg(root / "IMG_ONE.JPG", (80, 90, 100))
            many = write_jpeg(root / "IMG_MANY.JPG", (40, 50, 60))

            def counter(image):
                # Color is unused; the stub keys off image size identity via a side map.
                return counter.mapping[id(image)]

            # classify loads a new image object, so key off pixel color instead.
            def counter_by_color(image):
                pixel = image.convert("RGB").getpixel((0, 0))
                if pixel[0] > 100:
                    return 0
                if pixel[0] > 60:
                    return 1
                return 3

            vision.FACE_COUNTER = counter_by_color
            report = classify_library(root, output, mode="faces")
            self.assertTrue((output / "no-face" / "IMG_NONE.JPG").is_file())
            self.assertTrue((output / "single" / "IMG_ONE.JPG").is_file())
            self.assertTrue((output / "multiple" / "IMG_MANY.JPG").is_file())
            self.assertEqual(report["counts"]["single"], 1)
            self.assertTrue(none.is_file() and one.is_file() and many.is_file())

    def test_people_grouping_with_stub_embeddings(self) -> None:
        import numpy as np

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "library"
            output = base / "classified"
            write_jpeg(root / "A.JPG", (10, 10, 10))
            write_jpeg(root / "B.JPG", (20, 20, 20))
            write_jpeg(root / "C.JPG", (200, 200, 200))

            def embedder(image):
                pixel = image.convert("RGB").getpixel((0, 0))
                if pixel[0] < 50:
                    return [np.array([1.0, 0.0, 0.0], dtype=np.float32)]
                return []

            vision.FACE_EMBEDDER = embedder
            vision.FACE_COUNTER = lambda image: 0
            report = classify_library(root, output, mode="people")
            self.assertTrue((output / "person-01" / "A.JPG").is_file())
            self.assertTrue((output / "person-01" / "B.JPG").is_file())
            self.assertTrue((output / "no-face" / "C.JPG").is_file())
            self.assertEqual(report["counts"]["person-01"], 2)

    def test_missing_vision_packages_raise_for_content(self) -> None:
        original = vision.vision_packages_status
        vision.vision_packages_status = lambda: {"opencv": False, "onnxruntime": False, "tokenizers": False}
        try:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / "library"
                write_jpeg(root / "IMG.JPG", (12, 34, 56))
                with self.assertRaises(VisionUnavailable):
                    classify_library(root, Path(tmp) / "out", mode="content")
                code = main(["classify", "--root", str(root), "--by", "faces", "--output", str(Path(tmp) / "faces")])
                self.assertEqual(code, 2)
        finally:
            vision.vision_packages_status = original


if __name__ == "__main__":
    unittest.main()
