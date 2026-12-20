"""Render a one-page sourced decision memo from the verified offline calculations."""
import argparse
import json
from pathlib import Path

from reportlab.lib.colors import HexColor, white
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph


NAVY = HexColor("#102D48")
BLUE = HexColor("#2466A3")
TEAL = HexColor("#007D74")
DARK = HexColor("#183148")
MUTED = HexColor("#4B6275")
GRAY = HexColor("#D6E4F1")
PAPER = HexColor("#F2F6FB")
TINT = HexColor("#E7F3F0")


def money(number):
    return f"${number:,.2f}"


def label(pdf, content, x, y, size, color=DARK, font="Helvetica"):
    pdf.setFont(font, size)
    pdf.setFillColor(color)
    pdf.drawString(x, y, content)


def text(pdf, content, x, top, width, font=10.5, leading=14.5):
    para = Paragraph(content, ParagraphStyle("clean", fontName="Helvetica",
                     fontSize=font, leading=leading, textColor=DARK))
    _, height = para.wrap(width, 400)
    para.drawOn(pdf, x, top - height)
    return top - height


def panel(pdf, x, y, w, h, color=white):
    pdf.setFillColor(color)
    pdf.roundRect(x, y, w, h, 11, stroke=0, fill=1)


def link(pdf, title, x, y, url):
    label(pdf, title, x, y, 8.4, BLUE, "Helvetica-Bold")
    width = pdf.stringWidth(title, "Helvetica-Bold", 8.4)
    pdf.setStrokeColor(BLUE)
    pdf.setLineWidth(.35)
    pdf.line(x, y - 1.7, x + width, y - 1.7)
    pdf.linkURL(url, (x, y - 2.4, x + width, y + 9), relative=0, thickness=0)
    return x + width + 15


