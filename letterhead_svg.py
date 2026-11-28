"""Generate an infinite-resolution vector SVG letterhead matching Maaden Steel Works W.L.L."""

import base64
import html
import os


def _esc(val: str) -> str:
    return html.escape(str(val or ""), quote=True)


def _load_asset_data_uri(filename: str, assets_dir: str = None) -> str:
    candidates = []
    if assets_dir:
        candidates.append(os.path.join(assets_dir, filename))
    candidates.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", filename))
    for p in candidates:
        if os.path.isfile(p):
            with open(p, "rb") as fh:
                return "data:image/png;base64," + base64.b64encode(fh.read()).decode("ascii")
    return ""


def build_letterhead_svg(settings: dict = None, assets_dir: str = None) -> str:
    """Return a crisp 722x1024 (A4 aspect) vector SVG of the official Maaden letterhead."""
    s = settings or {}
    company_upper = (s.get("company_name") or "MAADEN STEEL WORKS W.L.L.").upper()
    tel = s.get("tel") or "44724354"
    fax = s.get("fax") or "44724354"
    mob = s.get("signatory_mobile") or "50124500"
    cr_no = s.get("cr_no") or "138706"
    po_box = s.get("po_box") or "96224"
    email = (s.get("email") or "INFO@MAADENSTEEL.COM").upper()

    footer_left = f"TEL : {tel}   FAX : {fax}   MOB : {mob}   C.R : {cr_no}   BOX : {po_box}"
    footer_right = f"EMAIL : {email}"
    logo_uri = _load_asset_data_uri("maaden_logo_white.png", assets_dir)
    watermark_uri = _load_asset_data_uri("maaden_watermark.png", assets_dir)
    if logo_uri:
        top_logo_svg = (
            f'<image href="{logo_uri}" x="20" y="7" width="128" height="73" '
            f'preserveAspectRatio="xMidYMid meet"/>'
        )
    else:
        top_logo_svg = """<g transform="translate(24, 9) scale(0.92)">
    <polygon points="0,66 0,24 45,0 50,0 5,26 5,66" fill="#ffffff"/>
    <polygon points="14,66 14,32 58,8 62,8 19,34 19,66" fill="#e2e8f0"/>
    <polygon points="28,66 28,40 71,16 74,16 33,42 33,66" fill="#ffffff"/>
    <circle cx="45.5" cy="52" r="2.0" fill="#ffffff"/>
    <text x="51" y="61" class="f-head" font-size="22.5" letter-spacing="0.4" fill="#ffffff">MAADEN</text>
    <text x="51" y="72.5" class="f-sans" font-size="8.6" font-weight="600" letter-spacing="0.25" fill="#e2e8f0">STEEL WORKS W.L.L.</text>
  </g>"""

    if watermark_uri:
        watermark_svg = (
            f'<image href="{watermark_uri}" x="96" y="340" width="530" height="319" '
            f'opacity="0.16" preserveAspectRatio="xMidYMid meet"/>'
        )
    else:
        watermark_svg = """<g transform="translate(96, 350)" opacity="0.16">
    <polygon points="0,275 0,104 188,0 225,0 16,116 16,275" fill="#e08256"/>
    <polygon points="56,275 56,136 240,34 265,34 72,146 72,275" fill="#bfa18f"/>
    <polygon points="113,275 113,168 292,68 310,68 128,176 128,275" fill="#5d78a3"/>
    <circle cx="180" cy="212" r="6.5" fill="#5d78a3"/>
    <text x="196" y="242" class="f-head" font-size="80" letter-spacing="1.5" fill="#5d78a3">MAADEN</text>
    <text x="184" y="280" class="f-sans" font-size="31" font-weight="600" letter-spacing="1.2" fill="#e08256">STEEL WORKS W.L.L.</text>
  </g>"""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 722 1024" width="722" height="1024" shape-rendering="geometricPrecision" text-rendering="geometricPrecision">
  <defs>
    <style>
      .f-sans {{ font-family: "Segoe UI", "Arial", "Helvetica Neue", sans-serif; }}
      .f-head {{ font-family: "Arial Black", "Segoe UI", "Arial", sans-serif; font-weight: 900; }}
    </style>
  </defs>

  <!-- Crisp A4 sheet base and outer subtle frame -->
  <rect x="0" y="0" width="722" height="1024" fill="#ffffff"/>
  <rect x="4" y="5" width="714" height="1014" fill="none" stroke="#cbd5e1" stroke-width="1.2"/>

  <!-- Top accent bar -->
  <polygon points="270,48 564,48 549,64 254,64" fill="#eef2f7"/>

  <!-- Top Navy Header Banner -->
  <polygon points="4,6 718,6 718,33 579,33 564,48 275,48 242,82 4,82" fill="#164478"/>

  <!-- Top-Left Official White Maaden Logo -->
  {top_logo_svg}

  <!-- Top-Right Company Title -->
  <text x="688" y="102" text-anchor="end" class="f-sans" font-size="18.5" font-weight="800" letter-spacing="0.4" fill="#164478">{_esc(company_upper)}</text>

  <!-- Center Official Watermark -->
  {watermark_svg}

  <!-- Bottom accent bar -->
  <polygon points="194,946 486,946 472,962 180,962" fill="#eef2f7"/>

  <!-- Bottom Navy Footer Banner -->
  <polygon points="4,985 160,985 175,968 476,968 507,932 718,932 718,1019 4,1019" fill="#164478"/>

  <!-- Footer Contact Information -->
  <text x="16" y="1008" class="f-sans" font-size="10.4" font-weight="700" letter-spacing="0.2" fill="#ffffff">{_esc(footer_left)}</text>
  <text x="706" y="1007" text-anchor="end" class="f-sans" font-size="13.5" font-weight="700" letter-spacing="0.25" fill="#ffffff">{_esc(footer_right)}</text>
</svg>
"""


def build_letterhead_data_uri(settings: dict = None, assets_dir: str = None) -> str:
    svg = build_letterhead_svg(settings, assets_dir=assets_dir)
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"
