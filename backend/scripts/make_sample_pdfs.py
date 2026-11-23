"""Generate mock vendor quotation PDFs for testing AI extraction.

Real vendors send quotations in very different layouts, so each sample uses a
different style: a formal table, a prose letter, a compact quote slip and a
quote from a vendor that is not in our database yet.

Usage, from the backend folder:
    python -m scripts.make_sample_pdfs
"""

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT_DIR = Path(__file__).resolve().parents[2] / "data" / "sample_pdfs"
styles = getSampleStyleSheet()
H, N, S = styles["Heading1"], styles["Normal"], styles["Heading3"]


def table(rows, widths):
    t = Table(rows, colWidths=widths)
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef7")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
    ]))
    return t


def build(name, story):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SimpleDocTemplate(str(OUT_DIR / name), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                      topMargin=16 * mm, bottomMargin=16 * mm).build(story)
    print("wrote", OUT_DIR / name)


def technova():
    build("technova_quotation.pdf", [
        Paragraph("TechNova Distributors", H),
        Paragraph("No. 14, 2nd Cross, Peenya Industrial Area, Bengaluru 560058<br/>"
                  "sales@technova.example | GSTIN: 29ABCDE1234F1Z5", N),
        Spacer(1, 10),
        Paragraph("QUOTATION", S),
        table([["Quotation No", "TN/Q/2026/0871", "Date", "22-09-2026"],
               ["Customer", "Acme Procurement Pvt Ltd", "Your Ref", "RFQ-2026-017"]], [32 * mm, 55 * mm, 25 * mm, 50 * mm]),
        Spacer(1, 10),
        table([["#", "Description", "Qty", "Unit Price (Rs.)", "Amount (Rs.)"],
               ["1", "Rugged 10-inch Android tablet, IP67", "8", "11,250.00", "90,000.00"],
               ["2", "Vehicle mount kit", "8", "1,125.00", "9,000.00"],
               ["", "", "", "Sub Total", "99,000.00"],
               ["", "", "", "IGST @ 18%", "17,820.00"],
               ["", "", "", "Grand Total", "1,16,820.00"]], [8 * mm, 78 * mm, 14 * mm, 32 * mm, 32 * mm]),
        Spacer(1, 12),
        Paragraph("<b>Terms &amp; Conditions</b>", N),
        Paragraph("1. Payment Terms: Net 30 days from date of invoice.<br/>"
                  "2. Delivery: 2 weeks from receipt of purchase order.<br/>"
                  "3. Validity: This quotation is valid for 30 days.<br/>"
                  "4. Warranty: 1 year manufacturer warranty.", N),
        Spacer(1, 20),
        Paragraph("For TechNova Distributors<br/><br/>Authorised Signatory", N),
    ])


def orion():
    build("orion_offer_letter.pdf", [
        Paragraph("ORION SYSTEMS PVT LTD", H),
        Paragraph("Andheri East, Mumbai 400069 | GSTIN 27ORNSY9012M1Z8", N),
        Spacer(1, 14),
        Paragraph("Ref: ORN-2026-552 &nbsp;&nbsp;&nbsp; dated September 24, 2026", N),
        Spacer(1, 10),
        Paragraph("Dear Sir/Madam,", N),
        Spacer(1, 6),
        Paragraph(
            "Thank you for your enquiry RFQ-2026-017 regarding rugged tablets for your warehouse. We are pleased "
            "to offer eight (8) rugged 10-inch tablets with IP67 rating together with vehicle mounting kits for a "
            "total of INR 1,08,900 inclusive of all taxes and freight.", N),
        Spacer(1, 6),
        Paragraph(
            "Payment may be made within 45 days of invoice. We can deliver the goods in 10 working days from the "
            "date of your order. This offer remains valid for one month from the date above.", N),
        Spacer(1, 6),
        Paragraph("We look forward to your valued order.", N),
        Spacer(1, 18),
        Paragraph("Yours faithfully,<br/>Rahul Menon<br/>Key Accounts, Orion Systems Pvt Ltd<br/>sales@orionsys.example", N),
    ])


def sigma():
    build("sigma_quote_slip.pdf", [
        Paragraph("Sigma Networks", H),
        Paragraph("Delhi | sales@sigmanet.example", N),
        Spacer(1, 8),
        table([["QUOTE #", "SN-7781"], ["Quote date", "2026/09/25"], ["For", "8 x Rugged tablet + mount"],
               ["Amount Payable", "INR 97,350/-"], ["Terms", "50% advance, balance on delivery"],
               ["Lead time", "3 weeks"], ["Valid till", "15 days"]], [45 * mm, 90 * mm]),
        Spacer(1, 10),
        Paragraph("Prices include GST. Subject to stock availability.", N),
    ])


def zenith():
    build("zenith_new_vendor_quote.pdf", [
        Paragraph("Zenith Compute Solutions", H),
        Paragraph("Plot 9, HITEC City, Hyderabad 500081<br/>Email: quotes@zenithcompute.example<br/>"
                  "GSTIN: 36ZENIT4321C1Z7", N),
        Spacer(1, 10),
        Paragraph("PROFORMA QUOTATION", S),
        Paragraph("Quote Number: ZC-QT-0193<br/>Quote Date: 26.09.2026<br/>Reference: RFQ-2026-017", N),
        Spacer(1, 8),
        table([["Item", "Qty", "Rate", "Total"],
               ["Rugged tablet 10\" IP67 with 4G", "8", "12,100", "96,800"],
               ["Vehicle mount kit", "8", "950", "7,600"],
               ["GST 18%", "", "", "18,792"],
               ["TOTAL (Rs.)", "", "", "1,23,192"]], [85 * mm, 15 * mm, 30 * mm, 30 * mm]),
        Spacer(1, 10),
        Paragraph("Payment: NET 60<br/>Delivery: one week<br/>Offer validity: 45 days", N),
    ])


if __name__ == "__main__":
    technova()
    orion()
    sigma()
    zenith()
