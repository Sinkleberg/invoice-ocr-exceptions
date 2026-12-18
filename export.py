"""Write operational review and cleared line CSVs from OCR results without the answer key."""

import argparse
import csv
import json
from pathlib import Path


def safe_text(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def export_csv(folder, extracted):
    folder.mkdir()
    with (folder / "page-review.csv").open("x", encoding="utf-8", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(["source_pdf", "page", "invoice_id", "source_total_cents", "status", "review_flags"])
        for entry in extracted:
            writer.writerow([safe_text(entry["source"]), entry["page"], entry["invoice_id"], entry["total_cents"],
                             entry["status"], "|".join(entry["flags"])])
    with (folder / "approved-lines.csv").open("x", encoding="utf-8", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(["source_pdf", "page", "invoice_id", "sku", "quantity", "unit_cents", "line_cents"])
        for entry in extracted:
            if entry["status"] == "cleared":
                for item in entry["items"]:
                    writer.writerow([safe_text(entry["source"]), entry["page"], entry["invoice_id"], item["sku"],
                                     item["quantity"], item["unit_cents"], item["line_cents"]])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extracted", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="new directory for CSV files")
    args = parser.parse_args()
    export_csv(args.output, json.loads(args.extracted.read_text(encoding="utf-8")))


if __name__ == "__main__":
    main()