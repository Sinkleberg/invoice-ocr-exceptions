# Invoice OCR exceptions

![A scanned invoice with unreadable cents illustrates an OCR batch that cleared six of eight eligible pages.](evidence/cover.png)

## Buyer summary

This workflow turns scanned invoices into checked line items and a review queue that links each exception back to its source PDF page. In a fictional batch using a layout held out from development, it cleared six of eight eligible pages, reconciled 12 lines across invoices totaling $373.00, and made zero false approvals. It flagged all four seeded faults, including unreadable cents, two arithmetic errors, and a partial scan.

![Invoice OCR review board showing the held pages and the cropped total on page 10](evidence/invoice-ocr-review.png)

## Five-minute review

1. Open [the review board](evidence/review.html) and [the held-out invoices](fixtures/heldout-invoices.pdf). Go to page 10. The printed total ends in `96.` after the cents were obscured. The corresponding [page review](evidence/page-review.csv) leaves the total blank.
2. On page 9, compare the printed subtotal of 76.00 and freight of 9.00 to the printed total of 86.00. Page 11 instead has a wrong line amount even though the printed invoice total balances. Neither page contributes rows to the [cleared lines export](evidence/approved-lines.csv).
3. Compare [the score](evidence/score.json) to the exports. Pages 4 and 8 were also held because some legible source fields could not be confirmed by OCR. Import the SKU column as text to retain leading zeros.

## Reproduce

Use Python 3.10 or later with Pillow and NumPy, Poppler's `pdftoppm`, and Tesseract with English language data. The commands assume both executables are on PATH. Alternatively, pass local executable paths using `--poppler` and `--tesseract`. Supply fresh output paths.

```sh
python -B extract.py --pdf fixtures/heldout-invoices.pdf --scratch ../invoice-raster --output ../invoice-pages.json
python -B score.py --extracted ../invoice-pages.json --answer fixtures/answer-key.json --output ../invoice-score
python -B export.py --extracted ../invoice-pages.json --output ../invoice-csv
python -B -m unittest -v test_lab
```

The unit and PDF integrity tests also use pypdf. Generating the two fixture PDFs again uses ReportLab and the installed Windows Arial font in addition to Pillow and NumPy. The two artwork drivers are [development](fixtures/development.py) and [held-out](fixtures/heldout.py). The saved PDFs already contain the noisy, skewed, and deliberately damaged artwork.

## Validation and scope

The extractor was frozen after testing the two development layouts and before creating the third vendor layout. The held-out replay ran from a directory containing only the frozen extractor and the raster PDF. It produced identical page records. It used Poppler-rendered pixels, Tesseract word positions, document headers and integer-cent checks. The separate answer key was opened by the scorer after extraction. The CSV exporter uses the extraction result directly.

The controls also exchanged two invoice IDs with equal totals and simulated approving a page with unreadable cents. Independent scoring detected both changes. Coverage reflects these original synthetic full-page invoices, shared field labels and printed Latin-script text. Handwriting, multilingual invoices, other scan conditions, native Excel import and live accounts-payable use fall outside the tested scope.