"""Score extracted page records against a separately authored answer after OCR finishes."""

import argparse
import copy
import json
from pathlib import Path

IDENTITY = ("invoice_id", "invoice_date", "vendor")
AMOUNTS = ("subtotal_cents", "freight_cents", "credit_cents", "total_cents")
FIELDS = (*IDENTITY, *AMOUNTS, "items")


def index(entries):
    indexed = {entry["page"]: entry for entry in entries}
    if len(indexed) != len(entries):
        raise ValueError("Duplicate source page")
    return indexed


def evaluate(extracted, answer):
    observations, expected = index(extracted), index(answer)
    if observations.keys() != expected.keys():
        raise ValueError("Extraction and answer need the same page keys")
    report = []
    for page, key in expected.items():
        actual = observations[page]
        mismatches = [field for field in FIELDS if actual[field] != key[field]]
        expected_flag = key.get("required_flag")
        observed_flags = actual["flags"]
        shows_right_problem = expected_flag in observed_flags if expected_flag else True
        exact_flags = key.get("exact_flags")
        if exact_flags is not None:
            shows_right_problem = observed_flags == exact_flags
        false_clear = actual["status"] == "cleared" and (key["expect"] == "hold" or bool(mismatches))
        correct_clear = actual["status"] == "cleared" and not false_clear
        control_pass = key["expect"] == "hold" and (
            actual["status"] == "held" and not mismatches and shows_right_problem
        )
        report.append({
            "page": page, "source": actual["source"], "quality": key["quality"], "expected": key["expect"],
            "actual": actual["status"], "flags": observed_flags, "field_mismatches": mismatches,
            "correct_clear": correct_clear, "false_clear": false_clear, "control_pass": control_pass,
            "invoice_id": actual["invoice_id"], "total_cents": actual["total_cents"],
        })
    clean = [page for page in report if page["expected"] == "clearable"]
    controls = [page for page in report if page["expected"] == "hold"]
    return {
        "pages": report,
        "summary": {
            "pages": len(report),
            "eligible_pages": len(clean),
            "cleared_pages": sum(row["correct_clear"] for row in report),
            "false_clears": sum(row["false_clear"] for row in report),
            "held_pages": sum(row["actual"] == "held" for row in report),
            "correct_controls": sum(row["control_pass"] for row in controls),
            "controls": len(controls),
            "cleared_cents": sum(row["total_cents"] for row in report if row["correct_clear"]),
            "cleared_line_items": sum(len(observations[row["page"]]["items"]) for row in report if row["correct_clear"]),
        },
    }


def require_fault_detection(extracted, answer):
    reports = []

    swap = copy.deepcopy(extracted)
    pages = index(swap)
    before_total = sum(entry["total_cents"] for entry in swap if entry["total_cents"] is not None)
    pages[7]["invoice_id"], pages[8]["invoice_id"] = pages[8]["invoice_id"], pages[7]["invoice_id"]
    after_total = sum(entry["total_cents"] for entry in swap if entry["total_cents"] is not None)
    swap_result = evaluate(swap, answer)
    swap_flags = [row["page"] for row in swap_result["pages"] if "invoice_id" in row["field_mismatches"]]
    reports.append({"fault": "same_total_invoice_id_swap", "detected": before_total == after_total and swap_flags == [7, 8],
                    "pages": swap_flags, "sum_unchanged": before_total == after_total,
                    "false_clears_detected": swap_result["summary"]["false_clears"]})

    bypass = copy.deepcopy(extracted)
    target = index(bypass)[10]
    target["status"] = "cleared"
    target["flags"] = []
    held_result = evaluate(bypass, answer)
    readout = [row["page"] for row in held_result["pages"] if row["false_clear"]]
    reports.append({"fault": "approve_unreadable_total", "detected": readout == [10], "pages": readout})
    return reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extracted", type=Path, required=True)
    parser.add_argument("--answer", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="new directory for score.json")
    args = parser.parse_args()
    extracted = json.loads(args.extracted.read_text(encoding="utf-8"))
    answer = json.loads(args.answer.read_text(encoding="utf-8"))
    score = evaluate(extracted, answer)
    score["negative_controls"] = require_fault_detection(extracted, answer)
    score["passed"] = (
        score["summary"]["false_clears"] == 0
        and score["summary"]["cleared_pages"] >= 6
        and score["summary"]["correct_controls"] == score["summary"]["controls"] == 4
        and all(row["detected"] for row in score["negative_controls"])
    )
    args.output.mkdir()
    with (args.output / "score.json").open("x", encoding="utf-8", newline="\n") as out:
        json.dump(score, out, indent=2)
        out.write("\n")
    print(json.dumps({**score["summary"], "passed": score["passed"]}))
    return 0 if score["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())