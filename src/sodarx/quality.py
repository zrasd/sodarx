"""Quality flags for METEK SODAR data.

The exact meaning of every ER octal bit is instrument/software specific.
By default this module applies the safe rule ER == "0" through all checks,
and marks any nonzero code as suspect or invalid while preserving the
original code. The ER interpretation is pluggable via QualityConfig.er_check,
so advanced users can inject a custom bitmask/octal rule without modifying
the library. Manufacturer documentation is required to turn unknown bits
into specific reasons.
"""

from __future__ import annotations

from dataclasses import dataclass
from statistics import mean
from typing import Callable, Iterable

from .models import QualitySummary, SdrRecord


class QualityFlag:
    VALID = "valid"
    SUSPECT = "suspect"
    MISSING = "missing"
    INVALID = "invalid"


RULE_NONE = "none"
RULE_SNR = "snr"
RULE_DA = "da"
RULE_SPEED = "speed"
RULE_DIRECTION = "direction"

# Default field-to-rule mapping. Keys ending in "*" are prefix patterns;
# all other keys match exact field names. A leading "*" matches every field.
DEFAULT_FIELD_RULES: dict[str, str] = {
    "SN*": RULE_SNR,
    "DA*": RULE_DA,
    "V": RULE_SPEED,
    "VR*": RULE_SPEED,
    "D": RULE_DIRECTION,
}


@dataclass
class QualityConfig:
    snr_min: float = -30.0
    da_min: float = 0.0
    speed_min: float = 0.0
    speed_max: float = 60.0
    direction_min: float = 0.0
    direction_max: float = 360.0
    er_nonzero_suspect: bool = True
    # Optional pluggable ER-code checker (raw code string -> bool; True = clean).
    # Defaults to the conservative "ER == '0'" rule; advanced users can supply
    # a custom bitmask/octal interpretation without modifying the library.
    er_check: Callable[[str | None], bool] | None = None
    # Configurable field-to-rule mapping. It may be:
    #   * a dict mapping exact field names or "prefix*" patterns to a rule
    #     category ("snr", "da", "speed", "direction", or "none");
    #   * a callable(field_name) -> rule category or None.
    # A match in field_rules overrides the corresponding default; unmatched
    # fields fall back to DEFAULT_FIELD_RULES.
    field_rules: dict[str, str] | Callable[[str], str | None] | None = None


@dataclass
class MaskedRecord:
    record: SdrRecord
    flags: dict[str, list[str]]
    reasons: dict[str, list[str]]


def _as_number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _er_ok(raw: str | None) -> bool:
    return raw is not None and raw.strip() == "0"


def _normalize_rule(category: str) -> str:
    return category.strip().lower()


def _lookup_field_rule(mapping: dict[str, str], field: str) -> str | None:
    """Resolve an exact name, a wildcard, or the longest matching prefix."""
    if field in mapping:
        return mapping[field]
    if "*" in mapping:
        return mapping["*"]
    best_prefix: str | None = None
    best_category: str | None = None
    for pattern, category in mapping.items():
        if not pattern.endswith("*"):
            continue
        prefix = pattern[:-1]
        if field.startswith(prefix) and (best_prefix is None or len(prefix) > len(best_prefix)):
            best_prefix = prefix
            best_category = category
    return best_category


def _field_rule(field: str, config: QualityConfig) -> str | None:
    """Return the effective rule category for a field, honouring overrides."""
    custom = config.field_rules
    if custom is not None:
        if callable(custom):
            category = custom(field)
            if category is not None:
                return _normalize_rule(category)
        else:
            category = _lookup_field_rule(custom, field)
            if category is not None:
                return _normalize_rule(category)
    category = _lookup_field_rule(DEFAULT_FIELD_RULES, field)
    return None if category is None else _normalize_rule(category)


def _mask_for(
    values: list,
    er_values: list[str] | None,
    field: str,
    config: QualityConfig,
) -> tuple[list[str], list[str]]:
    flags: list[str] = []
    reasons: list[str] = []
    n = len(values)
    er_values = er_values or []
    er_ok = config.er_check if config.er_check is not None else _er_ok
    rule = _field_rule(field, config)
    for i in range(n):
        er = er_values[i] if i < len(er_values) else None
        value = values[i]
        if value is None:
            flags.append(QualityFlag.MISSING)
            reasons.append("missing fixed-width value")
        elif (config.er_nonzero_suspect and er is not None and not er_ok(er)):
            flags.append(QualityFlag.SUSPECT)
            reasons.append(f"ER={er}")
        else:
            number = _as_number(value)
            if number is None:
                flags.append(QualityFlag.MISSING)
                reasons.append("non-numeric value")
            elif rule == RULE_SNR and number < config.snr_min:
                flags.append(QualityFlag.SUSPECT)
                reasons.append(f"SNR={number:.2f} below {config.snr_min:.2f}")
            elif rule == RULE_DA and number < config.da_min:
                flags.append(QualityFlag.SUSPECT)
                reasons.append(f"DA={number:.2f} below {config.da_min:.2f}")
            elif rule == RULE_SPEED and (number < config.speed_min or number > config.speed_max):
                flags.append(QualityFlag.SUSPECT)
                reasons.append(f"speed={number:.2f} outside physical range")
            elif rule == RULE_DIRECTION and (number < config.direction_min or number > config.direction_max):
                flags.append(QualityFlag.SUSPECT)
                reasons.append(f"direction={number:.2f} outside physical range")
            else:
                flags.append(QualityFlag.VALID)
                reasons.append("")
    return flags, reasons


