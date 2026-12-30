"""Column clean-up, year filter, renaming and typing, duplicate removal.

Moved from data_analysis.ipynb on 2026-12-30; the code is unchanged."""

import numpy as np
import pandas as pd


def clean_column_names(df):
    df = df.copy()  # don't change raw_accy_df
    df.columns = (
        df.columns.str.replace("\n", " ")       # line break -> space, so words don't join
                  .str.strip()
                  .str.lower()
                  .str.replace(r"\s+", "_", regex=True)  # spaces -> _   <-- the missing step
                  .str.replace("_/_", "_")      # commentaire_/_remarques -> commentaire_remarques
                  .str.replace(r"_+", "_", regex=True)
    )
    return df


# Create a func that drops any empty columns from the dataframe and returns the cleaned dataframe. Then at the end, I want you to write another line that removes any columns that have all NaN values.

def drop_empty_columns(df):
    df = df.dropna(axis=1, how='all')
    df = df.dropna(axis=0, how='all')
    return df


 


def filter_by_year(df, min_year, max_year=None, from_col='model_year_from', to_col='model_year_to'):
    """Keep the records whose year range touches [min_year, max_year] (both ends included).

    min_year:  first year to keep.
    max_year:  last year to keep; None = no upper limit.
    from_col / to_col: the record's year range. For a df with one year per row
                       (after expand_years) pass the same column twice: from_col='Year', to_col='Year'.

    A record is kept if any year of its range is in the window: 2023-2025 is kept for min_year=2025.
    Ranges typed backwards (2026-2024) are read the right way round.
    Rows with a missing or non-numeric year can't be judged: they are kept and counted, so later steps report them.
    The index is kept as is, so each row still traces back to its row in the file.
    """
    missing = [c for c in {from_col, to_col} if c not in df.columns]
    if missing:
        raise KeyError(f"Column(s) not in df: {missing}")
    if max_year is not None and max_year < min_year:
        raise ValueError(f"max_year ({max_year}) is before min_year ({min_year})")

    df = df.loc[:, ~df.columns.duplicated()]        # a duplicated column would make df[col] a table
    a = pd.to_numeric(df[from_col], errors='coerce')   # text like "2021" -> 2021, junk -> NaN
    b = pd.to_numeric(df[to_col], errors='coerce')
    lo, hi = np.fmin(a, b), np.fmax(a, b)            # backwards ranges read the right way round
    unreadable = a.isna() | b.isna()

    in_window = hi >= min_year
    if max_year is not None:
        in_window &= lo <= max_year
    keep = in_window | unreadable

    window = f"{min_year}-{max_year}" if max_year is not None else f"{min_year} and later"
    print(f"Year filter ({window}): kept {int(keep.sum())} of {len(df)} rows, removed {int((~keep).sum())}"
          + (f"; {int(unreadable.sum())} rows with a missing/non-numeric year kept for review"
             if unreadable.any() else ""))
    return df[keep].copy()


# Function that takes in a df and the col_mapping dictionary and renames the columns based on the mapping, and also converts the data types of the columns based on the mapping. Then return the cleaned dataframe.

def rename_and_convert_data_types(df, col_mapping):
    # Rename columns based on the mapping
    df = df.rename(columns={k: v[0] for k, v in col_mapping.items()})
    
    # Convert data types based on the mapping
    for col, (new_name, dtype) in col_mapping.items():
        if col in df.columns:
            df[new_name] = df[col].astype(dtype)
    
    return df


# remove duplicated records, comparing the values in all the columns
# (except standardized_from: it only records the spelling a value had before standardization, G-06)

def remove_duplicates(df, ignore=('standardized_from',)):
    before = len(df)
    compare = [c for c in df.columns if c not in ignore]
    df = df.drop_duplicates(subset=compare, keep='first')   # index kept: it is the row in the file (source_row)
    print(f"Removed {before - len(df)} duplicate rows ({before} -> {len(df)})")
    return df
