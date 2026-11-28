"""Desktop launcher for Maaden Steel Works Quotation Studio (Windows .exe & macOS)."""

import os
import re
import subprocess
import sys
import threading
import time
import webbrowser

from db import get_connection, get_quotation, get_settings
from server import find_browser_binary, render_pdf_bytes, start_server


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

        target_paths = self._window.create_file_dialog(
            webview.SAVE_DIALOG,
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


def main():
    server, db_path, bundle_root = start_server(port=0)
    _, port = server.server_address
    url = f"http://127.0.0.1:{port}/"
    assets_dir = os.path.join(bundle_root, "assets")

    srv_thread = threading.Thread(target=server.serve_forever, daemon=True)
    srv_thread.start()

    # Prefer native pywebview window (used by the packaged Windows .exe)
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
        webview.start(debug=bool(os.environ.get("MAADEN_DEBUG")))
        server.shutdown()
        return
    except ImportError:
        pass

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


if __name__ == "__main__":
    main()
