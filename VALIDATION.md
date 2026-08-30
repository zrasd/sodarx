# sodarx Validation Record

Version 1.0.0

This document records the internal validation performed for the release
described in the SoftwareX manuscript. It reports parser consistency,
reproducibility and quality-flag behaviour. It does not claim an accuracy
assessment of the SODAR measurements.

## 1. Unit tests

Run the test suite with:

```bash
python -m unittest discover -s tests -v
```

The release includes 13 unit-test methods. The NetCDF4 export test runs when the
optional `sodarx[netcdf]` extra is installed.

The tests cover:

- Fixed-width parsing of blank cells and negative values;
- `.SDR` and `.sdr.gz` handling;
- Six-character value columns, including signed values and blank slots;
- `SN1` and `ER1` identification and raw ER-code preservation;
- Default four-state masks (`valid`, `suspect`, `missing`, `invalid`);
- A pluggable custom ER checker (`QualityConfig.er_check`);
- Dictionary and callable field-to-rule mappings (`QualityConfig.field_rules`);
- SNR and DA thresholds;
- Per-height statistics and common-height-grid inference;
- Shear exponent, u/v wind components and wind power density formulas; and
- Optional NetCDF4 export with CF-1.8-style metadata and parallel QC variables.

## 2. Sample-file checks

The repository contains one METEK PCS.2000-64 product-layer sample:

```text
examples/data/0802.sdr
```

The sample is provided for testing sodarx only. It may not be redistributed or
used for any purpose other than testing this software. The full data-use
notice is in `examples/data/DATA_LICENSE.txt`.

The sample contains:

- 130 records at 10-minute resolution;
- 31 height levels from 40 to 720 m;
- 4,030 height slots;
- product-layer fields including `V`, `D`, `SN1`-`SN3`, `DA1`-`DA3`,
  `ER1`-`ER3`, radial and vector wind fields.

For the wind-speed field `V`, the sample produces:

- 3,359 valid cells;
- 411 suspect cells;
- 260 missing cells;
- 0 invalid cells;
- a valid fraction of 83.35%.

The sample parses successfully, produces the expected field summaries and
exports successfully to NetCDF4 with parallel QC variables and CF-1.8-style
metadata.

## 3. Raw-layer support

The parser also supports METEK raw-layer files containing beam-specific radial
fields, spectral line counts and raw error-code strings. Raw-layer support is
covered by unit tests and development checks. No raw-layer sample is
distributed in this repository.

## 4. Known limitations

- `ER` codes are manufacturer-specific and not fully public. sodarx therefore
  uses the conservative `ER == "0"` default and keeps the original raw code for
  traceability;
- sodarx is not a real-time acquisition system;
- Full-archive raw-layer parsing is not claimed in this release;
- NetCDF output declares CF-1.8 metadata but has not yet been independently
  certified by an external CF checker;
- Independent instrument-level validation against a tower, radiosonde or lidar
  has not yet been performed;
- Scenario thresholds in the examples are research examples and are not
  operational thresholds.

## 5. Reproduction notes

The validation above uses the source tree in `src/sodarx/` and the sample file
in `examples/data/`. The sample is not covered by the MIT software license.
