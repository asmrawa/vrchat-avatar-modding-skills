import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/vrchat-avatar-modding/scripts/vrc_variants.py"


class VariantChecks(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "Assets").mkdir()
        (self.root / "Assets/A.unity").write_text("%YAML 1.1")
        self.target = dict(scene="Assets/A.unity", avatar="Root", renderer="Plane", slot=0)
        self.states = {}
        self.samples = []
        for bit in "01":
            material_id = ("a" if bit == "0" else "b") * 32
            texture_id = ("c" if bit == "0" else "d") * 32
            material = f"Assets/M{bit}.mat"
            texture = f"Assets/T{bit}.png"
            clip = f"Assets/S{bit}.anim"
            (self.root / texture).write_bytes(bit.encode())
            (self.root / material).write_text(
                "  - _MainTex:\n      m_Texture: {fileID: 2800000, guid: " + texture_id + ", type: 3}\n")
            (self.root / clip).write_text(
                "  - serializedVersion: 2\n      value: {fileID: 2100000, guid: " + material_id +
                ", type: 2}\n    attribute: m_Materials.Array.data[0]\n    path: Plane\n")
            for name, identifier in [(material, material_id), (texture, texture_id)]:
                (self.root / (name + ".meta")).write_text("guid: " + identifier)
            self.states[bit] = dict(material=material, textures={"_MainTex": texture}, clip=clip)
            self.samples.append(dict(self.target, state=bit, material=material_id,
                                     textures={"_MainTex": texture_id}))
        self.plans = [dict(self.target, axes=["prop"], default="0", states=self.states)]
        self.samples.append(self.samples[0].copy())

    def check(self, code, observations=True):
        plan = self.root / "plan.json"
        plan.write_text(json.dumps(self.plans))
        command = [sys.executable, str(SCRIPT), str(self.root), str(plan)]
        if observations:
            observed = self.root / "observed.json"
            observed.write_text(json.dumps(self.samples))
            command.extend(["--observed", str(observed)])
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        if code != 1:
            return json.loads(result.stdout)

    def test_disk_and_roundtrip(self):
        self.assertEqual(self.check(0, False)["evidence"], "disk only")
        self.assertEqual(self.check(0)["states"], 2)

    def test_missing_state(self):
        del self.states["1"]
        self.check(1)

    def test_missing_restore_and_stale_sample(self):
        self.samples.pop()
        self.samples[1]["material"] = self.samples[0]["material"]
        self.assertEqual(len(self.check(2)["errors"]), 2)

    def test_wrong_clip_and_texture(self):
        self.states["0"]["textures"] = self.states["1"]["textures"]
        self.states["0"]["clip"] = self.states["1"]["clip"]
        self.assertEqual(len(self.check(2, False)["errors"]), 2)

    def test_multi_scene_and_replaced_file(self):
        (self.root / "Assets/B.unity").write_text("%YAML 1.1")
        self.plans.append(dict(self.plans[0], scene="Assets/B.unity"))
        baseline = self.check(0, False)
        self.assertEqual(len(baseline["shared_materials"]), 2)
        name = self.states["0"]["textures"]["_MainTex"]
        self.states["0"]["sha256"] = {"_MainTex": baseline["sha256"][name]}
        (self.root / name).write_bytes(b"changed")
        self.assertEqual(len(self.check(2, False)["errors"]), 2)
