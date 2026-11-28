"""SQLite persistence layer for Maaden Steel Works Quotation Studio."""

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import sys
from contextlib import contextmanager
from datetime import datetime

DEFAULT_APP_PASSWORD = "maaden123"


def hash_password(password: str, salt: str = None) -> str:
    """Return salted PBKDF2-HMAC-SHA256 password hash."""
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    if not stored_hash or "$" not in stored_hash:
        return False
    salt, expected = stored_hash.split("$", 1)
    candidate = hashlib.pbkdf2_hmac("sha256", (password or "").encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return hmac.compare_digest(candidate, expected)


def get_app_data_dir() -> str:
    """Return a writable, upgrade-safe directory for persistent app data."""
    override = os.environ.get("MAADEN_DATA_DIR")
    if override:
        os.makedirs(override, exist_ok=True)
        return override

    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        path = os.path.join(base, "MaadenQuotation")
    elif sys.platform == "darwin":
        path = os.path.join(os.path.expanduser("~"), "Library", "Application Support", "MaadenQuotation")
    else:
        path = os.path.join(os.path.expanduser("~"), ".local", "share", "MaadenQuotation")

    os.makedirs(path, exist_ok=True)
    return path


def get_default_db_path() -> str:
    return os.path.join(get_app_data_dir(), "maaden_quotations.db")


DEFAULT_SETTINGS = {
    "company_name": "Maaden Steel Works W.L.L.",
    "company_short": "MAADEN",
    "ref_prefix": "MQS",
    "default_location": "Qatar",
    "currency_symbol": "Q.R.",
    "default_greeting": "Dear Sir,",
    "default_intro": (
        "With reference to the above subject, we are very pleased to submit our offer "
        "for fabrication, supplying and installation of Steel Works."
    ),
    "default_validity_days": "10",
    "default_validity_text": (
        "This proposal is valid for 10 days from the above noted date. "
        "Any extension of validity by MAADEN must be in writing."
    ),
    "default_payment_text": "100% Cash Payment.",
    "default_period_days": "10",
    "default_period_text": "The time required to complete the work fully only 10 days.",
    "signoff_closing": "Best regards,\nYours faithfully,",
    "signatory_name": "Mr. Ahmed Soliman",
    "signatory_title": "General Manager",
    "signatory_mobile": "50124500",
    "tel": "44724354",
    "fax": "44724354",
    "cr_no": "138706",
    "po_box": "96224",
    "email": "INFO@MAADENSTEEL.COM",
    "show_watermark_note": "0",
    "signature_data_url": "",
    "app_lock_enabled": "1",
    "app_password_hash": "",
}


DEFAULT_CATALOG_ITEMS = [
    {
        "name": "Steel Frame",
        "unit": "NOS",
        "default_rate": 1800.0,
        "notes": "Fabrication, supply and installation of Steel Frame",
        "dimensions": "3330X1200 mm",
        "sections": "SHS20X1.5",
        "anchors": "Expansion Bolts",
        "finish": "Epoxy Primer",
        "custom_specs": [],
    },
    {
        "name": "Steel Structure",
        "unit": "TON",
        "default_rate": 8500.0,
        "notes": "Fabrication, supply and erection of Structural Steel Works",
        "dimensions": "As per approved structural drawings",
        "sections": "IPE / HEA / RHS Columns & Rafters",
        "anchors": "Anchor Bolts & MS Base Plates",
        "finish": "Shot Blasted + Epoxy Primer + PU Topcoat",
        "custom_specs": [
            {"label": "Steel Grade", "value": "S275JR / S355JR"},
            {"label": "Connections", "value": "High Strength Bolts Grade 8.8"},
        ],
    },
    {
        "name": "Steel Warehouse",
        "unit": "SQM",
        "default_rate": 450.0,
        "notes": "Design, fabrication, supply and erection of Pre-Engineered Steel Warehouse",
        "dimensions": "As per site layout",
        "sections": "Built-up I-Sections & C/Z Purlins",
        "anchors": "J-Type / L-Type Anchor Bolts",
        "finish": "Epoxy Zinc Phosphate Primer + Enamel Topcoat",
        "custom_specs": [
            {"label": "Roof & Wall Cladding", "value": "50mm Insulated Sandwich Panel"},
            {"label": "Accessories", "value": "Flashing, Gutters & Downspouts"},
        ],
    },
    {
        "name": "Steel Handrail",
        "unit": "LM",
        "default_rate": 280.0,
        "notes": "Fabrication, supply and installation of Mild Steel Handrail",
        "dimensions": "Height 1000 mm",
        "sections": "Pipe 50mm Top Rail, SHS 40x40 Posts",
        "anchors": "Base Plate with Expansion Bolts",
        "finish": "Epoxy Primer + Gloss Paint",
        "custom_specs": [],
    },
    {
        "name": "Steel Gates",
        "unit": "NOS",
        "default_rate": 6500.0,
        "notes": "Fabrication, supply and installation of Heavy Duty Steel Gate",
        "dimensions": "4500X2200 mm",
        "sections": "RHS 80x40x3 mm Frame, SHS 25x25 Pickets",
        "anchors": "Floor Track, Guide Rollers & Hinges",
        "finish": "Red Oxide + Two Coats Enamel",
        "custom_specs": [
            {"label": "Hardware", "value": "Heavy Duty Lockset & Stoppers"},
        ],
    },
    {
        "name": "Steel Shades",
        "unit": "SQM",
        "default_rate": 380.0,
        "notes": "Fabrication, supply and installation of Steel Car Parking / Area Shade",
        "dimensions": "As per site requirement",
        "sections": "Cantilever Steel Columns & Curved Pipes",
        "anchors": "Base Plates with Chemical Anchors",
        "finish": "Galvanized + Epoxy Paint",
        "custom_specs": [
            {"label": "Shade Cover", "value": "HDPE / PVC Fabric"},
        ],
    },
    {
        "name": "Steel Canopy",
        "unit": "SQM",
        "default_rate": 420.0,
        "notes": "Fabrication, supply and installation of Steel Canopy",
        "dimensions": "As per approved drawing",
        "sections": "RHS 100x50x3 mm & SHS 50x50x2 mm",
        "anchors": "Base Plate 10mm with Anchor Bolts",
        "finish": "Galvanized + Epoxy Paint",
        "custom_specs": [
            {"label": "Roofing", "value": "Polycarbonate / Cladding Sheet"},
        ],
    },
]


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


@contextmanager
def get_connection(db_path: str = None):
    path = db_path or get_default_db_path()
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str = None) -> str:
    """Create tables if missing and seed initial settings/sample data once."""
    path = db_path or get_default_db_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with get_connection(path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS clients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                contact_person TEXT DEFAULT '',
                phone TEXT DEFAULT '',
                email TEXT DEFAULT '',
                location TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS catalog_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                unit TEXT NOT NULL DEFAULT 'NOS',
                default_rate REAL NOT NULL DEFAULT 0,
                dimensions TEXT DEFAULT '',
                sections TEXT DEFAULT '',
                anchors TEXT DEFAULT '',
                finish TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                custom_specs_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS quotations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ref_no TEXT NOT NULL UNIQUE,
                doc_title TEXT NOT NULL DEFAULT 'Proposal Offer',
                quote_date TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'draft',
                client_id INTEGER REFERENCES clients(id) ON DELETE SET NULL,
                to_company TEXT NOT NULL DEFAULT '',
                attn_name TEXT DEFAULT '',
                from_company TEXT NOT NULL DEFAULT 'Maaden Steel Works W.L.L.',
                project_name TEXT NOT NULL DEFAULT '',
                location TEXT NOT NULL DEFAULT '',
                subject TEXT NOT NULL DEFAULT '',
                greeting TEXT NOT NULL DEFAULT 'Dear Sir,',
                intro_text TEXT NOT NULL DEFAULT '',
                currency TEXT NOT NULL DEFAULT 'Q.R.',
                discount_amount REAL NOT NULL DEFAULT 0,
                vat_percent REAL NOT NULL DEFAULT 0,
                subtotal REAL NOT NULL DEFAULT 0,
                grand_total REAL NOT NULL DEFAULT 0,
                annexure_title TEXT NOT NULL DEFAULT 'Proposal Validity, Payment, Project period.',
                validity_days INTEGER NOT NULL DEFAULT 10,
                validity_text TEXT NOT NULL DEFAULT '',
                payment_text TEXT NOT NULL DEFAULT '',
                period_days INTEGER NOT NULL DEFAULT 10,
                period_text TEXT NOT NULL DEFAULT '',
                extra_clauses_json TEXT NOT NULL DEFAULT '[]',
                annexure_notes TEXT NOT NULL DEFAULT '',
                signoff_closing TEXT NOT NULL DEFAULT '',
                signatory_name TEXT NOT NULL DEFAULT '',
                signatory_title TEXT NOT NULL DEFAULT '',
                signatory_mobile TEXT NOT NULL DEFAULT '',
                internal_notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS quotation_sections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                quotation_id INTEGER NOT NULL REFERENCES quotations(id) ON DELETE CASCADE,
                sort_order INTEGER NOT NULL DEFAULT 0,
                title TEXT NOT NULL DEFAULT 'Steel Works'
            );

            CREATE TABLE IF NOT EXISTS quotation_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                section_id INTEGER NOT NULL REFERENCES quotation_sections(id) ON DELETE CASCADE,
                sort_order INTEGER NOT NULL DEFAULT 0,
                title TEXT NOT NULL DEFAULT '',
                dimensions TEXT DEFAULT '',
                sections_spec TEXT DEFAULT '',
                anchors TEXT DEFAULT '',
                finish TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                qty REAL NOT NULL DEFAULT 1,
                unit TEXT NOT NULL DEFAULT 'NOS',
                rate REAL NOT NULL DEFAULT 0,
                line_total REAL NOT NULL DEFAULT 0,
                custom_specs_json TEXT NOT NULL DEFAULT '[]'
            );
            """
        )

        # Safe schema migrations for existing user databases
        def _ensure_column(table: str, col: str, col_def: str):
            cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
            if col not in cols:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}")

        _ensure_column("catalog_items", "custom_specs_json", "TEXT NOT NULL DEFAULT '[]'")
        _ensure_column("quotation_items", "custom_specs_json", "TEXT NOT NULL DEFAULT '[]'")
        _ensure_column("quotations", "annexure_notes", "TEXT NOT NULL DEFAULT ''")

        # Ensure all default settings keys exist
        for k, v in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                (k, v),
            )

        # Initialize default password hash once if missing or blank
        pw_row = conn.execute("SELECT value FROM settings WHERE key = 'app_password_hash'").fetchone()
        if not pw_row or not (pw_row["value"] or "").strip():
            conn.execute(
                "INSERT INTO settings (key, value) VALUES ('app_password_hash', ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (hash_password(DEFAULT_APP_PASSWORD),),
            )

        quote_count = conn.execute("SELECT COUNT(*) FROM quotations").fetchone()[0]
        client_count = conn.execute("SELECT COUNT(*) FROM clients").fetchone()[0]

        ts = now_iso()
        # Ensure all core Maaden Steel Works catalog items exist even on existing databases
        for item in DEFAULT_CATALOG_ITEMS:
            exists = conn.execute(
                "SELECT id FROM catalog_items WHERE LOWER(name) = LOWER(?)",
                (item["name"],),
            ).fetchone()
            if not exists:
                conn.execute(
                    """
                    INSERT INTO catalog_items
                        (name, unit, default_rate, dimensions, sections, anchors, finish, notes, custom_specs_json, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item["name"],
                        item["unit"],
                        item["default_rate"],
                        item["dimensions"],
                        item["sections"],
                        item["anchors"],
                        item["finish"],
                        item["notes"],
                        json.dumps(item.get("custom_specs") or [], ensure_ascii=False),
                        ts,
                        ts,
                    ),
                )

        if client_count == 0 and quote_count == 0:
            cur = conn.execute(
                """
                INSERT INTO clients (name, contact_person, phone, email, location, notes, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                ("Shelter Group", "", "", "", "Al Saad, Qatar", "Sample client from initial setup", ts, ts),
            )
            client_id = cur.lastrowid

            q_cur = conn.execute(
                """
                INSERT INTO quotations (
                    ref_no, doc_title, quote_date, status, client_id,
                    to_company, attn_name, from_company, project_name, location, subject,
                    greeting, intro_text, currency, discount_amount, vat_percent, subtotal, grand_total,
                    annexure_title, validity_days, validity_text, payment_text, period_days, period_text,
                    extra_clauses_json, signoff_closing, signatory_name, signatory_title, signatory_mobile,
                    internal_notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "MQS-161126-01",
                    "Proposal Offer",
                    "2026-11-16",
                    "sent",
                    client_id,
                    "Shelter Group",
                    "",
                    "Maaden Steel Works W.L.L.",
                    "Residential Building at Al Saad – Steel Works",
                    "Al Saad, Qatar",
                    "Quotation for fabrication, supplying and installation Steel Works",
                    "Dear Sir,",
                    DEFAULT_SETTINGS["default_intro"],
                    "Q.R.",
                    0.0,
                    0.0,
                    1800.0,
                    1800.0,
                    "Proposal Validity, Payment, Project period.",
                    10,
                    DEFAULT_SETTINGS["default_validity_text"],
                    "100% Cash Payment.",
                    10,
                    DEFAULT_SETTINGS["default_period_text"],
                    "[]",
                    DEFAULT_SETTINGS["signoff_closing"],
                    DEFAULT_SETTINGS["signatory_name"],
                    DEFAULT_SETTINGS["signatory_title"],
                    DEFAULT_SETTINGS["signatory_mobile"],
                    "Initial sample quotation matching reference layout",
                    ts,
                    ts,
                ),
            )
            qid = q_cur.lastrowid
            s_cur = conn.execute(
                "INSERT INTO quotation_sections (quotation_id, sort_order, title) VALUES (?, ?, ?)",
                (qid, 0, "Steel Works"),
            )
            sid = s_cur.lastrowid
            conn.execute(
                """
                INSERT INTO quotation_items
                    (section_id, sort_order, title, dimensions, sections_spec, anchors, finish, notes, qty, unit, rate, line_total)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sid,
                    0,
                    "Steel Frame",
                    "3330X1200 mm",
                    "SHS20X1.5",
                    "Expansion Bolts",
                    "Epoxy Primer",
                    "",
                    1.0,
                    "NOS",
                    1800.0,
                    1800.0,
                ),
            )

        conn.commit()
    return path


def next_ref_for_date(conn: sqlite3.Connection, quote_date_iso: str, prefix: str = None) -> str:
    """Generate next sequential REF like MQS-DDMMYY-01 for the given YYYY-MM-DD date."""
    if not prefix:
        row = conn.execute("SELECT value FROM settings WHERE key = 'ref_prefix'").fetchone()
        prefix = (row["value"] if row else "MQS").strip() or "MQS"

    try:
        dt = datetime.strptime(quote_date_iso[:10], "%Y-%m-%d")
    except ValueError:
        dt = datetime.now()

    date_token = dt.strftime("%d%m%y")
    base = f"{prefix}-{date_token}-"
    rows = conn.execute(
        "SELECT ref_no FROM quotations WHERE ref_no LIKE ?",
        (f"{base}%",),
    ).fetchall()

    max_seq = 0
    for r in rows:
        tail = r["ref_no"][len(base):]
        if tail.isdigit():
            max_seq = max(max_seq, int(tail))
    return f"{base}{max_seq + 1:02d}"


def get_settings(conn: sqlite3.Connection, include_secrets: bool = False) -> dict:
    rows = conn.execute("SELECT key, value FROM settings").fetchall()
    result = dict(DEFAULT_SETTINGS)
    for r in rows:
        result[r["key"]] = r["value"]
    if not include_secrets:
        result.pop("app_password_hash", None)
    return result


def save_settings(conn: sqlite3.Connection, data: dict) -> dict:
    protected = {"app_password_hash"}
    for k, v in data.items():
        if k in DEFAULT_SETTINGS and k not in protected:
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (k, "" if v is None else str(v)),
            )
    conn.commit()
    return get_settings(conn)


def check_app_password(conn: sqlite3.Connection, password: str) -> bool:
    s = get_settings(conn, include_secrets=True)
    return verify_password(password, s.get("app_password_hash", ""))


def change_app_password(conn: sqlite3.Connection, current_password: str, new_password: str) -> None:
    if len(new_password or "") < 4:
        raise ValueError("New password must be at least 4 characters.")
    if not check_app_password(conn, current_password):
        raise ValueError("Current password is incorrect.")
    conn.execute(
        "INSERT INTO settings (key, value) VALUES ('app_password_hash', ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (hash_password(new_password),),
    )
    conn.commit()


def _hydrate_quotation(conn: sqlite3.Connection, row: sqlite3.Row) -> dict:
    q = dict(row)
    try:
        q["extra_clauses"] = json.loads(q.pop("extra_clauses_json", "[]") or "[]")
    except json.JSONDecodeError:
        q["extra_clauses"] = []

    if not (q.get("annexure_notes") or "").strip() and q["extra_clauses"]:
        lines = []
        for c in q["extra_clauses"]:
            body = (c.get("body") or "").strip()
            title = (c.get("title") or "").strip()
            if body and title and title.lower() != "note":
                lines.append(f"{title}: {body}")
            elif body:
                lines.append(body)
        q["annexure_notes"] = "\n".join(lines)

    sec_rows = conn.execute(
        "SELECT * FROM quotation_sections WHERE quotation_id = ? ORDER BY sort_order ASC, id ASC",
        (q["id"],),
    ).fetchall()

    sections = []
    for s in sec_rows:
        item_rows = conn.execute(
            "SELECT * FROM quotation_items WHERE section_id = ? ORDER BY sort_order ASC, id ASC",
            (s["id"],),
        ).fetchall()
        items = []
        sec_total = 0.0
        for it in item_rows:
            d = dict(it)
            try:
                d["custom_specs"] = json.loads(d.pop("custom_specs_json", "[]") or "[]")
            except json.JSONDecodeError:
                d["custom_specs"] = []
            sec_total += float(d["line_total"] or 0)
            items.append(d)
        sections.append(
            {
                "id": s["id"],
                "sort_order": s["sort_order"],
                "title": s["title"],
                "section_total": round(sec_total, 2),
                "items": items,
            }
        )
    q["sections"] = sections
    return q


def list_quotations(conn: sqlite3.Connection, search: str = "", status: str = "") -> list:
    sql = """
        SELECT q.*,
               (SELECT COUNT(*) FROM quotation_items qi
                JOIN quotation_sections qs ON qi.section_id = qs.id
                WHERE qs.quotation_id = q.id) AS item_count
        FROM quotations q
        WHERE 1=1
    """
    params = []
    if status and status != "all":
        sql += " AND q.status = ?"
        params.append(status)
    if search:
        like = f"%{search.strip()}%"
        sql += " AND (q.ref_no LIKE ? OR q.to_company LIKE ? OR q.project_name LIKE ? OR q.subject LIKE ?)"
        params.extend([like, like, like, like])
    sql += " ORDER BY q.quote_date DESC, q.id DESC"
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def get_quotation(conn: sqlite3.Connection, qid: int) -> dict:
    row = conn.execute("SELECT * FROM quotations WHERE id = ?", (qid,)).fetchone()
    if not row:
        return None
    return _hydrate_quotation(conn, row)


def _compute_totals(payload: dict):
    sections = payload.get("sections") or []
    subtotal = 0.0
    normalized_sections = []
    for s_idx, sec in enumerate(sections):
        items_out = []
        for i_idx, item in enumerate(sec.get("items") or []):
            qty = float(item.get("qty") or 0)
            rate = float(item.get("rate") or 0)
            line_total = round(qty * rate, 2)
            subtotal += line_total
            custom_specs = [
                {"label": (sp.get("label") or "").strip(), "value": (sp.get("value") or "").strip()}
                for sp in (item.get("custom_specs") or [])
                if (sp.get("label") or "").strip() or (sp.get("value") or "").strip()
            ]
            items_out.append(
                {
                    "title": (item.get("title") or "").strip(),
                    "dimensions": (item.get("dimensions") or "").strip(),
                    "sections_spec": (item.get("sections_spec") or "").strip(),
                    "anchors": (item.get("anchors") or "").strip(),
                    "finish": (item.get("finish") or "").strip(),
                    "notes": (item.get("notes") or "").strip(),
                    "custom_specs": custom_specs,
                    "qty": qty,
                    "unit": (item.get("unit") or "NOS").strip() or "NOS",
                    "rate": rate,
                    "line_total": line_total,
                    "sort_order": i_idx,
                }
            )
        normalized_sections.append(
            {
                "title": (sec.get("title") or "Steel Works").strip() or "Steel Works",
                "sort_order": s_idx,
                "items": items_out,
            }
        )

    subtotal = round(subtotal, 2)
    discount = max(0.0, float(payload.get("discount_amount") or 0))
    vat_percent = max(0.0, float(payload.get("vat_percent") or 0))
    after_discount = max(0.0, subtotal - discount)
    grand_total = round(after_discount * (1.0 + vat_percent / 100.0), 2)
    return normalized_sections, subtotal, discount, vat_percent, grand_total


def upsert_client_by_name(conn: sqlite3.Connection, name: str, location: str = "") -> int:
    clean = (name or "").strip()
    if not clean:
        return None
    row = conn.execute("SELECT id FROM clients WHERE LOWER(name) = LOWER(?)", (clean,)).fetchone()
    if row:
        return row["id"]
    ts = now_iso()
    cur = conn.execute(
        """
        INSERT INTO clients (name, contact_person, phone, email, location, notes, created_at, updated_at)
        VALUES (?, '', '', '', ?, '', ?, ?)
        """,
        (clean, location or "", ts, ts),
    )
    return cur.lastrowid


def save_quotation(conn: sqlite3.Connection, payload: dict, qid: int = None) -> dict:
    ts = now_iso()
    settings = get_settings(conn)
    quote_date = (payload.get("quote_date") or datetime.now().strftime("%Y-%m-%d"))[:10]
    ref_no = (payload.get("ref_no") or "").strip()
    if not ref_no:
        ref_no = next_ref_for_date(conn, quote_date)

    to_company = (payload.get("to_company") or "").strip()
    location = (payload.get("location") if "location" in payload else settings["default_location"]) or ""
    location = location.strip()
    client_id = payload.get("client_id")
    if not client_id and to_company:
        client_id = upsert_client_by_name(conn, to_company, location)

    normalized_sections, subtotal, discount, vat_percent, grand_total = _compute_totals(payload)
    extra_clauses = payload.get("extra_clauses") or []
    extra_json = json.dumps(extra_clauses, ensure_ascii=False)

    def _text(key: str, default_key: str = None, fallback: str = "") -> str:
        if key in payload and payload[key] is not None:
            return str(payload[key]).strip()
        if default_key:
            return str(settings.get(default_key, fallback)).strip()
        return fallback

    fields = (
        ref_no,
        _text("doc_title", fallback="Proposal Offer") or "Proposal Offer",
        quote_date,
        _text("status", fallback="draft") or "draft",
        client_id,
        to_company,
        _text("attn_name"),
        _text("from_company", "company_name", "Maaden Steel Works W.L.L."),
        _text("project_name"),
        location,
        _text("subject"),
        _text("greeting", "default_greeting", "Dear Sir,"),
        _text("intro_text", "default_intro"),
        _text("currency", "currency_symbol", "Q.R.") or "Q.R.",
        discount,
        vat_percent,
        subtotal,
        grand_total,
        _text("annexure_title", fallback="Proposal Validity, Payment, Project period."),
        int(payload.get("validity_days") or settings.get("default_validity_days") or 10),
        _text("validity_text", "default_validity_text"),
        _text("payment_text", "default_payment_text"),
        int(payload.get("period_days") or settings.get("default_period_days") or 10),
        _text("period_text", "default_period_text"),
        extra_json,
        _text("annexure_notes"),
        _text("signoff_closing", "signoff_closing"),
        _text("signatory_name", "signatory_name"),
        _text("signatory_title", "signatory_title"),
        _text("signatory_mobile", "signatory_mobile"),
        _text("internal_notes"),
    )

    if qid is None:
        cur = conn.execute(
            """
            INSERT INTO quotations (
                ref_no, doc_title, quote_date, status, client_id,
                to_company, attn_name, from_company, project_name, location, subject,
                greeting, intro_text, currency, discount_amount, vat_percent, subtotal, grand_total,
                annexure_title, validity_days, validity_text, payment_text, period_days, period_text,
                extra_clauses_json, annexure_notes, signoff_closing, signatory_name, signatory_title, signatory_mobile,
                internal_notes, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            fields + (ts, ts),
        )
        qid = cur.lastrowid
    else:
        conn.execute(
            """
            UPDATE quotations SET
                ref_no=?, doc_title=?, quote_date=?, status=?, client_id=?,
                to_company=?, attn_name=?, from_company=?, project_name=?, location=?, subject=?,
                greeting=?, intro_text=?, currency=?, discount_amount=?, vat_percent=?, subtotal=?, grand_total=?,
                annexure_title=?, validity_days=?, validity_text=?, payment_text=?, period_days=?, period_text=?,
                extra_clauses_json=?, annexure_notes=?, signoff_closing=?, signatory_name=?, signatory_title=?, signatory_mobile=?,
                internal_notes=?, updated_at=?
            WHERE id=?
            """,
            fields + (ts, qid),
        )
        conn.execute("DELETE FROM quotation_sections WHERE quotation_id = ?", (qid,))

    for sec in normalized_sections:
        scur = conn.execute(
            "INSERT INTO quotation_sections (quotation_id, sort_order, title) VALUES (?, ?, ?)",
            (qid, sec["sort_order"], sec["title"]),
        )
        sid = scur.lastrowid
        for it in sec["items"]:
            conn.execute(
                """
                INSERT INTO quotation_items
                    (section_id, sort_order, title, dimensions, sections_spec, anchors, finish, notes, custom_specs_json, qty, unit, rate, line_total)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sid,
                    it["sort_order"],
                    it["title"],
                    it["dimensions"],
                    it["sections_spec"],
                    it["anchors"],
                    it["finish"],
                    it["notes"],
                    json.dumps(it.get("custom_specs") or [], ensure_ascii=False),
                    it["qty"],
                    it["unit"],
                    it["rate"],
                    it["line_total"],
                ),
            )

    conn.commit()
    return get_quotation(conn, qid)


def duplicate_quotation(conn: sqlite3.Connection, qid: int) -> dict:
    src = get_quotation(conn, qid)
    if not src:
        return None
    today_iso = datetime.now().strftime("%Y-%m-%d")
    src.pop("id", None)
    src["quote_date"] = today_iso
    src["ref_no"] = next_ref_for_date(conn, today_iso)
    src["status"] = "draft"
    return save_quotation(conn, src, qid=None)


def delete_quotation(conn: sqlite3.Connection, qid: int) -> bool:
    cur = conn.execute("DELETE FROM quotations WHERE id = ?", (qid,))
    conn.commit()
    return cur.rowcount > 0


def list_clients(conn: sqlite3.Connection, search: str = "") -> list:
    if search.strip():
        like = f"%{search.strip()}%"
        rows = conn.execute(
            """
            SELECT * FROM clients
            WHERE name LIKE ? OR contact_person LIKE ? OR phone LIKE ? OR location LIKE ?
            ORDER BY name COLLATE NOCASE ASC
            """,
            (like, like, like, like),
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM clients ORDER BY name COLLATE NOCASE ASC").fetchall()
    return [dict(r) for r in rows]


def save_client(conn: sqlite3.Connection, data: dict, cid: int = None) -> dict:
    ts = now_iso()
    fields = (
        (data.get("name") or "").strip(),
        (data.get("contact_person") or "").strip(),
        (data.get("phone") or "").strip(),
        (data.get("email") or "").strip(),
        (data.get("location") or "").strip(),
        (data.get("notes") or "").strip(),
    )
    if not fields[0]:
        raise ValueError("Client name is required")

    if cid is None:
        cur = conn.execute(
            """
            INSERT INTO clients (name, contact_person, phone, email, location, notes, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            fields + (ts, ts),
        )
        cid = cur.lastrowid
    else:
        conn.execute(
            """
            UPDATE clients
            SET name=?, contact_person=?, phone=?, email=?, location=?, notes=?, updated_at=?
            WHERE id=?
            """,
            fields + (ts, cid),
        )
    conn.commit()
    row = conn.execute("SELECT * FROM clients WHERE id = ?", (cid,)).fetchone()
    return dict(row) if row else None


def delete_client(conn: sqlite3.Connection, cid: int) -> bool:
    cur = conn.execute("DELETE FROM clients WHERE id = ?", (cid,))
    conn.commit()
    return cur.rowcount > 0


def _hydrate_catalog_row(row: sqlite3.Row) -> dict:
    d = dict(row)
    try:
        d["custom_specs"] = json.loads(d.pop("custom_specs_json", "[]") or "[]")
    except json.JSONDecodeError:
        d["custom_specs"] = []
    return d


def list_catalog_items(conn: sqlite3.Connection, search: str = "") -> list:
    if search.strip():
        like = f"%{search.strip()}%"
        rows = conn.execute(
            """
            SELECT * FROM catalog_items
            WHERE name LIKE ? OR dimensions LIKE ? OR sections LIKE ? OR finish LIKE ? OR notes LIKE ?
            ORDER BY name COLLATE NOCASE ASC
            """,
            (like, like, like, like, like),
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM catalog_items ORDER BY name COLLATE NOCASE ASC").fetchall()
    return [_hydrate_catalog_row(r) for r in rows]


def save_catalog_item(conn: sqlite3.Connection, data: dict, item_id: int = None) -> dict:
    ts = now_iso()
    custom_specs = [
        {"label": (sp.get("label") or "").strip(), "value": (sp.get("value") or "").strip()}
        for sp in (data.get("custom_specs") or [])
        if (sp.get("label") or "").strip() or (sp.get("value") or "").strip()
    ]
    fields = (
        (data.get("name") or "").strip(),
        (data.get("unit") or "NOS").strip() or "NOS",
        float(data.get("default_rate") or 0),
        (data.get("dimensions") or "").strip(),
        (data.get("sections") or "").strip(),
        (data.get("anchors") or "").strip(),
        (data.get("finish") or "").strip(),
        (data.get("notes") or "").strip(),
        json.dumps(custom_specs, ensure_ascii=False),
    )
    if not fields[0]:
        raise ValueError("Item name is required")

    if item_id is None:
        cur = conn.execute(
            """
            INSERT INTO catalog_items
                (name, unit, default_rate, dimensions, sections, anchors, finish, notes, custom_specs_json, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            fields + (ts, ts),
        )
        item_id = cur.lastrowid
    else:
        conn.execute(
            """
            UPDATE catalog_items
            SET name=?, unit=?, default_rate=?, dimensions=?, sections=?, anchors=?, finish=?, notes=?, custom_specs_json=?, updated_at=?
            WHERE id=?
            """,
            fields + (ts, item_id),
        )
    conn.commit()
    row = conn.execute("SELECT * FROM catalog_items WHERE id = ?", (item_id,)).fetchone()
    return _hydrate_catalog_row(row) if row else None


def delete_catalog_item(conn: sqlite3.Connection, item_id: int) -> bool:
    cur = conn.execute("DELETE FROM catalog_items WHERE id = ?", (item_id,))
    conn.commit()
    return cur.rowcount > 0


def export_backup_bytes(db_path: str = None) -> bytes:
    """Create a consistent SQLite snapshot and return its raw .db bytes."""
    import tempfile

    src_path = db_path or get_default_db_path()
    with tempfile.TemporaryDirectory(prefix="maaden_bkp_") as tmpdir:
        snap_path = os.path.join(tmpdir, "backup.db")
        src = sqlite3.connect(src_path)
        dst = sqlite3.connect(snap_path)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        with open(snap_path, "rb") as fh:
            return fh.read()


def restore_backup_bytes(db_path: str, raw_bytes: bytes) -> dict:
    """Validate an uploaded SQLite .db backup and safely restore it into db_path."""
    import tempfile

    if not raw_bytes or not raw_bytes.startswith(b"SQLite format 3\x00"):
        raise ValueError("Invalid backup file. Please select a valid Maaden .db backup file.")

    required_tables = {
        "settings",
        "clients",
        "catalog_items",
        "quotations",
        "quotation_sections",
        "quotation_items",
    }

    with tempfile.TemporaryDirectory(prefix="maaden_rst_") as tmpdir:
        cand_path = os.path.join(tmpdir, "candidate.db")
        with open(cand_path, "wb") as fh:
            fh.write(raw_bytes)

        cand = sqlite3.connect(cand_path)
        try:
            integrity = cand.execute("PRAGMA integrity_check").fetchone()
            if not integrity or integrity[0] != "ok":
                raise ValueError("Backup database failed integrity check.")

            tables = {
                r[0]
                for r in cand.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            }
            missing = required_tables - tables
            if missing:
                raise ValueError(f"Backup file is missing required tables: {', '.join(sorted(missing))}")

            dst = sqlite3.connect(db_path)
            try:
                cand.backup(dst)
            finally:
                dst.close()
        finally:
            cand.close()

    init_db(db_path)
    with get_connection(db_path) as conn:
        q_count = conn.execute("SELECT COUNT(*) FROM quotations").fetchone()[0]
    return {"ok": True, "quotations_count": q_count}


