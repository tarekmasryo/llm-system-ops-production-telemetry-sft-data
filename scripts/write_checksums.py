from __future__ import annotations

import argparse
import hashlib
from pathlib import Path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Write SHA256 checksums for dataset files.")
    p.add_argument(
        "--root",
        type=Path,
        default=Path("."),
        help="Repo root.",
    )
    p.add_argument(
        "--out",
        type=Path,
        default=Path("checksums.sha256"),
        help="Output checksums file.",
    )
    p.add_argument(
        "--include",
        nargs="+",
        default=[
            "data/*.csv",
            "README.md",
            "CHANGELOG.md",
            "LICENSE",
            "data_dictionary.csv",
            "docs/data_dictionary.md",
        ],
        help="Glob patterns (relative to root).",
    )
    return p.parse_args()


def main() -> None:
    args = parse_args()
    root: Path = args.root
    out: Path = args.out

    patterns = args.include
    files: list[Path] = []
    for pat in patterns:
        files.extend(sorted(root.glob(pat)))

    files = [p for p in files if p.is_file()]
    if not files:
        raise SystemExit("No files matched include patterns.")

    lines = []
    for p in files:
        digest = sha256_file(p)
        rel = p.relative_to(root).as_posix()
        lines.append(f"{digest}  {rel}")

    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"✅ Wrote {out.resolve()} ({len(lines)} entries)")


if __name__ == "__main__":
    main()
