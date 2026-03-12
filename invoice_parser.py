"""
Invoice parsing helpers.

This module contains a pluggable parser for extracting invoice data
from an image.  The ``parse_invoice`` function takes the path to an
image file and returns a list of dictionaries, one per line item
found on the invoice.  Each dictionary may contain keys such as
``brand``, ``date_in``, ``model_no``, ``color_code``, ``size``,
``bridge``, ``temple``, ``sunglass``, ``cost``, ``cost_taxed``,
``sold``, ``invoice_no``, ``invoice_date``, and ``note``.  Missing
keys are allowed and will be treated as blank values in the review
screen.

The provided implementation is a basic starting point that uses
``pytesseract`` for OCR.  It attempts to extract text from the
invoice and parse each line into individual fields using simple
heuristics.  Because invoice formats vary widely and OCR can be
noisy, this parser should be considered a stub.  You are encouraged
to refine it to match your invoice layout as you collect more
examples.

Dependencies:
  - Pillow
  - pytesseract

If these packages are not installed or OCR fails, the parser will
gracefully return an empty list.
"""

from __future__ import annotations

import re
from typing import Dict, List

try:
    import pytesseract
    from PIL import Image
except ImportError:
    # If OCR libraries are not installed, provide a no-op fallback
    pytesseract = None  # type: ignore
    Image = None  # type: ignore


def parse_invoice(image_path: str) -> List[Dict[str, str]]:
    """Parse an invoice image and return extracted line items.

    Args:
        image_path: Path to the image file containing the invoice.

    Returns:
        A list of dictionaries, one per line item.  Each dict may
        contain some of the expected keys; missing keys are allowed.

    This function uses simple heuristics to split the OCR'd text into
    lines and then attempts to identify model numbers and other
    attributes.  Because invoice layouts differ, you should adjust
    this logic to suit your supplier's format.  At minimum, this
    implementation will return an empty list if parsing fails.
    """
    if not pytesseract or not Image:
        # OCR libraries are unavailable
        return []
    try:
        img = Image.open(image_path)
    except Exception:
        return []
    # Perform OCR using pytesseract.  You may need to tweak the
    # configuration (e.g. language, psm) to match your invoice.
    try:
        text = pytesseract.image_to_string(img, config="--psm 6")
    except Exception:
        return []
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    items: List[Dict[str, str]] = []
    # Simple heuristic: look for lines that contain a model number
    # pattern and cost.  Model numbers in the sample invoice appear as
    # alphanumeric strings (letters and numbers) separated by spaces.
    # Cost values may contain digits and optional decimal points.
    model_pattern = re.compile(r"[A-Z0-9]{4,}[ -]?[A-Z0-9]{0,}")
    price_pattern = re.compile(r"\d+[.,]\d{2}")
    for line in lines:
        model_match = model_pattern.search(line)
        price_match = price_pattern.search(line)
        if model_match:
            item: Dict[str, str] = {}
            item["model_no"] = model_match.group().replace(" ", "").replace("-", "").strip()
            if price_match:
                # Assume the extracted price is the taxed cost
                item["cost_taxed"] = price_match.group().replace(",", "")
            # Attempt to split the line by spaces and pick out other fields.
            # In the absence of reliable separators, leave them blank.
            item["color_code"] = ""
            item["size"] = ""
            item["bridge"] = ""
            item["temple"] = ""
            item["sunglass"] = ""
            item["cost"] = ""
            item["sold"] = ""
            item["invoice_no"] = ""
            item["invoice_date"] = ""
            item["note"] = ""
            item["date_in"] = ""
            item["brand"] = ""
            items.append(item)
    return items