"""Deterministic fictional receipt fixtures and transcription-only scoring."""
import argparse
import json
import re
import struct
import zlib
from collections import Counter
from decimal import Decimal
from pathlib import Path

TRUTH = (
    ("ITEM A", Decimal("2"), Decimal("10.00"), Decimal("20.00")),
    ("ITEM B", Decimal("3"), Decimal("7.50"), Decimal("22.50")),
)
TOTAL = Decimal("42.50")
ITEMISED_TRUTH = (
    ("ITEM A", Decimal("2"), Decimal("1234.50"), Decimal("2469.00")),
    ("ITEM B", Decimal("0.125"), Decimal("800.00"), Decimal("100.00")),
    ("ITEM C", Decimal("2"), Decimal("45.00"), Decimal("90.00")),
    ("ITEM C", Decimal("2"), Decimal("45.00"), Decimal("90.00")),
)
ITEMISED_ADJUSTMENTS = {"tax": Decimal("10.00"), "discount": Decimal("2.00"), "rounding": Decimal("-0.01")}
ITEMISED_TOTAL = (
    sum(row[3] for row in ITEMISED_TRUTH)
    + ITEMISED_ADJUSTMENTS["tax"] - ITEMISED_ADJUSTMENTS["discount"] + ITEMISED_ADJUSTMENTS["rounding"]
)
LAYOUTS = ("basic", "itemised")
WIDTH, HEIGHT, SCALE = 900, 300, 5
# Each base-32 digit encodes one row of a five-column bitmap glyph.
FONT = {
    " ": "0000000", ".": "000000C", ",": "0000448", "-": "000E000", "0": "EHHHHHE", "1": "4C4444E",
    "2": "EH1248V", "3": "EH161HE", "4": "26AIV22", "5": "VGGU11U",
    "6": "68GUHHE", "7": "V124888", "8": "EHHEHHE", "9": "EHHF12C",
    "A": "EHHVHHH", "B": "UHHUHHU", "C": "FGGGGGF", "D": "UHHHHHU", "E": "VGGUGGV", "F": "VGGUGGG",
    "H": "HHHVHHH", "I": "E44444E", "L": "GGGGGGV", "M": "HRLLHHH",
    "N": "HPPLJHH", "O": "EHHHHHE", "P": "UHHUGGG", "R": "UHHUKIH",
    "S": "FGGE11U", "T": "V444444", "U": "HHHHHHE", "X": "HHA4AHH", "Y": "HHA4444",
}
VARIANTS = ("plain", "faded", "skewed", "blurred")
NUMBER = r"\d+(?:\.\d{1,3})?"
ROW = re.compile(rf"^(.+?)\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})$")
PRINTED_TOTAL = re.compile(rf"^(?:TOTAL|GRAND TOTAL|NET PAYABLE)\s*:?\s*({NUMBER})$")


MONEY = r"(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,2}(?:,[0-9]{2})+,[0-9]{3})(?:\.[0-9]{1,2})?"
ITEMISED_ROW = re.compile(rf"^(.+?)\s+({NUMBER})\s+({MONEY})\s+({MONEY})$")
ITEMISED_PRINTED_TOTAL = re.compile(rf"^(?:TOTAL|GRAND TOTAL|NET PAYABLE)\s*:?\s*({MONEY})$")


def _truth(layout):
    if layout == "basic":
        return TRUTH, TOTAL
    if layout == "itemised":
        return ITEMISED_TRUTH, ITEMISED_TOTAL
    raise ValueError(f"Unknown synthetic layout: {layout}")


def _png(pixels):
    def chunk(kind, payload):
        return (
            struct.pack(">I", len(payload)) + kind + payload
            + struct.pack(">I", zlib.crc32(kind + payload))
        )

    scanlines = b"".join(b"\0" + row for row in pixels)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", len(pixels[0]), len(pixels), 8, 0, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(scanlines))
        + chunk(b"IEND", b"")
    )


