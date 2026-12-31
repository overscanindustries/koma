#!/usr/bin/env python3
"""The page's embedded Koma files: the ones flasher.json pins, rebuilt correctly, and nothing of Ricoh's. No browser, no
camera. Without KOMA_FIRMWARE the tests that need Ricoh's file are skipped; ricoh-blocks.bin still finds its bytes.

    python3 -m pytest tools/komaset/web/test_flasher_bundle.py -v
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bundle_install as bundle  # noqa: E402
from koma import loader  # noqa: E402

PAGE = bundle.PAGE.read_text(encoding="utf-8")
SPEC = bundle.load()
STOCK = loader.read_stock(Path(os.environ["KOMA_FIRMWARE"])) if os.environ.get("KOMA_FIRMWARE") else None


def with_file(data: bytes) -> str:
    """The page with `data` where the package belongs."""
    return re.sub(r'("package":\{"delta":")[^"]*', lambda m: m[1] + base64.b64encode(data).decode(), PAGE, count=1)


class Bundle(unittest.TestCase):
    def test_page_holds_the_pinned_files(self):
        self.assertEqual(bundle.render(PAGE, SPEC), PAGE)

    def test_a_changed_file_is_refused(self):
        spec = json.loads(json.dumps(SPEC))
        spec["package"]["sha256"] = "0" * 64
        with self.assertRaises(bundle.BundleError):
            bundle.render(PAGE, spec)

    def test_no_ricoh_bytes(self):
        self.assertEqual(bundle.ricoh_runs(PAGE), [])

    def test_koma_files_are_deltas(self):
        data = bundle.install_data(SPEC)
        for key in ("firmware", "package", "install", "remove"):
            self.assertNotIn("data", data[key])
            self.assertEqual(base64.b64decode(data[key]["delta"])[:8], loader.DELTA_MAGIC)

    def test_unfinished_page_is_not_released(self):
        spec = json.loads(json.dumps(SPEC))
        spec["install"] = None
        with self.assertRaisesRegex(bundle.BundleError, "not ready"):
            bundle.check(bundle.render(PAGE, spec), spec, release=True)

    def test_site_page_has_no_network_and_no_outside_files(self):
        page = bundle.site(PAGE)
        policy = re.search(r'Content-Security-Policy" content="([^"]*)"', page)[1]
        self.assertIn("default-src 'none'", policy)
        self.assertNotIn("connect-src", policy)
        self.assertNotIn("http", policy)
        self.assertNotRegex(policy, r"script-src[^;]*unsafe-inline")
        for tag in re.findall(r"<(?:script|img|iframe|source|video|audio)\b[^>]*\bsrc=\"([^\"]*)\"", page):
            self.assertTrue(tag.startswith("data:"), tag[:80])
        for link in re.findall(r"<link\b[^>]*>", page):
            self.assertRegex(link, r'rel="canonical"|href="data:')
        self.assertNotRegex(page, r"@import|url\(\s*['\"]?https?:")

    @unittest.skipUnless(STOCK, "needs KOMA_FIRMWARE (Ricoh's 2.40 file)")
    def test_no_ricoh_bytes_against_the_file_itself(self):
        self.assertEqual(bundle.ricoh_runs(PAGE, STOCK), [])

    @unittest.skipUnless(STOCK, "needs KOMA_FIRMWARE (Ricoh's 2.40 file)")
    def test_ricoh_bytes_are_found(self):
        package = loader.apply_delta(STOCK, bundle.read(SPEC["package"]))
        for data in (package, STOCK[0x40000:0x40100]):
            page = with_file(data)
            self.assertTrue(bundle.ricoh_runs(page))
            self.assertTrue(bundle.ricoh_runs(page, STOCK))

    @unittest.skipUnless(STOCK, "needs KOMA_FIRMWARE (Ricoh's 2.40 file)")
    def test_package_fields_match_the_rebuilt_package(self):
        package = loader.apply_delta(STOCK, bundle.read(SPEC["package"]))
        data = bundle.install_data(SPEC)
        self.assertEqual(hashlib.sha256(package).hexdigest(), data["package"]["sha256"])
        self.assertEqual(len(package), data["package"]["bytes"])
        self.assertEqual(f"0x{int.from_bytes(package[16:20], 'big'):08x}", data["package"]["sum"])
        self.assertIn(f"KOMA V{data['version']} {data['package']['build']} G".encode(), package)

    @unittest.skipUnless(STOCK, "needs KOMA_FIRMWARE (Ricoh's 2.40 file)")
    def test_pinned_files_are_reproducible(self):
        self.assertEqual(bundle.block_hashes(STOCK), bundle.BLOCKS.read_bytes())
        self.assertEqual(bundle.firmware_delta(STOCK), bundle.read(SPEC["firmware"]))

    def test_page_is_ready_to_release(self):
        bundle.check(PAGE, SPEC, release=True)

    def test_page_script_parses_cleanly(self):
        import shutil
        import subprocess
        import tempfile
        if not shutil.which("node"):
            self.skipTest("node not installed")
        scripts = re.findall(r"<script>(.*?)</script>", PAGE, re.S)
        self.assertTrue(scripts)
        for script in scripts:
            with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as f:
                f.write(script)
                path = f.name
            try:
                res = subprocess.run(["node", "--check", path], capture_output=True, text=True)
                self.assertEqual(res.returncode, 0, res.stderr)
            finally:
                os.unlink(path)


if __name__ == "__main__":
    unittest.main()
