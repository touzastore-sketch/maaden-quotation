"""HTML/CSS A4 quotation renderer for Maaden Steel Works W.L.L."""

import base64
import html
import os
from datetime import datetime

from letterhead_svg import build_letterhead_data_uri
from number_to_words import amount_to_qr_words


def _esc(val) -> str:
    return html.escape("" if val is None else str(val), quote=True)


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


def _load_letterhead_data_uri(assets_dir: str) -> str:
    path = os.path.join(assets_dir, "letterhead.jpg")
    if not os.path.exists(path):
        return ""
    with open(path, "rb") as fh:
        encoded = base64.b64encode(fh.read()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"


def build_quotation_html(quotation: dict, settings: dict, assets_dir: str, for_print: bool = True) -> str:
    """Render a standalone HTML document for either PDF printing or iframe preview."""
    letterhead_uri = build_letterhead_data_uri(settings, assets_dir=assets_dir)
    currency = quotation.get("currency") or settings.get("currency_symbol") or "Q.R."
    grand_total = float(quotation.get("grand_total") or 0)
    subtotal = float(quotation.get("subtotal") or 0)
    discount = float(quotation.get("discount_amount") or 0)
    vat_percent = float(quotation.get("vat_percent") or 0)
    total_words = amount_to_qr_words(grand_total, currency_label=currency)
    headline_total = _fmt_money(grand_total, always_decimals=False)

    meta_rows = [
        ("Date:", _format_date(quotation.get("quote_date", ""))),
        ("REF:", quotation.get("ref_no", "")),
        ("To:", quotation.get("to_company", "")),
    ]
    if (quotation.get("attn_name") or "").strip():
        meta_rows.append(("Attn:", quotation.get("attn_name", "")))
    meta_rows.extend(
        [
            ("From:", quotation.get("from_company") or settings.get("company_name") or "Maaden Steel Works W.L.L."),
            ("Project:", quotation.get("project_name", "")),
            ("Location:", quotation.get("location", "")),
            ("Subject:", quotation.get("subject", "")),
        ]
    )

    meta_html = "\n".join(
        f"""
        <tr>
            <td class="meta-label">{_esc(label)}</td>
            <td class="meta-value{' meta-ref' if label == 'REF:' else ''}">{_esc(val)}</td>
        </tr>
        """
        for label, val in meta_rows
        if val or label in ("Date:", "REF:", "To:", "From:")
    )

    sections = quotation.get("sections") or []
    sections_html_parts = []
    for s_idx, sec in enumerate(sections, start=1):
        sec_title = sec.get("title") or "Steel Works"
        items = sec.get("items") or []
        item_rows = []
        for idx, it in enumerate(items, start=1):
            specs = []
            if (it.get("notes") or "").strip():
                notes_html = "<br>".join(_esc(line) for line in it["notes"].splitlines() if line.strip())
                specs.append(f'<div class="spec-line"><span class="spec-k">Description:</span> {notes_html}</div>')
            if (it.get("dimensions") or "").strip():
                specs.append(f'<div class="spec-line"><span class="spec-k">Dimensions:</span> {_esc(it["dimensions"])}</div>')
            if (it.get("sections_spec") or "").strip():
                specs.append(f'<div class="spec-line"><span class="spec-k">Sections:</span> {_esc(it["sections_spec"])}</div>')
            if (it.get("anchors") or "").strip():
                specs.append(f'<div class="spec-line"><span class="spec-k">Anchors:</span> {_esc(it["anchors"])}</div>')
            if (it.get("finish") or "").strip():
                specs.append(f'<div class="spec-line"><span class="spec-k">Finish:</span> {_esc(it["finish"])}</div>')
            for sp in it.get("custom_specs") or []:
                lbl = (sp.get("label") or "").strip()
                val = (sp.get("value") or "").strip()
                if lbl and val:
                    specs.append(f'<div class="spec-line"><span class="spec-k">{_esc(lbl)}:</span> {_esc(val)}</div>')
                elif val:
                    specs.append(f'<div class="spec-line">{_esc(val)}</div>')

            item_rows.append(
                f"""
                <tr class="item-row">
                    <td class="col-sr">{idx}</td>
                    <td class="col-desc">
                        <div class="item-title">{_esc(it.get("title") or "Item")}</div>
                        {''.join(specs)}
                    </td>
                    <td class="col-qty">{_fmt_money(it.get("qty", 0), always_decimals=True)}</td>
                    <td class="col-unit">{_esc(it.get("unit") or "NOS")}</td>
                    <td class="col-rate">{_fmt_money(it.get("rate", 0), always_decimals=True)}</td>
                    <td class="col-total">{_fmt_money(it.get("line_total", 0), always_decimals=True)}</td>
                </tr>
                """
            )

        if not item_rows:
            item_rows.append(
                '<tr><td colspan="6" class="empty-row">No items added to this section yet.</td></tr>'
            )

        footer_rows = []
        if len(sections) > 1:
            footer_rows.append(
                f"""
                <tr class="subtotal-row">
                    <td colspan="5" class="total-label">Section {s_idx} Subtotal ({_esc(currency)})</td>
                    <td class="total-val">{_fmt_money(sec.get("section_total", 0))}</td>
                </tr>
                """
            )

        if s_idx == len(sections):
            if discount > 0 or vat_percent > 0:
                footer_rows.append(
                    f"""
                    <tr class="subtotal-row">
                        <td colspan="5" class="total-label">Subtotal ({_esc(currency)})</td>
                        <td class="total-val">{_fmt_money(subtotal)}</td>
                    </tr>
                    """
                )
            if discount > 0:
                footer_rows.append(
                    f"""
                    <tr class="subtotal-row">
                        <td colspan="5" class="total-label">Discount ({_esc(currency)})</td>
                        <td class="total-val">- {_fmt_money(discount)}</td>
                    </tr>
                    """
                )
            if vat_percent > 0:
                after_disc = max(0.0, subtotal - discount)
                vat_amt = after_disc * (vat_percent / 100.0)
                footer_rows.append(
                    f"""
                    <tr class="subtotal-row">
                        <td colspan="5" class="total-label">VAT ({vat_percent:g}%)</td>
                        <td class="total-val">{_fmt_money(vat_amt)}</td>
                    </tr>
                    """
                )
            footer_rows.append(
                f"""
                <tr class="grand-total-row">
                    <td colspan="5" class="total-label">Total Price ({_esc(currency)})</td>
                    <td class="total-val">{_fmt_money(grand_total)}</td>
                </tr>
                """
            )

        sections_html_parts.append(
            f"""
            <div class="section-block">
                <div class="section-banner">Section {s_idx}: {_esc(sec_title)}</div>
                <table class="items-table">
                    <thead>
                        <tr>
                            <th class="col-sr">Sr.</th>
                            <th class="col-desc">Item Description</th>
                            <th class="col-qty">Qty.</th>
                            <th class="col-unit">Unit</th>
                            <th class="col-rate">Rate ({_esc(currency)})</th>
                            <th class="col-total">Total ({_esc(currency)})</th>
                        </tr>
                    </thead>
                    <tbody>
                        {''.join(item_rows)}
                        {''.join(footer_rows)}
                    </tbody>
                </table>
            </div>
            """
        )

    annexure_num = len(sections) + 1
    clauses = [
        (f"{annexure_num}.1 Proposal Validity:", quotation.get("validity_text") or ""),
        (f"{annexure_num}.2 Payment:", quotation.get("payment_text") or ""),
        (f"{annexure_num}.3 Project period:", quotation.get("period_text") or ""),
    ]

    clauses_html = "\n".join(
        f"""
        <div class="clause-item">
            <div class="clause-title">{_esc(heading)}</div>
            <div class="clause-body">- {_esc(body)}</div>
        </div>
        """
        for heading, body in clauses
        if body
    )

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
        notes_items_html = "\n".join(
            f'<div class="clause-item note-line"><div class="clause-body">{"" if ln.startswith("-") else "- "}{_esc(ln)}</div></div>'
            for ln in note_lines
        )
        clauses_html += f'\n<div class="clause-item notes-heading"><div class="clause-title">{annexure_num}.4 Notes:</div></div>\n{notes_items_html}'

    closing_lines = [line.strip() for line in (quotation.get("signoff_closing") or "").splitlines() if line.strip()]
    closing_html = "<br>".join(_esc(line) for line in closing_lines)
    sig_img = (settings.get("signature_data_url") or "").strip()
    sig_img_html = f'<img src="{_esc(sig_img)}" alt="Signature" class="sig-image" />' if sig_img else ""

    bg_css = f'background-image: url("{letterhead_uri}");' if letterhead_uri else ""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>{_esc(quotation.get("ref_no") or "Quotation")} - {_esc(quotation.get("doc_title") or "Proposal Offer")}</title>
<style>
    @page {{
        size: A4 portrait;
        margin: 34mm 15mm 31mm 15mm;
        background-image: url("{letterhead_uri}");
        background-size: 210mm 297mm;
        background-position: -15mm -34mm;
        background-repeat: no-repeat;
        @top-left-corner {{
            content: "";
            background-image: url("{letterhead_uri}");
            background-size: 210mm 297mm;
            background-position: 0 0;
            background-repeat: no-repeat;
        }}
        @top-center {{
            content: "";
            width: 180mm;
            background-image: url("{letterhead_uri}");
            background-size: 210mm 297mm;
            background-position: -15mm 0;
            background-repeat: no-repeat;
        }}
        @top-right-corner {{
            content: "";
            background-image: url("{letterhead_uri}");
            background-size: 210mm 297mm;
            background-position: -195mm 0;
            background-repeat: no-repeat;
        }}
        @left-middle {{
            content: "";
            height: 232mm;
            background-image: url("{letterhead_uri}");
            background-size: 210mm 297mm;
            background-position: 0 -34mm;
            background-repeat: no-repeat;
        }}
        @right-middle {{
            content: "";
            height: 232mm;
            background-image: url("{letterhead_uri}");
            background-size: 210mm 297mm;
            background-position: -195mm -34mm;
            background-repeat: no-repeat;
        }}
        @bottom-left-corner {{
            content: "";
            background-image: url("{letterhead_uri}");
            background-size: 210mm 297mm;
            background-position: 0 -266mm;
            background-repeat: no-repeat;
        }}
        @bottom-right {{
            content: "Page | " counter(page) " of " counter(pages);
            width: 180mm;
            background-image: url("{letterhead_uri}");
            background-size: 210mm 297mm;
            background-position: -15mm -266mm;
            background-repeat: no-repeat;
            font-family: "Segoe UI", "Calibri", Arial, sans-serif;
            font-size: 8.5pt;
            font-weight: 600;
            color: #475569;
            vertical-align: top;
            text-align: right;
            padding-top: 1.2mm;
        }}
        @bottom-right-corner {{
            content: "";
            background-image: url("{letterhead_uri}");
            background-size: 210mm 297mm;
            background-position: -195mm -266mm;
            background-repeat: no-repeat;
        }}
    }}

    * {{
        box-sizing: border-box;
        -webkit-print-color-adjust: exact !important;
        print-color-adjust: exact !important;
    }}

    html, body {{
        margin: 0;
        padding: 0;
        font-family: "Segoe UI", "Calibri", "Helvetica Neue", Arial, sans-serif;
        font-size: 9.6pt;
        line-height: 1.38;
        color: #1e293b;
        background: transparent;
    }}

    .letterhead-fixed {{
        display: none;
    }}

    .doc-content {{
        position: relative;
        z-index: 1;
    }}

    .doc-title-wrap {{
        text-align: center;
        margin: 0 0 9px 0;
    }}

    .doc-title {{
        display: inline-block;
        font-size: 14.5pt;
        font-weight: 700;
        color: #0f3b70;
        letter-spacing: 0.4px;
        padding-bottom: 3px;
        border-bottom: 2px solid #0f3b70;
    }}

    .meta-card {{
        border: 1px solid #d5e0ec;
        border-left: 3.5px solid #0f3b70;
        border-radius: 4px;
        background: rgba(248, 250, 252, 0.72);
        padding: 6px 11px;
        margin-bottom: 9px;
    }}

    .meta-table {{
        width: 100%;
        border-collapse: collapse;
    }}

    .meta-table td {{
        padding: 1.8px 4px;
        vertical-align: top;
        font-size: 9.4pt;
    }}

    .meta-label {{
        width: 78px;
        font-weight: 700;
        color: #0f3b70;
        white-space: nowrap;
    }}

    .meta-value {{
        color: #0f172a;
        font-weight: 500;
    }}

    .meta-ref {{
        font-weight: 700;
        color: #0f3b70;
        letter-spacing: 0.3px;
    }}

    .opening {{
        margin: 6px 0 9px 0;
        font-size: 9.5pt;
        color: #1e293b;
    }}

    .opening .greeting {{
        font-weight: 600;
        margin-bottom: 2px;
    }}

    .total-callout {{
        background: rgba(238, 244, 251, 0.85);
        border: 1px solid #c7d7ea;
        border-left: 4px solid #0f3b70;
        border-radius: 4px;
        padding: 6px 12px;
        text-align: center;
        margin: 8px 0 11px 0;
        break-inside: avoid;
    }}

    .total-callout-main {{
        font-size: 10.8pt;
        font-weight: 700;
        color: #0f3b70;
    }}

    .total-callout-words {{
        font-size: 9.2pt;
        font-weight: 500;
        color: #334155;
        margin-top: 1px;
    }}

    .section-block {{
        margin-bottom: 11px;
    }}

    .section-banner {{
        background: #0f3b70;
        color: #ffffff;
        font-size: 10pt;
        font-weight: 700;
        padding: 4.5px 10px;
        border-radius: 3px 3px 0 0;
        letter-spacing: 0.2px;
        break-after: avoid;
    }}

    .items-table {{
        width: 100%;
        border-collapse: collapse;
        background: rgba(255, 255, 255, 0.58);
    }}

    .items-table th,
    .items-table td {{
        border: 1px solid #bfd0e2;
        padding: 5px 7px;
        vertical-align: top;
        font-size: 9.2pt;
    }}

    .items-table thead th {{
        background: #eaf1f8;
        color: #0f3b70;
        font-weight: 700;
        text-align: center;
        font-size: 9pt;
    }}

    .items-table thead th.col-desc {{
        text-align: left;
    }}

    .col-sr {{
        width: 32px;
        text-align: center;
        font-weight: 600;
    }}

    .col-desc {{
        text-align: left;
    }}

    .col-qty {{
        width: 56px;
        text-align: center;
        font-variant-numeric: tabular-nums;
    }}

    .col-unit {{
        width: 50px;
        text-align: center;
        font-weight: 600;
    }}

    .col-rate {{
        width: 80px;
        text-align: right;
        font-variant-numeric: tabular-nums;
    }}

    .col-total {{
        width: 84px;
        text-align: right;
        font-variant-numeric: tabular-nums;
        font-weight: 600;
    }}

    .item-row {{
        break-inside: avoid;
    }}

    .item-title {{
        font-weight: 700;
        color: #0f172a;
        font-size: 9.6pt;
        margin-bottom: 2px;
    }}

    .spec-line {{
        font-size: 8.9pt;
        color: #334155;
        line-height: 1.35;
    }}

    .spec-k {{
        font-weight: 700;
        color: #0f3b70;
    }}

    .spec-notes {{
        margin-top: 2px;
        font-size: 8.7pt;
        color: #475569;
    }}

    .subtotal-row td {{
        background: #f8fafc;
        font-weight: 600;
        color: #334155;
    }}

    .grand-total-row td {{
        background: #eaf1f8;
        font-weight: 700;
        color: #0f3b70;
        font-size: 9.6pt;
    }}

    .total-label {{
        text-align: right;
        padding-right: 10px !important;
    }}

    .total-val {{
        text-align: right;
        font-variant-numeric: tabular-nums;
    }}

    .empty-row {{
        text-align: center;
        color: #64748b;
        padding: 12px !important;
        font-style: italic;
    }}

    .annexure-block {{
        margin-top: 10px;
    }}

    .annexure-sub {{
        font-weight: 700;
        color: #0f3b70;
        font-size: 9.4pt;
        margin: 6px 0 6px 0;
        break-after: avoid;
    }}

    .clause-item {{
        margin-bottom: 6px;
        break-inside: avoid;
    }}

    .notes-heading {{
        margin-bottom: 2px;
        break-after: avoid;
    }}

    .note-line {{
        margin-bottom: 3px;
    }}

    .clause-title {{
        font-weight: 700;
        color: #0f172a;
        font-size: 9.3pt;
    }}

    .clause-body {{
        padding-left: 12px;
        color: #334155;
        font-size: 9.2pt;
        margin-top: 1px;
    }}

    .signoff-block {{
        margin-top: 16px;
        break-inside: avoid;
        font-size: 9.4pt;
        line-height: 1.38;
        color: #0f172a;
    }}

    .signoff-company {{
        font-weight: 700;
        color: #0f3b70;
        margin-top: 2px;
    }}

    .signoff-name {{
        font-weight: 700;
        margin-top: 2px;
    }}

    .sig-image {{
        display: block;
        max-height: 50px;
        max-width: 160px;
        margin: 4px 0 2px 0;
        object-fit: contain;
    }}

    /* Screen preview mode */
    @media screen {{
        html, body {{
            background: transparent;
            margin: 0;
            padding: 0;
        }}
        body.screen-paginated {{
            width: 210mm;
            margin: 0 auto;
        }}
        .letterhead-fixed {{
            display: none;
        }}
        .a4-sheet {{
            width: 210mm;
            height: 297mm;
            padding: 34mm 15mm 31mm 15mm;
            margin: 0 auto 16px auto;
            background: #ffffff;
            position: relative;
            overflow: hidden;
            box-shadow: 0 10px 26px rgba(15, 23, 42, 0.22);
        }}
        .a4-sheet:last-child {{
            margin-bottom: 4px;
        }}
        .sheet-bg {{
            position: absolute;
            top: 0;
            left: 0;
            width: 210mm;
            height: 297mm;
            z-index: 0;
            background-size: 210mm 297mm;
            background-repeat: no-repeat;
            background-position: top left;
            {bg_css}
            pointer-events: none;
        }}
        .sheet-inner {{
            position: relative;
            z-index: 1;
            width: 100%;
        }}
        .sheet-page-num {{
            position: absolute;
            right: 15mm;
            bottom: 26.5mm;
            z-index: 2;
            font-family: "Segoe UI", "Calibri", Arial, sans-serif;
            font-size: 8.5pt;
            font-weight: 600;
            color: #475569;
        }}
    }}
</style>
</head>
<body class="{'print-doc' if for_print else 'screen-paginated'}">
    <div class="letterhead-fixed"></div>
    <div class="doc-content" id="docContent">
        <div class="doc-title-wrap">
            <div class="doc-title">{_esc(quotation.get("doc_title") or "Proposal Offer")}</div>
        </div>

        <div class="meta-card">
            <table class="meta-table">
                {meta_html}
            </table>
        </div>

        <div class="opening">
            <div class="greeting">{_esc(quotation.get("greeting") or "Dear Sir,")}</div>
            <div>{_esc(quotation.get("intro_text") or "")}</div>
        </div>

        <div class="total-callout">
            <div class="total-callout-main">Total price rate quotation: {_esc(headline_total)} {_esc(currency)}</div>
            <div class="total-callout-words">({_esc(total_words)})</div>
        </div>

        {''.join(sections_html_parts)}

        <div class="annexure-block">
            <div class="section-banner">Section {annexure_num}: ANNEXURE</div>
            <div class="annexure-sub">{_esc(quotation.get("annexure_title") or "Proposal Validity, Payment, Project period.")}</div>
            {clauses_html}
        </div>

        <div class="signoff-block">
            <div>{closing_html}</div>
            {sig_img_html}
            <div class="signoff-company">{_esc(quotation.get("from_company") or settings.get("company_name") or "Maaden Steel Works W.L.L.")}</div>
            <div class="signoff-name">{_esc(quotation.get("signatory_name") or "")}</div>
            <div>{_esc(quotation.get("signatory_title") or "")}</div>
            {'<div>Mob: ' + _esc(quotation.get("signatory_mobile")) + '</div>' if (quotation.get("signatory_mobile") or "").strip() else ''}
        </div>
    </div>
    {"" if for_print else _SCREEN_PAGINATION_SCRIPT}
</body>
</html>
"""


_SCREEN_PAGINATION_SCRIPT = """
    <script>
    (function paginateScreenA4() {
        var doc = document.getElementById("docContent");
        if (!doc) return;

        var probe = document.createElement("div");
        probe.style.cssText = "position:absolute;visibility:hidden;width:180mm;height:232mm;margin:0;padding:0;";
        document.body.appendChild(probe);
        var maxH = probe.getBoundingClientRect().height;
        document.body.removeChild(probe);

        doc.style.width = "180mm";

        var sheets = [];
        function createSheet() {
            var sheet = document.createElement("div");
            sheet.className = "a4-sheet";
            var bg = document.createElement("div");
            bg.className = "sheet-bg";
            var inner = document.createElement("div");
            inner.className = "sheet-inner";
            var pnum = document.createElement("div");
            pnum.className = "sheet-page-num";
            sheet.appendChild(bg);
            sheet.appendChild(inner);
            sheet.appendChild(pnum);
            document.body.appendChild(sheet);
            sheets.push({ sheet: sheet, inner: inner, pnum: pnum });
            return inner;
        }

        var currentInner = createSheet();

        function fitsInCurrent() {
            return currentInner.scrollHeight <= maxH + 1;
        }

        function appendOrNewSheet(node) {
            currentInner.appendChild(node);
            if (!fitsInCurrent() && currentInner.children.length > 1) {
                currentInner.removeChild(node);
                currentInner = createSheet();
                currentInner.appendChild(node);
            }
        }

        var children = Array.from(doc.children);
        children.forEach(function (el) {
            if (el.classList.contains("section-block")) {
                currentInner.appendChild(el);
                if (fitsInCurrent()) return;
                currentInner.removeChild(el);

                var banner = el.querySelector(".section-banner");
                var origTable = el.querySelector(".items-table");
                var thead = origTable ? origTable.querySelector("thead") : null;
                var rows = origTable ? Array.from(origTable.querySelectorAll("tbody > tr")) : [];

                function newSectionChunk(withBanner) {
                    var wrap = document.createElement("div");
                    wrap.className = "section-block";
                    if (withBanner && banner) wrap.appendChild(banner.cloneNode(true));
                    var tbl = document.createElement("table");
                    tbl.className = "items-table";
                    if (thead) tbl.appendChild(thead.cloneNode(true));
                    var tb = document.createElement("tbody");
                    tbl.appendChild(tb);
                    wrap.appendChild(tbl);
                    return { wrap: wrap, tbody: tb };
                }

                var chunk = newSectionChunk(true);
                currentInner.appendChild(chunk.wrap);

                rows.forEach(function (row, idx) {
                    var rowClone = row.cloneNode(true);
                    chunk.tbody.appendChild(rowClone);
                    if (!fitsInCurrent()) {
                        chunk.tbody.removeChild(rowClone);
                        if (chunk.tbody.children.length === 0) {
                            currentInner.removeChild(chunk.wrap);
                            if (currentInner.children.length > 0) {
                                currentInner = createSheet();
                            }
                            chunk = newSectionChunk(idx === 0);
                            currentInner.appendChild(chunk.wrap);
                            chunk.tbody.appendChild(rowClone);
                        } else {
                            currentInner = createSheet();
                            chunk = newSectionChunk(false);
                            currentInner.appendChild(chunk.wrap);
                            chunk.tbody.appendChild(rowClone);
                        }
                    }
                });
                return;
            }

            if (el.classList.contains("annexure-block")) {
                currentInner.appendChild(el);
                if (fitsInCurrent()) return;
                currentInner.removeChild(el);

                var aBanner = el.querySelector(".section-banner");
                var aSub = el.querySelector(".annexure-sub");
                var clauses = Array.from(el.querySelectorAll(".clause-item"));

                var aWrap = document.createElement("div");
                aWrap.className = "annexure-block";
                if (aBanner) aWrap.appendChild(aBanner.cloneNode(true));
                if (aSub) aWrap.appendChild(aSub.cloneNode(true));
                currentInner.appendChild(aWrap);

                if (clauses.length > 0) {
                    var firstClause = clauses[0].cloneNode(true);
                    aWrap.appendChild(firstClause);
                    if (!fitsInCurrent() && currentInner.children.length > 1) {
                        currentInner.removeChild(aWrap);
                        currentInner = createSheet();
                        currentInner.appendChild(aWrap);
                    }
                    for (var c = 1; c < clauses.length; c++) {
                        var cl = clauses[c].cloneNode(true);
                        aWrap.appendChild(cl);
                        if (!fitsInCurrent()) {
                            aWrap.removeChild(cl);
                            var orphanHeading = null;
                            if (aWrap.lastElementChild && aWrap.lastElementChild.classList.contains("notes-heading")) {
                                orphanHeading = aWrap.removeChild(aWrap.lastElementChild);
                            }
                            currentInner = createSheet();
                            aWrap = document.createElement("div");
                            aWrap.className = "annexure-block";
                            aWrap.style.marginTop = "0";
                            if (orphanHeading) aWrap.appendChild(orphanHeading);
                            aWrap.appendChild(cl);
                            currentInner.appendChild(aWrap);
                        }
                    }
                }
                return;
            }

            appendOrNewSheet(el);
        });

        doc.remove();
        var total = sheets.length;
        sheets.forEach(function (s, idx) {
            s.pnum.textContent = "Page | " + (idx + 1) + " of " + total;
        });
        window.__maadenPageCount = total;
    })();
    </script>
"""
