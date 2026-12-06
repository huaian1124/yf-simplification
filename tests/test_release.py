import hashlib
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from tarfile import open as tar_open
from zipfile import ZipFile

from build_release import CORE_NAMES, HARNESS, ROOT, SKILL, build


VERSION = json.loads((HARNESS / "package.json").read_bytes())["version"]
RELEASE = ROOT / "release" / f"v{VERSION}"


class ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build()

    def test_rebuild_is_byte_identical(self):
        original = (RELEASE / "SHA256SUMS").read_bytes()
        time.sleep(1.1)
        build()
        self.assertEqual((RELEASE / "SHA256SUMS").read_bytes(), original)

    def test_each_bundle_runs_all_portable_commands(self):
        bundles = {
            f"yf-simplification-{VERSION}.zip": ("yf-simplification/", ("agents/openai.yaml",)),
            f"yf-simplification-Doubao-{VERSION}.zip": ("", ()),
            f"yf-simplification-WorkBuddy-{VERSION}.zip": ("yf-simplification/", ()),
            f"yf-simplification-Antigravity-{VERSION}.zip": (".agents/skills/yf-simplification/", ()),
        }
        with tempfile.TemporaryDirectory(prefix="yf 测试 ") as scratch:
            base = Path(scratch)
            repo = base / "仓库 与输入"
            repo.mkdir()
            instructions = repo / "AGENTS.md"
            instructions.write_bytes("按真实证据下结论。\n".encode("utf-8"))
            (repo / "app.py").write_text("print('sample')\n", encoding="utf-8")
            git = ["git", "-C", str(repo)]
            subprocess.run([*git, "init", "--quiet"], check=True)
            subprocess.run([*git, "add", "."], check=True)
            subprocess.run([*git, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                            "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "测试基线"], check=True)
            scores = base / "评分.json"
            scores.write_text(json.dumps({"trials": [
                {"id": f"{condition}{i}", "condition": condition, "total": total, "valid": True}
                for condition, total in [("A", 9), ("B", 9), ("C", 7)] for i in range(3)
            ]}), encoding="utf-8")

            for filename, (prefix, optional) in bundles.items():
                with self.subTest(package=filename), ZipFile(RELEASE / filename) as archive:
                    expected = {prefix + name: (SKILL / name).read_bytes()
                                for name in (*CORE_NAMES, *optional)}
                    self.assertEqual({name: archive.read(name) for name in archive.namelist()}, expected)
                    target = base / filename
                    archive.extractall(target)
                    self.run_core(target / prefix, repo, instructions, scores)

            with tar_open(RELEASE / f"dsh-yf-simplification-{VERSION}.tgz") as archive:
                expected = {"package/" + name: (root / name).read_bytes()
                            for root, names in [
                                (SKILL, CORE_NAMES), (HARNESS, ("package.json", "cordis.patch.yml", "dsh-plugin.mjs"))
                            ] for name in names}
                self.assertEqual({entry.name: archive.extractfile(entry).read() for entry in archive}, expected)
                target = base / "原生插件"
                for name, data in expected.items():
                    path = target / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
                self.run_core(target / "package", repo, instructions, scores)

    def run_core(self, root, repo, instructions, scores):
        result = root / "测试结果.json"
        command = [sys.executable, "-X", "utf8", str(root / "scripts/audit.py"), "--output", str(result)]
        for args in [("inventory", repo), ("seal", instructions), ("gate", scores)]:
            subprocess.run([*command, *map(str, args)], check=True, capture_output=True)
            report = json.loads(result.read_bytes())
            if args[0] == "inventory":
                self.assertEqual([item["path"] for item in report["files"]], ["AGENTS.md"])
                self.assertEqual(report["total_bytes"], len(instructions.read_bytes()))
            elif args[0] == "seal":
                self.assertEqual(report["sha256"][str(instructions)], hashlib.sha256(instructions.read_bytes()).hexdigest())
            else:
                self.assertEqual(report["selected"], "B")

    def test_release_checksums(self):
        for line in (RELEASE / "SHA256SUMS").read_text(encoding="ascii").splitlines():
            digest, name = line.split("  ", 1)
            self.assertEqual(hashlib.sha256((RELEASE / name).read_bytes()).hexdigest(), digest)


if __name__ == "__main__":
    unittest.main()
