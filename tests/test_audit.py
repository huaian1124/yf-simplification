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

    def test_outputs_never_replace_input_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "scores.json"
            rows = [{"id": f"{label}{n}", "condition": label, "total": 7, "valid": True}
                    for label in "ABC" for n in range(3)]
            original = json.dumps({"trials": rows}).encode()
            for command in (("seal", source), ("gate", source), ("batch", AUDIT.parents[2], source, AUDIT)):
                with self.subTest(command=command[0]):
                    source.write_bytes(original)
                    result = self.run_audit("--output", source, *command)
                    self.assertEqual(source.read_bytes(), original)
                    self.assertEqual(result.returncode, 2)

    def test_ambiguous_scores_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "scores.json"
            rows = [{"id": f"{label}{n}", "condition": label, "total": 7, "valid": True}
                    for label in "ABC" for n in range(3)]
            data = json.dumps({"trials": rows})
            for invalid in (data.replace('"valid": true', '"valid": false,"valid": true', 1),
                            data.replace('"A0"', '"  "'), data.replace('"A1"', '" A0 "')):
                source.write_text(invalid, encoding="utf-8")
                self.assertEqual(self.run_audit("gate", source).returncode, 2)

    def test_decimal_gap_at_the_exact_threshold(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "scores.json"
            rows = [{"id": f"{label}{n}", "condition": label, "total": score, "valid": True}
                    for label, score in zip("ABC", (5, 7.6, 7.4)) for n in range(3)]
            source.write_text(json.dumps({"trials": rows}), encoding="utf-8")
            result = self.run_audit("gate", source, "--min-gap", "0.2")
            self.assertEqual(json.loads(result.stdout)["selected"], "B")

    def test_inventory_does_not_silently_include_parent_repo(self):
        result = self.run_audit("inventory", AUDIT.parent)
        self.assertEqual(result.returncode, 2)

    def test_legacy_stdout_remains_json(self):
        result = self.run_audit("seal", AUDIT)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["sha256"][str(AUDIT)], hashlib.sha256(AUDIT.read_bytes()).hexdigest())

    def test_batch_matches_each_individual_result(self):
        with tempfile.TemporaryDirectory() as directory:
            scores = Path(directory) / "scores.json"
            scores.write_text(json.dumps({"trials": [
                {"id": f"{label}{n}", "condition": label, "total": score, "valid": True}
                for label, score in zip("ABC", (9, 7, 6)) for n in range(3)
            ]}), encoding="utf-8")
            repo = AUDIT.parents[2]
            run = self.run_audit("batch", repo, scores, AUDIT, "--min-gap", "3")
            self.assertEqual(run.returncode, 0, run.stderr)
            report = json.loads(run.stdout)
            self.assertEqual(report["inventory"], json.loads(self.run_audit("inventory", repo).stdout))
            self.assertEqual(report["gate"], json.loads(self.run_audit("gate", scores, "--min-gap", "3").stdout))
            self.assertEqual(report["seal"]["sha256"], json.loads(self.run_audit("seal", AUDIT).stdout)["sha256"])


    def test_summary_matches_full_inventory_and_keeps_original_unicode(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            for path, size in (("甲/规则.md", 11), ("甲/补充.md", 5), ("乙/说明.md", 7), ("根.md", 4)):
                member = repo / path
                member.parent.mkdir(exist_ok=True)
                member.write_bytes(b"a" * size)
            git = ["git", "-C", str(repo)]
            subprocess.run([*git, "init", "-q"], check=True)
            subprocess.run([*git, "add", "."], check=True)
            subprocess.run([*git, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                            "-c", "commit.gpgsign=false", "commit", "-qm", "测试"], check=True)
            output = repo / "完整清单.json"
            run = self.run_audit("--output", output, "inventory", repo, "--summary", "--top", "2")
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("甲/规则.md", run.stdout)
            summary = json.loads(run.stdout)
            full = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(summary["commit"], full["commit"][:12])
            self.assertEqual(summary["file_count"], len(full["files"]))
            self.assertEqual(summary["total_bytes"], sum(item["bytes"] for item in full["files"]))
            self.assertEqual(summary["largest"], [{"path": "甲/规则.md", "bytes": 11}, {"path": "乙/说明.md", "bytes": 7}])
            self.assertEqual(sum(item["bytes"] for item in summary["directories"]) + summary["other"]["bytes"], 27)
            self.assertEqual(summary["truncated"], 2)

    def test_gate_requires_explicit_valid_for_all_trials(self):
        with tempfile.TemporaryDirectory() as directory:
            scores = Path(directory) / "scores.json"
            rows = [{"id": f"{label}{index}", "condition": label, "total": 8, "valid": True}
                    for label in "ABC" for index in range(3)]
            del rows[0]["valid"]
            scores.write_text(json.dumps({"trials": rows}), encoding="utf-8")
            result = self.run_audit("gate", scores)
            self.assertEqual(result.returncode, 2, result.stdout)


if __name__ == "__main__":
    unittest.main()
