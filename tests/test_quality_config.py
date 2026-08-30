from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from sodarx.parser import parse_file
from sodarx.quality import (
    QualityConfig,
    QualityFlag,
    build_quality_masks,
    field_summary,
    summarize_quality,
)


class QualityConfigTest(unittest.TestCase):
    def test_threshold_flags(self):
        sample = """SDR 180802002000 UTC+08 AVE   600 MIN    30 MAX   610 STP    20
H      40    60
SN1  21.4  -0.8
DA1   100    50
ER1     0     0
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.SDR"
            path.write_text(sample, encoding="ascii")
            rec = parse_file(path)[0]
        masked = build_quality_masks(rec, QualityConfig(snr_min=0, da_min=80))
        self.assertEqual(masked.flags["SN1"][0], QualityFlag.VALID)
        self.assertEqual(masked.flags["SN1"][1], QualityFlag.SUSPECT)
        self.assertEqual(masked.flags["DA1"][1], QualityFlag.SUSPECT)
        summary = field_summary([rec], "SN1", QualityConfig(snr_min=0, da_min=80))
        self.assertEqual(summary["valid"], 1)
        self.assertEqual(summary["suspect"], 1)

    def test_custom_er_check(self):
        # A custom ER checker treats codes "0" and "1" as clean; the default
        # conservative rule would flag ER=1 as suspect.
        sample = """SDR 180802002000 UTC+08 AVE   600 MIN    30 MAX   610 STP    20
H      40    60
V     1.2   2.3
ER1     0     1
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.SDR"
            path.write_text(sample, encoding="ascii")
            rec = parse_file(path)[0]
        custom = QualityConfig(er_check=lambda raw: raw in ("0", "1"))
        masked = build_quality_masks(rec, custom)
        self.assertEqual(masked.flags["V"], [QualityFlag.VALID, QualityFlag.VALID])
        default = build_quality_masks(rec, QualityConfig())
        self.assertEqual(default.flags["V"][1], QualityFlag.SUSPECT)

    def test_custom_field_rules(self):
        # A custom dictionary can disable a default rule for SNR fields and
        # attach a physical-range rule to otherwise unconstrained P1 values.
        sample = (
            "SDR 180802002000 UTC+08 AVE   600 MIN    30 MAX   610 STP    20\n"
            "H      40    60\n"
            f"SN1{-40.0:>6}{0.0:>6}\n"
            f"P1 {100.0:>6}{1.0:>6}\n"
            f"ER1{0:>6}{0:>6}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.SDR"
            path.write_text(sample, encoding="ascii")
            rec = parse_file(path)[0]

        custom = QualityConfig(field_rules={"SN*": "none", "P1": "speed"})
        masked = build_quality_masks(rec, custom)
        self.assertEqual(masked.flags["SN1"], [QualityFlag.VALID, QualityFlag.VALID])
        self.assertEqual(masked.flags["P1"], [QualityFlag.SUSPECT, QualityFlag.VALID])
        summary = summarize_quality([rec], custom)
        self.assertEqual(summary.suspect_cells, 1)

        default = build_quality_masks(rec, QualityConfig())
        self.assertEqual(default.flags["SN1"][0], QualityFlag.SUSPECT)
        self.assertEqual(default.flags["P1"], [QualityFlag.VALID, QualityFlag.VALID])

    def test_custom_field_rules_callback(self):
        # A callable field-rules resolver is also accepted; None falls back to
        # the default mapping, so V/D/SN/DA keep their shipped behaviour.
        sample = (
            "SDR 180802002000 UTC+08 AVE   600 MIN    30 MAX   610 STP    20\n"
            "H      40    60\n"
            f"SN1{-40.0:>6}{0.0:>6}\n"
            f"P1 {100.0:>6}{1.0:>6}\n"
            f"ER1{0:>6}{0:>6}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.SDR"
            path.write_text(sample, encoding="ascii")
            rec = parse_file(path)[0]

        resolver = lambda name: "speed" if name.startswith("P") else None
        masked = build_quality_masks(
            rec,
            QualityConfig(field_rules=resolver),
        )
        self.assertEqual(masked.flags["P1"], [QualityFlag.SUSPECT, QualityFlag.VALID])
        self.assertEqual(masked.flags["SN1"][0], QualityFlag.SUSPECT)


if __name__ == "__main__":
    unittest.main()
