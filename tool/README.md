# meta_hunter — image metadata extractor

Purpose:
- Extract EXIF / PNG textual chunks / XMP and other metadata from images.
- Useful for CTF OSINT tasks: players can download an image and run this tool to reveal embedded clues.

Install dependencies (recommended):
  pip3 install Pillow requests piexif

Usage:
  # Local image
  python3 meta_hunter.py assets/willow_140226.jpg

  # From a URL (raw GitHub link or other)
  python3 meta_hunter.py https://raw.githubusercontent.com/you/repo/main/assets/willow_140226.jpg

Output:
- Human-readable summary printed to stdout
- Full JSON report saved as meta_hunter_report_<timestamp>.json

Optional: If you have `exiftool` installed, the script will call it to fetch extended metadata (recommended).

Ethics:
- Only run this tool on images you own or have permission to inspect.
- Do not use on private-person images without consent.
