# SPDX-License-Identifier: MIT
"""SoapySX wiring files are read like device-tree strings: a trailing newline
would become part of the value ("m17\\n" is an unknown board)."""

import unittest
from pathlib import Path

WIRING = Path(__file__).resolve().parent.parent / "config" / "soapysx-wiring"


class WiringFiles(unittest.TestCase):
    def test_values_have_no_trailing_newline(self):
        files = [p for p in WIRING.rglob("*") if p.is_file() and p.suffix != ".md"]
        self.assertTrue(files, f"no wiring files under {WIRING}")
        for p in files:
            with self.subTest(file=str(p.relative_to(WIRING))):
                data = p.read_bytes()
                self.assertTrue(data, "empty value")
                self.assertFalse(data.endswith((b"\n", b"\r")), "ends with a newline")

    def test_each_wiring_dir_has_a_name_file(self):
        for d in [p for p in WIRING.iterdir() if p.is_dir()]:
            with self.subTest(dir=d.name):
                self.assertTrue((d / "name").is_file(), "SoapySX needs a 'name' file to use the directory")


if __name__ == "__main__":
    unittest.main()
