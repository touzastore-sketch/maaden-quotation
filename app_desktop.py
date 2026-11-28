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
import urllib.request
import webbrowser

from datetime import datetime

from db import (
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

            # Verify HTTP server responds
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=10) as resp:
                if resp.status != 200:
                    raise RuntimeError(f"Health endpoint returned {resp.status}")

            # Verify PDF generation if Edge/Chrome is present
            browser = find_browser_binary()
            if browser:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/quotations/1/pdf", timeout=30) as resp:
                    pdf = resp.read()
                    if not pdf.startswith(b"%PDF-"):
                        raise RuntimeError("Invalid PDF output from frozen app")
        finally:
            server.shutdown()
            server.server_close()
            srv_thread.join(timeout=2)
            gc.collect()

    print("SMOKE TEST PASSED")
    return 0


class DesktopBridge:
    """Optional pywebview JS API bridge for native Save As PDF dialog."""

    def __init__(self, db_path: str, assets_dir: str):
        self._db_path = db_path
        self._assets_dir = assets_dir
        self._window = None

    def attach_window(self, window):
        self._window = window

    def save_quotation_pdf(self, quotation_id: int) -> dict:
        import webview

        with get_connection(self._db_path) as conn:
            q = get_quotation(conn, int(quotation_id))
            settings = get_settings(conn)
        if not q:
            return {"ok": False, "error": "Quotation not found"}

        safe_ref = re.sub(r"[^A-Za-z0-9._-]+", "_", q.get("ref_no") or f"Quotation_{quotation_id}")
        default_name = f"{safe_ref}.pdf"

        save_mode = webview.FileDialog.SAVE if hasattr(webview, "FileDialog") else webview.SAVE_DIALOG
        target_paths = self._window.create_file_dialog(
            save_mode,
            save_filename=default_name,
            file_types=("PDF Documents (*.pdf)",),
        )
        if not target_paths:
            return {"ok": False, "cancelled": True}

        target_path = target_paths[0] if isinstance(target_paths, (list, tuple)) else target_paths
        if not target_path.lower().endswith(".pdf"):
            target_path += ".pdf"

        pdf_bytes = render_pdf_bytes(q, settings, self._assets_dir)
        with open(target_path, "wb") as fh:
            fh.write(pdf_bytes)

        # Open exported PDF with Windows/macOS default viewer for convenience
        try:
            if sys.platform == "win32":
                os.startfile(target_path)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", target_path])
        except Exception:
            pass

        return {"ok": True, "path": target_path}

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
