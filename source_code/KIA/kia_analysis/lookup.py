"""Look up records by part number; first record with labour hours.

Moved from data_analysis.ipynb on 2026-12-30; the code is unchanged."""

import re

import pandas as pd


def find_parts(df, part_numbers, column='part_number', partial=False):
    """Return the rows whose part number matches.

    part_numbers: one part number ("L3F03AP000") or a list of them.
    partial=True also matches rows that contain the text (e.g. "L3F17" finds L3F17AP001 and L3F17AP101).
    Matching ignores case and surrounding spaces; part numbers are compared as given, never padded.
    """
    if isinstance(part_numbers, str):
        part_numbers = [part_numbers]
    wanted = [str(p).strip().upper() for p in part_numbers]

    # A column listed twice makes df[column] return a table: keep the first copy
    df = df.loc[:, ~df.columns.duplicated()]
    values = df[column].astype(str).str.strip().str.upper()

    if partial:
        pattern = '|'.join(map(re.escape, wanted))
        mask = values.str.contains(pattern, regex=True, na=False)
    else:
        mask = values.isin(wanted)

    result = df[mask]
    not_found = [p for p in wanted if not values.str.contains(re.escape(p), regex=True).any()] if partial \
                else sorted(set(wanted) - set(values[mask]))
    if not_found:
        print(f"Not found: {not_found}")
    print(f"{len(result)} rows for {len(wanted) - len(not_found)} of {len(wanted)} part numbers")
    return result


def first_labour_record(df, part_numbers, part_col='part_number', labour_col='Labour_hours'):
    """For each part number, the first record with a value in labour_col.

    Returns one row per part number, in the order given:
      found=True  -> that part's first record with labour hours (all its columns)
      found=False -> a message saying no record has labour hours (or the part isn't in df)
    Part numbers are matched exactly (ignoring case and spaces), never padded.
    """
    if isinstance(part_numbers, str):
        part_numbers = [part_numbers]

    df = df.loc[:, ~df.columns.duplicated()]       # a duplicated column would make df[col] a table
    keys = df[part_col].astype(str).str.strip().str.upper()
    labour = pd.to_numeric(df[labour_col], errors='coerce')   # "nan" text / blanks -> missing

    rows = []
    for pn in dict.fromkeys(str(p).strip().upper() for p in part_numbers):   # unique, order kept
        records = df[keys == pn]
        with_labour = records[labour.loc[records.index].notna()]

        if records.empty:
            rows.append({'lookup_part_number': pn, 'found': False,
                         'message': 'Part number not in the data'})
        elif with_labour.empty:
            rows.append({'lookup_part_number': pn, 'found': False,
                         'message': f'No record with {labour_col} ({len(records)} records, all blank)'})
        else:
            first = with_labour.iloc[0]
            rows.append({'lookup_part_number': pn, 'found': True,
                         'message': f'{labour_col} = {first[labour_col]} '
                                    f'(row {first.name}, {len(with_labour)} of {len(records)} records have it)',
                         'source_row': first.name, **first.to_dict()})

    result = pd.DataFrame(rows)
    print(f"{int(result['found'].sum())} of {len(result)} part numbers have a {labour_col} value")
    return result
