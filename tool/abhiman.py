#!/usr/bin/env python3
"""
meta_hunter.py — lightweight image metadata extractor

Usage:
    # Local file
    python3 meta_hunter.py /path/to/image.jpg

    # URL
    python3 meta_hunter.py https://raw.githubusercontent.com/you/repo/main/assets/willow_140226.jpg

Output:
    - Prints a readable summary to stdout
    - Writes a JSON report to ./meta_hunter_report_<timestamp>.json

Notes:
    - Preferred: install dependencies with `pip install Pillow requests piexif`
    - If exiftool is installed in PATH, the script will optionally call it for extended metadata.
    - Ethical: only use on images you control or have permission to inspect. Do not use on private / third-party personal images.
"""

import sys
import os
import io
import json
import time
import tempfile
import subprocess
from datetime import datetime
from urllib.parse import urlparse

# Try imports; exit with instructions if missing
try:
    from PIL import Image, PngImagePlugin, ExifTags
except Exception as e:
    print("Error importing Pillow (PIL). Install with: pip install Pillow")
    raise e

try:
    import requests
except Exception:
    requests = None

# Optional: piexif for nicer EXIF decoding (not mandatory)
try:
    import piexif
except Exception:
    piexif = None

def is_url(path):
    try:
        p = urlparse(path)
        return p.scheme in ("http", "https")
    except Exception:
        return False

def fetch_url_to_temp(url):
    if requests is None:
        raise RuntimeError("requests not installed. Install with: pip install requests")
    r = requests.get(url, timeout=15)
    r.raise_for_status()
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(url)[1] or ".img")
    tmp.write(r.content)
    tmp.flush()
    tmp.close()
    return tmp.name

def read_basic_pillow_metadata(path):
    meta = {}
    try:
        with Image.open(path) as im:
            meta['format'] = im.format
            meta['mode'] = im.mode
            meta['size'] = im.size
            # PNG text chunks
            if im.format == 'PNG':
                info = {}
                # PNG textual chunks can be in info dict
                for k, v in im.info.items():
                    try:
                        info[k] = v
                    except Exception:
                        info[k] = str(v)
                meta['png_info'] = info
            # ICC
            if 'icc_profile' in im.info:
                meta['icc_profile_present'] = True
            else:
                meta['icc_profile_present'] = False

            # EXIF via Pillow
            exif_data = {}
            try:
                exif = im._getexif()
                if exif is not None:
                    for tag, val in exif.items():
                        name = ExifTags.TAGS.get(tag, tag)
                        exif_data[name] = val
            except Exception:
                exif_data = {}
            meta['exif'] = exif_data

            # Raw info dictionary (may contain MakerNote etc.)
            meta['raw_info'] = {k: (v if isinstance(v, (str,int,float,tuple)) else str(type(v))) for k,v in im.info.items()}

            # Try to read XMP (approximate) — search bytes for "<x:xmpmeta" or "xmp"
            try:
                im.fp.seek(0)
                blob = im.fp.read()
                if isinstance(blob, bytes):
                    bs = blob
                else:
                    bs = bytes(blob)
                idx = bs.find(b"<x:xmpmeta")
                if idx >= 0:
                    end = bs.find(b"</x:xmpmeta>", idx)
                    if end >= 0:
                        xmp = bs[idx:end+12].decode(errors='ignore')
                        meta['xmp'] = xmp
                    else:
                        meta['xmp'] = bs[idx:idx+1000].decode(errors='ignore')
                else:
                    meta['xmp'] = None
            except Exception:
                meta['xmp'] = None

    except Exception as e:
        meta['error'] = f"Pillow error: {e}"
    return meta

def run_exiftool(path):
    """If exiftool is available, run it and capture JSON output for richer info."""
    try:
        res = subprocess.run(["exiftool", "-j", path], capture_output=True, text=True, timeout=10)
        if res.returncode == 0 and res.stdout:
            try:
                parsed = json.loads(res.stdout)
                if isinstance(parsed, list) and parsed:
                    return parsed[0]
            except Exception:
                return {'exiftool_raw': res.stdout}
        else:
            return {'exiftool_error': res.stderr.strip() if res.stderr else 'non-zero exit'}
    except FileNotFoundError:
        return None
    except Exception as e:
        return {'exiftool_exception': str(e)}

def build_report(filepath, source_label):
    report = {
        'extraction_time': datetime.utcnow().isoformat() + 'Z',
        'source': source_label,
        'file_path': filepath,
        'pillow': {},
        'exiftool': None,
    }
    report['pillow'] = read_basic_pillow_metadata(filepath)
    exiftool_data = run_exiftool(filepath)
    if exiftool_data is not None:
        report['exiftool'] = exiftool_data
    return report

def print_summary(report):
    print("\n--- META HUNTER REPORT SUMMARY ---\n")
    print(f"Source   : {report.get('source')}")
    print(f"File     : {report.get('file_path')}")
    p = report.get('pillow', {})
    print(f"Format   : {p.get('format')} | Size: {p.get('size')} | Mode: {p.get('mode')}")
    exif = p.get('exif') or {}
    if exif:
        # Show some common fields if present
        for k in ('DateTimeOriginal','DateTime','Make','Model','Artist','Copyright','Software'):
            if k in exif:
                print(f"{k:18}: {exif[k]}")
    # PNG textual keys
    if p.get('png_info'):
        print("\nPNG textual fields:")
        for k,v in p.get('png_info', {}).items():
            print(f"  {k}: {v}")
    # XMP
    if p.get('xmp'):
        print("\nXMP snippet found (truncated):")
        print(p.get('xmp')[:500])
    # Exiftool additional
    if report.get('exiftool'):
        print("\n[exiftool] sample keys (if any):")
        et = report['exiftool']
        # print a few top-level fields
        for k in ('DateTimeOriginal','CreateDate','GPSLatitude','GPSLongitude','Artist','Software'):
            if k in et:
                print(f"  {k}: {et[k]}")
    print("\nFull JSON report saved in current directory.\n")

def main():
    if len(sys.argv) != 2:
        print("Usage: python3 meta_hunter.py <image-path-or-url>")
        sys.exit(1)

    target = sys.argv[1]
    tmp_path = None
    source_label = target
    try:
        if is_url(target):
            if requests is None:
                print("Error: requests not installed. Install with: pip install requests")
                sys.exit(1)
            print(f"Downloading {target} ...")
            tmp_path = fetch_url_to_temp(target)
            filepath = tmp_path
            source_label = target
        else:
            filepath = os.path.abspath(target)
            if not os.path.isfile(filepath):
                print("Error: file not found:", filepath)
                sys.exit(1)

        report = build_report(filepath, source_label)
        # write JSON report
        ts = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
        outname = f"meta_hunter_report_{ts}.json"
        with open(outname, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        print_summary(report)
        print("JSON report:", outname)
    finally:
        if tmp_path:
            try:
                os.remove(tmp_path)
            except Exception:
                pass

if __name__ == "__main__":
    main()
