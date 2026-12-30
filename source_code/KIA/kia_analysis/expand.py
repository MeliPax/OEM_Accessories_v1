"""Fix reversed years; one row per year; one row per trim.

Moved from data_analysis.ipynb on 2026-12-30; the code is unchanged."""

import numpy as np
import pandas as pd


def fix_swapped_years(df, min_col='model_year_from', max_col='model_year_to', suffix='_fixed'):
    """Swap min/max years on rows where min_col > max_col (a typo), without touching the originals.

    Adds:
      source_row        the row's index in df, so every record traces back to where it came from
      <min_col>_fixed   from-year, swapped where needed
      <max_col>_fixed   to-year, swapped where needed
      years_swapped     True on rows that were swapped
      year_fix_note     what was done on that row ('' if nothing)
    """
    missing = [c for c in (min_col, max_col) if c not in df.columns]
    if missing:
        raise KeyError(f"Column(s) not in df: {missing}")

    df = df.loc[:, ~df.columns.duplicated()].copy()   # copy: the input df is left unchanged
    new_min, new_max = f"{min_col}{suffix}", f"{max_col}{suffix}"
    clash = [c for c in (new_min, new_max, 'years_swapped', 'year_fix_note') if c in df.columns]
    if clash:
        raise ValueError(f"df already has {clash}; run on the original df or pass another suffix")

    if 'source_row' not in df.columns:
        df.insert(0, 'source_row', df.index)

    lo = pd.to_numeric(df[min_col], errors='coerce')
    hi = pd.to_numeric(df[max_col], errors='coerce')
    swap = (lo > hi).fillna(False)          # only rows where both are numbers and from > to

    df[new_min] = lo.where(~swap, hi)
    df[new_max] = hi.where(~swap, lo)
    df['years_swapped'] = swap
    df['year_fix_note'] = ''
    df.loc[swap, 'year_fix_note'] = (
        f"{min_col}/{max_col} swapped: " + lo[swap].astype('Int64').astype(str)
        + "-" + hi[swap].astype('Int64').astype(str) + " -> "
        + hi[swap].astype('Int64').astype(str) + "-" + lo[swap].astype('Int64').astype(str)
    )
    # Blanks or text the swap couldn't judge: left as is, noted for review
    unreadable = lo.isna() | hi.isna()
    df.loc[unreadable, 'year_fix_note'] = 'year missing or not a number: not checked'

    # Whole-number years stay whole numbers (blanks allowed)
    df[new_min] = df[new_min].round().astype('Int64')
    df[new_max] = df[new_max].round().astype('Int64')

    print(f"Swapped years on {int(swap.sum())} rows"
          + (f"; {int(unreadable.sum())} rows with missing/non-numeric years left for review"
             if unreadable.any() else ""))
    return df


