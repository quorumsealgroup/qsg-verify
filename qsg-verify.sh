#!/usr/bin/env bash
# qsg-verify.sh — offline SHA-256 release and checksum verifier.
# Uses sha256sum or shasum -a 256. No network access.

set -u

VERSION="1.0.1"
EXIT_VERIFIED=0
EXIT_MISMATCH=1
EXIT_USAGE=2

usage() {
  cat <<'EOF'
Usage:
  qsg-verify.sh --file <path> --sha256 <hex>
  qsg-verify.sh --checksums <CHECKSUMS.txt> [--base-dir <dir>]
  qsg-verify.sh --version
EOF
}

die_usage() {
  echo "qsg-verify: $1" >&2
  exit "$EXIT_USAGE"
}

hash_file() {
  local path="$1"
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum -- "$path" | awk '{print tolower($1)}'
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 -- "$path" | awk '{print tolower($1)}'
  else
    die_usage "neither sha256sum nor shasum is available"
  fi
}

is_hex64() {
  local value="$1"
  [[ "$value" =~ ^[0-9a-fA-F]{64}$ ]]
}

lower() {
  printf '%s' "$1" | tr 'A-F' 'a-f'
}

FILE=""
SHA256=""
CHECKSUMS=""
BASE_DIR=""
HAVE_FILE=0
HAVE_SHA=0
HAVE_CHECKSUMS=0
HAVE_BASE=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --file)
      [[ $# -ge 2 ]] || die_usage "--file requires a path"
      FILE="$2"
      HAVE_FILE=1
      shift 2
      ;;
    --sha256)
      [[ $# -ge 2 ]] || die_usage "--sha256 requires a digest"
      SHA256="$2"
      HAVE_SHA=1
      shift 2
      ;;
    --checksums)
      [[ $# -ge 2 ]] || die_usage "--checksums requires a path"
      CHECKSUMS="$2"
      HAVE_CHECKSUMS=1
      shift 2
      ;;
    --base-dir)
      [[ $# -ge 2 ]] || die_usage "--base-dir requires a directory"
      BASE_DIR="$2"
      HAVE_BASE=1
      shift 2
      ;;
    --version)
      echo "qsg-verify $VERSION"
      exit "$EXIT_VERIFIED"
      ;;
    -h|--help)
      usage
      exit "$EXIT_VERIFIED"
      ;;
    *)
      die_usage "unknown argument: $1"
      ;;
  esac
done

if [[ "$HAVE_BASE" -eq 1 && "$HAVE_CHECKSUMS" -eq 0 ]]; then
  die_usage "--base-dir is only valid with --checksums"
fi

if [[ "$HAVE_FILE" -eq 1 || "$HAVE_SHA" -eq 1 ]] && [[ "$HAVE_CHECKSUMS" -eq 1 ]]; then
  die_usage "use either --file/--sha256 or --checksums, not both"
fi

if [[ "$HAVE_FILE" -eq 0 && "$HAVE_SHA" -eq 0 && "$HAVE_CHECKSUMS" -eq 0 ]]; then
  usage >&2
  die_usage "provide --file and --sha256, or --checksums"
fi

if [[ "$HAVE_FILE" -eq 1 || "$HAVE_SHA" -eq 1 ]]; then
  if [[ "$HAVE_FILE" -eq 0 || "$HAVE_SHA" -eq 0 ]]; then
    die_usage "--file and --sha256 must be used together"
  fi
  if ! is_hex64 "$SHA256"; then
    die_usage "expected a 64-character hexadecimal SHA-256 digest"
  fi
  EXPECTED="$(lower "$SHA256")"
  if [[ ! -f "$FILE" ]]; then
    echo "MISSING   $FILE"
    exit "$EXIT_MISMATCH"
  fi
  ACTUAL="$(hash_file "$FILE")"
  if [[ "$ACTUAL" == "$EXPECTED" ]]; then
    echo "VERIFIED  $FILE"
    exit "$EXIT_VERIFIED"
  fi
  echo "MISMATCH  $FILE"
  echo "  expected  $EXPECTED"
  echo "  actual    $ACTUAL"
  exit "$EXIT_MISMATCH"
fi

if [[ ! -f "$CHECKSUMS" ]]; then
  die_usage "checksums file not found: $CHECKSUMS"
fi

if [[ "$HAVE_BASE" -eq 0 ]]; then
  BASE_DIR="$(dirname -- "$CHECKSUMS")"
fi
if [[ ! -d "$BASE_DIR" ]]; then
  die_usage "base directory not found: $BASE_DIR"
fi

entries=0
verified=0
failed=0
line_no=0

while IFS= read -r line || [[ -n "$line" ]]; do
  line_no=$((line_no + 1))
  line="$(printf '%s' "$line" | tr -d '\r')"
  trimmed="$(printf '%s' "$line" | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//')"
  [[ -z "$trimmed" ]] && continue
  case "$trimmed" in
    \#*) continue ;;
  esac

  digest=""
  filename=""
  if [[ "$trimmed" =~ ^[Ss][Hh][Aa]256[[:space:]]\((.*)\)[[:space:]]=[[:space:]](.+)$ ]]; then
    filename="$(printf '%s' "${BASH_REMATCH[1]}")"
    digest="$(printf '%s' "${BASH_REMATCH[2]}" | sed -e 's/[[:space:]]*$//')"
  else
    digest="${trimmed%%[[:space:]]*}"
    filename="$(printf '%s' "$trimmed" | sed -e 's/^[^[:space:]][^[:space:]]*[[:space:]][[:space:]]*//')"
    case "$filename" in
      \**) filename="${filename#\*}" ;;
    esac
  fi

  if [[ -z "$filename" ]] || ! is_hex64 "$digest"; then
    die_usage "line $line_no: expected '<sha256>  <filename>'"
  fi

  entries=$((entries + 1))
  expected="$(lower "$digest")"
  target="$filename"
  if [[ "$filename" != /* ]]; then
    target="$BASE_DIR/$filename"
  fi

  if [[ ! -f "$target" ]]; then
    echo "MISSING   $filename"
    failed=1
    continue
  fi

  actual="$(hash_file "$target")"
  if [[ "$actual" == "$expected" ]]; then
    echo "VERIFIED  $filename"
    verified=$((verified + 1))
  else
    echo "MISMATCH  $filename"
    echo "  expected  $expected"
    echo "  actual    $actual"
    failed=1
  fi
done < "$CHECKSUMS"

if [[ "$entries" -eq 0 ]]; then
  die_usage "checksums file contains no entries"
fi

if [[ "$failed" -eq 1 ]]; then
  echo "RESULT    MISMATCH ($verified/$entries verified)"
  exit "$EXIT_MISMATCH"
fi

echo "RESULT    VERIFIED ($verified/$entries verified)"
exit "$EXIT_VERIFIED"
