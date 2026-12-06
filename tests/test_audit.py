import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


AUDIT = Path(__file__).resolve().parents[1] / "yf-simplification/scripts/audit.py"


class AuditTests(unittest.TestCase):
    def run_audit(self, *args):
        return subprocess.run(
            [sys.executable, "-X", "utf8", str(AUDIT), *map(str, args)],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    def test_output_writes_utf8_evidence_without_shell_redirection(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "含空格的 预登记.txt"
            source.write_text("数据", encoding="utf-8")
            output = Path(directory) / "封存 结果.json"
            executed = self.run_audit("--output", output, "seal", source)
            self.assertEqual(executed.returncode, 0, executed.stderr)
            self.assertEqual(executed.stdout, "")
            self.assertIn("预登记", output.read_text(encoding="utf-8"))
            expected = hashlib.sha256(source.read_bytes()).hexdigest()
            self.assertEqual(json.loads(output.read_bytes())["sha256"][str(source)], expected)
            previous = output.read_bytes()
            failed = self.run_audit("--output", output, "seal", source.with_suffix(".missing"))
            self.assertNotEqual(failed.returncode, 0)
            self.assertEqual(output.read_bytes(), previous)

    def test_legacy_stdout_remains_json(self):
        result = self.run_audit("seal", AUDIT)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["sha256"][str(AUDIT)], hashlib.sha256(AUDIT.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
