from __future__ import annotations

from gzip import GzipFile
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from tarfile import TarInfo, open as tar_open
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parent
SKILL = ROOT / "yf-simplification"
HARNESS = ROOT / "adapters/harness"
CORE_NAMES = ("SKILL.md", "scripts/audit.py", "references/runtime.md")


def build() -> list[Path]:
    core = {path: (SKILL / path).read_bytes() for path in CORE_NAMES}
    harness = {path: (HARNESS / path).read_bytes()
               for path in ("package.json", "cordis.patch.yml", "dsh-plugin.mjs")}
    version = json.loads(harness["package.json"])["version"]
    frontmatter = core["SKILL.md"].decode("utf-8").split("---", 2)[1]
    if not re.fullmatch(r"\d+\.\d+\.\d+", version) or f'  version: "{version}"' not in frontmatter.splitlines():
        raise ValueError("技能与 Harness 包版本必须一致。")
    release = ROOT / "release" / f"v{version}"
    release.mkdir(parents=True, exist_ok=True)

    bundles = {
        f"yf-simplification-{version}.zip": (
            "yf-simplification/", {**core, "agents/openai.yaml": (SKILL / "agents/openai.yaml").read_bytes()}
        ),
        f"yf-simplification-Doubao-{version}.zip": ("", core),
        f"yf-simplification-WorkBuddy-{version}.zip": ("yf-simplification/", core),
        f"yf-simplification-Antigravity-{version}.zip": (".agents/skills/yf-simplification/", core),
    }
    files = []
    for filename, (prefix, entries) in bundles.items():
        path = release / filename
        with ZipFile(path, "w", compression=ZIP_DEFLATED) as archive:
            for relative, payload in sorted(entries.items()):
                entry = ZipInfo(prefix + relative)
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                archive.writestr(entry, payload, compress_type=ZIP_DEFLATED)
        files.append(path)

    path = release / f"dsh-yf-simplification-{version}.tgz"
    with GzipFile(filename=str(path), mode="wb", mtime=0) as compressed, tar_open(fileobj=compressed, mode="w") as archive:
        for relative, payload in sorted({**core, **harness}.items()):
            member = TarInfo("package/" + relative)
            member.size = len(payload)
            member.mode = 0o644
            archive.addfile(member, BytesIO(payload))
    files.append(path)

    sums = "".join(f"{sha256(path.read_bytes()).hexdigest()}  {path.name}\n" for path in sorted(files))
    (release / "SHA256SUMS").write_bytes(sums.encode("ascii"))
    return files


if __name__ == "__main__":
    for artifact in build():
        print(artifact.relative_to(ROOT).as_posix())
