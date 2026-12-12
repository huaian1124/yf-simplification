import hashlib
import io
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

    def test_compare_original_seal_before_batch(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            plan, rubric, scores = root / "预登记.md", root / "评分器.py", root / "scores.json"
            manifest, report = root / "seal.json", root / "result.json"
            plan.write_bytes(b"original")
            rubric.write_bytes(b"v1")
            scores.write_text(json.dumps({"trials": [
                {"id": f"{c}{i}", "condition": c, "total": 6, "valid": True}
                for c in "ABC" for i in range(3)
            ]}), encoding="utf-8")
            self.assertEqual(self.run_audit("--output", manifest, "seal", plan, rubric).returncode, 0)
            args = ("batch", AUDIT.parents[2], scores, rubric, plan, "--verify-seal", manifest)
            result = self.run_audit("--output", report, *args)
            self.assertEqual(result.returncode, 0, result.stderr)
            saved = report.read_bytes()
            self.assertTrue(json.loads(saved)["seal_verified"])
            before = manifest.read_bytes()
            self.assertEqual(self.run_audit("--output", manifest, *args).returncode, 2)
            self.assertEqual(manifest.read_bytes(), before)
            self.assertEqual(self.run_audit("batch", AUDIT.parents[2], scores, plan,
                                            "--verify-seal", manifest).returncode, 2)
            rubric.write_bytes(b"v2")
            result = self.run_audit("--output", report, *args)
            self.assertEqual(result.returncode, 2)
            self.assertIn("评分器.py", result.stderr)
            self.assertEqual(report.read_bytes(), saved)
            self.assertEqual(manifest.read_bytes(), before)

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
            streamed = self.run_audit("inventory", repo, "--summary", "--top", "2")
            self.assertEqual(json.loads(streamed.stdout), {k: v for k, v in summary.items() if k != "report"})
            self.assertEqual(summary["commit"], full["commit"][:12])
            self.assertEqual(summary["file_count"], len(full["files"]))
            self.assertEqual(summary["total_bytes"], sum(item["bytes"] for item in full["files"]))
            self.assertEqual(summary["largest"], [{"path": "甲/规则.md", "bytes": 11}, {"path": "乙/说明.md", "bytes": 7}])
            self.assertEqual(sum(item["bytes"] for item in summary["directories"]) + summary["other"]["bytes"], 27)
            self.assertEqual(summary["truncated"], 2)

    def test_summary_matches_full_for_unicode_chunk_boundaries_and_top_zero(self):
        from importlib.util import module_from_spec, spec_from_file_location
        from unittest.mock import patch
        spec = spec_from_file_location("audit", AUDIT)
        mod = module_from_spec(spec)
        spec.loader.exec_module(mod)
        records = [f"100644 blob abc {n % 4 + 1}\t文档/条目{n:05}.md\0".encode() for n in range(4500)]
        with patch.object(mod.subprocess, "Popen") as spawn:
            process = spawn.return_value.__enter__.return_value
            process.stdout = io.BytesIO(b"".join(records))
            process.wait.return_value = 0
            entries = list(mod.candidate_files(mod.tree_records(Path("."), "fixture")))
        self.assertEqual(len(entries), len(records))
        for top in (0, 10, 100):
            result = mod.summarize_inventory({"commit": "fixture", "files": iter(entries)}, top)
            expected = sorted(entries, key=lambda item: (-item["bytes"], item["path"]))[:top]
            self.assertEqual([i["path"] for i in result["largest"]], [i["path"] for i in expected])
            self.assertEqual(result["file_count"], 4500)
            self.assertEqual(result["total_bytes"], 11250)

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
