"""Render invoice PDFs and read their pixels into a conservative page review queue."""

import argparse
import csv
from dataclasses import dataclass
from datetime import date
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess

import numpy as np
from PIL import Image, ImageOps

FIELDS = ("SUBTOTAL", "FREIGHT", "CREDIT", "TOTAL")
COLUMNS = {"SKU", "QTY", "PRICE", "AMOUNT"}
CONFIDENCE = 62.0


@dataclass(frozen=True)
class Word:
    text: str
    confidence: float
    x: int
    y: float
    height: int


def parse_money(text):
    match = re.fullmatch(r"(-?)\s*\$?\s*(\d{1,7}|\d{1,3}(?:,\d{3})+)\.(\d{2})", text.strip())
    if not match:
        return None
    sign, whole, fraction = match.groups()
    value = int(whole.replace(",", "")) * 100 + int(fraction)
    return -value if sign else value


def reconstruct_rows(tsv):
    words = []
    for row in csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE):
        if row["level"] != "5" or not (row["text"] or "").strip():
            continue
        height = int(row["height"])
        words.append(Word(row["text"].strip(), float(row["conf"]), int(row["left"]),
                          int(row["top"]) + height / 2, height))

    rows = []
    for word in sorted(words, key=lambda item: item.y):
        if not rows:
            rows.append([word])
            continue
        last = rows[-1]
        baseline = float(np.median([item.y for item in last]))
        median_height = float(np.median([item.height for item in last]))
        if abs(baseline - word.y) > max(6.0, max(median_height, word.height) * .42):
            rows.append([word])
        else:
            last.append(word)
    return [sorted(line, key=lambda item: item.x) for line in rows]


def join(words):
    return " ".join(word.text for word in words).strip()


def confident(words, threshold=CONFIDENCE):
    return bool(words) and min(word.confidence for word in words) >= threshold


def read_label(rows, label):
    matches = []
    expected = label.split()
    for row in rows:
        tokens = [word.text.upper().rstrip(":") for word in row]
        if tokens[:len(expected)] == expected:
            value = row[len(expected):]
            value = [word for word in value if word.text != ":"]
            matches.append(value)
    return matches[0] if len(matches) == 1 else []


def read_header(rows):
    for index, row in enumerate(rows):
        columns = [(word.x, word.text.upper()) for word in row if word.text.upper() in COLUMNS]
        if len(columns) == 4 and set(name for _, name in columns) == COLUMNS:
            return index, columns
    return None


def parse_lines(rows, issues):
    table = read_header(rows)
    if table is None:
        issues.append("item_header_missing")
        return []
    index, columns = table
    edges = [(a[0] + b[0]) / 2 for a, b in zip(columns, columns[1:])]
    items = []
    for row in rows[index + 1:]:
        if row[0].text.upper().rstrip(":") in (*FIELDS, "END"):
            break
        cells = {name: [] for _, name in columns}
        for word in row:
            column = sum(word.x > boundary for boundary in edges)
            cells[columns[column][1]].append(word)
        sku = join(cells["SKU"]).upper()
        # Wrapped descriptions occupy one cell. Two numeric cells without an ID indicate a damaged row.
        similar_sku = bool(re.fullmatch(r"\d{4,7}", sku))
        has_numbers = sum(bool(re.search(r"\d", join(cells[name]))) for name in ("QTY", "PRICE", "AMOUNT"))
        if not similar_sku and has_numbers < 2:
            continue
        quantity_text = join(cells["QTY"])
        quantity = int(quantity_text) if re.fullmatch(r"[1-9]\d{0,2}", quantity_text) else None
        price = parse_money(join(cells["PRICE"]))
        amount = parse_money(join(cells["AMOUNT"]))
        line = {"sku": sku if similar_sku and confident(cells["SKU"]) else None,
                "quantity": quantity if confident(cells["QTY"]) else None,
                "unit_cents": price if confident(cells["PRICE"]) else None,
                "line_cents": amount if confident(cells["AMOUNT"]) else None}
        items.append(line)
        if None in line.values() or (price is not None and price < 0) or (amount is not None and amount < 0):
            issues.append("item_unreadable")
        elif line["quantity"] * line["unit_cents"] != line["line_cents"]:
            issues.append("line_arithmetic")
    if not items:
        issues.append("items_missing")
    return items


