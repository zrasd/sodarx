import unittest

from sodarx.diagnostics import shear_exponent, wind_components, wind_power_density


class DiagnosticsTest(unittest.TestCase):
    def test_shear_and_components(self):
        self.assertAlmostEqual(shear_exponent(5, 6, 40, 80), 0.263, places=3)
        u, v = wind_components(10, 90)
        self.assertAlmostEqual(u, -10.0)
        self.assertAlmostEqual(v, 0.0, places=6)

    def test_power_density(self):
        self.assertAlmostEqual(wind_power_density(10, rho=1.225), 612.5)
        self.assertIsNone(wind_power_density(-1))


if __name__ == "__main__":
    unittest.main()

