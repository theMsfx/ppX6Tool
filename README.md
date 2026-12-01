# ppX6Tool

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Version](https://img.shields.io/badge/version-1.1.0-blue)
![Python](https://img.shields.io/badge/python-3.10%2B-green)
![Platform](https://img.shields.io/badge/platform-Windows%20(BLE)-lightgrey)

**Print text, images, QR codes and page layouts on the Mafiti Portable Printer X6 over Bluetooth LE.**

ppX6Tool is a small Python command-line tool for the X6, a BLE thermal "cat printer" with a
384-dot (48 bytes per line) print head. No vendor app, no cloud, no account: just a script and a printer.

## Features

- **Text**: word wrap, alignment, font size, any TrueType font
- **Images**: scaled to paper width, transparency flattened, optional dithering and contrast
- **QR codes**: crisp integer-scaled modules, error correction levels, optional caption
- **ppX6Edit projects**: print page layouts (shapes, lines, text, images) saved by the [ppX6Edit](https://github.com/theMsfx/ppX6Edit) editor
- **Preview mode**: render to PNG without using any paper
- **Darkness control**: 1-10 scale

> **Looking for a graphical editor?** [ppX6Edit](https://github.com/theMsfx/ppX6Edit) is the companion
> app for designing page layouts and printing them natively to the X6. ppX6Tool is its command-line counterpart.

## Requirements

- Windows 10/11 with Bluetooth LE (the BLE library also supports macOS/Linux, but this tool is tested on Windows only; adjust `--font` there)
- Python 3.10 or newer (developed with 3.13)
- A Mafiti Portable Printer X6, switched on, with paper loaded

## Installation

No compilation is needed: ppX6Tool is plain Python.

```
git clone https://github.com/theMsfx/ppX6Tool.git
cd ppX6Tool
py -3.13 -m pip install -r requirements.txt
```

(Use `python` instead of `py -3.13` if that is how Python is launched on your system. Optionally use a virtual environment: `py -3.13 -m venv .venv` then `.venv\Scripts\activate`.)

### Printer address

Nothing to configure: pair or switch on the printer and ppX6Tool finds it by scanning for a device
named `X6` (about 10 seconds). If several printers are in range, the first is used and the others are listed;
pick one explicitly with `--address AA:BB:CC:DD:EE:FF`. Passing the address also skips the scan.

### Check the connection

```
py -3.13 queryX6.py [--address MAC]
```

Prints nothing on paper. A reply to the version query (`51 78 a8 ...`) means everything works.
The X6 does not answer the battery query.

## Usage

Run all commands from the project folder. `py -3.13 printX6.py --version` shows the installed version.

### Text

```
py -3.13 printX6.py "Hello world"
py -3.13 printX6.py -f note.txt --size 32
echo some text | py -3.13 printX6.py -
py -3.13 printX6.py "Title" --align center --size 40
```

### Image

```
py -3.13 printX6.py -i photo.jpg
py -3.13 printX6.py -i logo.png --no-dither          # sharp black/white for logos and line art
py -3.13 printX6.py -i photo.jpg --contrast 1.4 --energy 6
```

Images are scaled to 384 px width, transparency is flattened to white, and photos are
Floyd-Steinberg dithered unless `--no-dither` is given.

### QR code

```
py -3.13 printX6.py --qr "https://example.com"
py -3.13 printX6.py --qr "https://example.com" "Scan me" --qr-ec H
```

Positional text becomes a caption. Include the scheme (`https://`) so scanners treat the data as a link.
If the data is too long for the paper width the tool exits with an error instead of printing an unscannable code.

### ppX6Edit project (page layout)

```
py -3.13 printX6.py --project page.json
py -3.13 printX6.py --project page.json --no-dither --energy 6
py -3.13 printX6.py --project page.json --preview out.png    # render only, no paper used
```

Prints a project saved by the **[ppX6Edit](https://github.com/theMsfx/ppX6Edit)** editor. The page is scaled to the 384-dot paper width, so a
page exactly 384 px wide prints 1:1. The ppX6Edit app itself prints natively (File -> Print, Ctrl+P);
this mode is a command-line convenience with its own renderer (Arial), so it can differ slightly from the app's preview.

### Options

| Option | Applies to | Description |
| --- | --- | --- |
| `--energy 1-10` | all | Darkness, 1 = light, 10 = darkest, default 3 |
| `--align left\|center\|right` | text, QR caption | Alignment, default left (QR caption defaults to centered) |
| `--size N` | text, captions | Font size in px, default 28 |
| `--font PATH` | text, captions | TTF font, default `C:/Windows/Fonts/arial.ttf` |
| `-f FILE` | text | Read text from a UTF-8 file |
| `-i FILE` | image | Print an image file |
| `--no-dither` | image, project | Plain threshold instead of dithering |
| `--contrast X` | image | Contrast factor, default 1.0 |
| `--qr DATA` | QR | Print a QR code |
| `--qr-ec L\|M\|Q\|H` | QR | Error correction, default M |
| `--project FILE` | project | Print a ppX6Edit project file (JSON) |
| `--preview PNG` | all | Render to a PNG and exit without printing |
| `--address MAC` | all | Printer BLE address (default: auto-detect) |
| `--version` | - | Show version and exit |

## Project layout

| File | Purpose |
| --- | --- |
| `printX6.py` | Main tool: text, images, QR codes, projects |
| `queryX6.py` | Read-only status / version / battery queries (connectivity check) |
| `test.png` | Sample image for testing |
| `requirements.txt` | Python dependencies |
| `CHANGELOG.md` | Release history |

## How it works

- BLE service `AE30`: commands are written to `AE01` (write without response), notifications arrive on `AE02`.
- Packet: `51 78 <cmd> 00 <len_lo> <len_hi> <data> <crc8> ff` (CRC-8, polynomial 0x07, over the data).
- Commands used: `A4` quality, `AF` energy, `BD` speed, `BE` drawing mode (0 image, 1 text),
  `A6` lattice start/end, `A2` bitmap line (48 bytes, LSB = leftmost dot, 1 = black), `A1` paper feed.
- Query commands: `A3` status, `A8` version (firmware seen: `1.3.5.3X`).

## Troubleshooting

- **"Printer not found"**: switch the printer on, move closer, and make sure no phone or other app holds the BLE connection. Check the address.
- **Too light / too dark**: adjust `--energy`. QR codes and photos usually want 5-8.
- **Blank or garbled output**: check that the paper is loaded print-side correctly, then re-run `queryX6.py`.
- **QR does not scan**: raise `--energy`, use `--qr-ec L` for denser data to get larger modules, or shorten the data.

## Versioning

ppX6Tool follows [Semantic Versioning](https://semver.org/). Releases are tagged `vMAJOR.MINOR.PATCH`;
see [CHANGELOG.md](CHANGELOG.md).

## Support the project

If ppX6Tool saved you a trip to the app store or made your tiny printer a little less annoying,
you can fuel the next feature with caffeine. Every coffee turns into more thermal-paper experiments.

[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-themsfx-FFDD00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/themsfx)
[![Ko-fi](https://img.shields.io/badge/Ko--fi-themsfx-FF5E5B?logo=kofi&logoColor=white)](https://ko-fi.com/themsfx)

- Buy Me a Coffee: <https://buymeacoffee.com/themsfx>
- Ko-fi: <https://ko-fi.com/themsfx>

Stars, issues and pull requests are just as welcome.

## License

Released under the [MIT License](LICENSE). Copyright (c) 2026 TheMsfx.
