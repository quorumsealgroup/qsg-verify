#!/usr/bin/env python3
"""qsg-verify: offline SHA-256 release and checksum verifier.

Python 3 standard library only. No network access.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import sys
from pathlib import Path

VERSION = "1.0.1"
CHUNK_SIZE = 1024 * 1024

EXIT_VERIFIED = 0
EXIT_MISMATCH = 1
EXIT_USAGE = 2


class FormatError(Exception):
    """Checksum file or digest is not in a supported format."""


def normalize_digest(value: str) -> str:
    digest = value.strip().lower()
    if len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
        raise FormatError("expected a 64-character hexadecimal SHA-256 digest")
    return digest


def sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(CHUNK_SIZE)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()


def digests_equal(actual: str, expected: str) -> bool:
    return hmac.compare_digest(actual.encode("ascii"), expected.encode("ascii"))


def parse_checksum_line(line: str, line_no: int) -> tuple[str, str] | None:
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return None

    # BSD tagged form: SHA256 (filename) = digest
    if stripped.upper().startswith("SHA256 (") and ") = " in stripped:
        name_part, digest_part = stripped.split(") = ", 1)
        filename = name_part[len("SHA256 (") :]
        if not filename:
            raise FormatError(f"line {line_no}: missing filename")
        return normalize_digest(digest_part), filename

    parts = stripped.split(None, 1)
    if len(parts) != 2:
        raise FormatError(f"line {line_no}: expected '<sha256>  <filename>'")
    digest = normalize_digest(parts[0])
    filename = parts[1]
    if filename.startswith("*"):
        filename = filename[1:]
    if not filename:
        raise FormatError(f"line {line_no}: missing filename")
    return digest, filename


def load_checksums(path: Path) -> list[tuple[str, str]]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise FormatError(f"cannot read checksums file: {exc}") from exc
    except UnicodeDecodeError as exc:
        raise FormatError("checksums file is not valid UTF-8") from exc

    entries: list[tuple[str, str]] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        parsed = parse_checksum_line(line, line_no)
        if parsed is not None:
            entries.append(parsed)
    if not entries:
        raise FormatError("checksums file contains no entries")
    return entries


def verify_one(path: Path, expected: str) -> int:
    if not path.is_file():
        print(f"MISSING   {path}")
        return EXIT_MISMATCH
    actual = sha256_file(path)
    if digests_equal(actual, expected):
        print(f"VERIFIED  {path}")
        return EXIT_VERIFIED
    print(f"MISMATCH  {path}")
    print(f"  expected  {expected}")
    print(f"  actual    {actual}")
    return EXIT_MISMATCH


def verify_batch(checksums: Path, base_dir: Path) -> int:
    entries = load_checksums(checksums)
    failed = False
    verified = 0
    for expected, filename in entries:
        target = Path(filename)
        if not target.is_absolute():
            target = base_dir / target
        if not target.is_file():
            print(f"MISSING   {filename}")
            failed = True
            continue
        actual = sha256_file(target)
        if digests_equal(actual, expected):
            print(f"VERIFIED  {filename}")
            verified += 1
        else:
            print(f"MISMATCH  {filename}")
            print(f"  expected  {expected}")
            print(f"  actual    {actual}")
            failed = True
    total = len(entries)
    if failed:
        print(f"RESULT    MISMATCH ({verified}/{total} verified)")
        return EXIT_MISMATCH
    print(f"RESULT    VERIFIED ({verified}/{total} verified)")
    return EXIT_VERIFIED


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qsg-verify",
        description="Offline SHA-256 verifier for a single file or a CHECKSUMS.txt / SHA256SUMS.txt list.",
    )
    parser.add_argument("--file", help="file to verify")
    parser.add_argument("--sha256", help="expected 64-character SHA-256 digest")
    parser.add_argument("--checksums", help="CHECKSUMS.txt or SHA256SUMS.txt to verify")
    parser.add_argument(
        "--base-dir",
        help="directory that listed filenames are relative to (default: directory of the checksums file)",
    )
    parser.add_argument("--version", action="version", version=f"qsg-verify {VERSION}")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    single = args.file is not None or args.sha256 is not None
    batch = args.checksums is not None

    if args.base_dir is not None and not batch:
        print("qsg-verify: --base-dir is only valid with --checksums", file=sys.stderr)
        return EXIT_USAGE
    if single and batch:
        print("qsg-verify: use either --file/--sha256 or --checksums, not both", file=sys.stderr)
        return EXIT_USAGE
    if not single and not batch:
        parser.print_usage(sys.stderr)
        print("qsg-verify: provide --file and --sha256, or --checksums", file=sys.stderr)
        return EXIT_USAGE

    if single:
        if args.file is None or args.sha256 is None:
            print("qsg-verify: --file and --sha256 must be used together", file=sys.stderr)
            return EXIT_USAGE
        try:
            expected = normalize_digest(args.sha256)
        except FormatError as exc:
            print(f"qsg-verify: {exc}", file=sys.stderr)
            return EXIT_USAGE
        return verify_one(Path(args.file), expected)

    checksums = Path(args.checksums)
    if not checksums.is_file():
        print(f"qsg-verify: checksums file not found: {checksums}", file=sys.stderr)
        return EXIT_USAGE
    base_dir = Path(args.base_dir) if args.base_dir is not None else checksums.parent
    if not base_dir.is_dir():
        print(f"qsg-verify: base directory not found: {base_dir}", file=sys.stderr)
        return EXIT_USAGE
    try:
        return verify_batch(checksums, base_dir)
    except FormatError as exc:
        print(f"qsg-verify: {exc}", file=sys.stderr)
        return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
