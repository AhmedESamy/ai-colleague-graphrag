# convert_docs.py: turn exported documents into text files GraphRAG can index
# usage: python convert_docs.py exported_docs/ kb/input/
import csv
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from docling.document_converter import DocumentConverter
from markitdown import MarkItDown

MAX_TABLE_ROWS = 2000      # larger spreadsheets are usually data, not documentation
OLD_OFFICE = {".doc": "docx", ".ppt": "pptx"}   # formats MarkItDown can't read directly
markitdown = MarkItDown()
docling = DocumentConverter()   # downloads its layout and OCR models on first use


def convert(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        # PDFs don't store table structure; Docling rebuilds it, and reads scans with OCR
        return docling.convert(str(path)).document.export_to_markdown()
    if suffix in OLD_OFFICE:
        # LibreOffice saves old Word/PowerPoint files in the current format first
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["soffice", "--headless", "--convert-to", OLD_OFFICE[suffix],
                            "--outdir", tmp, str(path)], check=True, capture_output=True)
            return markitdown.convert(str(next(Path(tmp).iterdir()))).markdown
    return markitdown.convert(str(path)).markdown  # Word, Excel, PowerPoint, HTML, email...


src, dst = Path(sys.argv[1]), Path(sys.argv[2])
dst.mkdir(parents=True, exist_ok=True)
report = []

for path in sorted(p for p in src.rglob("*") if p.is_file()):
    rel = path.relative_to(src)
    out = dst / (str(rel).replace("/", "__") + ".txt")   # folder + name = unique title
    modified = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).date().isoformat()
    row = {"title": out.name, "source": str(rel), "last_modified": modified}

    if out.exists() and out.stat().st_mtime >= path.stat().st_mtime:
        report.append(row | {"result": "unchanged"})
        continue
    try:
        text = convert(path).strip()
    except Exception as e:  # unknown format, damaged or password-protected file
        reason = "unsupported format" if "Unsupported" in type(e).__name__ else type(e).__name__
        report.append(row | {"result": f"failed: {reason}"})
        continue

    if len(text) < 50:
        result = "empty: no readable text found"   # images, diagrams, near-empty files
    elif text.count("\n|") > MAX_TABLE_ROWS:
        result = "skipped: large data table"
    else:
        out.write_text(text, encoding="utf-8")
        result = "converted"
    report.append(row | {"result": result})

# documents deleted at the source are removed here too
kept = {r["title"] for r in report if r["result"] in ("converted", "unchanged")}
for old in dst.glob("*.txt"):
    if old.name not in kept:
        old.unlink()
        report.append({"title": old.name, "source": "", "last_modified": "", "result": "removed"})

with open("conversion_report.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=["title", "source", "last_modified", "result"])
    writer.writeheader()
    writer.writerows(report)
print(Counter(r["result"].split(":")[0] for r in report))
