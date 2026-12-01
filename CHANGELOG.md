# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-12-01

First public release, renamed to **ppX6Tool**.

### Added
- Text printing with word wrap, alignment and font size (`--align`, `--size`, `--font`).
- Image printing with Floyd-Steinberg dithering and contrast (`-i`, `--no-dither`, `--contrast`).
- QR code printing with caption and error correction (`--qr`, `--qr-ec`).
- ppX6Edit project printing (`--project`) and render-only `--preview`.
- Darkness control on a 1-10 scale (`--energy`).
- `queryX6.py` connectivity check (status / version / battery queries).
- `--version` flag, MIT license, requirements file.
