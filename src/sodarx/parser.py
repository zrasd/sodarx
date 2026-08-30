"""Fixed-width parser for METEK SDR text files."""

from __future__ import annotations

import csv
import gzip
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Iterable, Iterator

from .models import Cell, SdrRecord


RECORD_RE = re.compile(r"^SDR\s+(\d{12})\s+(\S+)")
CONFIG_KEYS = (
    "AVE", "MIN", "MAX", "NOI", "STP", "VOL", "XMT", "MIX",
    "SMP", "AZI", "ZEN", "TMP", "FEC", "DST", "SVS", "XTL",
)
SPECTRA_RE = re.compile(r"^F([0-9A-V])([0-9A-VR])$")
NUMERIC_RE = re.compile(r"([-+]?\d+(?:\.\d+)?)")


def _open(path: Path):
    with path.open("rb") as f:
        magic = f.read(2)
    if magic == b"\x1f\x8b":
        return gzip.open(path, "rt", encoding="ascii", errors="replace")
    return path.open("rt", encoding="ascii", errors="replace")


def parse_timestamp(value: str) -> str | None:
    try:
        return datetime.strptime(value, "%y%m%d%H%M%S").strftime("%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def fixed_chunks(line: str):
    """Return (label, six-character chunks)."""
    label = line[:6].strip()
    chunks = [line[i:i + 6] for i in range(6, len(line), 6)]
    return label, chunks


def split_label_line(line: str) -> tuple[str, int]:
    """Return (canonical label, start of the six-character value grid).

    METEK SDR field names occupy exactly three characters (H__, V__,
    F01, SN1, R 1, DA1, ER1). The value table starts at column 3 and
    every value is packed in six characters.
    """
    raw_label = line[:3]
    label = re.sub(r"\s+", "", raw_label).upper()
    return label, 3


def parse_numeric_line(line: str) -> tuple[str, list[float | None]]:
    label, start = split_label_line(line)
    if label == "H":
        # Heights are always present in this dataset; use the numeric tokens
        # so the occasional one-character formatting drift in H lines does not
        # shift the whole height vector.
        values = []
        for token in NUMERIC_RE.findall(line[start:]):
            try:
                values.append(float(token))
            except ValueError:
                values.append(None)
        return label, values
    chunks = [line[i:i + 6] for i in range(start, len(line), 6)]
    values: list[float | None] = []
    for chunk in chunks:
        token = chunk.strip()
        if not token:
            values.append(None)
            continue
        try:
            values.append(float(token))
        except ValueError:
            values.append(None)
    return label, values


def parse_raw_line(line: str) -> tuple[str, list[str]]:
    label, start = split_label_line(line)
    chunks = [line[i:i + 6] for i in range(start, len(line), 6)]
    return label, [chunk.strip() for chunk in chunks]


def canonical_field(label: str) -> str:
    return re.sub(r"\s+", "", label).upper()


def read_config(header: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for key in CONFIG_KEYS:
        m = re.search(rf"\b{key}\s+([^\s]+)", header)
        if m:
            out[key] = m.group(1)
    return out


def _align(values: Iterable[Cell], n_heights: int) -> list[Cell]:
    values = list(values)
    if n_heights <= 0:
        return values
    return (values + [None] * n_heights)[:n_heights]


def _new_record(
    folder: str,
    path: Path,
    timestamp: str,
    timezone: str,
    header: str,
) -> SdrRecord:
    return SdrRecord(
        folder=folder,
        filename=path.name,
        year_month=path.parent.name,
        timestamp=timestamp,
        timezone=timezone,
        header=header,
        config=read_config(header),
        source_path=path,
    )


def _ingest(record: SdrRecord, line: str) -> None:
    label, values = parse_numeric_line(line)
    canonical = canonical_field(label)
    if canonical == "H":
        record.heights = values
        return

    if canonical.startswith("F"):
        fm = SPECTRA_RE.match(canonical)
        if fm:
            record.spectra_count += 1
            record.spectra_beams.append(fm.group(2))
        return

    if canonical.startswith("ER"):
        label, raw = parse_raw_line(line)
        record.raw_codes[canonical] = raw
        record.fields[canonical] = raw
        return

    record.fields[canonical] = _align(values, record.height_slots)


def iter_file(
    path: str | Path,
    folder: str | None = None,
) -> Iterator[SdrRecord]:
    """Yield records from one SDR file without keeping them in memory."""
    path = Path(path)
    folder = folder if folder is not None else path.parent.parent.name
    current: SdrRecord | None = None
    with _open(path) as f:
        for raw_line in f:
            m = RECORD_RE.match(raw_line)
            if m:
                if current is not None:
                    yield current
                ts = parse_timestamp(m.group(1))
                current = _new_record(
                    folder=folder,
                    path=path,
                    timestamp=ts or "",
                    timezone=m.group(2),
                    header=raw_line.strip(),
                )
                continue
            if current is None:
                continue
            if not raw_line.strip():
                continue
            if "\x00" in raw_line:
                current.has_nul = True
                current.n_nul += raw_line.count("\x00")
            _ingest(current, raw_line.rstrip("\r\n"))
    if current is not None:
        yield current


def parse_file(
    path: str | Path,
    folder: str | None = None,
) -> list[SdrRecord]:
    """Parse one SDR file into a list of records."""
    return list(iter_file(path, folder=folder))


def iter_folder(
    folder: str | Path,
    pattern: str = "*",
    max_files: int | None = None,
) -> Iterator[SdrRecord]:
    """Yield records from all files in a folder tree."""
    root = Path(folder)
    paths = sorted(p for p in root.rglob(pattern) if p.is_file())
    if max_files is not None:
        paths = paths[:max_files]
    for path in paths:
        yield from iter_file(path, folder=path.parent.parent.name)


def parse_folder(
    folder: str | Path,
    pattern: str = "*",
    max_files: int | None = None,
) -> list[SdrRecord]:
    """Parse all files in a folder tree into a list."""
    return list(iter_folder(folder, pattern=pattern, max_files=max_files))


def count_folder(
    folder: str | Path,
    pattern: str = "*",
) -> tuple[int, int]:
    """Return (number of parsed files, number of records)."""
    root = Path(folder)
    paths = sorted(p for p in root.rglob(pattern) if p.is_file())
    records = 0
    for path in paths:
        records += sum(1 for _ in iter_file(path, folder=path.parent.parent.name))
    return len(paths), records


def to_csv(records: Iterable[SdrRecord], path: str | Path) -> None:
    rows = []
    for r in records:
        field_names = sorted(r.fields.keys())
        rows.append(
            {
                "folder": r.folder,
                "filename": r.filename,
                "year_month": r.year_month,
                "timestamp": r.timestamp,
                "timezone": r.timezone,
                "n_heights": r.height_slots,
                "n_spectra": r.spectra_count,
                "n_fields": len(field_names),
                "fields": ",".join(field_names),
                "config": json.dumps(r.config, ensure_ascii=False),
                "has_nul": int(r.has_nul),
                "n_nul": r.n_nul,
            }
        )
    dst = Path(path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    with dst.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else [])
        if rows:
            writer.writeheader()
            writer.writerows(rows)


def to_json(records: Iterable[SdrRecord], path: str | Path) -> None:
    payload = []
    for r in records:
        field_names = sorted(r.fields.keys())
        payload.append(
            {
                "folder": r.folder,
                "filename": r.filename,
                "year_month": r.year_month,
                "timestamp": r.timestamp,
                "timezone": r.timezone,
                "config": r.config,
                "n_heights": r.height_slots,
                "n_spectra": r.spectra_count,
                "n_fields": len(field_names),
                "fields": ",".join(field_names),
                "has_nul": r.has_nul,
                "n_nul": r.n_nul,
            }
        )
    Path(path).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
