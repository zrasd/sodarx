"""Core data models for sodarx."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


Numeric = float | int | None
Cell = Numeric | str | None


@dataclass
class SdrRecord:
    """One SDR block, i.e. everything between two ``SDR`` markers."""

    folder: str = ""
    filename: str = ""
    year_month: str = ""
    timestamp: str = ""
    timezone: str = ""
    header: str = ""

    heights: list[float | None] = field(default_factory=list)
    fields: dict[str, list[Cell]] = field(default_factory=dict)
    raw_codes: dict[str, list[str]] = field(default_factory=dict)
    config: dict[str, str] = field(default_factory=dict)

    spectra_count: int = 0
    spectra_beams: list[str] = field(default_factory=list)
    has_nul: bool = False
    n_nul: int = 0

    source_path: Path | None = None

    @property
    def height_slots(self) -> int:
        return len(self.heights)

    @property
    def n_fields(self) -> int:
        return len(self.fields)

    def get(self, name: str) -> list[Cell]:
        return self.fields.get(name, [])

    def has(self, name: str) -> bool:
        return bool(self.fields.get(name))


@dataclass
class QualitySummary:
    """Aggregate quality counts for a list of records."""

    records: int = 0
    files: int = 0
    height_slots: int = 0
    valid_cells: int = 0
    suspect_cells: int = 0
    missing_cells: int = 0
    invalid_cells: int = 0
    er_zero: int = 0
    er_total: int = 0
    sn_valid: int = 0
    sn_total: int = 0
    sn_mean: float | None = None
    da_valid: int = 0
    da_total: int = 0
    da_mean: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "records": self.records,
            "files": self.files,
            "height_slots": self.height_slots,
            "valid_cells": self.valid_cells,
            "suspect_cells": self.suspect_cells,
            "missing_cells": self.missing_cells,
            "invalid_cells": self.invalid_cells,
            "er_zero": self.er_zero,
            "er_total": self.er_total,
            "sn_valid": self.sn_valid,
            "sn_total": self.sn_total,
            "sn_mean": self.sn_mean,
            "da_valid": self.da_valid,
            "da_total": self.da_total,
            "da_mean": self.da_mean,
        }

