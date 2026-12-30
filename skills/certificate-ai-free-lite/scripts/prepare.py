"""Prepare one private Certificate AI Free Lite preview or an approved PDF.

Requires Python 3.9+ and the bundled Start.html. PDF export also uses
an installed Chrome or Edge. No browser is needed to create the preview.
"""

import argparse
import base64
import binascii
import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata


TEMPLATE = Path(__file__).resolve().parent.parent / "Start.html"
MARKER = "const BOOT = null;"
LIMITS = {"name": 112, "award": 140, "date": 10, "issuer": 96}
FORBIDDEN = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069]")
MANUAL = "Open Start.html in Chrome or Edge and review and export the certificate there."


class Problem(Exception):
    """A diagnostic suitable for display without revealing the certificate."""


def unique_keys(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise Problem("Use each field only once.")
    return obj


def read_record(path):
    if not path.is_file():
        raise Problem("Select one local JSON file.")
    with path.open("rb") as stream:
        raw = stream.read(16_385)
    if len(raw) > 16_384:
        raise Problem("The input exceeds 16 KiB. Use one record only.")
    try:
        obj = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys)
    except (ValueError, RecursionError):
        raise Problem("Provide a single valid UTF-8 JSON object.") from None
    if not isinstance(obj, dict) or obj.keys() != LIMITS.keys():
        raise Problem("Provide exactly four fields: name, award, date and issuer.")
    for key, limit in LIMITS.items():
        value = obj[key]
        if not isinstance(value, str) or FORBIDDEN.search(value):
            raise Problem(f"Use single-line text without control characters for {key}.")
        if not any(unicodedata.category(c)[0] in "LN" for c in value):
            raise Problem(f"Provide a visible value for {key}.")
        try:
            units = len(value.encode("utf-16-le")) // 2
        except UnicodeError:
            raise Problem(f"Invalid Unicode in {key}.") from None
        if units > limit:
            raise Problem(f"Shorten {key} to at most {limit} UTF-16 units.")
    date = obj["date"]
    try:
        if not re.fullmatch(r"[1-9][0-9]{3}-[0-9]{2}-[0-9]{2}", date):
            raise ValueError
        datetime.date.fromisoformat(date)
    except ValueError:
        raise Problem("Use a valid calendar date in YYYY-MM-DD format, year 1000-9999.") from None
    return obj


def prefill(record, approved):
    if not TEMPLATE.is_file():
        raise Problem("Restore the original Start.html beside the scripts folder.")
    template = TEMPLATE.read_text(encoding="utf-8")
    if template.count(MARKER) != 1:
        raise Problem("Use the original blank Start.html from this pack.")
    # Keep every value inside one JS string, including HTML-looking text.
    data = json.dumps(record, ensure_ascii=True, separators=(",", ":"))
    for char in "<>&":
        data = data.replace(char, "\\u%04x" % ord(char))
    boot = "const BOOT = {record:" + data + ",approved:" + ("true" if approved else "false") + "};"
    return template.replace(MARKER, boot)


def browser():
    if sys.platform == "win32":
        for relative in ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe"):
            for folder in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
                if not os.environ.get(folder):
                    continue
                exe = Path(os.environ[folder]) / relative
                if exe.is_file():
                    return str(exe)
    elif sys.platform == "darwin":
        for root in (Path("/Applications"), Path.home() / "Applications"):
            for app in ("Google Chrome", "Microsoft Edge"):
                exe = root / (app + ".app") / "Contents" / "MacOS" / app
                if exe.is_file():
                    return str(exe)
    else:
        for name in ("google-chrome", "google-chrome-stable", "microsoft-edge", "microsoft-edge-stable"):
            exe = shutil.which(name)
            if exe:
                return exe
    raise Problem("Chrome or Edge was not found. " + MANUAL)


def render(page):
    executable = browser()
    with tempfile.TemporaryDirectory(prefix="certificate-preview-") as temp:
        root = Path(temp).resolve()
        source = root / "certificate.html"
        source.write_text(page, encoding="utf-8")
        cmd = [
            executable, "--headless", "--dump-dom", "--no-first-run",
            "--no-default-browser-check", "--disable-background-networking",
            "--disable-component-update", "--disable-extensions", "--disable-sync",
            "--disable-default-apps", "--host-resolver-rules=MAP * ~NOTFOUND",
            "--user-data-dir=" + str(root / "profile"), source.as_uri(),
        ]
        with tempfile.TemporaryFile(dir=temp) as output:
            try:
                subprocess.run(cmd, check=True, timeout=45, stdin=subprocess.DEVNULL,
                               stdout=output, stderr=subprocess.DEVNULL,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except (OSError, subprocess.SubprocessError):
                raise Problem("Local browser export failed or timed out. " + MANUAL) from None
            output.seek(0)
            limit = 24 * 1024 * 1024
            dom = output.read(limit + 1)
    if len(dom) > limit:
        raise Problem("The rendered document exceeds the export limit. " + MANUAL)
    result = re.search(rb'<pre id="pdf-result">([A-Za-z0-9+/=]+)</pre>', dom)
    if not result:
        raise Problem("PDF generation did not finish. Check field lengths and layout. " + MANUAL)
    try:
        pdf = base64.b64decode(result.group(1), validate=True)
    except binascii.Error:
        raise Problem("The browser returned incomplete data. " + MANUAL) from None
    if not pdf.startswith(b"%PDF-") or not pdf.rstrip().endswith(b"%%EOF"):
        raise Problem("The browser returned an incomplete PDF. " + MANUAL)
    return pdf


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="UTF-8 JSON containing name, award, date and issuer")
    parser.add_argument("--out", required=True, type=Path, help="New .html preview or .pdf file")
    parser.add_argument("--approved", action="store_true", help="Export a PDF only after issuer approval")
    args = parser.parse_args()
    dest = args.out
    if args.approved and dest.suffix.lower() != ".pdf":
        raise Problem("Use --approved only with a new .pdf output.")
    if not args.approved and dest.suffix.lower() != ".html":
        raise Problem("Choose a new .html preview. A PDF requires issuer approval and --approved.")
    if not dest.parent.is_dir() or (os.name == "nt" and (":" in dest.name or dest.is_reserved())):
        raise Problem("Choose a regular file name in an existing private directory.")
    if dest.exists() or dest.is_symlink():
        raise Problem("The output already exists. Choose a different file name.")
    page = prefill(read_record(args.input), args.approved)
    data = render(page) if args.approved else page.encode("utf-8")
    # Create exclusively, even if another process created the file during export.
    with open(dest, "xb", opener=lambda path, flags: os.open(path, flags, 0o600)) as stream:
        stream.write(data)
    print("PDF saved locally. Check the final page before sharing." if args.approved else
          "Private preview saved. It contains recipient details. Review it before export.")


if __name__ == "__main__":
    try:
        main()
    except Problem as error:
        sys.exit(str(error))
    except (OSError, UnicodeError):
        sys.exit("Unable to read or write a local file. Check locations, permissions and available space.")
