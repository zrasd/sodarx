from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from sodarx.parser import parse_file
from sodarx.standardize import export_netcdf, height_statistics, infer_height_grid

try:
    import netCDF4  # noqa: F401
    HAS_NETCDF = True
except ImportError:
    HAS_NETCDF = False


SAMPLE = """SDR 180802002000 UTC+08 AVE   600 MIN    30 MAX   610 STP    20
H      40    60    80   100
SN1  21.4  -0.8   1.9   1.7
"""


class StandardizeTest(unittest.TestCase):
    def setUp(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.SDR"
            path.write_text(SAMPLE, encoding="ascii")
            self.records = parse_file(path)

    def test_height_statistics(self):
        grid = infer_height_grid(self.records)
        self.assertEqual(grid, [40.0, 60.0, 80.0, 100.0])
        stats = height_statistics(self.records, "SN1", grid)
        self.assertEqual(stats["40.0"]["n"], 1)
        self.assertAlmostEqual(stats["40.0"]["mean"], 21.4)
        self.assertEqual(stats["80.0"]["mean"], 1.9)

    @unittest.skipUnless(HAS_NETCDF, "netCDF4 is not installed")
    def test_netcdf_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "sample.nc"
            export_netcdf(self.records, out, field_names=["SN1"])
            self.assertTrue(out.exists())
            with netCDF4.Dataset(out) as ds:
                self.assertEqual(ds.getncattr("Conventions"), "CF-1.8")
                self.assertEqual(ds.variables["time"].getncattr("axis"), "T")
                self.assertEqual(ds.variables["height"].getncattr("positive"), "up")
                self.assertEqual(ds.variables["qc_SN1"].getncattr("flag_meanings"),
                                 "valid suspect missing invalid")


if __name__ == "__main__":
    unittest.main()
