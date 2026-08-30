from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from sodarx.parser import parse_file
from sodarx.quality import QualityFlag, build_quality_masks, summarize_quality


SAMPLE = """SDR 180802002000 UTC+08 AVE   600 MIN    30 MAX   610 STP    20
H      40    60    80   100
SN1  21.4  -0.8   1.9   1.7
ER1     0   020     0     0
DA1    90    80    70    60
"""


class QualityTest(unittest.TestCase):
    def test_mask_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.SDR"
            path.write_text(SAMPLE, encoding="ascii")
            rec = parse_file(path)[0]
        masked = build_quality_masks(rec)
        self.assertEqual(masked.flags["SN1"][0], QualityFlag.VALID)
        self.assertEqual(masked.flags["SN1"][1], QualityFlag.SUSPECT)

    def test_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.SDR"
            path.write_text(SAMPLE, encoding="ascii")
            recs = parse_file(path)
        summary = summarize_quality(recs)
        self.assertEqual(summary.er_zero, 3)
        self.assertEqual(summary.sn_valid, 4)
        self.assertEqual(summary.da_valid, 4)


if __name__ == "__main__":
    unittest.main()
