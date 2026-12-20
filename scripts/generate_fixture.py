"""Generate tests/fixtures/sample_invoice.pdf — a realistic 2-page invoice.

Run from the repo root (inside or outside the devcontainer):
  python3 scripts/generate_fixture.py

Requires fpdf2: pip install fpdf2
"""

from __future__ import annotations

import os
from pathlib import Path

from fpdf import FPDF

# Project root = parents[1] of this file: scripts/generate_fixture.py -> root
_PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT = _PROJECT_ROOT / "tests" / "fixtures" / "sample_invoice.pdf"


class InvoicePDF(FPDF):
    def header(self):
        self.set_font("helvetica", "B", 20)
        self.cell(0, 10, "INVOICE", align="C", new_x="LMARGIN", new_y="NEXT")
        self.ln(5)

    def footer(self):
        self.set_y(-15)
        self.set_font("helvetica", "I", 8)
        self.cell(0, 10, f"Page {self.page_no()}", align="C")


def main() -> None:
    pdf = InvoicePDF()
    pdf.set_auto_page_break(auto=True, margin=20)

    # ===== Page 1: Header + vendor + line items =====
    pdf.add_page()
    pdf.set_font("helvetica", "", 12)

    pdf.set_font("helvetica", "B", 14)
    pdf.cell(0, 8, "Invoice Number: INV-2024-001", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("helvetica", "", 12)
    pdf.cell(0, 8, "Invoice Date: 2024-03-15", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 8, "Due Date: 2024-04-15", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 8, "Payment Terms: Net 30", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(10)

    pdf.set_font("helvetica", "B", 14)
    pdf.cell(0, 8, "From:", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("helvetica", "", 12)
    pdf.cell(0, 7, "Acme Industrial Supplies Ltd.", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, "123 Factory Road", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, "Detroit, MI 48201", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, "Phone: (313) 555-0142", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, "Email: billing@acme-industrial.example.com", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(10)

    pdf.set_font("helvetica", "B", 14)
    pdf.cell(0, 8, "Bill To:", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("helvetica", "", 12)
    pdf.cell(0, 7, "Midwest Manufacturing Co.", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, "456 Production Avenue", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, "Cleveland, OH 44113", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(10)

    pdf.set_font("helvetica", "B", 14)
    pdf.cell(0, 8, "Line Items", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    pdf.set_font("helvetica", "B", 11)
    pdf.set_fill_color(220, 220, 220)
    pdf.cell(70, 8, "Description", border=1, fill=True)
    pdf.cell(25, 8, "Qty", border=1, fill=True, align="C")
    pdf.cell(35, 8, "Unit Price", border=1, fill=True, align="R")
    pdf.cell(35, 8, "Amount", border=1, fill=True, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("helvetica", "", 11)
    items = [
        ("Hydraulic Pump Assembly", "2", "$450.00", "$900.00"),
        ("Stainless Steel Valves (pack of 10)", "5", "$120.00", "$600.00"),
        ("Industrial Grade Lubricant (5gal)", "3", "$85.00", "$255.00"),
        ("Safety Inspection Service", "1", "$350.00", "$350.00"),
    ]
    for desc, qty, unit, amt in items:
        pdf.cell(70, 8, desc, border=1)
        pdf.cell(25, 8, qty, border=1, align="C")
        pdf.cell(35, 8, unit, border=1, align="R")
        pdf.cell(35, 8, amt, border=1, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(10)

    # ===== Page 2: Totals + notes =====
    pdf.add_page()
    pdf.set_font("helvetica", "B", 14)
    pdf.cell(0, 8, "Summary", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)

    pdf.set_font("helvetica", "", 12)
    pdf.set_x(100)
    pdf.cell(50, 8, "Subtotal:", align="R")
    pdf.cell(40, 8, "$2,105.00", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(100)
    pdf.cell(50, 8, "Tax (8%):", align="R")
    pdf.cell(40, 8, "$168.40", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(100)
    pdf.cell(50, 8, "Shipping:", align="R")
    pdf.cell(40, 8, "$45.00", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    pdf.set_font("helvetica", "B", 14)
    pdf.set_x(100)
    pdf.cell(50, 10, "TOTAL AMOUNT DUE:", align="R")
    pdf.cell(40, 10, "$2,318.40", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(15)

    pdf.set_font("helvetica", "B", 12)
    pdf.cell(0, 8, "Payment Information", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("helvetica", "", 11)
    pdf.cell(0, 7, "Please remit payment to:", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, "Bank: First National Bank", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, "Account: 9876543210", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, "Routing: 044000024", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 7, "Reference: INV-2024-001", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(10)

    pdf.set_font("helvetica", "B", 12)
    pdf.cell(0, 8, "Notes", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("helvetica", "", 11)
    pdf.multi_cell(
        0,
        7,
        (
            "Thank you for your business. This invoice covers industrial supplies "
            "and services delivered to Midwest Manufacturing Co. during Q1 2024. "
            "Please include the invoice number INV-2024-001 with your payment. "
            "A late fee of 1.5% per month applies to balances over 30 days past due."
        ),
    )

    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    pdf.output(str(OUTPUT))
    print(f"Wrote {OUTPUT} ({os.path.getsize(OUTPUT)} bytes, {pdf.page_no()} pages)")


if __name__ == "__main__":
    main()
