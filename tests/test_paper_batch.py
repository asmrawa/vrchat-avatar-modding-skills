import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from PIL import Image


SCRIPT = Path(__file__).resolve().parents[1] / "skills/vrchat-avatar-modding/scripts/vrc_paper_batch.py"


class BatchChecks(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.ref = Image.new("RGBA", (4, 4), (10, 20, 30, 254))
        self.ref.save(self.root / "ref.png")
        smile = self.ref.copy()
        smile.putpixel((1, 1), (7, 8, 9, 254))
        smile.save(self.root / "smile.png")
        self.shirt = self.ref.copy()
        self.shirt.putpixel((2, 3), (45, 45, 70, 255))
        self.shirt.save(self.root / "shirt.png")
        face = Image.new("L", (4, 4))
        face.putpixel((1, 1), 255)
        face.save(self.root / "face.png")
        self.job = dict(id="A", base="Normal", states=dict(Normal="ref.png", Smile="smile.png"),
                        masters=dict(Shirt="shirt.png"), allow="face.png",
                        protect=[[0, 0, 4, 2]], existing="out/A")

    def run_batch(self, *args, code=0, jobs=None):
        plan = self.root / "plan.json"
        plan.write_text(json.dumps(jobs or [self.job]), encoding="utf-8")
        result = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), str(plan), *args],
                                cwd=self.root, text=True, capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return json.loads(result.stdout) if result.stdout else None

    def test_round_trip_and_overwrite_guard(self):
        report = self.run_batch("--export", "out")
        self.assertEqual(report["passed"], 2)
        with Image.open(self.root / "out/A/Shirt_Smile.png") as im:
            self.assertEqual(im.getpixel((1, 1)), (7, 8, 9, 254))
            self.assertEqual(im.getpixel((2, 3)), (45, 45, 70, 255))
        self.run_batch("--export", "out", code=1)
        self.assertEqual(self.run_batch(), report)
        self.shirt.save(self.root / "out/A/Shirt_Smile.png")
        self.assertEqual(self.run_batch(code=2)["errors"], 1)

    def test_protected_edge_and_missing_master_do_not_block_good_job(self):
        self.shirt.putpixel((0, 0), (11, 20, 30, 254))
        self.shirt.save(self.root / "bad.png")
        bad = dict(self.job, id="B", masters=dict(Bad="bad.png", Missing="missing.png"))
        report = self.run_batch("--export", "out", code=2, jobs=[bad, self.job])
        self.assertEqual((report["errors"], report["passed"]), (4, 2))
        self.assertIn("protected pixels", report["rows"][0]["error"])
        self.assertFalse((self.root / "out/B").exists())

    def test_overlap_outside_and_duplicate(self):
        self.job["protect"] = [[0, 0, 1, 1]]
        self.shirt.putpixel((1, 1), (255, 0, 0, 255))
        self.shirt.save(self.root / "shirt.png")
        report = self.run_batch("--export", "out", code=2)
        self.assertIn("overlaps", report["rows"][1]["error"])
        self.assertFalse((self.root / "out/A/Shirt_Smile.png").exists())
        self.job["allow"] = [[0, 0, 1, 1]]
        report = self.run_batch("--export", "out2", code=2)
        self.assertIn("outside", report["rows"][1]["error"])
        self.run_batch("--export", "out3", jobs=[self.job, self.job], code=1)
