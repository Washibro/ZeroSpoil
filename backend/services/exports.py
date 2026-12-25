import io
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Tuple

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from backend.models import ActionProposal, Product, Supermarket

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
LOGO_CANDIDATES = [
    ROOT_DIR / "frontend" / "public" / "zerospoil-logo.png",
    ROOT_DIR / "assets" / "zerospoil_logo.png",
    ROOT_DIR / "assets" / "zerospoil_logo.jpg",
]


def _fetch_manifest_rows(db: Session) -> List[Tuple[ActionProposal, Supermarket, Product]]:
    return (
        db.query(ActionProposal, Supermarket, Product)
        .join(Supermarket, ActionProposal.supermarket_id == Supermarket.id)
        .join(Product, ActionProposal.product_id == Product.id)
        .order_by(ActionProposal.id.asc())
        .all()
    )


def generate_dispatch_excel(db: Session) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Dhaka Dispatch Manifest"

    ws.merge_cells("A1:K1")
    ws["A1"] = "ZeroSpoil v2.1 B2B Cold-Chain Dispatch Manifest — Dhaka Hub"
    ws["A1"].font = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
    ws["A1"].fill = PatternFill(start_color="14532D", end_color="14532D", fill_type="solid")
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 26

    headers = [
        "Proposal ID",
        "Action",
        "Supermarket",
        "Route Corridor",
        "Product SKU",
        "Qty (kg)",
        "Markdown (%)",
        "Net Gain (BDT)",
        "Truck / Partner",
        "Status",
        "Approved By",
    ]
    ws.append(headers)
    header_fill = PatternFill(start_color="E7F6EC", end_color="E7F6EC", fill_type="solid")
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=2, column=col_idx)
        cell.font = Font(bold=True, color="14532D")
        cell.fill = header_fill

    for prop, store, prod in _fetch_manifest_rows(db):
        ws.append(
            [
                prop.proposal_code,
                prop.action_type,
                store.name,
                prop.route_corridor or store.route_corridor,
                prod.name,
                round(prop.recommended_qty_kg, 1),
                prop.discount_pct,
                round(prop.net_profit_bdt or prop.projected_savings_bdt, 0),
                prop.truck_id or "Recovery Van",
                prop.status,
                prop.approved_by_email or "Pending",
            ]
        )

    widths = [16, 12, 24, 28, 28, 12, 14, 15, 16, 14, 24]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.getvalue()


def generate_dispatch_pdf(db: Session, requested_by: str = "Operations Desk") -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
    )
    styles = getSampleStyleSheet()
    story = []

    logo_path = next((p for p in LOGO_CANDIDATES if p.exists()), None)
    if logo_path is not None:
        story.append(RLImage(str(logo_path), width=58 * mm, height=21 * mm, kind="proportional"))
        story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("<b>ZeroSpoil v2.1 — Dhaka Cold-Chain Dispatch Manifest</b>", styles["Title"]))
    story.append(
        Paragraph(
            f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} | Requested by: {requested_by}",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 5 * mm))

    table_data = [["Code", "Store & Corridor", "Product", "Qty (kg)", "Status", "Approver"]]
    rows = _fetch_manifest_rows(db)
    total_qty = 0.0
    total_savings = 0.0
    for prop, store, prod in rows:
        total_qty += prop.recommended_qty_kg
        total_savings += prop.projected_savings_bdt
        table_data.append(
            [
                prop.proposal_code,
                f"{store.name}\n({prop.route_corridor or store.route_corridor})",
                prod.name,
                f"{prop.recommended_qty_kg:.1f}",
                prop.status,
                prop.approved_by_email or "Pending",
            ]
        )

    tbl = Table(table_data, colWidths=[26 * mm, 46 * mm, 42 * mm, 16 * mm, 20 * mm, 32 * mm])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#14532D")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D6D3D1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#FAF8F5"), colors.white]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(tbl)
    story.append(Spacer(1, 6 * mm))
    story.append(
        Paragraph(
            f"<b>Summary:</b> {len(rows)} directives | Volume: {total_qty:.1f} kg | "
            f"Projected Recovery: BDT {total_savings:,.0f} | Governance: M-09 Human Sign-Off.",
            styles["Normal"],
        )
    )

    doc.build(story)
    buf.seek(0)
    return buf.getvalue()
