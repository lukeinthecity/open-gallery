"""Turn docs/MANUAL.md into a PDF in dist/, named after the app's version.

Usage: python make_manual.py
Needs the packages in requirements-build.txt, and Microsoft Edge to print the pages.
"""

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from gallery import __version__

ROOT = Path(__file__).resolve().parent
MANUAL = ROOT / "docs" / "MANUAL.md"
PDF = ROOT / "dist" / f"OpenGallery-Manual-{__version__}.pdf"

PAGE = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Open Gallery user manual, version {version}</title>
<style>
@page {{
  size: A4;
  margin: 20mm 18mm;
  @bottom-left {{ content: "Open Gallery {version}"; font: 9pt "Segoe UI", sans-serif; color: #52686d; }}
  @bottom-right {{ content: counter(page); font: 9pt "Segoe UI", sans-serif; color: #52686d; }}
}}
body {{ font: 10.5pt/1.5 "Segoe UI", sans-serif; color: #16282d; margin: 0; }}
h1, h2, h3 {{ line-height: 1.2; break-after: avoid; }}
h1 {{ font-size: 24pt; margin: 0 0 6pt; }}
h2 {{ font-size: 16pt; margin: 22pt 0 6pt; padding-top: 8pt; border-top: 1pt solid #cbd6d6; }}
h3 {{ font-size: 12pt; margin: 16pt 0 4pt; }}
p, ul, ol {{ margin: 0 0 8pt; }}
ul, ol {{ padding-left: 18pt; }}
a {{ color: #0b5c73; }}
img {{ display: block; width: 85%; }}
p:has(> img) {{ break-inside: avoid; margin: 10pt 0; }}
table {{ width: 100%; border-collapse: collapse; margin: 0 0 10pt; }}
th, td {{ padding: 4pt 10pt 4pt 0; border-bottom: 0.5pt solid #cbd6d6; text-align: left; vertical-align: top; }}
tr {{ break-inside: avoid; }}
code {{ font: 9.5pt Consolas, monospace; }}
</style>
</head>
<body>
{body}
</body>
</html>
"""


def find_edge() -> Path:
    for variable in ("ProgramFiles(x86)", "ProgramFiles"):
        edge = Path(os.environ.get(variable, "")) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
        if edge.exists():
            return edge
    sys.exit("Microsoft Edge was not found. It is needed to make the PDF.")


def make() -> Path:
    import markdown

    body = markdown.markdown(MANUAL.read_text(encoding="utf-8"), extensions=["tables", "toc", "sane_lists"])
    # The page is printed from another folder, so pictures need their full address.
    body = re.sub(r'src="(images/[^"]+)"', lambda match: f'src="{(MANUAL.parent / match[1]).as_uri()}"', body)

    PDF.parent.mkdir(exist_ok=True)
    PDF.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        page = Path(folder) / "manual.html"
        page.write_text(PAGE.format(version=__version__, body=body), encoding="utf-8")
        # Its own profile keeps this apart from an Edge window that is already open.
        subprocess.run([
            str(find_edge()), "--headless", "--disable-gpu", "--no-first-run", f"--user-data-dir={folder}/profile",
            "--no-pdf-header-footer", f"--print-to-pdf={PDF}", page.as_uri(),
        ], check=True, timeout=120, capture_output=True)
    if not PDF.exists():
        sys.exit("Edge did not make the PDF.")
    return PDF


if __name__ == "__main__":
    print(f"Made {make().relative_to(ROOT)} ({PDF.stat().st_size / 1e6:.1f} MB)")
