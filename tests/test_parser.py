from __future__ import annotations

import gzip
import tempfile
import unittest
from pathlib import Path

from sodarx.parser import parse_file


SAMPLE = """SDR 180802002000 UTC+08 AVE   600 MIN    30 MAX   610 NOI   690 STP    20
H      40    60    80   100
F01  35.5  32.7  29.2  31.4
SN1  21.4  -0.8   1.9   1.7
ER1     0   020     0     0
"""


class ParserTest(unittest.TestCase):
    def test_fixed_width_empty_and_negative(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.SDR"
            path.write_text(SAMPLE, encoding="ascii")
            records = parse_file(path)
        self.assertEqual(len(records), 1)
        rec = records[0]
        self.assertEqual(rec.heights, [40.0, 60.0, 80.0, 100.0])
        self.assertTrue(rec.has("SN1"))
        self.assertEqual(rec.get("SN1")[1], -0.8)
        self.assertEqual(rec.raw_codes["ER1"][1], "020")
        self.assertEqual(rec.config["AVE"], "600")
        self.assertEqual(rec.config["STP"], "20")
        self.assertEqual(rec.spectra_count, 1)

    def test_gzip_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.sdr.gz"
            with gzip.open(path, "wt", encoding="ascii") as f:
                f.write(SAMPLE)
            records = parse_file(path)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].heights[0], 40.0)

    def test_six_column_grid_with_signs_and_blanks(self):
        data = """SDR 180802002000 UTC+08 AVE   600 MIN    30 MAX   610 STP    20
H      40    60    80   100
SN1  21.4  -0.8   1.9   1.7
ER1     0   020     0     0
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "grid.SDR"
            path.write_text(data, encoding="ascii")
            records = parse_file(path)
        rec = records[0]
        self.assertEqual(rec.heights, [40.0, 60.0, 80.0, 100.0])
        self.assertEqual(rec.get("SN1"), [21.4, -0.8, 1.9, 1.7])
        self.assertEqual(rec.raw_codes["ER1"], ["0", "020", "0", "0"])


if __name__ == "__main__":
    unittest.main()
