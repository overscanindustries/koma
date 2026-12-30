#!/usr/bin/env python3
"""Koma Setup's install, update, uninstall and restore, in headless Chrome: opened as a local file, and as the hosted
site under /koma/. The memory card is the browser's private file system and the camera's report is written by the test,
so nothing here says what a camera does.

    python3 -m pytest tools/komaset/web/test_e2e_flasher.py -v

Needs `playwright` and Chrome / Chromium, else skipped. KOMA_FIRMWARE names Ricoh's qrflect3 2.40; KOMA_RICOH_EXE names
gr-240.exe for the tests that start from the download.
"""
from __future__ import annotations

import functools
import hashlib
import http.server
import os
import struct
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bundle_install as bundle  # noqa: E402
import flasher_fixture as fixture  # noqa: E402
from koma import loader  # noqa: E402
from test_e2e_browser import launch, sync_playwright  # noqa: E402

STOCK = Path(os.environ["KOMA_FIRMWARE"]) if os.environ.get("KOMA_FIRMWARE") else None
RICOH_EXE = Path(os.environ["KOMA_RICOH_EXE"]) if os.environ.get("KOMA_RICOH_EXE") else None
STOCK_SHA, ADJ_SHA = loader.STOCK_SHA256, "1dd1a9d9cb2d5a8386b059722c01ac025f10dbe5f507c7cdb9f5d486f9c21c3f"
needs_stock = unittest.skipUnless(STOCK, "needs KOMA_FIRMWARE (Ricoh's 2.40 file)")
needs_exe = unittest.skipUnless(RICOH_EXE, "needs KOMA_RICOH_EXE (gr-240.exe)")


def jpeg(tag: bytes) -> bytes:
    """A minimal GR DIGITAL photo header with firmware tag `tag`."""
    def entry(key, kind, count, offset):
        return struct.pack(">HHII", key, kind, count, offset)
    tiff = (b"MM\0*\0\0\0\x08\0\x03" + entry(0x10f, 2, 12, 50)
            + entry(0x110, 2, 16, 62) + entry(0x8769, 4, 1, 78)
            + bytes(4) + b"RICOH      \0GR Digital     \0"
            + b"\0\x01" + entry(0x927c, 7, 34, 96) + bytes(4)
            + b"Ricoh\0\0\0\0\x01" + entry(2, 2, 8, 122) + bytes(4)
            + tag.ljust(8, b"\0"))
    return b"\xff\xd8\xff\xe1" + struct.pack(">H", len(tiff) + 8) + b"Exif\0\0" + tiff + b"\xff\xd9"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


