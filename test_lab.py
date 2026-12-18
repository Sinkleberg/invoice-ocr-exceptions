from pathlib import Path
from tempfile import TemporaryDirectory
import csv
import unittest

from pypdf import PdfReader

from export import export_csv
from extract import Word, parse_money, review
from score import evaluate


def line(text, start=20):
    return [Word(token, 95.0, start + index * 45, 30, 30) for index, token in enumerate(text.split())]


def sample(total="31.75", sku="00362", item_total="30.00"):
    # An intentionally reordered header, with totals before items as in a summary-first page.
    header = [Word(name, 95.0, index * 160, 50, 30) for index, name in
              enumerate(("AMOUNT", "SKU", "PRICE", "QTY"))]
    values = [Word(value, 97.0, index * 160, 60, 30) for index, value in
              enumerate((item_total, sku, "15.00", "2"))]
    rows = [line("VENDOR: FICTIONAL WAREHOUSE"), line("INVOICE ID: INV-6770"),
            line("INVOICE DATE: 2026-03-22"), line("SUBTOTAL: 30.00"), line("FREIGHT: 5.00"),
            line("CREDIT: -3.25"), line(f"TOTAL: {total}"), header, values, line("Wrapped detail"),
            line("END ITEMS")]
    return review(rows, 3)


class ExtractTests(unittest.TestCase):
    def test_currency_parser_keeps_sign_and_refuses_incomplete_values(self):
        self.assertEqual(parse_money("-3.25"), -325)
        self.assertEqual(parse_money("$1,234.56"), 123456)
        for unreadable in ("96.", "96", "9O.00", "9 6.00", "9.6"):
            with self.subTest(unreadable=unreadable):
                self.assertIsNone(parse_money(unreadable))

    def test_header_column_order_is_not_fixed(self):
        result = sample()
        self.assertEqual(result["status"], "cleared")
        self.assertEqual(result["items"], [{"sku": "00362", "quantity": 2, "unit_cents": 1500, "line_cents": 3000}])
        self.assertEqual(result["credit_cents"], -325)

    def test_arithmetic_holds_an_intact_printed_total(self):
        result = sample(total="32.75")
        self.assertEqual(result["flags"], ["invoice_arithmetic"])
        self.assertEqual(result["total_cents"], 3275)

    def test_missing_total_remains_null_despite_reconcilable_components(self):
        result = sample(total="31.")
        self.assertEqual(result["flags"], ["total_unreadable"])
        self.assertIsNone(result["total_cents"])

    def test_wrong_line_holds_even_before_grand_total_checks(self):
        result = sample(item_total="31.00")
        self.assertEqual(result["status"], "held")
        self.assertIn("line_arithmetic", result["flags"])

    def test_no_id_inference_from_amounts(self):
        result = sample(sku="O0362")
        self.assertEqual(result["status"], "held")
        self.assertIsNone(result["items"][0]["sku"])


class IndependentScoreTests(unittest.TestCase):
    def test_wrong_cleared_id_is_caught_when_money_is_unchanged(self):
        actual = {**sample(), "source": "fake.pdf"}
        truth = {**actual, "invoice_id": "INV-6769", "expect": "clearable", "quality": "clean"}
        result = evaluate([actual], [truth])
        self.assertEqual(result["summary"]["false_clears"], 1)
        self.assertEqual(result["pages"][0]["field_mismatches"], ["invoice_id"])

    def test_export_needs_no_key_and_excludes_held_lines(self):
        approved = {**sample(), "source": "fake.pdf"}
        held = {**sample(total="31."), "page": 4, "source": "fake.pdf"}
        with TemporaryDirectory() as temporary:
            folder = Path(temporary) / "out"
            export_csv(folder, [approved, held])
            with (folder / "approved-lines.csv").open(newline="", encoding="utf-8") as file:
                lines = list(csv.DictReader(file))
            with (folder / "page-review.csv").open(newline="", encoding="utf-8") as file:
                pages = list(csv.DictReader(file))
            self.assertEqual([row["sku"] for row in lines], ["00362"])
            self.assertEqual([row["page"] for row in lines], ["3"])
            self.assertEqual([row["status"] for row in pages], ["cleared", "held"])
            self.assertEqual(pages[1]["source_total_cents"], "")

    def test_fixture_pdfs_are_rasters_without_extracted_text(self):
        root = Path(__file__).resolve().parent / "fixtures"
        for filename, count in (("development.pdf", 2), ("heldout-invoices.pdf", 12)):
            with self.subTest(file=filename):
                pdf = PdfReader(root / filename)
                self.assertEqual(len(pdf.pages), count)
                for page in pdf.pages:
                    self.assertEqual(page.extract_text(), "")
                    images = page["/Resources"]["/XObject"]
                    self.assertEqual(len(images), 1)
                    self.assertEqual(next(iter(images.values())).get_object()["/Subtype"], "/Image")


if __name__ == "__main__":
    unittest.main()