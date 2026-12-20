"""Board manuals: docs/manual/board-v2.md, board-v3.md -> docs/manual/ZVER-L8-v2.pdf, ZVER-L8-v3.pdf.

The Markdown files are the source and the browser version; this prints them through
headless Chrome. Needs Google Chrome, nothing else:
    python3 scripts/manual.py
"""
import base64
import html
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAN = ROOT / "docs" / "manual"
REPO = "https://github.com/ZverCustom/l8/blob/main/"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
DATE = "2026-12-21"

CSS = """
@page { size: A4; margin: 15mm 14mm 14mm 14mm; }
* { box-sizing: border-box; }
body { margin:0; color:#15171A; font: 9.4pt/1.45 "IBM Plex Sans","Helvetica Neue",Arial,sans-serif;
  -webkit-print-color-adjust:exact; print-color-adjust:exact; }
.mast { background:#15171A; color:#fff; padding:6mm 7mm 5mm; margin-bottom:5mm; }
.mast .k { font:500 7pt "IBM Plex Mono",Menlo,monospace; color:#9AA1AA; letter-spacing:1px; }
.mast .nm { font:700 22pt/1.1 "IBM Plex Sans",sans-serif; margin-top:2.5mm; }
.mast .nm i { font-style:normal; color:#FF5A1F; }
.mast .sub { color:#D9DDE1; font-size:10.5pt; margin-top:1mm; }
.board { display:block; width:100%; max-height:92mm; object-fit:cover; margin:0 0 4mm; }
h1 { display:none; }
h2 { font:700 11.5pt/1.2 "IBM Plex Sans",sans-serif; text-transform:uppercase; letter-spacing:0.8px;
  margin:6mm 0 2.4mm; padding-bottom:1.2mm; border-bottom:1.4pt solid #15171A; break-after:avoid; }
p { margin:0 0 2.2mm; }
ul, ol { margin:0 0 2.4mm; padding-left:5mm; }
li { margin-bottom:0.9mm; }
li::marker { color:#FF5A1F; font-weight:600; }
a { color:#15171A; text-decoration:underline; text-decoration-color:#FF5A1F; }
code { font:8.4pt "IBM Plex Mono",Menlo,monospace; background:#F3F4F6; padding:0 0.8mm; }
pre { background:#F3F4F6; border-left:1.6pt solid #15171A; padding:2.2mm 3mm; margin:0 0 3mm;
  font:7.8pt/1.5 "IBM Plex Mono",Menlo,monospace; white-space:pre-wrap; word-break:break-all; break-inside:avoid; }
pre code { background:none; padding:0; font:inherit; }
table { border-collapse:collapse; width:100%; margin:0 0 3mm; border-top:1.4pt solid #15171A; }
th { font:600 7.4pt "IBM Plex Sans",sans-serif; text-transform:uppercase; letter-spacing:0.7px; color:#646B75;
  text-align:left; padding:1.2mm 1.8mm 1mm; border-bottom:0.6pt solid #15171A; }
td { border-bottom:0.5pt solid #D3D7DC; padding:1.2mm 1.8mm; vertical-align:top; font-size:8.9pt; }
tr { break-inside:avoid; }
"""


def inline(text, base):
    def link(m):
        url = m.group(2)
        if not re.match(r"[a-z]+:", url):
            url = REPO + str((base / url).resolve().relative_to(ROOT))
        return f'<a href="{url}">{m.group(1)}</a>'

    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, text)


def to_html(md, base):
    out, lines, i = [], md.splitlines(), 0
    cells = lambda row: [c.strip() for c in row.strip().strip("|").split("|")]  # noqa: E731
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.startswith("!["):
            i += 1
        elif line.startswith("```"):
            j = i + 1
            while not lines[j].startswith("```"):
                j += 1
            out.append("<pre><code>" + html.escape("\n".join(lines[i + 1:j]), quote=False) + "</code></pre>")
            i = j + 1
        elif line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            out.append(f"<h{level}>{inline(line[level:].strip(), base)}</h{level}>")
            i += 1
        elif line.startswith("|"):
            head, i = cells(line), i + 2
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append(cells(lines[i]))
                i += 1
            out.append("<table><tr>" + "".join(f"<th>{inline(c, base)}</th>" for c in head) + "</tr>"
                       + "".join("<tr>" + "".join(f"<td>{inline(c, base)}</td>" for c in r) + "</tr>" for r in rows)
                       + "</table>")
        elif re.match(r"(- |\d+\. )", line):
            tag = "ul" if line.startswith("- ") else "ol"
            items = []
            while i < len(lines) and (re.match(r"(- |\d+\. )", lines[i]) or lines[i].startswith("  ")):
                if lines[i].startswith("  "):
                    items[-1] += " " + lines[i].strip()
                else:
                    items.append(re.sub(r"^(- |\d+\. )", "", lines[i]))
                i += 1
            out.append(f"<{tag}>" + "".join(f"<li>{inline(t, base)}</li>" for t in items) + f"</{tag}>")
        else:
            j = i
            while j < len(lines) and lines[j].strip() and not re.match(r"(#|\||```|- |\d+\. )", lines[j]):
                j += 1
            out.append("<p>" + inline(" ".join(s.strip() for s in lines[i:j]), base) + "</p>")
            i = j
    return "".join(out)


def build(rev):
    md = (MAN / f"board-{rev}.md").read_text(encoding="utf-8")
    img = base64.b64encode((MAN / f"board-{rev}.jpg").read_bytes()).decode()
    fonts = ("https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600;700"
             "&amp;family=IBM+Plex+Sans:wght@400;500;600;700&amp;display=block")
    page = ('<!doctype html><html lang="ru"><head><meta charset="utf-8">'
            f'<title>ZVER L8 · плата {rev} · мануал по плате</title><link href="{fonts}" rel="stylesheet">'
            f'<style>{CSS}</style></head><body>'
            f'<div class="mast"><div class="k">МАНУАЛ ПО ПЛАТЕ · ДЛЯ СЕБЯ · {DATE}</div>'
            f'<div class="nm">ZVER<i> L8</i></div><div class="sub">Плата {rev}: узлы, разъёмы, питание, GPIO, прошивка, проверка</div></div>'
            f'<img class="board" src="data:image/jpeg;base64,{img}" alt="плата {rev}">'
            + to_html(md, MAN) + "</body></html>")
    pdf = MAN / f"ZVER-L8-{rev}.pdf"
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "manual.html"
        src.write_text(page, encoding="utf-8")
        subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                        "--virtual-time-budget=8000", f"--print-to-pdf={pdf}", src.as_uri()],
                       check=True, capture_output=True, timeout=90)
    return pdf


if __name__ == "__main__":
    for rev in ("v2", "v3"):
        print(build(rev).relative_to(ROOT))