def expand_trims(df, trim_keyword='trim_', trim_cols=None, output_col='Trim',
                 key_cols=('part_number', 'model', 'Year'), keep_original_trims=False):
    """Copy each row once per trim it applies to, tagging transformations and issues.

    A trim repeated in the same record (e.g. 'X-Line Limited' in trim_4 and trim_6) is kept once:
    the copy is dropped, and the kept row is tagged so it can be reported (the repeat may hide a missing trim).
    Nothing else is dropped.

    trim_keyword: trim columns are the columns whose name contains it (trim_1 ... trim_7).
    trim_cols:    pass the list yourself to override the keyword search.
    output_col:   new column holding the single trim each row applies to.
    key_cols:     columns that identify a part on a vehicle (used to spot the same fitment in several rows).

    Added columns:
      source_row         the row's index in the original df (kept if already there)
      <output_col>       the trim this row applies to (blank on orphaned records)
      trim_source_col    the trim column it came from
      trim_raw_value     the value exactly as it was in the cell
      transformations    what was done:  expanded_by_trim; spaces_cleaned; kept_as_single_row_no_trim;
                                         duplicate_trim_removed (on the row kept)
      issues             what to check:  orphaned_no_trim; duplicate_trim_in_row (on the row kept);
                                         possible_multiple_trims_in_cell; same_part_vehicle_trim_in_other_row
      has_issue          True if this row has any issue
      record_has_issue   True on every row of a source record that has an issue anywhere
    """
    # --- input checks ---
    df = df.loc[:, ~df.columns.duplicated()].copy()
    new_cols = [output_col, 'trim_source_col', 'trim_raw_value', 'transformations',
                'issues', 'has_issue', 'record_has_issue']
    if trim_cols is None:
        trim_cols = [c for c in df.columns
                     if trim_keyword.casefold() in str(c).casefold() and c not in new_cols]
    if not trim_cols:
        raise KeyError(f"No columns containing '{trim_keyword}' found; pass trim_cols=[...]")
    missing = [c for c in trim_cols if c not in df.columns]
    if missing:
        raise KeyError(f"Trim column(s) not in df: {missing}")
    clash = [c for c in new_cols if c in df.columns]
    if clash:
        raise ValueError(f"df already has {clash}; run on the df before trim expansion")
    key_cols = [c for c in key_cols if c in df.columns]
    print(f"Trim columns used: {trim_cols}")

    if 'source_row' not in df.columns:
        df.insert(0, 'source_row', df.index)
    df['_pos'] = range(len(df))

    # --- one row per (record, trim cell) ---
    id_cols = [c for c in df.columns if c not in trim_cols]
    long = df.melt(id_vars=id_cols, value_vars=trim_cols,
                   var_name='trim_source_col', value_name='trim_raw_value')
    clean = long['trim_raw_value'].astype('string').str.strip().str.replace(r'\s+', ' ', regex=True)
    blank = clean.isna() | clean.eq('') | clean.str.casefold().isin(['nan', 'none', 'null'])
    long[output_col] = clean
    kept = long[~blank]          # empty trim cells only: no vehicle to copy the row for

    # --- records with no trim at all stay in, as one row with a blank trim ---
    orphans = df.loc[~df['_pos'].isin(kept['_pos']), id_cols].assign(
        trim_source_col=pd.NA, trim_raw_value=pd.NA, **{output_col: pd.NA})

    orphans = orphans.astype({c: kept[c].dtype for c in ('trim_source_col', 'trim_raw_value', output_col)})
    out = pd.concat([kept, orphans], ignore_index=True)
    out['_col_order'] = out['trim_source_col'].map({c: i for i, c in enumerate(trim_cols)}).fillna(-1)
    out = out.sort_values(['_pos', '_col_order']).reset_index(drop=True)

    # --- a trim repeated in the same record: keep the first, drop the copies ---
    orphan = out[output_col].isna()
    out['_key'] = out[output_col].str.casefold()
    repeat = ~orphan & out.duplicated(['_pos', '_key'], keep=False)
    copy = ~orphan & out.duplicated(['_pos', '_key'])            # every occurrence after the first
    removed = out.loc[copy, ['source_row', 'trim_source_col', 'trim_raw_value']]
    out = out[~copy].reset_index(drop=True)
    dup_row = repeat[~copy].reset_index(drop=True)               # the kept row of each repeated trim

    # --- flags ---
    orphan = out[output_col].isna()
    spaces = ~orphan & (out['trim_raw_value'].astype(str) != out[output_col].astype(str))
    multi = ~orphan & out[output_col].str.contains(r'[,;/+]|\band\b', case=False, regex=True, na=False)
    cross = pd.Series(False, index=out.index)
    if key_cols:
        n_sources = out[~orphan].groupby([*key_cols, '_key'], dropna=False)['source_row'].transform('nunique')
        cross.loc[n_sources.index] = n_sources.gt(1).to_numpy(dtype=bool)

    def join_tags(flags):
        tags = pd.Series('', index=out.index)
        for name, mask in flags.items():
            mask = pd.Series(mask, index=out.index).fillna(False).astype(bool)   # plain True/False on any pandas
            tags = tags.mask(mask, tags.where(tags.eq(''), tags + '; ') + name)
        return tags

    out['transformations'] = join_tags({'expanded_by_trim': ~orphan,
                                        'spaces_cleaned': spaces,
                                        'kept_as_single_row_no_trim': orphan,
                                        'duplicate_trim_removed': dup_row})
    out['issues'] = join_tags({'orphaned_no_trim': orphan,
                               'duplicate_trim_in_row': dup_row,
                               'possible_multiple_trims_in_cell': multi,
                               'same_part_vehicle_trim_in_other_row': cross})
    out['has_issue'] = out['issues'].ne('')
    out['record_has_issue'] = out.groupby('source_row')['has_issue'].transform('any')

    # --- finish: review columns first ---
    out = out.drop(columns=['_pos', '_col_order', '_key'])
    if keep_original_trims:
        out = out.merge(df[['source_row', *trim_cols]], on='source_row', how='left')
    front = ['source_row', *key_cols, output_col, 'trim_source_col', 'trim_raw_value',
             'has_issue', 'record_has_issue', 'issues', 'transformations']
    out = out[front + [c for c in out.columns if c not in front]]

    # --- report ---
    def tag_counts(col):
        return out[col].str.split('; ').explode().loc[lambda s: s.ne('')].value_counts()

    print("Trim expansion report")
    print("-" * 60)
    print(f"Records in:                 {len(df)}")
    print(f"Rows out:                   {len(out)}")
    print(f"Unique trim names:          {out[output_col].str.casefold().nunique()}")
    print(f"Records with issues:        {out.loc[out['has_issue'], 'source_row'].nunique()}")
    print(f"Rows with issues:           {int(out['has_issue'].sum())}")
    print("\nTransformations (rows):")
    print(tag_counts('transformations').to_string())
    issues = tag_counts('issues')
    print("\nIssues (rows):")
    print(issues.to_string() if len(issues) else "none")
    if len(removed):
        print(f"\nRepeated trims dropped: {len(removed)} rows from {removed['source_row'].nunique()} records"
              " (kept rows tagged duplicate_trim_in_row)")
        print(removed.drop_duplicates(['source_row', 'trim_source_col'])
                     .groupby(['source_row', 'trim_raw_value'])['trim_source_col'].agg(', '.join).to_string())
    return out


