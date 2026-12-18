"""Raster artwork helpers for fictional, image-only invoice PDFs."""

from io import BytesIO
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

W, H = 1600, 2100
INK, MUTED = "#14283a", "#395367"
BACKGROUND = "#ffffff"


def fonts(size, bold=False):
    # Font files from the local OS are rendered to pixels. The PDFs contain no embedded font data.
    root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    return ImageFont.truetype(str(root / ("arialbd.ttf" if bold else "arial.ttf")), size)


class Page:
    def __init__(self):
        self.image = Image.new("RGB", (W, H), BACKGROUND)
        self.draw = ImageDraw.Draw(self.image)

    def rect(self, box, color, outline=None):
        self.draw.rectangle(box, fill=color, outline=outline, width=2)

    def write(self, x, y, text, size=40, bold=False, ink=INK):
        self.draw.text((x, y), text, font=fonts(size, bold), fill=ink, anchor="lt")

    def rule(self, left, right, y, ink="#bfd1dc"):
        self.draw.line((left, y, right, y), fill=ink, width=3)

    def details(self, x, y, vendor, invoice, date):
        self.write(x, y, f"VENDOR: {vendor}")
        self.write(x, y + 62, f"INVOICE ID: {invoice}")
        self.write(x, y + 124, f"INVOICE DATE: {date}")

    def table(self, x, y, widths, order, rows):
        self.rect((x - 16, y - 13, x + sum(widths) - 20, y + 60), "#e7eef4")
        positions = dict(zip(order, (x + sum(widths[:i]) for i in range(4)), strict=True))
        for label in order:
            self.write(positions[label], y, label, 38, True)
        for index, (sku, quantity, price, amount, description) in enumerate(rows):
            at = y + 111 + index * 135
            values = {"SKU": sku, "QTY": str(quantity), "PRICE": price, "AMOUNT": amount}
            for label, value in values.items():
                self.write(positions[label], at, value)
            self.write(positions["SKU"], at + 47, description, 25, False, MUTED)
            self.rule(x - 16, x + sum(widths) - 20, at + 89)

    def totals(self, x, y, totals):
        for offset, (label, value) in enumerate(zip(("SUBTOTAL", "FREIGHT", "CREDIT", "TOTAL"), totals, strict=True)):
            self.write(x, y + offset * 58, f"{label}: {value}", 43 if label == "TOTAL" else 40, label == "TOTAL")

    def finished(self, angle=0, noise=0, seed=1):
        picture = self.image.rotate(angle, fillcolor="white", resample=Image.Resampling.BICUBIC)
        if noise:
            rng = np.random.default_rng(seed)
            pixels = np.asarray(picture, dtype=np.int16)
            grain = rng.normal(0, noise, size=(H, W, 1)).astype(np.int16)
            pixels = np.clip(pixels + grain, 0, 255).astype(np.uint8)
            picture = Image.fromarray(pixels)
        return picture


def save_pdf(output, images, title):
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    with output.open("xb") as handle:
        canvas = Canvas(handle, pagesize=(612, 792), invariant=1, pageCompression=1)
        canvas.setTitle(title)
        canvas.setAuthor("Fictional invoice fixtures")
        for picture in images:
            raster = BytesIO()
            picture.save(raster, format="JPEG", quality=90, subsampling=0, optimize=True)
            canvas.drawImage(ImageReader(raster), 0, 0, width=612, height=792)
            canvas.showPage()
        canvas.save()