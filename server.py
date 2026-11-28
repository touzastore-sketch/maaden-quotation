"""HTTP API server, static file host, and A4 PDF generator for Maaden Quotation Studio."""

import json
import logging
import mimetypes
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from db import (
    change_app_password,
    check_app_password,
    delete_catalog_item,
    delete_client,
    delete_quotation,
    duplicate_quotation,
    export_backup_bytes,
    get_connection,
    get_default_db_path,
    get_quotation,
    get_settings,
    init_db,
    list_catalog_items,
    list_clients,
    list_quotations,
    next_ref_for_date,
    restore_backup_bytes,
    save_catalog_item,
    save_client,
    save_quotation,
    save_settings,
)
from number_to_words import amount_to_qr_words
from quotation_renderer import build_quotation_html


def get_bundle_root() -> str:
    """Return resource root both in normal source mode and PyInstaller frozen .exe."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))


def find_all_browser_binaries() -> list:
    """Locate all installed Chromium-based browsers (Edge, Chrome, etc.) in priority order."""
    candidates = [os.environ.get("MAADEN_BROWSER_BIN", "")]
    if sys.platform == "win32":
        prog86 = os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")
        prog = os.environ.get("PROGRAMFILES", r"C:\Program Files")
        local = os.environ.get("LOCALAPPDATA", "")
        candidates.extend(
            [
                os.path.join(prog86, r"Microsoft\Edge\Application\msedge.exe"),
                os.path.join(prog, r"Microsoft\Edge\Application\msedge.exe"),
                os.path.join(prog, r"Google\Chrome\Application\chrome.exe"),
                os.path.join(prog86, r"Google\Chrome\Application\chrome.exe"),
                os.path.join(local, r"Google\Chrome\Application\chrome.exe") if local else "",
                shutil.which("msedge") or "",
                shutil.which("chrome") or "",
            ]
        )
    elif sys.platform == "darwin":
        candidates.extend(
            [
                "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                "/Applications/Chromium.app/Contents/MacOS/Chromium",
                "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
                shutil.which("google-chrome") or "",
                shutil.which("chromium") or "",
            ]
        )
    else:
        candidates.extend(
            [
                shutil.which("google-chrome") or "",
                shutil.which("chromium") or "",
                shutil.which("chromium-browser") or "",
                shutil.which("microsoft-edge") or "",
            ]
        )

    found = []
    seen = set()
    for path in candidates:
        if path and os.path.exists(path):
            norm = os.path.normcase(os.path.abspath(path))
            if norm not in seen:
                seen.add(norm)
                found.append(path)
    return found


def find_browser_binary() -> str:
    browsers = find_all_browser_binaries()
    return browsers[0] if browsers else ""


def render_pdf_bytes(quotation: dict, settings: dict, assets_dir: str) -> bytes:
    """Render an A4 PDF using Edge/Chrome headless, falling back to pure-Python ReportLab."""
    browsers = find_all_browser_binaries()
    html_content = build_quotation_html(quotation, settings, assets_dir, for_print=True)
    errors = []

    if browsers:
        tmpdir = tempfile.mkdtemp(prefix="maaden_pdf_")
        try:
            html_path = os.path.join(tmpdir, "quotation.html")
            with open(html_path, "w", encoding="utf-8") as fh:
                fh.write(html_content)

            file_url = "file:///" + os.path.abspath(html_path).replace("\\", "/").lstrip("/")
            kwargs = {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE, "timeout": 35}
            if sys.platform == "win32":
                kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)

            for b_idx, browser in enumerate(browsers):
                for mode_idx, headless_flag in enumerate(["--headless=new", "--headless"]):
                    pdf_path = os.path.join(tmpdir, f"quotation_{b_idx}_{mode_idx}.pdf")
                    user_data_dir = os.path.join(tmpdir, f"profile_{b_idx}_{mode_idx}")
                    os.makedirs(user_data_dir, exist_ok=True)
                    cmd = [
                        browser,
                        headless_flag,
                        "--disable-gpu",
                        "--no-sandbox",
                        "--disable-dev-shm-usage",
                        "--no-first-run",
                        "--no-default-browser-check",
                        f"--user-data-dir={user_data_dir}",
                        "--no-pdf-header-footer",
                        "--print-to-pdf-no-header",
                        f"--print-to-pdf={pdf_path}",
                        file_url,
                    ]
                    try:
                        proc = subprocess.run(cmd, **kwargs)
                        if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 1000:
                            with open(pdf_path, "rb") as fh:
                                return fh.read()
                        stderr_txt = proc.stderr.decode("utf-8", errors="ignore").strip()
                        stdout_txt = proc.stdout.decode("utf-8", errors="ignore").strip()
                        errors.append(
                            f"{os.path.basename(browser)} ({headless_flag}) rc={proc.returncode}: "
                            f"{stderr_txt or stdout_txt or 'no PDF produced'}"
                        )
                    except Exception as exc:
                        errors.append(f"{os.path.basename(browser)} ({headless_flag}) exception: {exc}")
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    # Automatic offline fallback via ReportLab (never fails due to Windows Edge/Chrome issues)
    if errors:
        logging.warning("Headless browser PDF failed (%s); using ReportLab fallback.", " | ".join(errors))
    try:
        from pdf_fallback import generate_pdf_bytes

        return generate_pdf_bytes(quotation, settings, assets_dir)
    except ImportError as imp_err:
        if errors:
            raise RuntimeError(f"Failed to generate PDF: {' | '.join(errors)}") from imp_err
        raise RuntimeError(
            "Microsoft Edge/Chrome failed or was not found, and ReportLab fallback is not installed."
        ) from imp_err


def make_handler(db_path: str, bundle_root: str):
    public_dir = os.path.join(bundle_root, "public")
    assets_dir = os.path.join(bundle_root, "assets")
    unlocked_tokens = set()

    class RequestHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _is_authorized(self, qs: dict) -> bool:
            with get_connection(db_path) as conn:
                settings = get_settings(conn)
            if settings.get("app_lock_enabled", "1") != "1":
                return True
            token = (self.headers.get("X-Auth-Token") or (qs.get("token", [""])[0] if qs else "")).strip()
            return bool(token and token in unlocked_tokens)

        def _require_auth(self, qs: dict = None) -> bool:
            if self._is_authorized(qs or {}):
                return True
            self._send_json({"error": "Authentication required", "locked": True}, HTTPStatus.UNAUTHORIZED)
            return False

        def log_message(self, format, *args):
            # Quiet server logging unless debugging
            if os.environ.get("MAADEN_DEBUG"):
                super().log_message(format, *args)

        def _send_json(self, payload, status=HTTPStatus.OK):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_bytes(self, data: bytes, content_type: str, status=HTTPStatus.OK, extra_headers=None):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            if extra_headers:
                for k, v in extra_headers.items():
                    self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def _read_json(self) -> dict:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length > 0 else b"{}"
            return json.loads(raw.decode("utf-8"))

        def _serve_file(self, base_dir: str, rel_path: str):
            safe = os.path.normpath(rel_path).lstrip("/\\")
            full_path = os.path.abspath(os.path.join(base_dir, safe))
            if not full_path.startswith(os.path.abspath(base_dir)) or not os.path.isfile(full_path):
                self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)
                return
            mime, _ = mimetypes.guess_type(full_path)
            with open(full_path, "rb") as fh:
                data = fh.read()
            self._send_bytes(data, mime or "application/octet-stream", extra_headers={"Cache-Control": "no-store"})

        def do_GET(self):
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)

            try:
                if path == "/api/health":
                    self._send_json(
                        {
                            "ok": True,
                            "db_path": db_path,
                            "browser": find_browser_binary(),
                        }
                    )
                    return

                if path == "/api/auth/status":
                    with get_connection(db_path) as conn:
                        s = get_settings(conn)
                    lock_enabled = s.get("app_lock_enabled", "1") == "1"
                    self._send_json(
                        {
                            "lock_enabled": lock_enabled,
                            "unlocked": self._is_authorized(qs),
                        }
                    )
                    return

                if path.startswith("/api/") and not self._require_auth(qs):
                    return

                if path == "/api/settings":
                    with get_connection(db_path) as conn:
                        self._send_json(get_settings(conn))
                    return

                if path == "/api/backup":
                    data = export_backup_bytes(db_path)
                    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    self._send_bytes(
                        data,
                        "application/octet-stream",
                        extra_headers={
                            "Content-Disposition": f'attachment; filename="maaden_backup_{stamp}.db"',
                            "Cache-Control": "no-store",
                        },
                    )
                    return

                if path == "/api/next-ref":
                    date_val = (qs.get("date", [""])[0] or "").strip()
                    with get_connection(db_path) as conn:
                        self._send_json({"ref_no": next_ref_for_date(conn, date_val)})
                    return

                if path == "/api/number-to-words":
                    amt = qs.get("amount", ["0"])[0]
                    cur = qs.get("currency", ["Q.R."])[0]
                    self._send_json({"words": amount_to_qr_words(amt, currency_label=cur)})
                    return

                if path == "/api/quotations":
                    search = qs.get("search", [""])[0]
                    status = qs.get("status", [""])[0]
                    with get_connection(db_path) as conn:
                        self._send_json({"items": list_quotations(conn, search=search, status=status)})
                    return

                m = re.fullmatch(r"/api/quotations/(\d+)", path)
                if m:
                    qid = int(m.group(1))
                    with get_connection(db_path) as conn:
                        q = get_quotation(conn, qid)
                    if not q:
                        self._send_json({"error": "Quotation not found"}, HTTPStatus.NOT_FOUND)
                        return
                    self._send_json(q)
                    return

                m = re.fullmatch(r"/api/quotations/(\d+)/preview", path)
                if m:
                    qid = int(m.group(1))
                    with get_connection(db_path) as conn:
                        q = get_quotation(conn, qid)
                        settings = get_settings(conn)
                    if not q:
                        self._send_json({"error": "Quotation not found"}, HTTPStatus.NOT_FOUND)
                        return
                    html_doc = build_quotation_html(q, settings, assets_dir, for_print=False)
                    self._send_bytes(html_doc.encode("utf-8"), "text/html; charset=utf-8")
                    return

                m = re.fullmatch(r"/api/quotations/(\d+)/pdf", path)
                if m:
                    qid = int(m.group(1))
                    inline = qs.get("inline", ["0"])[0] == "1"
                    with get_connection(db_path) as conn:
                        q = get_quotation(conn, qid)
                        settings = get_settings(conn)
                    if not q:
                        self._send_json({"error": "Quotation not found"}, HTTPStatus.NOT_FOUND)
                        return
                    pdf_bytes = render_pdf_bytes(q, settings, assets_dir)
                    safe_ref = re.sub(r"[^A-Za-z0-9._-]+", "_", q.get("ref_no") or f"Quotation_{qid}")
                    disp = "inline" if inline else "attachment"
                    self._send_bytes(
                        pdf_bytes,
                        "application/pdf",
                        extra_headers={
                            "Content-Disposition": f'{disp}; filename="{safe_ref}.pdf"',
                            "Cache-Control": "no-store",
                        },
                    )
                    return

                if path == "/api/clients":
                    search = qs.get("search", [""])[0]
                    with get_connection(db_path) as conn:
                        self._send_json({"items": list_clients(conn, search=search)})
                    return

                if path == "/api/catalog":
                    search = qs.get("search", [""])[0]
                    with get_connection(db_path) as conn:
                        self._send_json({"items": list_catalog_items(conn, search=search)})
                    return

                if path.startswith("/assets/"):
                    self._serve_file(assets_dir, path[len("/assets/"):])
                    return

                if path == "/" or path == "/index.html":
                    self._serve_file(public_dir, "index.html")
                    return

                self._serve_file(public_dir, path.lstrip("/"))

            except Exception as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)

        def do_POST(self):
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)
            try:
                if path == "/api/auth/login":
                    payload = self._read_json()
                    pw = payload.get("password") or ""
                    with get_connection(db_path) as conn:
                        ok = check_app_password(conn, pw)
                    if not ok:
                        self._send_json({"error": "Incorrect password."}, HTTPStatus.UNAUTHORIZED)
                        return
                    token = secrets.token_urlsafe(32)
                    unlocked_tokens.add(token)
                    self._send_json({"ok": True, "token": token})
                    return

                if path == "/api/auth/logout":
                    token = (self.headers.get("X-Auth-Token") or "").strip()
                    unlocked_tokens.discard(token)
                    self._send_json({"ok": True})
                    return

                if path.startswith("/api/") and not self._require_auth(qs):
                    return

                if path == "/api/auth/change-password":
                    payload = self._read_json()
                    with get_connection(db_path) as conn:
                        change_app_password(
                            conn,
                            payload.get("current_password") or "",
                            payload.get("new_password") or "",
                        )
                    self._send_json({"ok": True})
                    return

                if path == "/api/preview-html":
                    payload = self._read_json()
                    with get_connection(db_path) as conn:
                        settings = get_settings(conn)
                    # Compute live line/section totals without persisting
                    sections = payload.get("sections") or []
                    subtotal = 0.0
                    for sec in sections:
                        sec_total = 0.0
                        for it in sec.get("items") or []:
                            lt = round(float(it.get("qty") or 0) * float(it.get("rate") or 0), 2)
                            it["line_total"] = lt
                            sec_total += lt
                        sec["section_total"] = round(sec_total, 2)
                        subtotal += sec_total
                    discount = max(0.0, float(payload.get("discount_amount") or 0))
                    vat_pct = max(0.0, float(payload.get("vat_percent") or 0))
                    payload["subtotal"] = round(subtotal, 2)
                    payload["grand_total"] = round(max(0.0, subtotal - discount) * (1.0 + vat_pct / 100.0), 2)
                    html_doc = build_quotation_html(payload, settings, assets_dir, for_print=False)
                    self._send_bytes(html_doc.encode("utf-8"), "text/html; charset=utf-8")
                    return

                if path == "/api/quotations":
                    payload = self._read_json()
                    with get_connection(db_path) as conn:
                        q = save_quotation(conn, payload, qid=None)
                    self._send_json(q, HTTPStatus.CREATED)
                    return

                m = re.fullmatch(r"/api/quotations/(\d+)/duplicate", path)
                if m:
                    qid = int(m.group(1))
                    with get_connection(db_path) as conn:
                        dup = duplicate_quotation(conn, qid)
                    if not dup:
                        self._send_json({"error": "Quotation not found"}, HTTPStatus.NOT_FOUND)
                        return
                    self._send_json(dup, HTTPStatus.CREATED)
                    return

                if path == "/api/clients":
                    payload = self._read_json()
                    with get_connection(db_path) as conn:
                        c = save_client(conn, payload, cid=None)
                    self._send_json(c, HTTPStatus.CREATED)
                    return

                if path == "/api/catalog":
                    payload = self._read_json()
                    with get_connection(db_path) as conn:
                        item = save_catalog_item(conn, payload, item_id=None)
                    self._send_json(item, HTTPStatus.CREATED)
                    return

                if path == "/api/restore":
                    length = int(self.headers.get("Content-Length") or 0)
                    if length <= 0 or length > 50 * 1024 * 1024:
                        raise ValueError("Invalid backup file size.")
                    raw = self.rfile.read(length)
                    result = restore_backup_bytes(db_path, raw)
                    self._send_json(result)
                    return

                self._send_json({"error": "Endpoint not found"}, HTTPStatus.NOT_FOUND)
            except Exception as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)

        def do_PUT(self):
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)
            try:
                if path.startswith("/api/") and not self._require_auth(qs):
                    return
                if path == "/api/settings":
                    payload = self._read_json()
                    with get_connection(db_path) as conn:
                        updated = save_settings(conn, payload)
                    self._send_json(updated)
                    return

                m = re.fullmatch(r"/api/quotations/(\d+)", path)
                if m:
                    qid = int(m.group(1))
                    payload = self._read_json()
                    with get_connection(db_path) as conn:
                        q = save_quotation(conn, payload, qid=qid)
                    self._send_json(q)
                    return

                m = re.fullmatch(r"/api/clients/(\d+)", path)
                if m:
                    cid = int(m.group(1))
                    payload = self._read_json()
                    with get_connection(db_path) as conn:
                        c = save_client(conn, payload, cid=cid)
                    self._send_json(c)
                    return

                m = re.fullmatch(r"/api/catalog/(\d+)", path)
                if m:
                    item_id = int(m.group(1))
                    payload = self._read_json()
                    with get_connection(db_path) as conn:
                        item = save_catalog_item(conn, payload, item_id=item_id)
                    self._send_json(item)
                    return

                self._send_json({"error": "Endpoint not found"}, HTTPStatus.NOT_FOUND)
            except Exception as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)

        def do_DELETE(self):
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)
            try:
                if path.startswith("/api/") and not self._require_auth(qs):
                    return
                m = re.fullmatch(r"/api/quotations/(\d+)", path)
                if m:
                    qid = int(m.group(1))
                    with get_connection(db_path) as conn:
                        ok = delete_quotation(conn, qid)
                    self._send_json({"deleted": ok})
                    return

                m = re.fullmatch(r"/api/clients/(\d+)", path)
                if m:
                    cid = int(m.group(1))
                    with get_connection(db_path) as conn:
                        ok = delete_client(conn, cid)
                    self._send_json({"deleted": ok})
                    return

                m = re.fullmatch(r"/api/catalog/(\d+)", path)
                if m:
                    item_id = int(m.group(1))
                    with get_connection(db_path) as conn:
                        ok = delete_catalog_item(conn, item_id)
                    self._send_json({"deleted": ok})
                    return

                self._send_json({"error": "Endpoint not found"}, HTTPStatus.NOT_FOUND)
            except Exception as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)

    return RequestHandler


def start_server(port: int = 0, db_path: str = None):
    resolved_db = init_db(db_path or get_default_db_path())
    bundle_root = get_bundle_root()
    handler_cls = make_handler(resolved_db, bundle_root)
    server = ThreadingHTTPServer(("127.0.0.1", port), handler_cls)
    return server, resolved_db, bundle_root


if __name__ == "__main__":
    srv, dbp, _ = start_server(port=int(os.environ.get("MAADEN_PORT", "8765")))
    host, actual_port = srv.server_address
    print(f"Maaden Quotation Studio server running at http://{host}:{actual_port}")
    print(f"Database: {dbp}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.shutdown()
