"""Automated test suite for Maaden Steel Works Quotation Studio."""

import gc
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.request

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from db import DEFAULT_APP_PASSWORD, get_connection, init_db, next_ref_for_date
from number_to_words import amount_to_qr_words
from server import find_browser_binary, start_server


class TestNumberToWords(unittest.TestCase):
    def test_exact_sample_amount(self):
        self.assertEqual(amount_to_qr_words(1800), "One thousand, eight hundred Q.R.")

    def test_decimals_and_large_numbers(self):
        self.assertEqual(
            amount_to_qr_words(125450.50),
            "One hundred twenty-five thousand, four hundred fifty Q.R. and fifty Dirhams",
        )
        self.assertEqual(amount_to_qr_words(0), "Zero Q.R.")


class TestDatabaseAndServer(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "test_maaden.db")
        self.server, _, _ = start_server(port=0, db_path=self.db_path)
        _, self.port = self.server.server_address
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.auth_token = None
        _, _, login_body = self._req("/api/auth/login", method="POST", payload={"password": DEFAULT_APP_PASSWORD})
        self.auth_token = json.loads(login_body)["token"]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        gc.collect()
        self.tmpdir.cleanup()

    def _req(self, path, method="GET", payload=None, use_auth=True):
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"Content-Type": "application/json"} if payload is not None else {}
        if use_auth and getattr(self, "auth_token", None):
            headers["X-Auth-Token"] = self.auth_token
        req = urllib.request.Request(f"{self.base_url}{path}", data=data, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, resp.headers, resp.read()

    def test_seeded_sample_and_ref_sequence(self):
        status, _, body = self._req("/api/quotations")
        self.assertEqual(status, 200)
        items = json.loads(body)["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["ref_no"], "MQS-161126-01")
        self.assertEqual(items[0]["grand_total"], 1800.0)

        # Next ref on same date increments to -02
        _, _, ref_body = self._req("/api/next-ref?date=2026-11-16")
        self.assertEqual(json.loads(ref_body)["ref_no"], "MQS-161126-02")

        # Next ref on a different date starts at -01
        _, _, ref_other = self._req("/api/next-ref?date=2026-11-28")
        self.assertEqual(json.loads(ref_other)["ref_no"], "MQS-281126-01")

    def test_create_update_duplicate_delete_quotation(self):
        payload = {
            "quote_date": "2026-11-28",
            "to_company": "Qatar Steel Contracting",
            "project_name": "Warehouse Shed Structure",
            "location": "Industrial Area, Doha",
            "subject": "Fabrication and installation of steel canopy",
            "sections": [
                {
                    "title": "Steel Works",
                    "items": [
                        {
                            "title": "Steel Canopy",
                            "dimensions": "6000X4000 mm",
                            "sections_spec": "IPE180 & SHS50X2",
                            "anchors": "Chemical Anchors",
                            "finish": "Epoxy Primer + Topcoat",
                            "qty": 2,
                            "unit": "NOS",
                            "rate": 3250,
                        }
                    ],
                }
            ],
        }
        status, _, body = self._req("/api/quotations", method="POST", payload=payload)
        self.assertEqual(status, 201)
        created = json.loads(body)
        self.assertEqual(created["ref_no"], "MQS-281126-01")
        self.assertEqual(created["grand_total"], 6500.0)
        qid = created["id"]

        # Duplicate
        status, _, dup_body = self._req(f"/api/quotations/{qid}/duplicate", method="POST", payload={})
        self.assertEqual(status, 201)
        dup = json.loads(dup_body)
        self.assertNotEqual(dup["ref_no"], created["ref_no"])
        self.assertEqual(dup["grand_total"], 6500.0)

        # Delete duplicate
        status, _, del_body = self._req(f"/api/quotations/{dup['id']}", method="DELETE")
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(del_body)["deleted"])

    def test_clients_and_catalog_crud(self):
        _, _, cbody = self._req(
            "/api/clients",
            method="POST",
            payload={"name": "Al Rayyan Engineering", "location": "Doha, Qatar"},
        )
        client = json.loads(cbody)
        self.assertEqual(client["name"], "Al Rayyan Engineering")

        _, _, cat_body = self._req(
            "/api/catalog",
            method="POST",
            payload={"name": "Louvers Panel", "unit": "SQM", "default_rate": 350, "finish": "Powder Coated"},
        )
        cat = json.loads(cat_body)
        self.assertEqual(cat["name"], "Louvers Panel")

        # Verify all 7 core steel works items are seeded in catalog
        _, _, all_cat_body = self._req("/api/catalog")
        names = {x["name"] for x in json.loads(all_cat_body)["items"]}
        for required in (
            "Steel Frame",
            "Steel Structure",
            "Steel Warehouse",
            "Steel Handrail",
            "Steel Gates",
            "Steel Shades",
            "Steel Canopy",
        ):
            self.assertIn(required, names)

    def test_description_before_dimensions_and_unnumbered_notes(self):
        payload = {
            "quote_date": "2026-11-28",
            "to_company": "Pride Projects",
            "annexure_notes": "Crane and lifting operations shall be provided by Client.\nWater and power at site by Client.",
            "sections": [
                {
                    "title": "Steel Works",
                    "items": [
                        {
                            "title": "Steel Structure",
                            "notes": "Steel Frame for Roof",
                            "dimensions": "2000X5000",
                            "sections_spec": "SHS50X3",
                            "anchors": "HIT HY200",
                            "finish": "Epoxy Primer",
                            "custom_specs": [{"label": "Steel Grade", "value": "S275JR"}],
                            "qty": 50,
                            "unit": "SQ.M",
                            "rate": 500,
                        }
                    ],
                }
            ],
        }
        _, _, created_body = self._req("/api/quotations", method="POST", payload=payload)
        qid = json.loads(created_body)["id"]
        _, _, prev_bytes = self._req(f"/api/quotations/{qid}/preview")
        html_text = prev_bytes.decode("utf-8")
        self.assertLess(html_text.index("Description:</span> Steel Frame for Roof"), html_text.index("Dimensions:</span> 2000X5000"))
        self.assertIn("Steel Grade:</span> S275JR", html_text)
        self.assertIn("Notes:</div>", html_text)
        self.assertNotIn("2.4 Note:", html_text)

    def test_backup_and_restore(self):
        # Create an extra quotation, back up DB, delete it, then restore and confirm it returns
        _, _, c_body = self._req(
            "/api/quotations",
            method="POST",
            payload={"quote_date": "2026-11-28", "to_company": "Backup Test Client", "sections": []},
        )
        created = json.loads(c_body)
        qid = created["id"]

        status, _, bkp_bytes = self._req("/api/backup")
        self.assertEqual(status, 200)
        self.assertTrue(bkp_bytes.startswith(b"SQLite format 3\x00"))

        self._req(f"/api/quotations/{qid}", method="DELETE")
        _, _, after_del = self._req("/api/quotations")
        self.assertEqual(len(json.loads(after_del)["items"]), 1)

        req = urllib.request.Request(
            f"{self.base_url}/api/restore",
            data=bkp_bytes,
            headers={"Content-Type": "application/octet-stream", "X-Auth-Token": self.auth_token},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            self.assertEqual(resp.status, 200)
            res = json.loads(resp.read())
            self.assertTrue(res["ok"])
            self.assertEqual(res["quotations_count"], 2)

        _, _, after_rst = self._req("/api/quotations")
        refs = [q["ref_no"] for q in json.loads(after_rst)["items"]]
        self.assertIn(created["ref_no"], refs)

    def test_password_lock_and_change_password(self):
        # Unauthenticated access must fail with 401
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._req("/api/quotations", use_auth=False)
        self.assertEqual(ctx.exception.code, 401)

        # Wrong current password must be rejected
        with self.assertRaises(urllib.error.HTTPError) as ctx2:
            self._req(
                "/api/auth/change-password",
                method="POST",
                payload={"current_password": "wrong", "new_password": "newpass99"},
            )
        self.assertEqual(ctx2.exception.code, 400)

        # Change password cleanly and verify login with new password
        status, _, _ = self._req(
            "/api/auth/change-password",
            method="POST",
            payload={"current_password": DEFAULT_APP_PASSWORD, "new_password": "newpass99"},
        )
        self.assertEqual(status, 200)

        with self.assertRaises(urllib.error.HTTPError) as ctx3:
            self._req("/api/auth/login", method="POST", payload={"password": DEFAULT_APP_PASSWORD}, use_auth=False)
        self.assertEqual(ctx3.exception.code, 401)

        l_status, _, l_body = self._req(
            "/api/auth/login",
            method="POST",
            payload={"password": "newpass99"},
            use_auth=False,
        )
        self.assertEqual(l_status, 200)
        self.assertTrue(json.loads(l_body)["token"])

    def test_pdf_export_when_browser_available(self):
        if not find_browser_binary():
            self.skipTest("Chrome/Edge not installed in test environment")

        status, headers, pdf_bytes = self._req("/api/quotations/1/pdf")
        self.assertEqual(status, 200)
        self.assertIn("application/pdf", headers.get("Content-Type", ""))
        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))
        self.assertGreater(len(pdf_bytes), 15000)

        # Verify screen preview includes A4 multi-page paginator
        p_status, _, preview_html = self._req("/api/quotations/1/preview")
        self.assertEqual(p_status, 200)
        self.assertIn(b"paginateScreenA4", preview_html)

        # Also verify multi-page quotation PDF export
        multi_payload = {
            "quote_date": "2026-11-28",
            "to_company": "Al Wakrah Industrial Co.",
            "attn_name": "Eng. Khaled Al-Mansoor",
            "project_name": "Factory Extension & Mezzanine Steel Works",
            "location": "New Industrial Area, Qatar",
            "subject": "Quotation for fabrication, supplying and installation of Structural Steel Works",
            "sections": [
                {
                    "title": "Structural Steel & Mezzanine Works",
                    "items": [
                        {
                            "title": f"Steel Frame Bay {i}",
                            "dimensions": f"{3000 + i * 100}X1500 mm",
                            "sections_spec": "IPE240 / SHS50X2",
                            "anchors": "Chemical Anchors M16",
                            "finish": "Epoxy Primer + PU Topcoat",
                            "qty": 2,
                            "unit": "NOS",
                            "rate": 2400,
                        }
                        for i in range(1, 8)
                    ],
                }
            ],
        }
        _, _, created_body = self._req("/api/quotations", method="POST", payload=multi_payload)
        qid = json.loads(created_body)["id"]
        status2, _, pdf_multi = self._req(f"/api/quotations/{qid}/pdf")
        self.assertEqual(status2, 200)
        self.assertTrue(pdf_multi.startswith(b"%PDF-"))
        self.assertGreater(len(pdf_multi), 15000)

        out_dir = os.environ.get("MAADEN_SAMPLE_OUT")
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
            with open(os.path.join(out_dir, "verified_sample_1.pdf"), "wb") as f:
                f.write(pdf_bytes)
            with open(os.path.join(out_dir, "verified_sample_2.pdf"), "wb") as f:
                f.write(pdf_multi)


if __name__ == "__main__":
    unittest.main()
