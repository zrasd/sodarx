# sodarx User Guide

Version 1.0.0

## 1. Overview

`sodarx` is a Python toolkit for reading, quality-controlling, standardizing and
analyzing METEK PCS.2000-64 SODAR wind-profile data stored as `.SDR` or
`.sdr.gz` files. It provides a Python API and a command-line interface.

The core pipeline is:

```text
parser -> quality -> standardize -> diagnostics -> cli
```

The package preserves missing fixed-width cells, exposes configurable quality
rules, aligns records to a common height grid, and exports CSV, JSON or NetCDF4.

## 2. Installation

Python 3.10 or later is required. The core package has no mandatory third-party
runtime dependencies.

```bash
python -m pip install .
```

NetCDF4 export is optional:

```bash
python -m pip install ".[netcdf]"
```

For development:

```bash
python -m pip install -e ".[dev]"
```

## 3. Command-line usage

### 3.1 Parse

```bash
sodarx parse path/to/file.SDR --format summary
sodarx parse path/to/file.SDR --format json --out output.json
sodarx parse path/to/file.SDR --format csv --out output.csv
```

### 3.2 Count

Streaming file and record counts without retaining all records in memory:

```bash
sodarx count path/to/folder
```

### 3.3 Quality summary

```bash
sodarx qc path/to/file.SDR
sodarx qc path/to/file.SDR --print-mask
```

Example output:

```json
{
  "records": 1,
  "files": 1,
  "height_slots": 5,
  "valid_cells": 28,
  "suspect_cells": 7,
  "missing_cells": 0,
  "invalid_cells": 0,
  "er_zero": 4,
  "er_total": 5,
  "sn_valid": 5,
  "sn_total": 5,
  "sn_mean": 4.62,
  "da_valid": 5,
  "da_total": 5,
  "da_mean": 100.0
}
```

### 3.4 Export

```bash
sodarx export path/to/file.SDR --format csv --out output.csv
sodarx export path/to/file.SDR --format json --out output.json
sodarx export path/to/file.SDR --format netcdf \
  --field V --field D --field SN1 --out profiles.nc
```

## 4. Graphical launcher

The repository includes an interactive launcher that exposes the same pipeline
without requiring command-line arguments:

```bash
python main.py
```

The launcher is based on Python's standard-library `tkinter` and has no extra
mandatory dependency.

### 4.1 Opening data

- Click **Open file** to select a single `.SDR` or `.sdr.gz` file.
- Click **Open folder** to select a folder. The folder option uses a configurable
  `Max files` limit (default 100; set 0 to load all files).
- Click **Parse** to load the selected input.

The status bar reports the number of records, files, height slots and the four
quality-state totals.

### 4.2 Inspecting results

- The **Quality summary** tab lists per-field counts for `valid`, `suspect`,
  `missing` and `invalid` states.
- The **Height statistics** tab shows per-height sample size, mean, standard
  deviation, minimum and maximum for a selected field.
- The **Height-time preview** tab draws a color-coded grid for the selected
  field over up to 300 records. Green, yellow, grey and red represent valid,
  suspect, missing and invalid cells.

### 4.3 Exporting

- **NetCDF (.nc)** writes a CF-1.8-style NetCDF4 file with parallel `qc_<field>`
  variables. This button requires the optional `sodarx[netcdf]` extra.
- **CSV** and **JSON** write file- and record-level summaries.

## 5. Python API

### 5.1 Parse

```python
from sodarx.parser import parse_file, iter_file

records = parse_file("examples/data/0802.sdr")
for record in iter_file("examples/data/0802.sdr"):
    print(record.timestamp, record.height_slots, record.fields.keys())
```

### 5.2 Quality summaries

```python
from sodarx.quality import build_quality_masks, field_summaries, summarize_quality

summary = summarize_quality(records)
print(summary.to_dict())

counts = field_summaries(records, ["V", "D"])
print(counts)

masked = build_quality_masks(records[0])
print(masked.flags["V"])
```

Each cell receives one of four states:

- `valid`
- `suspect`
- `missing`
- `invalid`

### 5.3 Standardization and export

```python
from sodarx.standardize import (
    height_statistics,
    infer_height_grid,
    export_csv,
    export_json,
    export_netcdf,
)

grid = infer_height_grid(records)
stats = height_statistics(records, "V", grid=grid)
print(stats)

export_csv(records, "profiles.csv")
export_json(records, "profiles.json")
export_netcdf(records, "profiles.nc", field_names=["V", "D"])
```

### 5.4 Diagnostics

```python
from sodarx.diagnostics import (
    shear_exponent,
    velocity_difference,
    turbulence_proxy,
    wind_components,
    wind_power_density,
)

alpha = shear_exponent(2.5, 4.0, 40.0, 60.0)
delta = velocity_difference(2.5, 4.0)
ti = turbulence_proxy(0.4, 2.8)
u, v = wind_components(2.8, 270.0)
wpd = wind_power_density(2.8)
```

## 6. Quality configuration

### 6.1 Thresholds

```python
from sodarx.quality import QualityConfig

config = QualityConfig(
    snr_min=-30.0,
    da_min=0.0,
    speed_min=0.0,
    speed_max=60.0,
    direction_min=0.0,
    direction_max=360.0,
)
```

### 6.2 Custom ER rule

```python
config = QualityConfig(
    er_check=lambda raw: raw in ("0", "1"),
)
```

### 6.3 Field-to-rule mapping

```python
config = QualityConfig(
    field_rules={
        "SN*": "none",
        "P1": "speed",
    }
)
```

Accepted categories are:

- `snr`
- `da`
- `speed`
- `direction`
- `none`

An optional callable may also be used:

```python
config = QualityConfig(
    field_rules=lambda name: "speed" if name.startswith("P") else None,
)
```

## 7. NetCDF metadata

The optional NetCDF4 export writes CF-1.8 style metadata:

- global `Conventions`
- `time` and `height` coordinate variables
- `units`, `standard_name`, `axis`, `calendar` and `positive` where applicable
- field `units`, `long_name` and `standard_name`
- parallel `qc_<field>` variables with `flag_values` and `flag_meanings`

The output is intended for direct use with xarray and other CF-aware readers.

## 8. Example data

The repository contains one METEK PCS.2000-64 product-layer sample:

```text
examples/data/0802.sdr
```

The sample is provided for testing sodarx only. It may not be redistributed or
used for purposes other than testing this software. The sample is not covered
by the MIT license that applies to the source code.

## 9. Running tests

```bash
python -m unittest discover -s tests -v
```

The release includes tests for parsing, gzip support, missing values, quality
flags, field rules, diagnostics and NetCDF export.

## 10. Troubleshooting

### NetCDF export is unavailable

Install the optional dependency:

```bash
python -m pip install ".[netcdf]"
```

### No heights found

Ensure the SDR file contains a valid `H` line before the data fields.

### The CLI is not found

Install the package in editable mode or add the `sodarx` entry point to the
current environment:

```bash
python -m pip install -e .
```
