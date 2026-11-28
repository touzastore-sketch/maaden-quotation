"""Pure-Python ReportLab A4 PDF generator for Maaden Steel Works W.L.L."""

import base64
import io
import os
from datetime import datetime

from number_to_words import amount_to_qr_words


def _format_date(iso_date: str) -> str:
    try:
        dt = datetime.strptime((iso_date or "")[:10], "%Y-%m-%d")
        return dt.strftime("%d/%m/%Y")
    except ValueError:
        return iso_date or ""


def _fmt_money(amount, always_decimals: bool = True) -> str:
    val = float(amount or 0)
    if not always_decimals and abs(val - round(val)) < 1e-6:
        return f"{int(round(val)):,}"
    return f"{val:,.2f}"


def generate_pdf_bytes(quotation: dict, settings: dict, assets_dir: str) -> bytes:
    """Generate a crisp vector A4 quotation PDF directly in Python using ReportLab."""
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas as rl_canvas
    from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    navy = colors.HexColor("#0f3b70")
    navy_header = colors.HexColor("#164478")
    navy_soft = colors.HexColor("#eaf1f8")
    accent_bar = colors.HexColor("#eef2f7")
    border_col = colors.HexColor("#bfd0e2")
    frame_col = colors.HexColor("#cbd5e1")
    text_dark = colors.HexColor("#0f172a")
    text_body = colors.HexColor("#334155")
    text_muted = colors.HexColor("#475569")

    page_w, page_h = A4
    sx = page_w / 722.0
    sy = page_h / 1024.0

    logo_white_path = os.path.join(assets_dir, "maaden_logo_white.png")
    watermark_path = os.path.join(assets_dir, "maaden_watermark.png")

    company_upper = (settings.get("company_name") or "MAADEN STEEL WORKS W.L.L.").upper()
    tel = settings.get("tel") or "44724354"
    fax = settings.get("fax") or "44724354"
    mob = settings.get("signatory_mobile") or "50124500"
    cr_no = settings.get("cr_no") or "138706"
    po_box = settings.get("po_box") or "96224"
    email = (settings.get("email") or "INFO@MAADENSTEEL.COM").upper()
    footer_left = f"TEL : {tel}   FAX : {fax}   MOB : {mob}   C.R : {cr_no}   BOX : {po_box}"
    footer_right = f"EMAIL : {email}"

    def _poly(canv, pts, fill_color):
        canv.setFillColor(fill_color)
        path = canv.beginPath()
        x0, y0 = pts[0]
        path.moveTo(x0 * sx, page_h - y0 * sy)
        for vx, vy in pts[1:]:
            path.lineTo(vx * sx, page_h - vy * sy)
        path.close()
        canv.drawPath(path, stroke=0, fill=1)

    def _draw_letterhead_bg(canv):
        canv.saveState()

        # Subtle outer sheet border
        canv.setStrokeColor(frame_col)
        canv.setLineWidth(0.9)
        canv.rect(4 * sx, 5 * sy, 714 * sx, 1014 * sy, stroke=1, fill=0)

        # Top accent strip & navy header banner
        _poly(canv, [(270, 48), (564, 48), (549, 64), (254, 64)], accent_bar)
        _poly(canv, [(4, 6), (718, 6), (718, 33), (579, 33), (564, 48), (275, 48), (242, 82), (4, 82)], navy_header)

        # Top-left official white Maaden logo
        if os.path.isfile(logo_white_path):
            canv.drawImage(
                logo_white_path,
                20 * sx,
                page_h - 80 * sy,
                width=128 * sx,
                height=73 * sy,
                mask="auto",
                preserveAspectRatio=True,
            )

        # Top-right company title
        canv.setFont("Helvetica-Bold", 15)
        canv.setFillColor(navy_header)
        canv.drawRightString(688 * sx, page_h - 102 * sy, company_upper)

        # Center watermark with soft transparency
        if os.path.isfile(watermark_path):
            canv.saveState()
            canv.setFillAlpha(0.16)
            canv.setStrokeAlpha(0.16)
            canv.drawImage(
                watermark_path,
                96 * sx,
                page_h - 659 * sy,
                width=530 * sx,
                height=319 * sy,
                mask="auto",
                preserveAspectRatio=True,
            )
            canv.restoreState()

        # Bottom accent strip & navy footer banner
        _poly(canv, [(194, 946), (486, 946), (472, 962), (180, 962)], accent_bar)
        _poly(canv, [(4, 985), (160, 985), (175, 968), (476, 968), (507, 932), (718, 932), (718, 1019), (4, 1019)], navy_header)

        # Footer contact text
        canv.setFont("Helvetica-Bold", 8.6)
        canv.setFillColor(colors.white)
        canv.drawString(16 * sx, page_h - 1008 * sy, footer_left)
        canv.setFont("Helvetica-Bold", 11)
        canv.drawRightString(706 * sx, page_h - 1007 * sy, footer_right)

        canv.restoreState()

    class LetterheadDocTemplate(SimpleDocTemplate):
        """Draw the letterhead at the start of every page BEFORE flowables."""

        def handle_pageBegin(self):
            super().handle_pageBegin()
            _draw_letterhead_bg(self.canv)

    class NumberedCanvas(rl_canvas.Canvas):
        """Only overlays 'Page | X of Y' after counting total pages."""

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._saved_page_states = []

        def showPage(self):
            self._saved_page_states.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total_pages = len(self._saved_page_states)
            for state in self._saved_page_states:
                self.__dict__.update(state)
                self.saveState()
                self.setFont("Helvetica-Bold", 8.5)
                self.setFillColor(text_muted)
                self.drawRightString(page_w - 15 * mm, 27.5 * mm, f"Page | {self._pageNumber} of {total_pages}")
                self.restoreState()
                super().showPage()
            super().save()

    buf = io.BytesIO()
    doc = LetterheadDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=34 * mm,
        bottomMargin=31 * mm,
        title=f"{quotation.get('ref_no') or 'Quotation'} - {quotation.get('doc_title') or 'Proposal Offer'}",
    )

    styles = getSampleStyleSheet()
    st_title = ParagraphStyle("MTitle", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=14, textColor=navy, alignment=TA_CENTER, spaceAfter=6)
    st_body = ParagraphStyle("MBody", parent=styles["Normal"], fontName="Helvetica", fontSize=9.2, leading=13, textColor=text_dark)
    st_small = ParagraphStyle("MSmall", parent=styles["Normal"], fontName="Helvetica", fontSize=8.8, leading=12, textColor=text_body)
    st_sec = ParagraphStyle("MSec", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=10, textColor=colors.white)
    st_th = ParagraphStyle("MTH", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8.8, textColor=navy, alignment=TA_CENTER)
    st_th_l = ParagraphStyle("MTHL", parent=st_th, alignment=TA_LEFT)
    st_td_c = ParagraphStyle("MTDC", parent=st_small, alignment=TA_CENTER)
    st_td_r = ParagraphStyle("MTDR", parent=st_small, alignment=TA_RIGHT)

    def p_esc(val: str) -> str:
        s = "" if val is None else str(val)
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")

    story = []
    story.append(Paragraph(f"<u>{p_esc(quotation.get('doc_title') or 'Proposal Offer')}</u>", st_title))

    meta_pairs = [
        ("Date:", _format_date(quotation.get("quote_date", ""))),
        ("REF:", quotation.get("ref_no", "")),
        ("To:", quotation.get("to_company", "")),
    ]
    if (quotation.get("attn_name") or "").strip():
        meta_pairs.append(("Attn:", quotation.get("attn_name", "")))
    meta_pairs.extend([
        ("From:", quotation.get("from_company") or settings.get("company_name") or "Maaden Steel Works W.L.L."),
        ("Project:", quotation.get("project_name", "")),
        ("Location:", quotation.get("location", "")),
        ("Subject:", quotation.get("subject", "")),
    ])
    meta_rows = [
        [Paragraph(f"<b>{p_esc(k)}</b>", ParagraphStyle("ML", parent=st_small, textColor=navy)), Paragraph(p_esc(v), st_body)]
        for k, v in meta_pairs
        if v or k in ("Date:", "REF:", "To:", "From:")
    ]
    meta_tbl = Table(meta_rows, colWidths=[22 * mm, 158 * mm])
    meta_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
        ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#d5e0ec")),
        ("LINEBEFORE", (0, 0), (0, -1), 3, navy),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(meta_tbl)
    story.append(Spacer(1, 5))

    story.append(Paragraph(f"<b>{p_esc(quotation.get('greeting') or 'Dear Sir,')}</b>", st_body))
    if (quotation.get("intro_text") or "").strip():
        story.append(Paragraph(p_esc(quotation.get("intro_text")), st_body))
    story.append(Spacer(1, 6))

    currency = quotation.get("currency") or settings.get("currency_symbol") or "Q.R."
    grand_total = float(quotation.get("grand_total") or 0)
    subtotal = float(quotation.get("subtotal") or 0)
    discount = float(quotation.get("discount_amount") or 0)
    vat_percent = float(quotation.get("vat_percent") or 0)
    total_words = amount_to_qr_words(grand_total, currency_label=currency)
    callout_tbl = Table([[
        Paragraph(
            f"<font color='#0f3b70' size='10.5'><b>Total price rate quotation: {_fmt_money(grand_total, False)} {p_esc(currency)}</b></font><br/>"
            f"<font color='#334155' size='9'>({p_esc(total_words)})</font>",
            ParagraphStyle("MC", parent=st_body, alignment=TA_CENTER, leading=14),
        )
    ]], colWidths=[180 * mm])
    callout_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), navy_soft),
        ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#c7d7ea")),
        ("LINEBEFORE", (0, 0), (0, -1), 3.5, navy),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(callout_tbl)
    story.append(Spacer(1, 8))

    sections = quotation.get("sections") or []
    col_widths = [11 * mm, 93 * mm, 16 * mm, 15 * mm, 22 * mm, 23 * mm]
    for s_idx, sec in enumerate(sections, start=1):
        sec_banner = Table([[Paragraph(f"Section {s_idx}: {p_esc(sec.get('title') or 'Steel Works')}", st_sec)]], colWidths=[180 * mm])
        sec_banner.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), navy),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ]))
        story.append(sec_banner)

        rows = [[
            Paragraph("Sr.", st_th),
            Paragraph("Item Description", st_th_l),
            Paragraph("Qty.", st_th),
            Paragraph("Unit", st_th),
            Paragraph(f"Rate ({p_esc(currency)})", st_th),
            Paragraph(f"Total ({p_esc(currency)})", st_th),
        ]]
        items = sec.get("items") or []
        for idx, it in enumerate(items, start=1):
            desc_parts = [f"<b>{p_esc(it.get('title') or 'Item')}</b>"]
            if (it.get("notes") or "").strip():
                desc_parts.append(f"<font color='#0f3b70'><b>Description:</b></font> {p_esc(it['notes'])}")
            if (it.get("dimensions") or "").strip():
                desc_parts.append(f"<font color='#0f3b70'><b>Dimensions:</b></font> {p_esc(it['dimensions'])}")
            if (it.get("sections_spec") or "").strip():
                desc_parts.append(f"<font color='#0f3b70'><b>Sections:</b></font> {p_esc(it['sections_spec'])}")
            if (it.get("anchors") or "").strip():
                desc_parts.append(f"<font color='#0f3b70'><b>Anchors:</b></font> {p_esc(it['anchors'])}")
            if (it.get("finish") or "").strip():
                desc_parts.append(f"<font color='#0f3b70'><b>Finish:</b></font> {p_esc(it['finish'])}")
            for sp in it.get("custom_specs") or []:
                lbl = (sp.get("label") or "").strip()
                val = (sp.get("value") or "").strip()
                if lbl and val:
                    desc_parts.append(f"<font color='#0f3b70'><b>{p_esc(lbl)}:</b></font> {p_esc(val)}")
                elif val:
                    desc_parts.append(p_esc(val))

            rows.append([
                Paragraph(str(idx), st_td_c),
                Paragraph("<br/>".join(desc_parts), st_small),
                Paragraph(_fmt_money(it.get("qty", 0)), st_td_c),
                Paragraph(f"<b>{p_esc(it.get('unit') or 'NOS')}</b>", st_td_c),
                Paragraph(_fmt_money(it.get("rate", 0)), st_td_r),
                Paragraph(f"<b>{_fmt_money(it.get('line_total', 0))}</b>", st_td_r),
            ])

        if not items:
            rows.append(["", Paragraph("<i>No items added to this section yet.</i>", st_small), "", "", "", ""])

        footer_start = len(rows)
        if len(sections) > 1:
            rows.append([Paragraph(f"<b>Section {s_idx} Subtotal ({p_esc(currency)})</b>", st_td_r), "", "", "", "", Paragraph(f"<b>{_fmt_money(sec.get('section_total', 0))}</b>", st_td_r)])
        if s_idx == len(sections):
            if discount > 0 or vat_percent > 0:
                rows.append([Paragraph(f"<b>Subtotal ({p_esc(currency)})</b>", st_td_r), "", "", "", "", Paragraph(f"<b>{_fmt_money(subtotal)}</b>", st_td_r)])
            if discount > 0:
                rows.append([Paragraph(f"<b>Discount ({p_esc(currency)})</b>", st_td_r), "", "", "", "", Paragraph(f"<b>- {_fmt_money(discount)}</b>", st_td_r)])
            if vat_percent > 0:
                vat_amt = max(0.0, subtotal - discount) * (vat_percent / 100.0)
                rows.append([Paragraph(f"<b>VAT ({vat_percent:g}%)</b>", st_td_r), "", "", "", "", Paragraph(f"<b>{_fmt_money(vat_amt)}</b>", st_td_r)])
            rows.append([Paragraph(f"<font color='#0f3b70'><b>Total Price ({p_esc(currency)})</b></font>", st_td_r), "", "", "", "", Paragraph(f"<font color='#0f3b70'><b>{_fmt_money(grand_total)}</b></font>", st_td_r)])

        t = Table(rows, colWidths=col_widths, repeatRows=1)
        ts_cmds = [
            ("GRID", (0, 0), (-1, -1), 0.6, border_col),
            ("BACKGROUND", (0, 0), (-1, 0), navy_soft),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ]
        for r_idx in range(footer_start, len(rows)):
            ts_cmds.append(("SPAN", (0, r_idx), (4, r_idx)))
            bg = navy_soft if r_idx == len(rows) - 1 and s_idx == len(sections) else colors.HexColor("#f8fafc")
            ts_cmds.append(("BACKGROUND", (0, r_idx), (-1, r_idx), bg))
        t.setStyle(TableStyle(ts_cmds))
        story.append(t)
        story.append(Spacer(1, 8))

    annexure_num = len(sections) + 1
    ann_banner = Table([[Paragraph(f"Section {annexure_num}: ANNEXURE", st_sec)]], colWidths=[180 * mm])
    ann_banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), navy),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(ann_banner)
    story.append(Spacer(1, 4))
    story.append(Paragraph(f"<font color='#0f3b70'><b>{p_esc(quotation.get('annexure_title') or 'Proposal Validity, Payment, Project period.')}</b></font>", st_body))
    story.append(Spacer(1, 4))

    for heading, body in [
        (f"{annexure_num}.1 Proposal Validity:", quotation.get("validity_text") or ""),
        (f"{annexure_num}.2 Payment:", quotation.get("payment_text") or ""),
        (f"{annexure_num}.3 Project period:", quotation.get("period_text") or ""),
    ]:
        if (body or "").strip():
            story.append(KeepTogether([
                Paragraph(f"<b>{p_esc(heading)}</b>", st_body),
                Paragraph(f"- {p_esc(body)}", ParagraphStyle("MCB", parent=st_small, leftIndent=10)),
                Spacer(1, 3),
            ]))

    notes_raw = (quotation.get("annexure_notes") or "").strip()
    if not notes_raw and quotation.get("extra_clauses"):
        legacy_lines = []
        for extra in quotation.get("extra_clauses") or []:
            t = (extra.get("title") or "").strip()
            b = (extra.get("body") or "").strip()
            if b and t and t.lower() != "note":
                legacy_lines.append(f"{t}: {b}")
            elif b:
                legacy_lines.append(b)
        notes_raw = "\n".join(legacy_lines)

    note_lines = [ln.strip() for ln in notes_raw.splitlines() if ln.strip()]
    if note_lines:
        story.append(Paragraph(f"<b>{annexure_num}.4 Notes:</b>", st_body))
        for ln in note_lines:
            prefix = "" if ln.startswith("-") else "- "
            story.append(Paragraph(f"{prefix}{p_esc(ln)}", ParagraphStyle("MNL", parent=st_small, leftIndent=10)))
        story.append(Spacer(1, 4))

    sign_parts = [Spacer(1, 10)]
    if (quotation.get("signoff_closing") or "").strip():
        sign_parts.append(Paragraph(p_esc(quotation.get("signoff_closing")), st_body))
    sig_data = (settings.get("signature_data_url") or "").strip()
    if sig_data.startswith("data:image/") and "," in sig_data:
        try:
            from reportlab.platypus import Image as RLImage

            b64_part = sig_data.split(",", 1)[1]
            img_bytes = base64.b64decode(b64_part)
            sign_parts.append(RLImage(io.BytesIO(img_bytes), width=38 * mm, height=14 * mm, kind="proportional"))
        except Exception:
            pass
    sign_parts.append(Paragraph(f"<font color='#0f3b70'><b>{p_esc(quotation.get('from_company') or settings.get('company_name') or 'Maaden Steel Works W.L.L.')}</b></font>", st_body))
    if (quotation.get("signatory_name") or "").strip():
        sign_parts.append(Paragraph(f"<b>{p_esc(quotation.get('signatory_name'))}</b>", st_body))
    if (quotation.get("signatory_title") or "").strip():
        sign_parts.append(Paragraph(p_esc(quotation.get("signatory_title")), st_body))
    if (quotation.get("signatory_mobile") or "").strip():
        sign_parts.append(Paragraph(f"Mob: {p_esc(quotation.get('signatory_mobile'))}", st_body))
    story.append(KeepTogether(sign_parts))

    doc.build(story, canvasmaker=NumberedCanvas)
    return buf.getvalue()
