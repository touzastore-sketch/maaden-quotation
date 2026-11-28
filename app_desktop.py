"""Desktop launcher for Maaden Steel Works Quotation Studio (Windows .exe & macOS)."""

import ctypes
import gc
import logging
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import webbrowser

from datetime import datetime

from db import (
    DEFAULT_APP_PASSWORD,
    export_backup_bytes,
    get_app_data_dir,
    get_connection,
    get_quotation,
    get_settings,
    restore_backup_bytes,
)
from server import find_browser_binary, render_pdf_bytes, start_server


def _configure_logging() -> str:
    log_path = os.path.join(get_app_data_dir(), "maaden_app.log")
    logging.basicConfig(
        filename=log_path,
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )
    return log_path


def _show_error_box(title: str, message: str):
    if sys.platform == "win32":
        try:
            ctypes.windll.user32.MessageBoxW(0, message, title, 0x10)
            return
        except Exception:
            pass
    print(f"{title}: {message}", file=sys.stderr)


def run_smoke_test() -> int:
    """Verify frozen bundle assets, local server, DB, and PDF generation."""
    with tempfile.TemporaryDirectory(prefix="maaden_smoke_") as tmpdir:
        db_path = os.path.join(tmpdir, "smoke.db")
        server, resolved_db, bundle_root = start_server(port=0, db_path=db_path)
        _, port = server.server_address
        srv_thread = threading.Thread(target=server.serve_forever, daemon=True)
        srv_thread.start()
        try:
            # Verify static UI & assets exist
            for rel in ("public/index.html", "public/app.js", "public/styles.css", "assets/maaden.ico"):
                full = os.path.join(bundle_root, rel)
                if not os.path.isfile(full):
                    raise RuntimeError(f"Missing bundled file: {rel}")

            # Verify HTTP server responds and lock screen is active before login
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=10) as resp:
                if resp.status != 200:
                    raise RuntimeError(f"Health endpoint returned {resp.status}")

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=10) as idx_resp:
                if b'id="lockOverlay"' not in idx_resp.read():
                    raise RuntimeError("Lock screen overlay missing from index.html")

            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/quotations", timeout=10)
                raise RuntimeError("Expected 401 before login")
            except urllib.error.HTTPError as auth_err:
                if auth_err.code != 401:
                    raise RuntimeError(f"Expected 401 before login, got {auth_err.code}")

            # Authenticate with default password
            import json as _json

            login_req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/auth/login",
                data=_json.dumps({"password": DEFAULT_APP_PASSWORD}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(login_req, timeout=10) as lresp:
                token = _json.loads(lresp.read())["token"]

            # Verify PDF generation if Edge/Chrome is present
            browser = find_browser_binary()
            if browser:
                pdf_req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/quotations/1/pdf",
                    headers={"X-Auth-Token": token},
                )
                with urllib.request.urlopen(pdf_req, timeout=30) as resp:
                    pdf = resp.read()
                    if not pdf.startswith(b"%PDF-"):
                        raise RuntimeError("Invalid PDF output from frozen app")

            # Also verify ReportLab fallback engine on Windows / when installed
            try:
                from pdf_fallback import generate_pdf_bytes

                with get_connection(resolved_db) as conn:
                    q1 = get_quotation(conn, 1)
                    s1 = get_settings(conn)
                fb_pdf = generate_pdf_bytes(q1, s1, os.path.join(bundle_root, "assets"))
                if not fb_pdf.startswith(b"%PDF-") or len(fb_pdf) < 5000:
                    raise RuntimeError("Invalid PDF output from ReportLab fallback")
                if b"Proposal Offer" not in fb_pdf and b"Shelter Group" not in fb_pdf:
                    # ReportLab compresses streams by default unless uncompressed; verify stream exists
                    import re as _re, zlib as _zlib
                    decoded = b"".join(
                        _zlib.decompress(m.group(1).strip(b"\r\n"))
                        for m in _re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", fb_pdf, _re.S)
                        if m.group(1).strip(b"\r\n").startswith(b"x")
                    )
                    if b"Proposal Offer" not in decoded or b"Shelter Group" not in decoded:
                        raise RuntimeError("ReportLab PDF missing quotation text content")
            except ImportError:
                pass
        finally:
            server.shutdown()
            server.server_close()
            srv_thread.join(timeout=2)
            gc.collect()

    print("SMOKE TEST PASSED")
    return 0


def _get_downloads_dir() -> str:
    """Return the user's real Downloads directory on Windows (even if redirected) and macOS/Linux."""
    if sys.platform == "win32":
        try:
            import ctypes.wintypes

            class GUID(ctypes.Structure):
                _fields_ = [
                    ("Data1", ctypes.wintypes.DWORD),
                    ("Data2", ctypes.wintypes.WORD),
                    ("Data3", ctypes.wintypes.WORD),
                    ("Data4", ctypes.c_ubyte * 8),
                ]

            folder_id = GUID(0x374DE290, 0x123F, 0x4565, (0x91, 0x64, 0x39, 0xC4, 0x92, 0x5E, 0x46, 0x7B))
            p_path = ctypes.c_wchar_p()
            if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(folder_id), 0, 0, ctypes.byref(p_path)) == 0:
                resolved = p_path.value
                ctypes.windll.ole32.CoTaskMemFree(p_path)
                if resolved:
                    os.makedirs(resolved, exist_ok=True)
                    return resolved
        except Exception:
            pass

    path = os.path.join(os.path.expanduser("~"), "Downloads")
    os.makedirs(path, exist_ok=True)
    return path