def render(data, path):
    pdf = canvas.Canvas(str(path), pagesize=(900,552), invariant=1)
    pdf.setTitle("Boston-area domestic airfare audit")
    pdf.setAuthor("Market fare research sample")
    pdf.setSubject("Historical Q1 market fares with USDOT and BTS source controls")
    rows = {r["market_id"]: r for r in data["markets"]}
    focus = rows[data["priority_market_id"]]
    a, b = [focus["periods"][year] for year in ("2024","2025")]

    pdf.setFillColor(PAPER)
    pdf.rect(0, 0, 900, 552, fill=1, stroke=0)
    panel(pdf, 33, 424, 834, 99, NAVY)
    label(pdf, "HISTORICAL U.S. AIRFARES", 53, 500, 9.5, HexColor("#B9D7EE"), "Helvetica-Bold")
    label(pdf, "Start the fare monitor with Boston-Atlanta", 53, 470, 31, white, "Times-Roman")
    label(pdf, "U.S. DOT city markets from 500 to 999 nonstop miles. Q1 2024 compared with Q1 2025.",
          54, 449, 11.4, HexColor("#DBEAF7"))

    for x, stat, annotation, fill in (
        (33, str(data["pair_count"]), "City markets compared", white),
        (314, str(data["hold_count"]), "Unpaired markets held", white),
        (595, str(data["pdf_fields"]), "Fields matched to reports", TINT),
    ):
        panel(pdf, x, 371, 272, 43, fill)
        label(pdf, stat, x+13, 382, 22.5, NAVY, "Helvetica-Bold")
        label(pdf, annotation, x+55, 388, 10, MUTED)

    panel(pdf, 33, 170, 477, 189)
    label(pdf, "Boston-Atlanta carrier averages", 50, 333, 19.5, NAVY, "Times-Roman")
    label(pdf, "USD each way", 51, 316, 9, MUTED)
    label(pdf, "Largest share", 304, 316, 9, BLUE, "Helvetica-Bold")
    label(pdf, "Lowest avg fare", 389, 316, 9, TEAL, "Helvetica-Bold")
    for year, rec, y in (("Q1 2024", a, 288),("Q1 2025", b, 233)):
        label(pdf, year, 50, y - 9, 10, DARK, "Helvetica-Bold")
        for i, color, code, val in (
            (0, BLUE, rec["lg"], rec["lg_fare"]), (1, TEAL, rec["low"], rec["low_fare"]),
        ):
            yy = y - 17*i
            length = val * 0.675
            pdf.setFillColor(color)
            pdf.roundRect(109, yy, length, 11, 2, fill=1, stroke=0)
            label(pdf, code + "  " + money(val), 115+length, yy+2, 9.4, DARK, "Helvetica-Bold")
        label(pdf, "Gap " + money(rec["gap"]), 399, y - 9, 9.5, NAVY, "Helvetica-Bold")
    label(pdf, "Eligible low-fare carrier changed from Spirit (NK) to JetBlue (B6).",
          50, 186, 9.4, MUTED)

    panel(pdf, 524, 170, 343, 189)
    label(pdf, "Four markets cross-checked", 539, 333, 16.7, NAVY, "Times-Roman")
    label(pdf, "Market average, each-way USD", 540, 316, 9, MUTED)
    label(pdf, "Destination", 540, 293, 8.7, MUTED, "Helvetica-Bold")
    label(pdf, "2024 Q1", 676, 293, 8.7, MUTED, "Helvetica-Bold")
    label(pdf, "2025 Q1", 737, 293, 8.7, MUTED, "Helvetica-Bold")
    label(pdf, "Change", 800, 293, 8.7, MUTED, "Helvetica-Bold")
    for i, key in enumerate(("30397","30977","31295","34492")):
        row = rows[key]
        y = 272 - i * 20
        pdf.setStrokeColor(GRAY)
        pdf.line(539, y + 12, 851, y + 12)
        label(pdf, row["place"], 540, y, 10, DARK, "Helvetica-Bold" if i == 0 else "Helvetica")
        label(pdf, money(row["periods"]["2024"]["average"]), 675, y, 9.6)
        label(pdf, money(row["periods"]["2025"]["average"]), 736, y, 9.6)
        label(pdf, "{:+.1%}".format(row["metrics"]["change_ratio"]), 800, y, 9.6, TEAL if i == 0 else DARK)
    label(pdf, "Across all 13 paired markets, the median change was " + "{:+.1%}.".format(data["median_market_change"]),
          540, 187, 8.8, MUTED)

    panel(pdf, 33, 73, 834, 86, TINT)
    label(pdf, "Pilot scope", 50, 138, 13.2, NAVY, "Helvetica-Bold")
    text(pdf, (
        f"Boston-Atlanta alone met the screen of <b>1,000 trips/day</b> and a "
        f"<b>USD 50 carrier gap</b> in both quarters. Start with BOS-ATL for a weekly matched sample. "
        "Hold cabin, stop count, time window and required fees constant."
    ), 50, 129, 410)
    label(pdf, "Comparability", 488, 138, 13.2, NAVY, "Helvetica-Bold")
    text(pdf, (
        "DOT airport rows show BOS, MHT and PVD in the wider Boston market. "
        "Fares mix product types and exclude extras such as baggage. "
        "The lowest-fare carrier generally needs a 10% share, with a DOT exception."
    ), 488, 129, 358)

    label(pdf, "Sources checked Dec 20, 2026", 37, 52, 9.0, NAVY, "Helvetica-Bold")
    x = 205
    for name, url in (
        ("DOT city-pair data", data["provenance"]["metadata"]["table_1"]),
        ("DOT airport-pair data", data["provenance"]["metadata"]["table_1a"]),
        ("BTS identifiers", data["provenance"]["metadata"]["bts_lookups"]),
        ("DOT Q1 2024 PDF", data["provenance"]["pdf_spot_check_urls"]["2024"]),
        ("DOT Q1 2025 PDF", data["provenance"]["pdf_spot_check_urls"]["2025"]),
        ("Fare definitions", data["provenance"]["metadata"]["method"]),
    ):
        x = link(pdf, name, x, 52, url)
    label(pdf, "Two market comparisons stayed on hold: Milwaukee lacks Q1 2025 and Louisville lacks Q1 2024 in the scoped view.",
          37, 34, 8.5, MUTED)
    label(pdf, "Historical city-market averages. No live fare quotes.", 37, 19, 8.5, MUTED)
    pdf.showPage()
    pdf.save()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit", type=Path)
    parser.add_argument("pdf", type=Path)
    args = parser.parse_args()
    render(json.loads(args.audit.read_bytes()), args.pdf)


if __name__ == "__main__":
    main()
