"""Author the two development layouts. Evaluation artwork uses a separate generator."""

from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from artwork import Page, save_pdf


def fabrication():
    p = Page()
    p.rect((0, 0, 1600, 27), "#203b51")
    p.write(112, 95, "BRIAR RIDGE", 92, True)
    p.write(117, 217, "Fabrication / Invoice", 38)
    p.rule(112, 1472, 297)
    p.details(112, 375, "BRIAR RIDGE FABRICATION", "INV-1750", "2026-02-19")
    p.table(119, 670, (470, 235, 300, 360), ("SKU", "QTY", "PRICE", "AMOUNT"),
            [("00412", 2, "15.40", "30.80", "Mounting plate"),
             ("07821", 5, "9.75", "48.75", "Threaded insert")])
    p.totals(940, 1270, ("79.55", "8.00", "-2.55", "85.00"))
    p.write(112, 1940, "Synthetic invoice for review practice", 28)
    return p.finished()


def supply():
    p = Page()
    p.rect((90, 86, 1504, 331), "#edf3f7")
    p.write(144, 144, "SUMMIT FINCH", 81, True)
    p.write(149, 251, "Wholesale supply", 45)
    p.details(680, 428, "SUMMIT FINCH SUPPLY", "INV-1815", "2026-02-23")
    p.table(143, 735, (480, 320, 217, 292), ("SKU", "PRICE", "QTY", "AMOUNT"),
            [("00087", 6, "6.25", "37.50", "Packing clip"),
             ("10954", 3, "19.50", "58.50", "Bench tray")])
    p.totals(144, 1380, ("96.00", "14.20", "-6.20", "104.00"))
    p.write(144, 1920, "Synthetic invoice for review practice", 28)
    return p.finished(angle=1.6, noise=8, seed=18)


if __name__ == "__main__":
    save_pdf(Path(sys.argv[1]), [fabrication(), supply()], "Development invoice scans")