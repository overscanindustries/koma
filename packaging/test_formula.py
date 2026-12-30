import tempfile
import unittest
from pathlib import Path

import check_formula
import koma_build


class Formula(unittest.TestCase):
    def test_exact_source_archive_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / koma_build.build_sdist(tmp)
            formula = Path(tmp) / "koma.rb"
            with self.assertRaises(ValueError):
                check_formula.check(archive, check_formula.TEMPLATE)
            formula.write_text(check_formula.render(archive), encoding="utf-8")
            check_formula.check(archive, formula)
            with self.assertRaises(ValueError):
                check_formula.render(Path(tmp) / "pyusb-1.3.1.tar.gz")
            archive.write_bytes(archive.read_bytes() + b"changed")
            with self.assertRaises(ValueError):
                check_formula.check(archive, formula)