def build_quality_masks(
    record: SdrRecord,
    config: QualityConfig | None = None,
) -> MaskedRecord:
    """Create per-field masks without modifying the original record."""
    config = config or QualityConfig()
    flags: dict[str, list[str]] = {}
    reasons: dict[str, list[str]] = {}
    for name, values in record.fields.items():
        if name.startswith("ER"):
            continue
        er_key = f"ER{name[len('ER'):]}" if name.startswith("SN") else "ER"
        er_values = record.raw_codes.get(er_key)
        if er_values is None:
            # Many files use ER1/ER2/ER3; find the first available family.
            for key in sorted(record.raw_codes):
                if key.startswith("ER"):
                    er_values = record.raw_codes[key]
                    break
        mask, reason = _mask_for(values, er_values, name, config)
        flags[name] = mask
        reasons[name] = reason
    return MaskedRecord(record=record, flags=flags, reasons=reasons)


def summarize_quality(
    records: Iterable[SdrRecord],
    config: QualityConfig | None = None,
) -> QualitySummary:
    records = list(records)
    summary = QualitySummary(
        records=len(records),
        files=len({(r.folder, r.year_month, r.filename) for r in records}),
        height_slots=sum(r.height_slots for r in records),
    )

    er_values: list[str] = []
    sn_values: list[float] = []
    da_values: list[float] = []

    for record in records:
        masked = build_quality_masks(record, config)
        for name, flags in masked.flags.items():
            values = record.fields[name]
            n = len(values)
            summary.valid_cells += sum(1 for f in flags if f == QualityFlag.VALID)
            summary.suspect_cells += sum(1 for f in flags if f == QualityFlag.SUSPECT)
            summary.missing_cells += sum(1 for f in flags if f == QualityFlag.MISSING)
            summary.invalid_cells += sum(1 for f in flags if f == QualityFlag.INVALID)
            if name.startswith("SN"):
                for v in values:
                    num = _as_number(v)
                    if num is not None:
                        sn_values.append(num)
                summary.sn_total += n
            elif name.startswith("DA"):
                for v in values:
                    num = _as_number(v)
                    if num is not None:
                        da_values.append(num)
                summary.da_total += n

        for raw in record.raw_codes.values():
            summary.er_total += sum(1 for v in raw if v is not None)
            er_values.extend(str(v) for v in raw if v is not None)

    summary.er_zero = sum(1 for v in er_values if _er_ok(v))
    summary.sn_valid = len(sn_values)
    summary.sn_mean = mean(sn_values) if sn_values else None
    summary.da_valid = len(da_values)
    summary.da_mean = mean(da_values) if da_values else None
    return summary


def field_summary(
    records: Iterable[SdrRecord],
    field_name: str,
    config: QualityConfig | None = None,
) -> dict:
    """Count quality flags for one field without storing all records."""
    counts = {QualityFlag.VALID: 0, QualityFlag.SUSPECT: 0,
              QualityFlag.MISSING: 0, QualityFlag.INVALID: 0}
    for record in records:
        masked = build_quality_masks(record, config)
        for flag in masked.flags.get(field_name, []):
            counts[flag] = counts.get(flag, 0) + 1
    total = sum(counts.values())
    return {
        "field": field_name,
        "valid": counts[QualityFlag.VALID],
        "suspect": counts[QualityFlag.SUSPECT],
        "missing": counts[QualityFlag.MISSING],
        "invalid": counts[QualityFlag.INVALID],
        "total": total,
        "valid_frac": counts[QualityFlag.VALID] / total if total else None,
    }


def field_summaries(
    records: Iterable[SdrRecord],
    fields: Iterable[str],
    config: QualityConfig | None = None,
) -> dict[str, dict]:
    """Compute field summaries for several fields in one pass."""
    fields = list(fields)
    counters = {
        field: {QualityFlag.VALID: 0, QualityFlag.SUSPECT: 0,
                QualityFlag.MISSING: 0, QualityFlag.INVALID: 0}
        for field in fields
    }
    for record in records:
        masked = build_quality_masks(record, config)
        for field in fields:
            for flag in masked.flags.get(field, []):
                counters[field][flag] = counters[field].get(flag, 0) + 1
    out = {}
    for field, counts in counters.items():
        total = sum(counts.values())
        out[field] = {
            "field": field,
            "valid": counts[QualityFlag.VALID],
            "suspect": counts[QualityFlag.SUSPECT],
            "missing": counts[QualityFlag.MISSING],
            "invalid": counts[QualityFlag.INVALID],
            "total": total,
            "valid_frac": counts[QualityFlag.VALID] / total if total else None,
        }
    return out
