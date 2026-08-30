"""Lightweight standardization and export helpers.

The production roadmap targets xarray/NetCDF/CF. This first version keeps
the interface dependency-free and returns dictionaries/CSV/JSON so that
parsing and quality logic can be tested without installing xarray.
"""

from __future__ import annotations

import csv
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import mean, pstdev
from typing import Iterable

from .models import SdrRecord
from .quality import QualityConfig, QualityFlag, build_quality_masks


EPOCH = datetime(1970, 1, 1)


def infer_height_grid(records: Iterable[SdrRecord], step: float = 20.0) -> list[float]:
    heights = set()
    for r in records:
        for h in r.heights:
            if h is not None:
                heights.add(float(h))
    if not heights:
        return []
    return sorted(heights)


def field_by_height(
    records: Iterable[SdrRecord],
    field_name: str,
    grid: list[float] | None = None,
) -> dict[str, list[float]]:
    """Return a height -> list of numeric values mapping."""
    grid = grid or infer_height_grid(records)
    lookup = {float(h): [] for h in grid}
    for r in records:
        values = r.get(field_name)
        for height, value in zip(r.heights, values):
            if height is None or value is None:
                continue
            try:
                h = float(height)
                v = float(value)
            except (TypeError, ValueError):
                continue
            if h in lookup:
                lookup[h].append(v)
    return {str(h): lookup[h] for h in grid}


def height_statistics(
    records: Iterable[SdrRecord],
    field_name: str,
    grid: list[float] | None = None,
) -> dict[str, dict]:
    grid = grid or infer_height_grid(records)
    by_height = field_by_height(records, field_name, grid)
    out = {}
    for h, values in by_height.items():
        if not values:
            out[h] = {"n": 0, "mean": None, "std": None, "min": None, "max": None}
            continue
        out[h] = {
            "n": len(values),
            "mean": mean(values),
            "std": pstdev(values) if len(values) > 1 else 0.0,
            "min": min(values),
            "max": max(values),
        }
    return out


def records_to_dicts(records: Iterable[SdrRecord]) -> list[dict]:
    out = []
    for r in records:
        out.append(
            {
                "folder": r.folder,
                "filename": r.filename,
                "year_month": r.year_month,
                "timestamp": r.timestamp,
                "timezone": r.timezone,
                "config": r.config,
                "n_heights": r.height_slots,
                "n_spectra": r.spectra_count,
                "has_nul": r.has_nul,
                "n_nul": r.n_nul,
            }
        )
    return out


def _parse_utc_offset(timezone: str | None):
    """Parse METEK timezone tokens such as ``UTC+08`` into a timedelta."""
    if not timezone:
        return None
    text = timezone.strip().upper().replace(" ", "")
    if text == "Z":
        return timedelta(0)
    match = re.search(r"(?:UTC|GMT)([+-])(\d{1,2})(?::?(\d{2}))?$", text)
    if not match:
        return None
    sign = 1 if match.group(1) == "+" else -1
    hours = int(match.group(2))
    minutes = int(match.group(3) or 0)
    return sign * timedelta(hours=hours, minutes=minutes)


def _utc_seconds(timestamp: str | None, timezone: str | None) -> float:
    if not timestamp:
        return float("nan")
    try:
        dt = datetime.fromisoformat(timestamp)
    except ValueError:
        return float("nan")
    offset = _parse_utc_offset(timezone)
    if offset is not None:
        dt = dt - offset
    return (dt - EPOCH).total_seconds()


def _field_long_name(field_name: str) -> str:
    if field_name == "V":
        return "horizontal wind speed"
    if field_name == "D":
        return "wind direction (meteorological)"
    if field_name.startswith("VR") or field_name.startswith("R"):
        return "radial wind speed"
    if field_name.startswith("SN"):
        return "signal-to-noise ratio"
    if field_name.startswith("DA"):
        return "data availability"
    return f"{field_name} field"


def _field_standard_name(field_name: str) -> str | None:
    if field_name == "V":
        return "wind_speed"
    if field_name == "D":
        return "wind_from_direction"
    return None


