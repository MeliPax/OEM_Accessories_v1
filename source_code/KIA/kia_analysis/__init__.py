"""Kia accessories analysis: the functions used by data_analysis.ipynb.

Modules, in processing order:
    cleaning         Column clean-up, year filter, renaming and typing, duplicate removal.
    vehicle_names    Standardize vehicle names with the aliases in config/models.yaml (R-28).
    lookup           Look up records by part number; first record with labour hours.
    profiling        Profiling: year coverage, model counts, numeric summaries, the data quality check.
    expand           Fix reversed years; one row per year; one row per trim.
    vehicles         Vehicle config, the description parser, and matching accessories to catalogue SKUs.
    attach           Attach model numbers to accessory rows, with the not-attached rows and the QA report (R-29).
    export_tables    Export (plan 002, R-30): build the data sheets and the report sheets as DataFrames.
    export_workbook  Export (plan 002, R-30): write the data and report sheets to one Excel file.
"""

from .cleaning import (
    clean_column_names,
    drop_empty_columns,
    filter_by_year,
    remove_duplicates,
    rename_and_convert_data_types,
)
from .vehicle_names import (
    standardize_vehicle_names,
)
from .lookup import (
    find_parts,
    first_labour_record,
)
from .profiling import (
    analyze_numeric_columns,
    data_quality_check,
    get_unique_models_and_counts,
    get_year_coverage,
)
from .expand import (
    expand_trims,
    expand_years,
    fix_swapped_years,
)
from .vehicles import (
    MAX_MODEL_NUMBERS,
    NUMBER_OK,
    load_vehicle_config,
    match_vehicle_skus,
    parse_vehicle_text,
)
from .attach import (
    attach_model_numbers,
)
from .export_tables import (
    DATA_COLUMNS,
    SEVERITY_RANK,
    VARIANT_FIELDS,
    add_vehicle_and_variant,
    build_causes,
    build_coverage,
    build_data_requests,
    build_data_sheets,
    build_summary,
)
from .export_workbook import (
    FILL_HEAD,
    FILL_IN,
    SHEET_FORBIDDEN,
    STATUS_FILL,
    TEXT_COLUMNS,
    ZERO_FILL,
    export_accessories_report,
    write_report_workbook,
)

__all__ = [
    'clean_column_names',
    'drop_empty_columns',
    'filter_by_year',
    'remove_duplicates',
    'rename_and_convert_data_types',
    'standardize_vehicle_names',
    'find_parts',
    'first_labour_record',
    'analyze_numeric_columns',
    'data_quality_check',
    'get_unique_models_and_counts',
    'get_year_coverage',
    'expand_trims',
    'expand_years',
    'fix_swapped_years',
    'MAX_MODEL_NUMBERS',
    'NUMBER_OK',
    'load_vehicle_config',
    'match_vehicle_skus',
    'parse_vehicle_text',
    'attach_model_numbers',
    'DATA_COLUMNS',
    'SEVERITY_RANK',
    'VARIANT_FIELDS',
    'add_vehicle_and_variant',
    'build_causes',
    'build_coverage',
    'build_data_requests',
    'build_data_sheets',
    'build_summary',
    'FILL_HEAD',
    'FILL_IN',
    'SHEET_FORBIDDEN',
    'STATUS_FILL',
    'TEXT_COLUMNS',
    'ZERO_FILL',
    'export_accessories_report',
    'write_report_workbook',
]