def review(rows, page):
    issues = []
    fields = {}
    for key, label in (("invoice_id", "INVOICE ID"), ("invoice_date", "INVOICE DATE"), ("vendor", "VENDOR")):
        words = read_label(rows, label)
        value = join(words).upper()
        if key == "invoice_date":
            try:
                value = date.fromisoformat(value).isoformat()
            except ValueError:
                value = None
        elif key == "invoice_id" and not re.fullmatch(r"INV-[0-9]{4,6}", value):
            value = None
        elif key == "vendor" and not re.fullmatch(r"[A-Z][A-Z ]{3,65}", value):
            value = None
        if not confident(words) or not value:
            value = None
            issues.append(key + "_unreadable")
        fields[key] = value

    for label in FIELDS:
        words = read_label(rows, label)
        value = parse_money(join(words)) if confident(words) else None
        if value is None:
            issues.append(label.lower() + "_unreadable")
        fields[label.lower() + "_cents"] = value

    items = parse_lines(rows, issues)
    subtot, freight, credit, total = (fields[label.lower() + "_cents"] for label in FIELDS)
    line_amounts = [item["line_cents"] for item in items]
    if subtot is not None and line_amounts and all(value is not None for value in line_amounts):
        if sum(line_amounts) != subtot:
            issues.append("subtotal_arithmetic")
    if freight is not None and freight < 0 or credit is not None and credit > 0:
        issues.append("component_sign")
    if None not in (subtot, freight, credit, total) and subtot + freight + credit != total:
        issues.append("invoice_arithmetic")
    return {"page": page, "status": "held" if issues else "cleared",
            "flags": sorted(set(issues)), **fields, "items": items}


def deskew(image):
    gray = ImageOps.grayscale(image)
    preview = gray.resize((600, round(gray.height / gray.width * 600)), Image.Resampling.BILINEAR)
    edges = np.abs(np.diff(np.asarray(preview, dtype=np.int16), axis=0))
    y, x = np.nonzero(edges > 16)
    if not len(y):
        return gray
    weights = edges[y, x]
    relative_x = x - preview.width / 2

    def score(angle):
        projected = np.rint(y - math.tan(math.radians(angle)) * relative_x).astype(int) + 40
        rows = np.bincount(projected, weights=weights)
        return float(np.square(rows).sum())

    angles = [quarter / 4 for quarter in range(-12, 13)]
    angle = max(angles, key=lambda value: (score(value), -abs(value)))
    return gray.rotate(angle, fillcolor=255, resample=Image.Resampling.BICUBIC)


def scan_page(png, executable):
    with Image.open(png) as rendered:
        page = deskew(rendered)
    encoded = io.BytesIO()
    page.save(encoded, format="PNG")
    process = subprocess.run(
        [executable, "stdin", "stdout", "-l", "eng", "--psm", "6", "tsv"],
        input=encoded.getvalue(), capture_output=True, timeout=25, check=True,
        env={**os.environ, "OMP_THREAD_LIMIT": "1"},
    )
    return reconstruct_rows(process.stdout.decode("utf-8"))


def pick_tool(value):
    path = shutil.which(value)
    if not path:
        raise FileNotFoundError(f"Required local executable missing: {value}")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True, help="new raster directory")
    parser.add_argument("--output", type=Path, required=True, help="new JSON results file")
    parser.add_argument("--poppler", default="pdftoppm")
    parser.add_argument("--tesseract", default="tesseract")
    args = parser.parse_args()
    if args.output.exists() or args.output.is_symlink():
        parser.error("a new output file is required")
    renderer, tesseract = pick_tool(args.poppler), pick_tool(args.tesseract)
    args.scratch.mkdir()
    subprocess.run([renderer, "-r", "200", "-gray", "-png", str(args.pdf.resolve()), str(args.scratch / "page")],
                   check=True, timeout=90)
    files = sorted(args.scratch.glob("page-*.png"), key=lambda path: int(path.stem.rsplit("-", 1)[1]))
    if not files:
        raise RuntimeError("Input produced no page images")
    entries = [review(scan_page(png, tesseract), int(png.stem.rsplit("-", 1)[1])) for png in files]
    for entry in entries:
        entry["source"] = args.pdf.name
    with args.output.open("x", encoding="utf-8", newline="\n") as output:
        json.dump(entries, output, indent=2)
        output.write("\n")
    print(json.dumps({"pages": len(entries), "cleared": sum(row["status"] == "cleared" for row in entries)}))


if __name__ == "__main__":
    main()