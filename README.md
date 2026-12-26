# qsg-verify

Offline SHA-256 release and checksum verifier.

`qsg-verify` checks a downloaded file against an expected SHA-256 digest, or checks every entry in a standard `CHECKSUMS.txt` / `SHA256SUMS.txt` file. It runs entirely offline: no network calls, no telemetry, and no third-party packages.

This repository is a standalone verification utility. It does not contain product source code.

## Install with Homebrew

```bash
brew install quorumsealgroup/tap/qsg-verify
```

This installs the `qsg-verify` command from the [official Homebrew tap](https://github.com/quorumsealgroup/homebrew-tap).

## Install with pip

`qsg-verify` is packaged as a standard Python wheel with zero runtime dependencies (Python 3.8 or later, standard library only).

Install the wheel attached to the [v1.0.1 GitHub Release](https://github.com/quorumsealgroup/qsg-verify/releases/tag/v1.0.1):

```bash
pip install https://github.com/quorumsealgroup/qsg-verify/releases/download/v1.0.1/qsg_verify-1.0.1-py3-none-any.whl
```

Or install straight from the tagged source:

```bash
pip install "qsg-verify @ https://github.com/quorumsealgroup/qsg-verify/archive/refs/tags/v1.0.1.tar.gz"
```

Both install a `qsg-verify` command on your `PATH`. You can also run it as a module:

```bash
qsg-verify --version
python3 -m qsg_verify --help
```

Before installing, you can check the download against the `SHA256SUMS.txt` and `SHA512SUMS.txt` files attached to the same release:

```bash
curl -LO https://github.com/quorumsealgroup/qsg-verify/releases/download/v1.0.1/qsg_verify-1.0.1-py3-none-any.whl
curl -LO https://github.com/quorumsealgroup/qsg-verify/releases/download/v1.0.1/SHA256SUMS.txt
sha256sum -c SHA256SUMS.txt --ignore-missing
pip install ./qsg_verify-1.0.1-py3-none-any.whl
```

The standalone scripts `qsg-verify.py` and `qsg-verify.sh` remain in this repository and work exactly as before.

## CI/CD templates

Ready-to-paste, fail-closed pipeline templates for GitLab CI, Jenkins, CircleCI, Docker multi-stage builds, and Kubernetes init containers live in [quorumsealgroup/qsg-ci-templates](https://github.com/quorumsealgroup/qsg-ci-templates). For GitHub Actions, see [quorumsealgroup/qsg-verify-action](https://github.com/quorumsealgroup/qsg-verify-action).

## Requirements

- Python 3.8 or later for `qsg-verify.py` (standard library only: `hashlib`, `hmac`, `argparse`, `pathlib`, `sys`)
- Bash, plus `sha256sum` or `shasum -a 256`, for `qsg-verify.sh`

## Usage

Verify one file against an expected digest:

```bash
python3 qsg-verify.py --file QSG-Watchdog-v1.0.1.zip --sha256 763e7ceb8b167af0b733132867a86fa98f959e770d14220912cef76930484a6a
./qsg-verify.sh --file QSG-Watchdog-v1.0.1.zip --sha256 763e7ceb8b167af0b733132867a86fa98f959e770d14220912cef76930484a6a
```

Verify every entry in a checksum list. Relative filenames are resolved from the directory that contains the checksums file, unless `--base-dir` is set:

```bash
python3 qsg-verify.py --checksums CHECKSUMS.txt
python3 qsg-verify.py --checksums SHA256SUMS.txt --base-dir ./release
./qsg-verify.sh --checksums CHECKSUMS.txt --base-dir ./release
```

Supported checksum lines:

- GNU text form: `<sha256>  <filename>`
- GNU binary form: `<sha256> *<filename>`
- BSD tagged form: `SHA256 (<filename>) = <sha256>`
- Blank lines and lines starting with `#` are ignored

Digest comparison in the Python CLI uses `hmac.compare_digest`.

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | VERIFIED — every checked file matched |
| `1` | MISMATCH or MISSING — a digest did not match, or a listed file was not found |
| `2` | USAGE or FORMAT ERROR — bad arguments, unreadable checksums file, or a malformed digest |

## Output

```text
VERIFIED  QSG-Watchdog-v1.0.1.zip
```

```text
MISMATCH  notes.txt
  expected  ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff
  actual    0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
RESULT    MISMATCH (1/2 verified)
```

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## Related

- Browser verifier: [https://quorumsealgroup.com/tools/](https://quorumsealgroup.com/tools/)
- Official checksums: [https://github.com/quorumsealgroup/security-posture](https://github.com/quorumsealgroup/security-posture)
- Readiness self-assessment: [https://quorumsealgroup.com/assessment/](https://quorumsealgroup.com/assessment/)
- QSG Watchdog: [https://quorumsealgroup.com/watchdog/](https://quorumsealgroup.com/watchdog/)

## License

MIT License. Copyright (c) 2026 Quorum Seal Group. See [LICENSE](LICENSE).
