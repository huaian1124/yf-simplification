from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
from heapq import nsmallest
import json
from math import isfinite
from pathlib import Path, PurePosixPath
from statistics import median
import subprocess
import sys
from tempfile import NamedTemporaryFile


TEXT_SUFFIXES = {".md", ".markdown", ".mdc", ".rst", ".adoc", ".txt", ".rules"}
RULE_NAMES = {".cursorrules", ".windsurfrules", ".clinerules", ".aider.conf.yml",
              "agents", "claude", "gemini", "spec", "skill"}


def inventory(repo: Path) -> dict:
    prefix, commit = subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", "--show-prefix", "HEAD"]
    ).splitlines()
    if prefix:
        raise ValueError("请指定 Git 仓库根目录，避免盘点范围扩大到上级仓库。")
    commit = commit.decode("ascii")
    names = subprocess.check_output(
        ["git", "-C", str(repo), "ls-tree", "-r", "-l", "-z", "--full-tree", commit]
    )
    files = []
    for record in names.split(b"\0"):
        if not record:
            continue
        header, rel = record.decode("utf-8", errors="surrogateescape").split("\t", 1)
        mode, kind, digest, size = header.split()
        path = PurePosixPath(rel.lower())
        rule_dir = path.parts[:2] == (".cursor", "rules") or path.parts[0] in {".clinerules", ".windsurf"}
        if kind == "blob" and (path.suffix in TEXT_SUFFIXES or path.name in RULE_NAMES or rule_dir):
            files.append({"path": rel, "bytes": int(size), "blob": digest, "symlink": mode == "120000"})
    return {"commit": commit, "files": files, "total_bytes": sum(item["bytes"] for item in files)}


def summarize_inventory(inventory: dict, top: int) -> dict:
    files = inventory["files"]
    grouped = {}
    for entry in files:
        directory, separator, _ = entry["path"].partition("/")
        group = grouped.setdefault(directory if separator else ".", [0, 0])
        group[0] += 1
        group[1] += entry["bytes"]
    largest = nsmallest(top, files, key=lambda entry: (-entry["bytes"], entry["path"]))
    directories = sorted(grouped.items(), key=lambda pair: (-pair[1][1], pair[0]))
    return {
        "commit": inventory["commit"][:12],
        "file_count": len(files),
        "total_bytes": inventory["total_bytes"],
        "largest": [{"path": item["path"], "bytes": item["bytes"]} for item in largest],
        "truncated": len(files) - len(largest),
        "directories": [{"path": name, "files": count, "bytes": size}
                        for name, (count, size) in directories[:top]],
        "other": {"directories": max(0, len(directories) - top),
                  "files": sum(count for _, (count, _) in directories[top:]),
                  "bytes": sum(size for _, (_, size) in directories[top:])},
    }


def file_digest(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def seal(paths: list[Path]) -> dict:
    return {
        "sealed_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sha256": {str(path): file_digest(path) for path in paths},
    }


def gate(rows: list[dict], max_score: float = 10, min_gap: float = 2) -> dict:
    if not 0 < min_gap <= max_score or not isfinite(max_score):
        raise ValueError("需要有效量表和正数门槛。")
    groups: dict[str, list[float]] = {key: [] for key in "CBA"}
    ids = set()
    for row in rows:
        key, label, score = row["id"], row["condition"], row["total"]
        if not isinstance(key, str) or not key or key.strip() != key or key in ids:
            raise ValueError("试验编号缺失、含首尾空白或重复。")
        if label not in groups or row.get("valid") is not True:
            raise ValueError(f"试验 {key} 的条件无效或证据未通过。")
        if type(score) not in (int, float) or not 0 <= score <= max_score:
            raise ValueError(f"试验 {key} 的总分超出量表。")
        ids.add(key)
        groups[label].append(score)
    if any(len(scores) != 3 for scores in groups.values()):
        raise ValueError("每个条件应有三次有效试验。")
    medians = {key: median(scores) for key, scores in groups.items()}
    chosen = "C"
    for label in "BA":
        if Decimal(str(medians[label])) - Decimal(str(medians[chosen])) >= Decimal(str(min_gap)):
            chosen = label
    return {"selected": chosen, "medians": medians, "max_score": max_score, "min_gap": min_gap}


def write_json(path: Path, payload: str) -> None:
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(payload.encode("utf-8", errors="backslashreplace"))
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("评分 JSON 中存在重复字段。")
    return result


def load_scores(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_fields)["trials"]


def main() -> None:
    parser = argparse.ArgumentParser(description="审计仓库文本、预登记封存及消融门槛复核。")
    parser.add_argument("--output", type=Path, help="将 JSON 直接写入指定 UTF-8 文件")
    sub = parser.add_subparsers(dest="action", required=True)
    inv = sub.add_parser("inventory", help="只读列出 Git HEAD 中的候选文本")
    inv.add_argument("repo", type=Path)
    inv.add_argument("--summary", action="store_true", help="输出摘要。结合 --output 时把完整明细写到文件")
    inv.add_argument("--top", type=int, default=10, help="摘要中最多列出的文件与目录数量，0 至 100")
    sub.add_parser("seal", help="生成预登记输入文件的 SHA-256").add_argument("files", nargs="+", type=Path)
    criterion = sub.add_parser("gate", help="用已解盲的九份评分计算保留条件")
    criterion.add_argument("scores", type=Path)
    batch = sub.add_parser("batch", help="一次回读盘点、封存和已经解盲的评分")
    batch.add_argument("repo", type=Path)
    batch.add_argument("scores", type=Path)
    batch.add_argument("files", type=Path, nargs="+")
    for command in (criterion, batch):
        command.add_argument("--max-score", type=float, default=10)
        command.add_argument("--min-gap", type=float, default=2)
    args = parser.parse_args()
    if args.action == "inventory" and not 0 <= args.top <= 100:
        parser.error("--top 需要介于 0 和 100 之间")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    try:
        if args.output is not None:
            inputs = list(getattr(args, "files", []))
            if hasattr(args, "scores"):
                inputs.append(args.scores)
            if args.output.resolve() in {path.resolve() for path in inputs}:
                parser.error("输出文件必须与封存材料和评分文件分开。")
        if args.action == "inventory":
            result = inventory(args.repo)
        elif args.action == "seal":
            result = seal(args.files)
        else:
            result = gate(load_scores(args.scores), args.max_score, args.min_gap)
            if args.action == "batch":
                result = {"inventory": inventory(args.repo), "seal": seal(args.files), "gate": result}
        if args.output is not None:
            write_json(args.output, json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        summary = args.action == "inventory" and args.summary
        if summary:
            result = summarize_inventory(result, args.top)
            if args.output is not None:
                result["report"] = str(args.output)
        if args.output is None or summary:
            print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    except (OSError, KeyError, TypeError, ValueError, RecursionError, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
