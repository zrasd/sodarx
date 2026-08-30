"""sodarx: parsing and quality control for METEK SODAR data."""

from .models import SdrRecord
from .parser import parse_file, parse_folder
from .quality import QualityConfig, QualityFlag, build_quality_masks, field_summaries, field_summary, summarize_quality
from .standardize import export_netcdf, height_statistics, infer_height_grid

__version__ = "1.0.0"

__all__ = [
    "SdrRecord",
    "QualityFlag",
    "QualityConfig",
    "parse_file",
    "parse_folder",
    "build_quality_masks",
    "summarize_quality",
    "field_summary",
    "field_summaries",
    "height_statistics",
    "infer_height_grid",
    "export_netcdf",
]