def _render(variant, layout):
    paper, ink = (247, 168) if variant == "faded" else (255, 20)
    if layout == "itemised":
        width, height, scale, line_gap = 960, 700, 4, 52
        line_text = (
            "SYNTHETIC ITEMISED BILL",
            *(f"{name}   {qty}   {rate:,.2f}   {amount:,.2f}" for name, qty, rate, amount in ITEMISED_TRUTH),
            f"TOTAL TAX   {ITEMISED_ADJUSTMENTS['tax']:.2f}",
            f"TOTAL DISCOUNT   {ITEMISED_ADJUSTMENTS['discount']:.2f}",
            f"ROUND OFF   {ITEMISED_ADJUSTMENTS['rounding']:.2f}",
            f"NET PAYABLE   {ITEMISED_TOTAL:,.2f}",
        )
    else:
        width, height, scale, line_gap = WIDTH, HEIGHT, SCALE, 56
        line_text = (
            "SYNTHETIC RECEIPT",
            *(f"{name}   {qty}   {rate:.2f}   {amount:.2f}" for name, qty, rate, amount in TRUTH),
            f"TOTAL   {TOTAL:.2f}",
        )
    pixels = [bytearray([paper]) * width for _ in range(height)]
    for line, label in enumerate(line_text):
        for col, character in enumerate(label):
            for gy, mask in enumerate(FONT[character]):
                for gx in range(5):
                    if not int(mask, 32) & (1 << (4 - gx)):
                        continue
                    for dy in range(scale):
                        for dx in range(scale):
                            x = 30 + (col * 6 + gx) * scale + dx
                            y = 24 + line * line_gap + gy * scale + dy
                            if variant == "skewed":
                                y += (x - 30) // 12  # About 4.8 degrees of scan skew.
                            pixels[y][x] = ink
    # Mild smoothing on all variants removes jagged bitmap edges. The blur
    # variant repeats the same separable [1, 2, 1] filter more heavily.
    for _ in range(5 if variant == "blurred" else 2):
        horizontal = [
            bytearray([row[0]]) + bytearray(
                (a + 2 * b + c + 2) // 4 for a, b, c in zip(row[:-2], row[1:-1], row[2:], strict=True)
            ) + bytearray([row[-1]])
            for row in pixels
        ]
        pixels = [horizontal[0], *(
            bytearray((a + 2 * b + c + 2) // 4 for a, b, c in zip(above, row, below, strict=True))
            for above, row, below in zip(horizontal[:-2], horizontal[1:-1], horizontal[2:], strict=True)
        ), horizontal[-1]]
    return _png(pixels)


def generate(out_dir, layout="basic"):
    truth, total = _truth(layout)
    out_dir.mkdir(parents=True, exist_ok=True)
    files = []
    for variant in VARIANTS:
        path = out_dir / f"{variant}.png"
        path.write_bytes(_render(variant, layout))
        files.append(path)
    metadata = {
        "synthetic": True, "layout": layout, "columns": ["description", "quantity", "unit_price", "amount"],
        "rows": [[str(field) for field in row] for row in truth],
        "printed_total": str(total),
    }
    if layout == "itemised":
        metadata["printed_adjustments"] = {key: str(value) for key, value in ITEMISED_ADJUSTMENTS.items()}
    (out_dir / "ground-truth.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return files


def score(text, layout="basic"):
    truth, expected_total = _truth(layout)
    total_pattern, row_pattern = PRINTED_TOTAL, ROW
    if layout == "itemised":
        total_pattern, row_pattern = ITEMISED_PRINTED_TOTAL, ITEMISED_ROW
    parsed_rows = Counter()
    parsed_totals = []
    for raw in text.splitlines():
        line = " ".join(raw.upper().split())
        if total := total_pattern.fullmatch(line):
            parsed_totals.append(Decimal(total[1].replace(",", "")))
        elif row := row_pattern.fullmatch(line):
            parsed_rows[(row[1], *(Decimal(field.replace(",", "")) for field in row.groups()[1:]))] += 1
    exact = (Counter(truth) & parsed_rows).total()
    count = parsed_rows.total()
    return {
        "exact_rows": exact,
        "expected_rows": len(truth),
        "candidate_rows": count,
        "row_precision": exact / count if count else None,
        "row_recall": exact / len(truth),
        "total_candidates": len(parsed_totals),
        "total_correct": parsed_totals == [expected_total],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    create = actions.add_parser("generate")
    create.add_argument("directory", type=Path)
    create.add_argument("--layout", choices=LAYOUTS, default="basic")
    inspect = actions.add_parser("score")
    inspect.add_argument("transcript", type=Path)
    inspect.add_argument("--layout", choices=LAYOUTS, default="basic")
    args = parser.parse_args()
    if args.action == "generate":
        for path in generate(args.directory, args.layout):
            print(path)
    else:
        print(json.dumps(score(args.transcript.read_text(encoding="utf-8"), args.layout), indent=2))


if __name__ == "__main__":
    main()
