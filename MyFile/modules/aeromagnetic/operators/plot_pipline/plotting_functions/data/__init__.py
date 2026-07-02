from .header_mapping import (
    detect_coordinate_mode,
    match_standard_header,
    resolve_requested_column,
    standardize_dataframe_headers,
    standardize_dataframe_headers_with_report,
)


def __getattr__(name: str):
    if name == "load_data":
        from .load_data import load_data

        return load_data
    if name == "data_basic_statistics":
        from .data_basic_statistics import data_basic_statistics

        return data_basic_statistics
    if name == "run_data_job":
        from .run_from_json import run_data_job

        return run_data_job
    raise AttributeError(name)


__all__ = [
    "load_data",
    "data_basic_statistics",
    "run_data_job",
    "match_standard_header",
    "standardize_dataframe_headers",
    "standardize_dataframe_headers_with_report",
    "resolve_requested_column",
    "detect_coordinate_mode",
]
