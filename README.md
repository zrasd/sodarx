# sodarx

`sodarx` is a Python toolkit for METEK PCS.2000-64 SODAR wind-profile data stored in vendor `.SDR` files.

Current version: `1.0.0`.

The toolkit provides:

- Automatic detection of `.SDR` and `.sdr.gz` files;
- Three-character field names and six-character value cells, with blank cells preserved as `None`;
- Support for field families such as `H`, `V`, `F01`, `SN1`, `DA1`, `ER1`, and `R 1`;
- Per-record header configuration extraction (`AVE/MIN/MAX/STP`);
- Record-level quality summaries and four-state `ER` masks (`valid`, `suspect`, `missing`, `invalid`);
- Configurable field-to-rule mappings through `QualityConfig.field_rules`;
- Per-height statistics and diagnostics for wind shear, speed difference, turbulence proxy, and wind power density;
- CSV and JSON export, plus optional NetCDF4/CF-style export (`sodarx[netcdf]`);
- A command-line interface named `sodarx`.

See the API reference and user guide in `docs/API.md` and `docs/USER_GUIDE.md`.

## Requirements

- Python 3.10 or later;
- No mandatory third-party runtime dependencies;
- Optional `sodarx[netcdf]` requires `netCDF4>=1.6` and `numpy>=1.21`.

The importable source package is located under `src/sodarx/`.

## Quick start

```bash
cd /path/to/sodarx
python -m sodarx.cli parse examples/data/0802.sdr
```

## Graphical launcher

The repository includes an interactive desktop launcher. Run it from the
repository root:

```bash
python main.py
```

The GUI uses the standard-library `tkinter` module and therefore adds no
mandatory third-party dependency. It can:

- open one `.SDR`/`.sdr.gz` file or a folder of SODAR files;
- parse the input and show record, file and height-slot counts;
- show per-field quality summaries (`valid`, `suspect`, `missing`, `invalid`);
- show per-height statistics for a selected field;
- show a color-coded height-time preview of parsed values and quality flags;
- export NetCDF4, CSV or JSON output.

On some Linux distributions, `tkinter` is distributed separately and may need
the system package `python3-tk`.

## Installation

```bash
pip install -e .
```

Install NetCDF support:

```bash
pip install -e ".[netcdf]"
```

## Complete example used in the manuscript

The following workflow reproduces the Python example in the SoftwareX manuscript.
Run it from the repository root after installing the optional NetCDF support:

```python
# If NetCDF export is needed:
# pip install -e ".[netcdf]"
from sodarx.parser import parse_file
from sodarx.quality import field_summaries
from sodarx.standardize import height_statistics, export_netcdf

records = parse_file("examples/data/0802.sdr")  # relative to the repository root
print(field_summaries(records, ["V", "D"]))       # valid/suspect/missing/invalid counts
print(height_statistics(records, "V"))            # per-height n/mean/std/min/max
export_netcdf(records, "profiles.nc", field_names=["V", "D"])  # current directory
```

The equivalent CLI workflow is:

```bash
sodarx parse path/to/file.SDR --format summary    # quality summary JSON
sodarx count path/to/folder                       # streaming file/record counts
sodarx qc path/to/file.SDR --print-mask           # first record's per-field masks
sodarx export path/to/file.SDR --format netcdf --field V --field D --out profiles.nc
```

Then use:

```bash
sodarx parse path/to/file.SDR
sodarx count path/to/folder
sodarx export path/to/file.SDR --format netcdf --field V --field D --out output.nc
sodarx qc path/to/file.SDR
```

Example output:

```json
{
  "records": 1,
  "files": 1,
  "height_slots": 31,
  ...
}
```

Streaming file and record counts without loading all records:

```bash
python -m sodarx.cli count path/to/folder
```

Export to NetCDF (requires `pip install -e ".[netcdf]"`):

```bash
python -m sodarx.cli export examples/data/0802.sdr \
  --format netcdf --field V --field D --field SN1 --out output.nc
```

Custom field rules:

```python
from sodarx.parser import parse_file
from sodarx.quality import QualityConfig, build_quality_masks

records = parse_file("examples/data/0802.sdr")
config = QualityConfig(
    field_rules={
        "SN*": "none",   # disable the default SNR threshold for SN fields
        "P1": "speed",   # treat P1 as a wind-speed-like physical-range field
    }
)
masked = build_quality_masks(records[0], config)
```

The repository includes one METEK PCS.2000-64 product-layer sample at
`examples/data/0802.sdr`. It is provided for testing and documenting sodarx
only. It may not be redistributed or used for purposes other than testing this
software. The sample is not covered by the MIT license that applies to the
source code.

## Tests

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

The release includes 13 passing unit tests.
See `VALIDATION.md` for the full internal-validation record.

## Documentation

- [API reference](docs/API.md)
- [User guide](docs/USER_GUIDE.md)
- [Graphical launcher description](docs/USER_GUIDE.md#graphical-launcher)
- [Validation record](VALIDATION.md)

## Source layout

- `src/sodarx/` contains the importable Python package;
- `tests/` contains the unit tests;
- `docs/` contains the API reference and user guide;
- `main.py` contains the standard-library graphical launcher;
- `examples/` contains the sample file and instructions for its limited use.

## License

The source code is released under the MIT License. See `LICENSE.txt`. The
sample data file is governed by `examples/data/DATA_LICENSE.txt`.

## Safety and data policy

- The toolkit reads raw SODAR files without modifying them;
- Original directories are never changed by default;
- Quality thresholds are configuration objects rather than hard-coded values;
- The included sample file may be used only for testing sodarx and may not be
  redistributed or reused for other purposes.
