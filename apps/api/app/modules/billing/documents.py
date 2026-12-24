"""Receipt PDFs (PAY-4) and the payments spreadsheet (PAY-9). Built in the worker or on
request; never stored in the database."""

import io
from datetime import date
from decimal import Decimal
from typing import Any

from fpdf import FPDF
from openpyxl import Workbook

from app.core.money import format_rupees


def _rupees(paise: int) -> str:
    # The PDF's built-in fonts have no rupee sign, so receipts write "Rs.".
    return format_rupees(paise).replace("₹", "Rs. ")


def receipt_pdf(
    *,
    number: str,
    is_tax_invoice: bool,
    issued_on: date,
    seller: dict[str, Any],
    buyer: dict[str, Any],
    lines: list[dict[str, Any]],
    total_paise: int,
    method: str,
    reference: str | None,
) -> bytes:
    pdf = FPDF(format=(148, 210))  # A5 in millimetres
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 9, seller["name"], new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    for detail in (seller.get("address"), seller.get("contact_number")):
        if detail:
            pdf.cell(0, 5, str(detail), new_x="LMARGIN", new_y="NEXT")
    if is_tax_invoice:
        pdf.cell(0, 5, f"GSTIN: {seller['gst_number']}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 7, "Tax invoice" if is_tax_invoice else "Receipt", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, f"Number: {number}    Date: {issued_on.strftime('%d %b %Y')}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, f"Received from: {buyer['name']} ({buyer['mobile']})", new_x="LMARGIN", new_y="NEXT")
    paid_by = method.replace("_", " ").upper() if method == "upi" else method.replace("_", " ").capitalize()
    pdf.cell(
        0,
        6,
        f"Paid by: {paid_by}" + (f"    Reference: {reference}" if reference else ""),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(3)
    width = pdf.w - pdf.l_margin - pdf.r_margin
    for line in lines:
        pdf.cell(width * 0.7, 7, str(line["label"]), border="B")
        pdf.cell(
            width * 0.3, 7, _rupees(int(line["amount_paise"])), border="B", align="R", new_x="LMARGIN", new_y="NEXT"
        )
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(width * 0.7, 8, "Total")
    pdf.cell(width * 0.3, 8, _rupees(total_paise), align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)
    pdf.set_font("Helvetica", "", 8)
    pdf.multi_cell(0, 4, "This receipt was generated electronically and needs no signature.")
    return bytes(pdf.output())


PAYMENT_COLUMNS = (
    "Date",
    "Receipt",
    "Member",
    "Method",
    "Reference",
    "Amount (Rs.)",
    "Refunded (Rs.)",
    "Status",
    "Recorded by",
    "Flag",
)


def payments_workbook(items: list[dict[str, Any]], *, gym_name: str, from_on: date, to_on: date) -> bytes:
    book = Workbook()
    sheet = book.active
    assert sheet is not None
    sheet.title = "Payments"
    sheet.append([f"{gym_name}: payments {from_on.isoformat()} to {to_on.isoformat()}"])
    sheet.append(list(PAYMENT_COLUMNS))
    for item in items:
        sheet.append(
            [
                item["paid_on"],
                item["receipt_number"],
                item["member_name"],
                item["method"],
                item["reference"],
                # Paise to rupees only for the accountant's sheet; exact because the divisor is 100.
                Decimal(item["amount_paise"]) / 100,
                Decimal(item["refunded_paise"]) / 100,
                item["status"],
                item["recorded_by_name"],
                item["flag_reason"],
            ]
        )
    # Names, references and reasons are typed by people: openpyxl would turn one starting
    # with "=" into a live formula when the owner opens the sheet, so every cell stays text.
    for row in sheet.iter_rows():
        for cell in row:
            if cell.data_type == "f":
                cell.data_type = "s"
    for column, width in zip("ABCDEFGHIJ", (12, 12, 24, 10, 18, 14, 14, 11, 18, 16), strict=True):
        sheet.column_dimensions[column].width = width
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()
