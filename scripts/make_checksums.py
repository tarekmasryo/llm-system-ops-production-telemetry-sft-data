from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_FILE = ROOT / "checksums.sha256"

DEFAULT_INCLUDE = [
    "data/*.csv",
    "data_dictionary.csv",
    "docs/data_dictionary.md",
    "CITATION.cff",
    "LICENSE",
]


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _iter_files(root: Path, patterns: list[str]) -> list[Path]:
    files: list[Path] = []
    for pat in patterns:
        files.extend(sorted(root.glob(pat)))
    files = [p for p in files if p.is_file()]
    # Deterministic order by relative path
    files.sort(key=lambda p: p.relative_to(root).as_posix())
    return files


def _read_expected(out_file: Path) -> dict[str, str]:
    expected: dict[str, str] = {}
    if not out_file.exists():
        return expected
    for line in out_file.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, rel = line.split(None, 1)
        expected[rel.strip()] = digest.strip()
    return expected


def main() -> int:
    ap = argparse.ArgumentParser(description="Write or verify repo SHA256 checksums.")
    ap.add_argument(
        "--check",
        action="store_true",
        help="Verify checksums.sha256 instead of writing it",
    )
    ap.add_argument(
        "--root",
        type=Path,
        default=ROOT,
        help="Repo root (default: this repo)",
    )
    ap.add_argument(
        "--out",
        type=Path,
        default=OUT_FILE,
        help="Output file (default: checksums.sha256 at repo root)",
    )
    ap.add_argument(
        "--include",
        nargs="+",
        default=DEFAULT_INCLUDE,
        help="Glob patterns (relative to root)",
    )
    args = ap.parse_args()

    root = args.root.resolve()
    out = args.out.resolve()
    files = _iter_files(root, args.include)

    if not files:
        print("❌ No files matched include patterns.")
        return 1

    if args.check:
        expected = _read_expected(out)
        if not expected:
            print("❌ checksums.sha256 not found or empty.")
            return 1

        mismatches = []
        for p in files:
            rel = p.relative_to(root).as_posix()
            got = _sha256_file(p)
            exp = expected.get(rel)
            if exp != got:
                mismatches.append((rel, exp, got))

        if mismatches:
            print("checksums.sha256 does not match current files.")
            print("Re-generate with: python scripts/make_checksums.py")
            # Keep output short
            sample = mismatches[:10]
            for rel, exp, got in sample:
                print(f"- {rel}: expected={exp} got={got}")
            return 1

        print("✅ checksums.sha256 matches current files.")
        return 0

    lines = []
    for p in files:
        rel = p.relative_to(root).as_posix()
        lines.append(f"{_sha256_file(p)}  {rel}")

    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"✅ Wrote {out} ({len(lines)} entries)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