@unittest.skipIf(sync_playwright is None, "playwright not installed")
class Flasher(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        folder = Path(cls.temp.name)
        cls.file = fixture.page(folder)
        cls.data = bundle.install_data(bundle.load())
        cls.server = http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0), functools.partial(Quiet, directory=str(fixture.site(folder))))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.hosted = f"http://localhost:{cls.server.server_port}/koma/"
        cls.pw = sync_playwright().start()
        cls.browser = launch(cls.pw)
        if cls.browser is None:
            cls.pw.stop()
            raise unittest.SkipTest("no Chrome / Chromium for playwright")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls.temp.cleanup()

    def setUp(self):
        self.errors: list[str] = []
        self.requests: list[str] = []
        self.contexts = []

    def tearDown(self):
        for c in self.contexts:
            c.close()
        self.assertEqual(self.errors, [], "page errors")

    # ---------------------------------------------------------------- helpers
    def open(self, url: str, width=1200, height=900, picker=True):
        ctx = self.browser.new_context(viewport={"width": width, "height": height}, accept_downloads=True)
        self.contexts.append(ctx)
        ctx.add_init_script("delete window.showSaveFilePicker;")  # headless has no save dialog: plain download
        if not picker:
            ctx.add_init_script("delete window.showDirectoryPicker;")
        pg = ctx.new_page()
        pg.set_default_timeout(8000)
        pg.on("pageerror", lambda e: self.errors.append(f"pageerror: {e}"))
        pg.on("console", lambda m: self.errors.append(f"console: {m.text}") if m.type == "error" else None)
        pg.on("request", lambda r: self.requests.append(r.url))
        pg.goto(url)
        return pg

    def local(self, route="#install", **kw):
        return self.open(self.file.as_uri() + route, **kw)

    def site(self, route="", **kw):
        return self.open(self.hosted + route, **kw)

    def photo(self, pg, selector, tag):
        pg.set_input_files(selector, dict(name="GR.JPG", mimeType="image/jpeg", buffer=jpeg(tag)))

    def on_card(self, pg):
        pg.click("#advancedInstall summary")
        pg.click("#begin")

    def download(self, pg, name, digest):
        with pg.expect_download() as download:
            pg.click("#installSave")
        self.assertEqual(download.value.suggested_filename, name)
        data = download.value.path().read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), digest)
        self.assertIn("Downloads", pg.inner_text("#installStatus"))
        self.assertFalse(pg.is_visible("#prompt"))
        if name == "GRMOD.BIN":
            pg.reload()
            pg.locator("#installStatus").filter(has_text="Downloads").wait_for()
        pg.click("#alreadyCopied")
        return data

    def card(self, pg):
        """Stand in for the folder picker: `sd` is the card, `pc` the computer. Writes, hashes and reads are real."""
        pg.evaluate("""async () => {
            const root=await navigator.storage.getDirectory();
            window.sd=await root.getDirectoryHandle('SD',{create:true});
            await sd.getDirectoryHandle('DCIM',{create:true});
            window.pc=await root.getDirectoryHandle('PC',{create:true});
            window.showDirectoryPicker=async opts=>opts.id==='koma-backups'?pc:sd;
            window.writeTest=async (name,data)=>{
                const fh=await sd.getFileHandle(name,{create:true});
                const w=await fh.createWritable();await w.write(data);await w.close();
            };
            window.readTest=async (dir,name)=>new Uint8Array(await (await (await dir.getFileHandle(name)).getFile()).arrayBuffer());
        }""")

    def on_sd(self, pg) -> dict:
        """{name: SHA-256} of the files on the card."""
        return pg.evaluate("""async () => {
            const out={};
            for await(const [name,entry] of sd.entries()) if(entry.kind==='file') out[name]=await sha256Hex(await readTest(sd,name));
            return out;
        }""")

    def write(self, pg, name, data):
        pg.evaluate("([n,d]) => writeTest(n,typeof d==='string'?d:new Uint8Array(d))",
                    [name, data if isinstance(data, str) else list(data)])

    def remove(self, pg, name):
        pg.evaluate("n => sd.removeEntry(n)", name)

    def rejected(self, pg, button="#readReceipt"):
        pg.click(button)
        pg.locator("#installStatus.error").wait_for()

    def previous(self, pg) -> bytes:
        """A stand-in for the camera's old package, made known to the page."""
        old = b"an older Koma package"
        pg.evaluate("([b, s, sum]) => installData.previous.push({version:'test', bytes:b, sum:sum, sha256:s})",
                    [len(old), hashlib.sha256(old).hexdigest(), "0x00000abc"])
        return old

    # ---------------------------------------------------------------- the page
    def test_home(self):
        for pg in (self.local(""), self.site()):
            self.assertEqual(pg.locator("#v-home a.btn:visible").all_inner_texts(), ["Install Koma", "Uninstall Koma"])
            self.assertIn("Koma " + self.data["version"], pg.inner_text("#homeMeta"))
            self.assertIn("Nothing is uploaded", pg.inner_text("#v-home"))

    def test_an_unfinished_page_prepares_nothing(self):
        spec = bundle.load()
        spec["install"] = None
        page = Path(self.temp.name) / "unfinished.html"
        page.write_text(bundle.render(bundle.PAGE.read_text(encoding="utf-8"), spec), encoding="utf-8")
        pg = self.open(page.as_uri() + "#install")
        pg.get_by_text("unfinished copy", exact=False).wait_for()
        for button in ("#internal", "#existing", "#begin"):
            self.assertEqual(pg.locator(button).count(), 0)

    def test_hosted_page_stays_on_its_own_and_hides_camera_tasks(self):
        pg = self.site("#tools")
        self.assertTrue(pg.is_visible("#hostedNote"))
        self.assertFalse(pg.is_visible("#mapBanner"))
        for task in ("photosTask", "shootTask", "remoteTask"):
            self.assertFalse(pg.is_visible("#" + task))
        for view in ("shoot", "photos", "remote"):
            pg.evaluate("v => { location.hash = v; }", view)
            pg.wait_for_function("() => !$('v-tools').hidden")
        for view in ("copy", "edit", "backup", "looks", "setup"):
            pg.evaluate("v => { location.hash = v; }", view)
            pg.wait_for_function("v => !$('v-' + v).hidden", arg=view)
            self.assertNotIn("USB cable", pg.inner_text("#v-" + view))
            self.assertNotIn("bridge", pg.inner_text("#v-" + view).lower())
        pg.wait_for_timeout(5000)  # longer than the bridge poll
        self.assertEqual({u.split("#")[0] for u in self.requests if not u.startswith(("data:", "blob:"))}, {self.hosted})
        blocked = pg.evaluate("() => fetch('http://localhost:8765/status').then(() => false, () => true)")
        self.assertTrue(blocked)
        self.assertTrue(any("Content Security Policy" in e or "violates" in e for e in self.errors), self.errors)
        self.errors.clear()

    def test_unsupported_browser(self):
        for opener in (self.local, self.site):
            pg = opener("", picker=False)
            self.assertIn("Chrome or Edge on a computer", pg.inner_text("#v-home .noPicker"))
            self.assertTrue(pg.locator("#v-home .noPicker a").get_attribute("href").endswith("docs/manual-install.md"))
            self.assertEqual(pg.locator("#v-home .btn:visible").count(), 0)
            pg.evaluate("location.hash = 'install'")
            pg.wait_for_selector("#v-install .noPicker")
            self.assertEqual(pg.locator("#internal").count() + pg.locator("#existing").count(), 0)
            self.on_card(pg)
            pg.wait_for_selector("#installVersion")

    # ---------------------------------------------------------------- Koma in the camera
    @needs_exe
    def test_new_install(self):
        pg = self.site("#install")
        self.card(pg)
        self.assertFalse(pg.is_visible("#begin"))
        pg.click("#internal")
        pg.click("#installVersion")
        pg.click("#installSkip")
        pg.set_input_files("#installSource", RICOH_EXE)
        pg.click("#prepareService")
        pg.wait_for_selector("#prompt")
        files = self.on_sd(pg)
        self.assertEqual({k: v for k, v in files.items() if k != "KOMAID.TXT"},
                         {"QRFLECT3": loader.KOMA10_SHA256, "GRMOD.BIN": self.data["install"]["sha256"],
                          "KOMAPKG.BIN": self.data["package"]["sha256"]})
        self.assertIn("permanently damage", pg.inner_text("#installBody"))
        pg.click("#prompt")
        pg.click("#installNext")
        self.assertIn("leave the card in", pg.inner_text("#installBody").lower())
        pg.click("#serviceRan")
        self.rejected(pg)  # the installer is still on the card
        self.remove(pg, "GRMOD.BIN")
        self.rejected(pg)  # no report
        self.write(pg, "IROMINST.TXT", fixture.report("install", "installed", self.data["package"]))
        pg.click("#readReceipt")
        pg.click("#saveReceipt")
        pg.wait_for_selector("#confirmInternal")
        self.assertIn(self.data["package"]["build"], pg.inner_text("#installFigure"))
        pg.click("#confirmInternal")
        pg.click("#largeCard")
        self.assertIn("FORMAT [CARD]", pg.inner_text("#installBody"))
        pg.click("#formatted")
        pg.click("#photoWorked")
        pg.get_by_role("heading", name="Koma is in your camera").wait_for()
        self.assertEqual({u.split("#")[0] for u in self.requests if not u.startswith(("data:", "blob:"))}, {self.hosted})

    @needs_stock
    def test_update_from_koma_10_keeps_the_firmware(self):
        pg = self.site("#install", width=360, height=820)
        self.card(pg)
        old = self.previous(pg)
        held = {"bytes": len(old), "sum": "0x00000abc"}
        pg.click("#existing")
        self.photo(pg, "#installPhoto", b"Rev024M")
        pg.wait_for_selector("#legacyCard")
        pg.go_back()
        self.photo(pg, "#installPhoto", b"240K1.0")
        pg.wait_for_selector("#installSkip")
        self.assertIn("firmware stays as it is", pg.inner_text("#installBody"))
        pg.click("#installSkip")
        self.assertIn("won’t update the camera’s firmware", pg.inner_text("#installBody"))
        pg.set_input_files("#installSource", STOCK)
        pg.wait_for_selector("#prepareService")
        self.write(pg, "QRFLECT3", "keep")
        self.rejected(pg, "#prepareService")
        self.remove(pg, "QRFLECT3")
        pg.click("#prepareService")
        pg.wait_for_selector("#serviceRan")
        self.assertTrue(pg.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        files = self.on_sd(pg)
        self.assertEqual({k: v for k, v in files.items() if k != "KOMAID.TXT"},
                         {"GRMOD.BIN": self.data["install"]["sha256"], "KOMAPKG.BIN": self.data["package"]["sha256"]})
        pg.click("#serviceRan")
        self.rejected(pg)
        self.remove(pg, "GRMOD.BIN")
        good = fixture.report("install", "installed", self.data["package"], held)
        token = pg.evaluate("async () => new TextDecoder().decode(await readTest(sd,'KOMAID.TXT'))")
        self.write(pg, "IROMINST.TXT", good)
        self.write(pg, "KOMABAK.BIN", old)
        self.write(pg, "KOMAID.TXT", "another card")
        self.rejected(pg)
        self.write(pg, "KOMAID.TXT", token)
        self.write(pg, "KOMABAK.BIN", "broken")
        self.rejected(pg)
        self.write(pg, "KOMABAK.BIN", old)
        src = f"dst_sum={self.data['package']['sum']}"
        for bad in (good.replace("end=1\n", ""), good.replace(src, "dst_sum=0x00000001"),
                    good.replace("result=installed", "result=restored"), good.replace("copy_rc=0", "copy_rc=1"),
                    good.replace("koma=once", "koma=irominstall"), good.replace("dst_before_sum=0x00000abc", "dst_before_sum=0x1")):
            self.assertNotEqual(bad, good)
            self.write(pg, "IROMINST.TXT", bad)
            self.rejected(pg)
        # a finished interrupted installation has no backup of its own
        self.write(pg, "IROMINST.TXT", good.replace("result=installed", "result=recovered"))
        self.rejected(pg)
        self.remove(pg, "KOMABAK.BIN")
        for bad in fixture.impossible_recoveries(self.data["package"], held):
            self.write(pg, "IROMINST.TXT", bad)
            self.rejected(pg)
        self.write(pg, "IROMINST.TXT", fixture.report("install", "recovered", self.data["package"]))
        pg.click("#readReceipt")
        pg.wait_for_selector("#saveReceipt")
        pg.go_back()
        self.write(pg, "KOMABAK.BIN", old)
        self.write(pg, "IROMINST.TXT", good)
        pg.wait_for_selector("#readReceipt")
        pg.click("#readReceipt")
        pg.wait_for_selector("#saveReceipt")
        pg.evaluate("window.picker=window.showDirectoryPicker;window.showDirectoryPicker=async()=>sd")
        self.rejected(pg, "#saveReceipt")  # the backup may not go on the setup card
        pg.evaluate("() => {window.showDirectoryPicker=window.picker}")
        pg.click("#saveReceipt")
        pg.wait_for_selector("#confirmInternal")
        self.assertTrue(pg.evaluate("""async want => {
            for await(const folder of pc.values()) return await sha256Hex(await readTest(folder,'KOMABAK.BIN'))===want;
            return false;
        }""", hashlib.sha256(old).hexdigest()))
        pg.click("#internalProblem")
        pg.click("#fallbackGuide")
        pg.wait_for_selector("#installSave")
        self.assertFalse(pg.is_visible("#prompt"))
        self.assertIn("fallback card", pg.inner_text("#installBody"))
        pg.go_back()
        pg.wait_for_selector("#fallbackGuide")
        pg.go_back()
        pg.click("#confirmInternal")
        pg.click("#largeCard")
        self.assertIn("erases every file", pg.inner_text("#installBody"))
        pg.click("#skipFormat")
        pg.click("#checkCard")
        pg.click("#smallCard")
        pg.click("#photoWorked")
        pg.get_by_role("heading", name="Koma is in your camera").wait_for()

    # ---------------------------------------------------------------- an interrupted installation
    def interrupted(self, pg, result=None):
        """Open the retry page with Ricoh's file chosen."""
        pg.click("#resume")
        pg.set_input_files("#installSource", STOCK)
        pg.wait_for_selector("#retrySame")

    def start_update(self, pg):
        pg.click("#existing")
        self.photo(pg, "#installPhoto", b"240K1.0")
        pg.click("#installSkip")
        pg.set_input_files("#installSource", STOCK)
        pg.click("#prepareService")
        pg.wait_for_selector("#serviceRan")

    def test_card_writer_matches_app(self):
        helper = Path(__file__).resolve().parents[2] / "komaapp/src/lib/serviceCard.js"
        self.assertIn(helper.read_text().split("export ", 1)[1], self.file.read_text())

    @needs_stock
    def test_retry_protects_shooting_card(self):
        pg = self.site("#install")
        self.card(pg)
        self.interrupted(pg)
        for name in ("GRMOD.BIN", "PARAM.CUR", "KOMALOG.TXT"):
            self.write(pg, name, "standalone camera file")
        before = self.on_sd(pg)
        self.rejected(pg, "#retrySame")
        self.assertEqual(self.on_sd(pg), before)
        self.assertFalse(pg.is_visible("#retryPrepare"))
        pg.evaluate("""async () => {
            const dcim=await sd.getDirectoryHandle('DCIM');
            const folder=await dcim.getDirectoryHandle('100RICOH',{create:true});
            await folder.getFileHandle('RIMG0001.JPG',{create:true});
        }""")
        self.rejected(pg, "#retrySame")
        self.assertEqual(self.on_sd(pg), before)

    @needs_stock
    def test_earlier_session_only_exports_files_and_uses_a_clean_card(self):
        pg = self.site("#install")
        self.card(pg)
        old = self.previous(pg)
        self.write(pg, "KOMAID.TXT", "another session")
        self.write(pg, "KOMABAK.BIN", old)
        self.write(pg, "IROMINST.TXT", "koma=once")
        self.write(pg, "KOMAPKG.BIN", "partial")
        before = self.on_sd(pg)
        self.interrupted(pg)
        pg.click("#retrySame")
        pg.click("#retrySaved")
        self.rejected(pg, "#retryPrepare")
        self.assertEqual(self.on_sd(pg), before)
        self.assertEqual(self.on_pc(pg)["KOMABAK.BIN"], before["KOMABAK.BIN"])
        pg.evaluate("""async () => {
            const root=await navigator.storage.getDirectory();
            window.sd=await root.getDirectoryHandle('other',{create:true});
            await sd.getDirectoryHandle('DCIM',{create:true});
        }""")
        self.watch(pg)
        pg.click("#retryPrepare")
        self.prepared(pg, old)

    @needs_stock
    def test_card_changes_before_retry(self):
        for name, replacement in (("KOMAPKG.BIN", None), ("GRMOD.BIN", "unrelated"), ("PARAM.OK", "new"),
                                  ("KOMAID.TXT", "swapped"), ("grmod.bin", "ambiguous"), ("KOMABAK.BIN", None)):
            with self.subTest(name=name):
                pg = self.site("#install")
                self.card(pg)
                self.start_update(pg)
                self.write(pg, "KOMABAK.BIN", self.previous(pg))
                pg.click("#powerLost")
                pg.click("#retrySame")
                pg.click("#retrySaved")
                pg.wait_for_selector("#retryPrepare")
                if replacement is None:
                    self.remove(pg, name)
                else:
                    self.write(pg, name, replacement)
                before = self.on_sd(pg)
                self.rejected(pg, "#retryPrepare")
                self.assertEqual(before, self.on_sd(pg))

    @needs_stock
    def test_failed_card_writes_never_arm_before_verified_payload(self):
        for cut in ("KOMAID.TXT", "KOMAPKG.BIN", "GRMOD.BIN"):
            with self.subTest(cut=cut):
                pg = self.site("#install")
                self.card(pg)
                pg.click("#existing")
                self.photo(pg, "#installPhoto", b"240K1.0")
                pg.click("#installSkip")
                pg.set_input_files("#installSource", STOCK)
                pg.evaluate("""cut => {
                    const f = FileSystemFileHandle.prototype, open = f.createWritable;
                    f.createWritable = async function(...a) {
                        const stream = await open.apply(this,a);
                        if(this.name === cut) stream.write = async () => { throw new DOMException('full','QuotaExceededError'); };
                        return stream;
                    };
                }""", cut)
                self.rejected(pg, "#prepareService")
                self.assertFalse(pg.is_visible("#serviceRan"))
                card = self.on_sd(pg)
                if cut != "GRMOD.BIN":
                    self.assertNotIn("GRMOD.BIN", card)
                else:
                    self.assertEqual(card["KOMAPKG.BIN"], self.data["package"]["sha256"])
                    self.assertEqual(card["GRMOD.BIN"], hashlib.sha256(b"").hexdigest())
                pg.context.close()
                self.contexts.pop()

    @needs_stock
    def test_retry_disconnect_and_backup_failure(self):
        for cut in ("backup", "GRMOD.BIN", "IROMINST.TXT", "KOMABAK.BIN"):
            with self.subTest(cut=cut):
                pg = self.site("#install")
                self.card(pg)
                self.start_update(pg)
                self.write(pg, "IROMINST.TXT", "koma=once\nversion=1\nresult=backup_fail\nend=1\n")
                self.write(pg, "KOMABAK.BIN", "partial")
                before = self.on_sd(pg)
                pg.click("#powerLost")
                pg.click("#retrySame")
                if cut == "backup":
                    pg.evaluate("""() => {
                        FileSystemFileHandle.prototype.createWritable = async () => { throw new DOMException('full','QuotaExceededError'); };
                    }""")
                    self.rejected(pg, "#retrySaved")
                    self.assertEqual(before, self.on_sd(pg))
                    self.assertFalse(pg.is_visible("#retryPrepare"))
                else:
                    pg.click("#retrySaved")
                    pg.wait_for_selector("#retryPrepare")
                    pg.evaluate("""cut => {
                        const d = FileSystemDirectoryHandle.prototype, unlink = d.removeEntry;
                        d.removeEntry = async function(name, ...args) {
                            await unlink.call(this,name,...args);
                            if(name===cut) throw new DOMException('disconnected','InvalidStateError');
                        };
                    }""", cut)
                    self.rejected(pg, "#retryPrepare")
                    after = self.on_sd(pg)
                    self.assertNotIn("GRMOD.BIN", after)
                    self.assertEqual(after["KOMAPKG.BIN"], before["KOMAPKG.BIN"])
                    self.assertEqual(self.on_pc(pg)["KOMABAK.BIN"], before["KOMABAK.BIN"])
                    self.assertFalse(pg.is_visible("#serviceRan"))
                pg.context.close()
                self.contexts.pop()

    def prepared(self, pg, backup: bytes | None):
        """The card as the installer needs it: these files and no others, GRMOD.BIN written last."""
        pg.wait_for_selector("#serviceRan")
        want = {"GRMOD.BIN": self.data["install"]["sha256"], "KOMAPKG.BIN": self.data["package"]["sha256"]}
        if backup:
            want["KOMABAK.BIN"] = hashlib.sha256(backup).hexdigest()
        self.assertEqual({k: v for k, v in self.on_sd(pg).items() if k != "KOMAID.TXT"}, want)
        self.assertEqual(pg.evaluate("window.wrote.at(-1)"), "GRMOD.BIN")

    def watch(self, pg):
        pg.evaluate("""() => {
            window.wrote=[]; const f=FileSystemFileHandle.prototype, w=f.createWritable;
            f.createWritable=function(...a) { wrote.push(this.name); return w.apply(this,a); };
        }""")

    def on_pc(self, pg) -> dict:
        """The last folder of files saved to the computer: {name: SHA-256}."""
        return pg.evaluate("""async () => {
            const all={};
            for await(const folder of pc.values()) { for await(const [n,e] of folder.entries()) all[n]=await sha256Hex(await readTest(folder,n)); }
            return all;
        }""")

    def finished(self, pg, result, old=None, before=None):
        self.remove(pg, "GRMOD.BIN")
        self.write(pg, "IROMINST.TXT", fixture.report("install", result, self.data["package"], before))
        pg.click("#serviceRan")
        pg.click("#readReceipt")
        pg.click("#saveReceipt")
        pg.wait_for_selector("#confirmInternal")

    @needs_stock
    def test_retry_with_the_same_card(self):
        for report, package in ((None, True), ("", True), ("koma=once\nversion=1\nresu", False)):
            with self.subTest(report=report):
                pg = self.site("#install")
                self.card(pg)
                old = self.previous(pg)
                module = loader.apply_delta(STOCK.read_bytes(), bundle.read(bundle.load()["package"]))
                self.start_update(pg)
                self.remove(pg, "GRMOD.BIN")
                self.write(pg, "KOMAPKG.BIN", module if package else module[:5000])
                self.write(pg, "KOMABAK.BIN", old)
                self.write(pg, "KOMALOG.TXT", "log")
                if report is not None:
                    self.write(pg, "IROMINST.TXT", report)
                pg.click("#powerLost")
                self.watch(pg)
                pg.click("#retrySame")
                pg.click("#retrySaved")
                pg.wait_for_selector("#retryPrepare")
                self.assertEqual(self.on_pc(pg)["KOMABAK.BIN"], hashlib.sha256(old).hexdigest())
                self.assertEqual("IROMINST.TXT" in self.on_pc(pg), report is not None)
                pg.click("#retryPrepare")
                pg.wait_for_selector("#serviceRan")
                self.assertIn("KOMALOG.TXT", self.on_sd(pg))
                self.remove(pg, "KOMALOG.TXT")
                self.prepared(pg, old)
                self.assertEqual("KOMAPKG.BIN" in pg.evaluate("window.wrote"), not package)
                self.finished(pg, "recovered")
                pg.context.close()
                self.contexts.pop()

    @needs_stock
    def test_retry_when_power_failed_while_the_backup_was_written(self):
        """GRMOD.BIN is still there: nothing inside the camera changed, so the partial backup just comes off."""
        pg = self.site("#install")
        self.card(pg)
        self.start_update(pg)
        self.write(pg, "KOMABAK.BIN", "half")
        pg.click("#powerLost")
        self.watch(pg)
        pg.click("#retrySame")
        pg.click("#retrySaved")
        pg.wait_for_selector("#retryPrepare")
        self.assertEqual(pg.locator("#savedBackup").count(), 0)
        self.assertEqual(self.on_pc(pg)["KOMABAK.BIN"], hashlib.sha256(b"half").hexdigest())
        pg.click("#retryPrepare")
        self.prepared(pg, None)
        self.finished(pg, "installed")

    @needs_stock
    def test_retry_replaces_a_damaged_backup_with_the_saved_one(self):
        pg = self.site("#install")
        self.card(pg)
        old = self.previous(pg)
        self.start_update(pg)
        self.remove(pg, "GRMOD.BIN")
        self.write(pg, "KOMABAK.BIN", "half")
        pg.click("#powerLost")
        self.watch(pg)
        pg.click("#retrySame")
        pg.click("#retrySaved")
        pg.set_input_files("#savedBackup", dict(name="KOMABAK.BIN", mimeType="application/octet-stream", buffer=b"wrong"))
        pg.locator("#installStatus.error").wait_for()
        pg.set_input_files("#savedBackup", dict(name="KOMABAK.BIN", mimeType="application/octet-stream", buffer=old))
        pg.get_by_text("Setup will add your saved copy", exact=False).wait_for()
        pg.click("#retryPrepare")
        self.prepared(pg, old)

    @needs_stock
    def test_retry_with_another_card(self):
        for saved in (True, False):
            with self.subTest(saved=saved):
                pg = self.site("#install")
                self.card(pg)
                old = self.previous(pg)
                self.interrupted(pg)
                self.watch(pg)
                pg.click("#retryFresh")
                if saved:
                    pg.set_input_files("#savedBackup", dict(name="KOMABAK.BIN", mimeType="application/octet-stream", buffer=old))
                    pg.get_by_text("Setup will add your saved copy", exact=False).wait_for()
                self.write(pg, "photo.jpg", "x")
                self.rejected(pg, "#retryPrepare")
                self.assertEqual(list(self.on_sd(pg)), ["photo.jpg"])
                self.remove(pg, "photo.jpg")
                pg.click("#retryPrepare")
                self.prepared(pg, old if saved else None)
                empty = {"bytes": 0, "sum": "0x00000000", "valid": 0}
                self.finished(pg, "recovered", before=empty if saved else None)
                pg.context.close()
                self.contexts.pop()

    @needs_stock
    def test_each_failed_result_leads_to_the_right_retry(self):
        old = b"an older Koma package"
        held = {"bytes": len(old), "sum": "0x00000abc"}
        for result, says in (("backup_fail", "use the backup"), ("unknown_prior", "can’t be identified"),
                             ("restored", "put your previous Koma back"), ("verify_fail", "no usable copy"),
                             ("same", None), ("cut", "didn’t finish")):
            with self.subTest(result=result):
                pg = self.site("#install")
                self.card(pg)
                self.previous(pg)
                pg.click("#existing")
                self.photo(pg, "#installPhoto", b"240K1.0")
                pg.click("#installSkip")
                pg.set_input_files("#installSource", STOCK)
                pg.click("#prepareService")
                pg.wait_for_selector("#serviceRan")
                self.watch(pg)
                if result not in ("backup_fail", "unknown_prior"):   # these two leave the installer on the card
                    self.remove(pg, "GRMOD.BIN")
                if result == "same":
                    self.finished_same(pg)
                    pg.context.close()
                    self.contexts.pop()
                    continue
                if result != "cut":
                    self.write(pg, "IROMINST.TXT", fixture.report("install", result, self.data["package"], held))
                if result != "unknown_prior":
                    self.write(pg, "KOMABAK.BIN", old)
                pg.click("#serviceRan")
                self.rejected(pg)
                self.assertIn(says, pg.inner_text("#installStatus"))
                pg.click("#retryInstall")
                pg.click("#retrySame")
                pg.click("#retrySaved")
                if result == "unknown_prior":
                    pg.wait_for_selector("#fallbackGuide")
                    self.assertEqual(pg.locator("#retryPrepare").count(), 0)   # nothing new to prove it with
                    pg.set_input_files("#savedBackup", dict(name="KOMABAK.BIN", mimeType="application/octet-stream", buffer=old))
                pg.click("#retryPrepare")
                self.prepared(pg, None if result == "backup_fail" else old)
                if result == "backup_fail":
                    self.write(pg, "KOMABAK.BIN", old)
                    self.finished(pg, "installed", before=held)
                else:
                    self.finished(pg, "recovered")
                pg.context.close()
                self.contexts.pop()

    def finished_same(self, pg):
        package = self.data["package"]
        self.write(pg, "IROMINST.TXT", fixture.report("install", "same", package, package))
        pg.click("#serviceRan")
        pg.click("#readReceipt")
        pg.click("#saveReceipt")
        pg.wait_for_selector("#confirmInternal")

    @needs_stock
    def test_a_card_from_an_earlier_setup_offers_the_retry(self):
        pg = self.site("#install")
        self.card(pg)
        self.write(pg, "KOMABAK.BIN", self.previous(pg))
        pg.click("#existing")
        self.photo(pg, "#installPhoto", b"240K1.0")
        pg.click("#installSkip")
        pg.set_input_files("#installSource", STOCK)
        self.rejected(pg, "#prepareService")
        pg.click("#retryInstall")
        pg.wait_for_selector("#retrySame")
        pg.click("#fallbackGuide")
        pg.wait_for_selector("#installSave")

    @needs_stock
    def test_repeat_an_interrupted_removal(self):
        pg = self.site("#stock")
        self.card(pg)
        old = self.previous(pg)
        self.photo(pg, "#stockBefore", self.data["tag"].encode())
        pg.click("#installSkip")
        pg.set_input_files("#stockSource", STOCK)
        pg.click("#prepareService")
        pg.wait_for_selector("#serviceRan")
        self.watch(pg)
        self.remove(pg, "GRMOD.BIN")
        self.write(pg, "KOMABAK.BIN", old)
        pg.click("#serviceRan")
        self.rejected(pg)
        pg.click("#retryInstall")
        pg.click("#retrySame")
        pg.click("#retrySaved")
        pg.click("#retryPrepare")
        pg.wait_for_selector("#serviceRan")
        files = self.on_sd(pg)
        self.assertEqual(set(files), {"GRMOD.BIN", "KOMAID.TXT", "KOMARM.TXT"})
        self.assertEqual(files["GRMOD.BIN"], self.data["remove"]["sha256"])
        # the removal tool refuses an unfinished copy: install first
        self.write(pg, "IROMINST.TXT", fixture.report("remove", "unknown_prior"))
        pg.click("#serviceRan")
        self.rejected(pg)
        pg.click("#retryInstall")
        pg.click("#installFirst")
        pg.wait_for_selector("#internal")

    @needs_stock
    def test_a_reloaded_tab_asks_for_the_ricoh_file_again(self):
        pg = self.site("#install")
        pg.click("#existing")
        self.photo(pg, "#installPhoto", b"240K1.0")
        pg.click("#installSkip")
        pg.set_input_files("#installSource", STOCK)
        pg.wait_for_selector("#prepareService")
        pg.reload()
        pg.wait_for_selector("#installSource", state="attached")
        self.assertFalse(pg.is_visible("#prepareService"))
        pg.set_input_files("#installSource", STOCK)
        pg.wait_for_selector("#prepareService")

    @needs_stock
    def test_a_damaged_page_writes_nothing(self):
        pg = self.site("#install")
        self.card(pg)
        pg.evaluate("() => { const d = b64(installData.package.delta); d[d.length - 1] ^= 1; installData.package.delta = btoa(Array.from(d, x => String.fromCharCode(x)).join('')); }")
        pg.click("#existing")
        self.photo(pg, "#installPhoto", b"240K1.0")
        pg.click("#installSkip")
        pg.set_input_files("#installSource", STOCK)
        self.rejected(pg, "#prepareService")
        self.assertIn("damaged", pg.inner_text("#installStatus"))
        self.assertEqual(self.on_sd(pg), {})

    @needs_stock
    def test_uninstall(self):
        pg = self.site("#stock", width=360, height=820)
        self.card(pg)
        old = self.previous(pg)
        self.photo(pg, "#stockBefore", self.data["tag"].encode())
        self.write(pg, "PARAM.CUR", bytes(4096))
        pg.click("#readOriginal")
        pg.click("#saveOriginal")
        pg.wait_for_selector("#prepareService, label:has(#stockSource)")
        self.remove(pg, "PARAM.CUR")
        from_delta = "delta" in self.data["remove"]
        if from_delta:
            pg.set_input_files("#stockSource", STOCK)
        pg.click("#prepareService")
        pg.wait_for_selector("#serviceRan")
        files = self.on_sd(pg)
        self.assertEqual(files["GRMOD.BIN"], self.data["remove"]["sha256"])
        self.assertEqual(files["KOMARM.TXT"], hashlib.sha256(b"").hexdigest())
        pg.click("#serviceRan")
        self.rejected(pg)
        self.remove(pg, "GRMOD.BIN")
        self.write(pg, "IROMINST.TXT", fixture.report("remove", "removed"))
        self.rejected(pg)  # no backup
        self.write(pg, "KOMABAK.BIN", "broken")
        self.rejected(pg)
        self.write(pg, "KOMABAK.BIN", old)
        self.write(pg, "IROMINST.TXT", fixture.report("remove", "removed").replace("result=removed", "result=failed"))
        self.rejected(pg)
        self.write(pg, "IROMINST.TXT", fixture.report("remove", "removed"))
        pg.click("#readReceipt")
        pg.click("#saveReceipt")
        pg.click("#continueRestore")
        if not from_delta:
            pg.set_input_files("#stockSource", STOCK)
        self.download(pg, "QRFLECT3", STOCK_SHA)
        pg.click("#prompt")
        pg.click("#installNext")
        self.photo(pg, "#stockAfter", b"240K1.0")
        pg.locator("#installStatus.error").wait_for()
        self.photo(pg, "#stockAfter", b"Rev0240")
        pg.get_by_text("The internal Koma file is gone.", exact=False).wait_for()

    # ---------------------------------------------------------------- Koma on a card
    @needs_exe
    def test_upgrade_to_ricoh_240_first(self):
        pg = self.local()
        self.on_card(pg)
        pg.click("#installByPhoto")
        self.photo(pg, "#installPhoto", b"Rev0108")
        pg.wait_for_selector("#installSkip")
        self.assertIn("twice", pg.inner_text("#installBody"))
        pg.click("#installSkip")
        data = RICOH_EXE.read_bytes()
        pg.set_input_files("#ricohSource", dict(name="gr-240.exe", mimeType="application/octet-stream",
                                                buffer=data[:-1] + bytes([data[-1] ^ 1])))
        pg.locator("#installStatus").filter(has_text="original").wait_for()
        self.assertFalse(pg.is_visible("#installSave"))
        pg.set_input_files("#ricohSource", RICOH_EXE)
        self.download(pg, "QRFLECT3", STOCK_SHA)
        self.download(pg, "QRFLECT7", ADJ_SHA)
        pg.click("#prompt")
        pg.click("#installNext")
        self.assertIn("Remove both", pg.inner_text("#installTitle"))
        pg.click("#ricohReturn")
        pg.click("#installVersion")
        self.download(pg, "QRFLECT3", loader.KOMA10_SHA256)

    @needs_stock
    def test_card_install_and_startup_check(self):
        pg = self.local()
        self.on_card(pg)
        pg.click("#installByPhoto")
        pg.set_input_files("#installPhoto", dict(name="bad.jpg", mimeType="image/jpeg", buffer=b"bad"))
        pg.locator("#installStatus.error").wait_for()
        self.photo(pg, "#installPhoto", b"Rev0240")
        pg.click("#installSkip")
        pg.set_input_files("#installSource", dict(name="bad", mimeType="application/octet-stream", buffer=bytes(2202472)))
        pg.locator("#installStatus.error").wait_for()
        pg.set_input_files("#installSource", STOCK)
        self.download(pg, "QRFLECT3", loader.KOMA10_SHA256)
        pg.click("#prompt")
        pg.click("#installNext")
        data = self.download(pg, "GRMOD.BIN", self.data["package"]["sha256"])
        self.assertFalse(pg.is_visible("#installFolder"))
        pg.click("#installTrouble")
        with tempfile.TemporaryDirectory() as temp:
            card = Path(temp)

            def check(expected):
                pg.set_input_files("#installFolder", card)
                pg.locator("#installStatus").filter(has_text=expected).wait_for()

            module, log, settings = card / "GRMOD.BIN", card / "KOMALOG.TXT", card / "PARAM.CUR"
            module.write_bytes(data)
            (card / "QRFLECT7").touch()
            check("Move QRFLECT7")
            (card / "QRFLECT7").unlink()
            module.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
            check("failed verification")
            module.write_bytes(data)
            check("No usable")
            record = data[data.index(b"KOMA TLM V1\n"):].split(b"END\n")[0] + b"END\n"
            for key, value in (("STAGE", 3), ("POOL", 0x3F80), ("RES", 0x3DAE00), ("SMC2", 0xA5), ("FRESH", 0x3C),
                               ("CANRY", 0xC0000000 | self.data["package"]["resident"])):
                record = record.replace(f"{key:5}=--------".encode(), f"{key:5}={value:08X}".encode())
            log.write_bytes(record)
            check("couldn’t confirm Koma started")
            record = record.replace(b"BUILD=--------", b"BUILD=" + self.data["package"]["build"].encode())
            log.write_bytes(record.replace(b"CANRY=C", b"CANRY=8"))
            check("couldn’t confirm Koma started")
            log.write_bytes(record)
            cur = bytearray(4096)
            settings.write_bytes(cur)
            check("does not match")
            cur[:4] = b"MG1H"
            cur[0x8d0:0x8da] = b"KSIO\x01240K2"
            settings.write_bytes(cur)
            check("does not match")
            cur[0x8d5:0x8dc] = self.data["tag"].encode()
            settings.write_bytes(cur)
            check(f"Koma {self.data['version']} started successfully")

    @needs_stock
    def test_card_update_and_save_failures(self):
        pg = self.local("")
        pg.click('#v-home a[href="#install"]')
        self.on_card(pg)
        pg.click("#installByPhoto")
        self.photo(pg, "#installPhoto", b"240K1.0")
        pg.wait_for_selector("#installSkip")
        pg.click("#backLink")
        pg.wait_for_selector("#installPhoto", state="attached")
        pg.go_forward()
        pg.click("#installSkip")
        pg.set_input_files("#installSource", STOCK)
        pg.wait_for_selector("#installSave")
        self.assertIn("Put Koma", pg.inner_text("#installTitle"))
        picker = "() => { window.showSaveFilePicker = async () => %s; }"
        pg.evaluate(picker % "{ throw new DOMException('cancel','AbortError'); }")
        pg.go_back()
        pg.go_forward()
        pg.click("#installSave")
        pg.wait_for_function("() => !$('installSave').disabled")
        pg.evaluate(picker % "({name:'GRMOD (1).BIN'})")
        pg.click("#installSave")
        pg.locator("#installStatus").filter(has_text="Keep the name").wait_for()
        pg.evaluate(picker % "({createWritable: async () => ({write: async () => {throw Error('disk full')}})})")
        pg.click("#installSave")
        pg.locator("#installStatus.error").filter(has_text="free space").wait_for()
        pg.evaluate(picker % "({createWritable: async () => ({write: async () => {}, close: async () => {}})})")
        pg.click("#installSave")
        pg.click("#installNext")
        self.assertIn("Koma is ready", pg.inner_text("#installTitle"))
        pg.click("#done")
        pg.click('#v-home a[href="#install"]')
        pg.wait_for_selector("#internal")

    def test_restore_ricoh(self):
        pg = self.local("#stock")
        self.photo(pg, "#stockBefore", b"Rev0240")
        pg.get_by_role("heading", name="Already running Ricoh 2.40").wait_for()
        pg.go_back()
        self.photo(pg, "#stockBefore", b"Rev024M")
        pg.wait_for_selector("#installSkip")
        self.assertNotIn("stays on", pg.inner_text("#installBody"))
        pg.go_back()
        invalid = jpeg(b"Rev024M").replace(b"Digital", b"DIGITAL")
        pg.set_input_files("#stockBefore", dict(name="wrong.jpg", mimeType="image/jpeg", buffer=invalid))
        pg.locator("#installStatus.error").wait_for()
        for tag in (b"240K2", b"240K1.0", b"240K1.1"):
            self.photo(pg, "#stockBefore", tag)
            pg.wait_for_selector("#installSkip")
            self.assertIn("stays on", pg.inner_text("#installBody"))
            if tag != b"240K1.1":
                pg.go_back()
        pg.click("#installSkip")
        pg.click("#keepInternal")
        pg.set_input_files("#stockSource", dict(name="wrong", mimeType="application/octet-stream", buffer=bytes(2202472)))
        pg.locator("#installStatus.error").wait_for()
        self.assertFalse(pg.is_visible("#installSave"))
        pg.click("#alreadyCopied")
        pg.click("#prompt")
        pg.click("#installNext")
        self.photo(pg, "#stockAfter", b"Rev0240")
        pg.get_by_role("heading", name="Ricoh 2.40 restored").wait_for()


if __name__ == "__main__":
    unittest.main()
