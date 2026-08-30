# sodarx Python API (v1.0.0)

## `sodarx.parser`

- `parse_file(path, folder=None)` -> list of `SdrRecord`; parse one `.SDR` or `.sdr.gz`.
- `iter_file(path, folder=None)` -> generator; streaming parser for one file.
- `parse_folder(folder, pattern="*", max_files=None)` -> list of `SdrRecord`.
- `iter_folder(folder, pattern="*", max_files=None)` -> generator.
- `count_folder(folder, pattern="*")` -> `(files, records)`.
- `to_csv(records, path)` and `to_json(records, path)`.

## `sodarx.models`

- `SdrRecord`: folder, filename, year_month, timestamp, timezone, header, config, heights, fields, raw_codes, spectra_count, NUL flags.
- `QualitySummary`: aggregate counts for records.

## `sodarx.quality`

- `QualityFlag`: `valid`, `suspect`, `missing`, `invalid`.
- `QualityConfig`: SNR, DA, speed, direction thresholds, configurable field-to-rule mapping, ER handling.
- `QualityConfig.field_rules`: optional dict (exact field names, `prefix*` patterns, or `*`) or callable `(field_name) -> rule category | None`. Categories are `snr`, `da`, `speed`, `direction`, and `none`; unmatched fields fall back to the shipped defaults.
- `build_quality_masks(record, config=None)` -> `MaskedRecord`.
- `summarize_quality(records, config=None)` -> `QualitySummary`.
- `field_summary(records, field, config=None)` -> per-field quality counts.
- `field_summaries(records, fields, config=None)` -> per-field counts in one pass.

## `sodarx.standardize`

- `infer_height_grid(records, step=20.0)` -> sorted unique heights.
- `field_by_height(records, field, grid=None)` -> height-to-values mapping.
- `height_statistics(records, field, grid=None)` -> per-height n/mean/std/min/max.
- `records_to_dicts(records)` -> list of record dictionaries.
- `export_csv(records, path)` / `export_json(records, path)`.
- `export_netcdf(records, path, field_names=..., quality_config=None, grid=None)`; requires `sodarx[netcdf]`.

`export_netcdf` writes CF-1.8-style metadata: global `Conventions`, `time`/`height`
coordinate variables with `units`, `standard_name`, `axis`, `calendar`/`positive`,
per-field `units`/`long_name`/`standard_name` where applicable, and parallel
`qc_<field>` variables with `flag_values`/`flag_meanings`.

## `sodarx.diagnostics`

- `shear_exponent(v1, v2, z1, z2)`.
- `velocity_difference(v1, v2)`.
- `turbulence_proxy(sigma, speed)`.
- `wind_components(speed, direction)` -> `(u, v)`.
- `wind_power_density(speed, rho=1.225)`.
- `mean_std(values)`.

## Typical workflow

```python
from sodarx.parser import parse_file
from sodarx.quality import build_quality_masks, field_summaries
from sodarx.standardize import export_netcdf, height_statistics

records = parse_file("examples/data/0802.sdr")
print(field_summaries(records, ["V", "D"]))
print(height_statistics(records, "V"))
export_netcdf(records, "profiles.nc", field_names=["V", "D"])
```

Custom quality rules can be attached without editing the library:

```python
from sodarx.quality import QualityConfig

# Disable the default SNR threshold for SN fields, and treat P1 as a speed field.
config = QualityConfig(field_rules={"SN*": "none", "P1": "speed"})

# Or resolve categories programmatically.
config = QualityConfig(
    field_rules=lambda name: "speed" if name.startswith("P") else None
)
```
