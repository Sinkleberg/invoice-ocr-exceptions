"""Post-freeze evaluation artwork for a third, previously unseen document family."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from artwork import Page, fonts, save_pdf

# Artwork data describes what is printed. The separate answer key is never imported here.
DOCUMENTS = [
    ("INV-2041", "2026-03-01", [("00104", 2, "18.40", "36.80", "Feeder bracket"),
      ("00802", 3, "21.75", "65.25", "Bearing sleeve")], ("102.05", "9.50", "-1.55", "110.00"), 0, 0, None),
    ("INV-2042", "2026-03-02", [("00024", 4, "7.25", "29.00", "Guide pin"),
      ("08230", 1, "14.60", "14.60", "Gasket kit")], ("43.60", "6.40", "-2.00", "48.00"), 1.65, 9, None),
    ("INV-2043", "2026-03-03", [("04290", 3, "8.35", "25.05", "Union seal"),
      ("00337", 2, "14.15", "28.30", "Return adapter")], ("53.35", "0.00", "-63.35", "-10.00"), -.75, 6, None),
    ("INV-2044", "2026-03-04", [("00050", 7, "5.80", "40.60", "Pivot shim"),
      ("48120", 2, "22.30", "44.60", "Coupler plate")], ("85.20", "13.80", "0.00", "99.00"), -1.85, 10, None),
    ("INV-2045", "2026-03-05", [("80044", 12, "3.15", "37.80", "Sleeve insert"),
      ("00570", 2, "12.05", "24.10", "Locking bracket")], ("61.90", "8.10", "-5.00", "65.00"), .5, 6, None),
    ("INV-2046", "2026-03-06", [("61005", 4, "6.80", "27.20", "Stop collar"),
      ("00016", 3, "9.45", "28.35", "Guard washer")], ("55.55", "14.45", "0.00", "70.00"), 2.15, 8, None),
    ("INV-2047", "2026-03-07", [("00621", 2, "12.80", "25.60", "Strap clamp"),
      ("90803", 6, "10.30", "61.80", "Seal housing")], ("87.40", "5.60", "-3.00", "90.00"), -1.0, 8, None),
    ("INV-2048", "2026-03-08", [("09350", 3, "14.60", "43.80", "Rivet block"),
      ("00115", 5, "8.80", "44.00", "Assembly bolt")], ("87.80", "6.20", "-4.00", "90.00"), .65, 7, None),
    ("INV-2049", "2026-03-09", [("90021", 2, "16.25", "32.50", "Bearings"),
      ("04109", 3, "14.50", "43.50", "Pin assembly")], ("76.00", "9.00", "0.00", "86.00"), 0, 0, None),
    ("INV-2050", "2026-03-10", [("00193", 5, "8.20", "41.00", "Locking nuts"),
      ("21022", 4, "12.25", "49.00", "Adjuster kit")], ("90.00", "7.50", "-1.50", "96.00"), -.65, 6, "abraded"),
    ("INV-2051", "2026-03-11", [("02182", 2, "15.40", "31.80", "Tension link"),
      ("60062", 3, "11.10", "33.30", "Outer spacer")], ("65.10", "3.90", "-1.00", "68.00"), 0, 0, None),
    ("INV-2052", "2026-03-12", [("71700", 1, "44.00", "44.00", "Support collar"),
      ("90980", 2, "11.00", "22.00", "Axle cap")], ("66.00", "4.00", "0.00", "70.00"), 0, 0, "partial"),
]


def scan(number, case):
    invoice, date, lines, totals, angle, noise, damage = case
    p = Page()
    p.rect((89, 86, 1510, 237), "#193f51")
    p.write(126, 116, "KESTREL  /  MERIDIAN", 71, True, "#ffffff")
    p.write(126, 265, "WAREHOUSE DISPATCH INVOICE", 36, True, "#2c5669")
    p.rule(100, 1500, 340)
    p.rect((102, 521, 630, 836), "#eef4f7", "#d0e0e7")
    p.totals(138, 550, totals)
    p.details(733, 380 if number % 2 else 413, "KESTREL MERIDIAN WORKS", invoice, date)
    p.write(733, 750, "DISPATCH RECORD", 32, True)
    p.rule(102, 1505, 972)
    p.write(125, 1002, "ITEMS SHIPPED", 36, True)
    p.table(127, 1118, (320, 458, 170, 435), ("AMOUNT", "SKU", "QTY", "PRICE"), lines)
    p.write(130, 1603, "END ITEMS", 26, True)
    p.rule(102, 1504, 1836)
    p.write(128, 1904, "Fictional vendor scan for invoice reconciliation", 28)
    if damage == "abraded":
        end = 138 + round(p.draw.textlength("TOTAL: 96.", font=fonts(43, True)))
        p.rect((end + 1, 717, end + 62, 783), "#dbe6eb")
    if damage == "partial":
        p.rect((0, 1073, 1600, 2099), "#edeff0")
        p.write(132, 1578, "LOWER PORTION OF PAGE NOT CAPTURED", 35, True, "#4a5563")
    return p.finished(angle=angle, noise=noise, seed=250 + number)


if __name__ == "__main__":
    save_pdf(Path(sys.argv[1]), (scan(index, case) for index, case in enumerate(DOCUMENTS, 1)),
             "Held-out fictional invoice scans")