def _unique_file_path(directory: str, base_name: str, ext: str = ".pdf") -> str:
    candidate = os.path.join(directory, f"{base_name}{ext}")
    if not os.path.exists(candidate):
        return candidate
    idx = 2
    while True:
        candidate = os.path.join(directory, f"{base_name} ({idx}){ext}")
        if not os.path.exists(candidate):
            return candidate
        idx += 1


class DesktopBridge:
    """Optional pywebview JS API bridge for direct PDF download and Backup/Restore dialogs."""

    def __init__(self, db_path: str, assets_dir: str):
        self._db_path = db_path
        self._assets_dir = assets_dir
        self._window = None

    def attach_window(self, window):
        self._window = window

    def save_quotation_pdf(self, quotation_id: int) -> dict:
        with get_connection(self._db_path) as conn:
            q = get_quotation(conn, int(quotation_id))
            settings = get_settings(conn)
        if not q:
            return {"ok": False, "error": "Quotation not found"}

        safe_ref = re.sub(r"[^A-Za-z0-9._-]+", "_", q.get("ref_no") or f"Quotation_{quotation_id}")
        downloads_dir = _get_downloads_dir()
        target_path = _unique_file_path(downloads_dir, safe_ref, ".pdf")

        pdf_bytes = render_pdf_bytes(q, settings, self._assets_dir)
        with open(target_path, "wb") as fh:
            fh.write(pdf_bytes)

        # Open exported PDF with Windows/macOS default viewer immediately
        try:
            if sys.platform == "win32":
                os.startfile(target_path)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", target_path])
        except Exception:
            pass

        return {"ok": True, "path": target_path, "filename": os.path.basename(target_path)}

    def save_backup_db(self) -> dict:
        import webview

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_name = f"maaden_backup_{stamp}.db"
        save_mode = webview.FileDialog.SAVE if hasattr(webview, "FileDialog") else webview.SAVE_DIALOG
        target_paths = self._window.create_file_dialog(
            save_mode,
            save_filename=default_name,
            file_types=("SQLite Backup (*.db)",),
        )
        if not target_paths:
            return {"ok": False, "cancelled": True}

        target_path = target_paths[0] if isinstance(target_paths, (list, tuple)) else target_paths
        if not target_path.lower().endswith(".db"):
            target_path += ".db"

        data = export_backup_bytes(self._db_path)
        with open(target_path, "wb") as fh:
            fh.write(data)
        return {"ok": True, "path": target_path}

    def restore_backup_db(self) -> dict:
        import webview

        open_mode = webview.FileDialog.OPEN if hasattr(webview, "FileDialog") else webview.OPEN_DIALOG
        selected = self._window.create_file_dialog(
            open_mode,
            allow_multiple=False,
            file_types=("SQLite Backup (*.db)",),
        )
        if not selected:
            return {"ok": False, "cancelled": True}

        src_path = selected[0] if isinstance(selected, (list, tuple)) else selected
        with open(src_path, "rb") as fh:
            raw = fh.read()
        return restore_backup_bytes(self._db_path, raw)


def main():
    if "--smoke-test" in sys.argv:
        sys.exit(run_smoke_test())

    log_path = _configure_logging()
    try:
        server, db_path, bundle_root = start_server(port=0)
        _, port = server.server_address
        url = f"http://127.0.0.1:{port}/"
        assets_dir = os.path.join(bundle_root, "assets")

        srv_thread = threading.Thread(target=server.serve_forever, daemon=True)
        srv_thread.start()

        # Prefer native EdgeChromium pywebview window (never fall back to legacy IE/MSHTML)
        try:
            import webview

            bridge = DesktopBridge(db_path, assets_dir)
            window = webview.create_window(
                "Maaden Steel Works W.L.L. — Quotation Studio",
                url,
                width=1420,
                height=900,
                min_size=(1100, 700),
                js_api=bridge,
            )
            bridge.attach_window(window)
            if sys.platform == "win32":
                webview.start(gui="edgechromium", debug=bool(os.environ.get("MAADEN_DEBUG")))
            else:
                webview.start(debug=bool(os.environ.get("MAADEN_DEBUG")))
            server.shutdown()
            return
        except Exception as exc:
            logging.warning("pywebview unavailable or failed (%s); falling back to browser app mode.", exc)

        # Fallback: launch standalone Edge / Chrome App Mode window (no browser tabs/address bar)
        browser = find_browser_binary()
        if browser:
            profile_dir = os.path.join(os.path.dirname(db_path), "browser_app_profile")
            os.makedirs(profile_dir, exist_ok=True)
            proc = subprocess.Popen(
                [
                    browser,
                    f"--app={url}",
                    "--window-size=1420,900",
                    f"--user-data-dir={profile_dir}",
                ]
            )
            try:
                proc.wait()
            except KeyboardInterrupt:
                pass
            server.shutdown()
            return

        webbrowser.open(url)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            server.shutdown()
    except Exception as fatal:
        logging.exception("Fatal startup error")
        _show_error_box(
            "Maaden Quotation Studio — Startup Error",
            f"Could not start the application:\n{fatal}\n\nLog file:\n{log_path}",
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