def expand_years(df, min_col='model_year_from', max_col='model_year_to', year_col='Year',
                 year_bounds=(1900, 2100), max_span=30):
    """One row per year in each record's [min_col, max_col] range, both ends included.

    Returns (expanded, invalid):
      expanded: the valid rows, repeated once per year, with a new year_col column and a
                source_row column (the row's index in df) so each copy traces back to its record
      invalid:  rows that could not be expanded, with an 'expand_issue' column saying why
    """
    # --- input checks: fail early with a clear message ---
    missing = [c for c in (min_col, max_col) if c not in df.columns]
    if missing:
        raise KeyError(f"Column(s) not in df: {missing}")
    if year_col in df.columns:
        raise ValueError(f"df already has a '{year_col}' column; pass another year_col name")

    df = df.loc[:, ~df.columns.duplicated()]   # a duplicated column would make df[col] a table

    lo = pd.to_numeric(df[min_col], errors='coerce')   # text like "2021" -> 2021, junk -> NaN
    hi = pd.to_numeric(df[max_col], errors='coerce')

    # --- find rows that can't be expanded, first problem wins ---
    issue = pd.Series('', index=df.index, dtype=object)
    def flag(mask, text):
        issue[mask & issue.eq('')] = text

    flag(lo.isna() | hi.isna(), 'year missing or not a number')
    flag((lo % 1 != 0) | (hi % 1 != 0), 'year is not a whole number')
    flag((lo < year_bounds[0]) | (hi > year_bounds[1]),
         f'year outside {year_bounds[0]}-{year_bounds[1]}')
    flag(lo > hi, f'{min_col} is after {max_col}')
    flag(hi - lo + 1 > max_span, f'range longer than {max_span} years')

    valid = issue.eq('')
    invalid = df[~valid].assign(expand_issue=issue[~valid])
    good = df[valid]

    # --- repeat each valid row once per year ---
    starts = lo[valid].astype(int).to_numpy()
    counts = (hi[valid].astype(int) - lo[valid].astype(int) + 1).to_numpy()
    pos = np.repeat(np.arange(len(good)), counts)                     # which row each copy comes from
    offset = np.arange(counts.sum()) - np.repeat(counts.cumsum() - counts, counts)  # 0, 1, 2... per row

    expanded = good.iloc[pos].copy()
    if 'source_row' not in expanded.columns:
        expanded.insert(0, 'source_row', good.index.to_numpy()[pos])
    expanded[year_col] = starts[pos] + offset
    expanded = expanded.reset_index(drop=True)

    print(f"Expanded {len(good)} rows into {len(expanded)} year rows"
          + (f"; {len(invalid)} rows not expanded (see invalid['expand_issue'])" if len(invalid) else ""))
    return expanded, invalid