def export_csv(records: Iterable[SdrRecord], path: str | Path) -> None:
    rows = records_to_dicts(records)
    dst = Path(path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        dst.write_text("", encoding="utf-8")
        return
    with dst.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def export_json(records: Iterable[SdrRecord], path: str | Path) -> None:
    Path(path).write_text(
        json.dumps(records_to_dicts(records), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def export_netcdf(
    records: Iterable[SdrRecord],
    path: str | Path,
    field_names: Iterable[str] = ("V", "D", "SN1", "SN2", "SN3",
                                  "DA1", "DA2", "DA3"),
    quality_config: QualityConfig | None = None,
    grid: Iterable[float] | None = None,
) -> None:
    """Export records to an optional NetCDF4/CF-style file.

    Requires ``sodarx[netcdf]`` (netCDF4 + numpy). The current implementation
    is intentionally simple: time and height dimensions, one variable per
    requested field, one matching integer QC variable.
    """
    try:
        import netCDF4 as nc
        import numpy as np
    except ImportError as exc:
        raise RuntimeError(
            "NetCDF export requires netCDF4 and numpy; install with "
            "`pip install sodarx[netcdf]`."
        ) from exc

    records = list(records)
    field_names = list(field_names)
    grid = list(grid) if grid is not None else infer_height_grid(records)
    if not grid:
        raise ValueError("No heights found; cannot create NetCDF dimensions.")

    dst = Path(path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    ds = nc.Dataset(dst, "w", format="NETCDF4")
    try:
        ds.Conventions = "CF-1.8"
        ds.title = "sodarx standardized METEK SODAR wind profiles"
        ds.source = "METEK PCS.2000-64 SODAR .SDR product/raw records"
        ds.history = "Created by sodarx export_netcdf"
        ds.date_created = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace(
            "+00:00", "Z"
        )

        ds.createDimension("time", len(records))
        ds.createDimension("height", len(grid))

        hvar = ds.createVariable("height", "f4", ("height",))
        hvar.units = "m"
        hvar.standard_name = "height"
        hvar.long_name = "height"
        hvar.axis = "Z"
        hvar.positive = "up"
        hvar[:] = np.asarray(grid, dtype=np.float32)

        times = [_utc_seconds(record.timestamp, record.timezone) for record in records]
        tvar = ds.createVariable("time", "f8", ("time",), fill_value=float("nan"))
        tvar.units = "seconds since 1970-01-01 00:00:00"
        tvar.standard_name = "time"
        tvar.long_name = "time"
        tvar.axis = "T"
        tvar.calendar = "standard"
        tvar[:] = np.asarray(times, dtype=np.float64)
        tvar.setncattr("timezone", "UTC+08")  # record timezone may vary; see source

        for field_name in field_names:
            data = np.full((len(records), len(grid)), np.nan, dtype=np.float32)
            qc = np.full((len(records), len(grid)), 2, dtype=np.int8)
            for i, record in enumerate(records):
                masked = build_quality_masks(record, quality_config)
                values = record.get(field_name)
                flags = masked.flags.get(field_name)
                by_height = {}
                for height, value in zip(record.heights, values):
                    if height is not None and value is not None:
                        try:
                            by_height[float(height)] = float(value)
                        except (TypeError, ValueError):
                            continue
                for j, height in enumerate(grid):
                    value = by_height.get(float(height))
                    if value is not None:
                        data[i, j] = value
                    if flags is not None:
                        idx = record.heights.index(height) if height in record.heights else None
                        if idx is not None and idx < len(flags):
                            flag = flags[idx]
                            qc[i, j] = {
                                QualityFlag.VALID: 0,
                                QualityFlag.SUSPECT: 1,
                                QualityFlag.MISSING: 2,
                                QualityFlag.INVALID: 3,
                            }.get(flag, 2)
            var = ds.createVariable(field_name, "f4", ("time", "height"), fill_value=float("nan"))
            var.units = _field_units(field_name)
            var.long_name = _field_long_name(field_name)
            standard_name = _field_standard_name(field_name)
            if standard_name:
                var.standard_name = standard_name
            var[:] = data
            qvar = ds.createVariable(f"qc_{field_name}", "i1", ("time", "height"), fill_value=-127)
            qvar.long_name = f"quality flag for {field_name}"
            qvar.flag_values = np.array([0, 1, 2, 3], dtype=np.int8)
            qvar.flag_meanings = "valid suspect missing invalid"
            qvar[:] = qc
    finally:
        ds.close()


def _field_units(field_name: str) -> str:
    if field_name.startswith("D"):
        return "degree"
    if field_name.startswith("DA"):
        return "%"
    if field_name.startswith("SN"):
        return "dB"
    return "m s-1"
