"""Archive tests for flatten, organize, pairs, and collisions."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from photo_archive.flatten import flatten_library
from photo_archive.organize import organize_inbox
from photo_archive.pairs import group_media, iter_media_files
from tests.helpers import write_bytes, write_jpeg


class FlattenTests(unittest.TestCase):
    def test_dry_run_does_not_move_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            nested = root / "12Dec" / "IMG_1001"
            write_jpeg(nested / "IMG_1001.JPG", (20, 40, 180), "2026:12:01 10:00:00")
            report = flatten_library(root / "12Dec", root / "12Dec", flatten_all=False, dry_run=True)
            self.assertEqual(report["totals"]["moved"], 1)
            self.assertTrue((nested / "IMG_1001.JPG").is_file())
            self.assertFalse((root / "12Dec" / "IMG_1001.JPG").exists())

    def test_flatten_moves_files_and_skips_collision(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            month = Path(tmp) / "3Mar"
            write_jpeg(month / "IMG_2002" / "IMG_2002.JPG", (200, 40, 40), "2026:03:02 09:00:00")
            write_jpeg(month / "IMG_2002.JPG", (10, 10, 10), "2026:03:02 09:00:00")
            write_jpeg(month / "IMG_2003" / "IMG_2003.JPG", (40, 180, 40), "2026:03:03 09:00:00")
            report = flatten_library(month, month, flatten_all=False, dry_run=False)
            self.assertEqual(report["totals"]["skipped_collision"], 1)
            self.assertTrue((month / "IMG_2003.JPG").is_file())
            self.assertTrue((month / "IMG_2002" / "IMG_2002.JPG").is_file())
            self.assertFalse((month / "IMG_2003").exists())

    def test_all_uses_explicit_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_jpeg(root / "2026" / "1Jan" / "IMG_1" / "IMG_1.JPG", (1, 2, 3), "2026:01:01 08:00:00")
            write_jpeg(root / "12Dec" / "IMG_2" / "IMG_2.JPG", (4, 5, 6), "2026:12:02 08:00:00")
            report = flatten_library(root, None, flatten_all=True, dry_run=False)
            self.assertGreaterEqual(report["totals"]["moved"], 2)
            self.assertTrue((root / "2026" / "1Jan" / "IMG_1.JPG").is_file())
            self.assertTrue((root / "12Dec" / "IMG_2.JPG").is_file())


class OrganizeTests(unittest.TestCase):
    def test_pairs_dates_undated_and_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "library"
            inbox = base / "inbox"
            write_jpeg(inbox / "IMG_3001.JPG", (30, 90, 180), "2026:04:12 18:30:00")
            write_bytes(inbox / "IMG_3001.MOV", b"live-photo-video")
            write_bytes(inbox / "IMG_3001.AAE", b"edit-list")
            write_jpeg(inbox / "IMG_3002.JPG", (180, 180, 40))
            write_bytes(inbox / "IMG_3999.MOV", b"orphan-video")

            groups = group_media(iter_media_files(inbox))
            paired = next(group for group in groups if group.key == "IMG_3001")
            self.assertEqual(len(paired.stills), 1)
            self.assertEqual(len(paired.videos), 1)
            self.assertEqual(len(paired.sidecars), 1)

            report_path = base / "import-report.json"
            dry = organize_inbox(root, inbox, apply=False, report_path=report_path)
            self.assertTrue((inbox / "IMG_3001.JPG").is_file())
            self.assertFalse((root / "2026" / "4Apr" / "IMG_3001.JPG").exists())
            self.assertEqual(dry["totals"]["undated_groups"], 2)
            self.assertEqual(dry["totals"]["unpaired_groups"], 2)

            applied = organize_inbox(root, inbox, apply=True, report_path=report_path)
            self.assertTrue((root / "2026" / "4Apr" / "IMG_3001.JPG").is_file())
            self.assertTrue((root / "2026" / "4Apr" / "IMG_3001.MOV").is_file())
            self.assertTrue((root / "2026" / "4Apr" / "IMG_3001.AAE").is_file())
            self.assertTrue((root / "_undated" / "IMG_3002.JPG").is_file())
            self.assertTrue((root / "_undated" / "IMG_3999.MOV").is_file())
            saved = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(saved["counts_by_month"]["2026/4Apr"], 3)
            self.assertGreaterEqual(applied["totals"]["moved"], 5)

    def test_organize_skips_collision(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "library"
            inbox = base / "inbox"
            write_jpeg(root / "2026" / "5May" / "IMG_4001.JPG", (1, 1, 1), "2026:05:01 11:00:00")
            write_jpeg(inbox / "IMG_4001.JPG", (9, 9, 9), "2026:05:01 11:00:00")
            report = organize_inbox(root, inbox, apply=True, report_path=base / "report.json")
            self.assertEqual(report["totals"]["collisions"], 1)
            self.assertTrue((inbox / "IMG_4001.JPG").is_file())


if __name__ == "__main__":
    unittest.main()
