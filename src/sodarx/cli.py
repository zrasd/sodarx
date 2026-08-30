"""Command-line interface for sodarx."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .parser import count_folder, parse_file, parse_folder, to_csv, to_json
from .quality import build_quality_masks, summarize_quality
from .standardize import export_csv, export_json, export_netcdf


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="sodarx")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command", required=True)

    parse = sub.add_parser("parse", help="parse one file or folder")
    parse.add_argument("path", nargs="+", help="SDR file or folder")
    parse.add_argument("--format", choices=["csv", "json", "summary"], default="summary")
    parse.add_argument("--out", default="-", help="output path, or - for stdout")
    parse.add_argument("--max-files", type=int, default=None)

    count = sub.add_parser("count", help="count files and records without loading them")
    count.add_argument("path", nargs="+")

    export = sub.add_parser("export", help="export parsed records to CSV/JSON/NetCDF")
    export.add_argument("path", nargs="+")
    export.add_argument("--format", choices=["csv", "json", "netcdf"], default="csv")
    export.add_argument("--out", required=True)
    export.add_argument("--field", action="append", default=None,
                        help="field name(s) for NetCDF; may be repeated")

    qc = sub.add_parser("qc", help="print quality summary")
    qc.add_argument("path", nargs="+")
    qc.add_argument("--print-mask", action="store_true", help="print first mask")
    qc.add_argument("--limit", type=int, default=5)

    return p


def _records(paths: list[str], max_files: int | None = None):
    records = []
    for item in paths:
        path = Path(item)
        if path.is_dir():
            records.extend(parse_folder(path, max_files=max_files))
        elif path.is_file():
            records.extend(parse_file(path))
        else:
            raise FileNotFoundError(item)
    return records


def _write(out: str, text: str) -> None:
    if out == "-":
        sys.stdout.write(text)
    else:
        Path(out).write_text(text, encoding="utf-8")


def main(argv=None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "count":
        total_files = 0
        total_records = 0
        details = []
        for item in args.path:
            path = Path(item)
            if not path.is_dir():
                raise FileNotFoundError(item)
            files, records = count_folder(path)
            total_files += files
            total_records += records
            details.append({"folder": str(path), "files": files, "records": records})
        _write("-", json.dumps(
            {"files": total_files, "records": total_records, "per_folder": details},
            ensure_ascii=False, indent=2,
        ) + "\n")
        return 0
    if args.command == "parse":
        records = _records(args.path, args.max_files)
        if args.format == "csv":
            out = args.out
            if out == "-":
                # Use to_json for stdout to keep the CLI simple and stable.
                _write("-", json.dumps(
                    [{"folder": r.folder, "filename": r.filename,
                      "n_heights": r.height_slots, "n_spectra": r.spectra_count}
                     for r in records],
                    ensure_ascii=False, indent=2,
                ) + "\n")
            else:
                to_csv(records, out)
        elif args.format == "json":
            if args.out == "-":
                _write("-", json.dumps(
                    [{"folder": r.folder, "filename": r.filename,
                      "n_heights": r.height_slots, "n_spectra": r.spectra_count}
                     for r in records],
                    ensure_ascii=False, indent=2,
                ) + "\n")
            else:
                to_json(records, args.out)
        else:
            summary = summarize_quality(records).to_dict()
            _write(args.out, json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
        return 0

    if args.command == "export":
        records = _records(args.path)
        if args.format in ("csv", "json"):
            if args.format == "csv":
                export_csv(records, args.out)
            else:
                export_json(records, args.out)
        else:
            fields = args.field or ["V", "D", "SN1", "SN2", "SN3",
                                    "DA1", "DA2", "DA3"]
            export_netcdf(records, args.out, field_names=fields)
        return 0

    if args.command == "qc":
        records = _records(args.path, args.limit)
        summary = summarize_quality(records).to_dict()
        _write("-", json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
        if args.print_mask:
            for record in records[:1]:
                masked = build_quality_masks(record)
                _write("-", json.dumps(
                    {"filename": record.filename,
                     "flags": {k: v[:8] for k, v in masked.flags.items()}},
                    ensure_ascii=False, indent=2,
                ) + "\n")
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
