"""Profiling: year coverage, model counts, numeric summaries, the data quality check.

Moved from data_analysis.ipynb on 2026-12-30; the code is unchanged, except data_quality_check: column_mapping now defaults to None (it was the
notebook's col_mapping, which the notebook now passes in)."""

import pandas as pd


# Year coverage in the dataset

# Create a function that takes in a dataframe and returns the minimum and maximum year from the "model_year_from" and "model_year_to" columns. Then return the min and max year as a tuple.
def get_year_coverage(df):
    df = df.loc[:, ~df.columns.duplicated()]
    min_year = df['model_year_from'].min()
    max_year = df['model_year_to'].max()
    return (min_year, max_year)


# Understanding models represented in the dataset

def get_unique_models_and_counts(df):
    model_counts = df['model'].value_counts()
    return model_counts


# Reviewing the numeric values

# Create a function that takes in a dataframe, a list of columns, and for each column it it will print the column name, the minimum value, the maximum value, the mean, and the standard deviation. Then return a new dataframe with the summary statistics for each column.
def analyze_numeric_columns(df, columns):
    summary_stats = []
    for col in columns:
        # print(f"Column: {col}")
        # print(f"Minimum: {df[col].min()}")
        # print(f"Maximum: {df[col].max()}")
        # print(f"Mean: {df[col].mean()}")
        # print(f"Standard Deviation: {df[col].std()}")
        summary_stats.append({
            'Column': col,
            'Min_val': df[col].min(),
            'Max_val': df[col].max(),
            'Mean': df[col].mean(),
            'Standard Deviation': df[col].std()
        })
    return pd.DataFrame(summary_stats)


 


def data_quality_check(df, data_rules, column_mapping=None):
    """Check df against data_rules. Returns (report, failed_rows).

    report:      one row per check (rule, columns, PASS / FAIL / MISSING COLUMN, failed row count)
    failed_rows: {"rule: columns": rows that broke it}
    """
    rename = {src: new for src, (new, _) in (column_mapping or {}).items()}
    col = lambda c: rename.get(c, c)   # old name -> new name; new names stay as they are

    # A column listed twice (e.g. partnumber) makes df[c] return a table, not a column: keep the first
    dupes = df.columns[df.columns.duplicated()].unique().tolist()
    if dupes:
        print(f"Note: duplicate columns kept once: {dupes}")
        df = df.loc[:, ~df.columns.duplicated()]

    results = []      # one row per rule check
    failed_parts = []  # failed rows from each check; combined into one DataFrame at the end  # rule description -> rows that broke it

    def record(rule, columns, mask=None, note=''):
        n_failed = int(mask.sum()) if mask is not None else None
        status = 'MISSING COLUMN' if mask is None else ('PASS' if n_failed == 0 else 'FAIL')
        results.append({'rule': rule, 'columns': columns, 'status': status,
                        'failed_rows': n_failed, 'note': note})
        if mask is not None and n_failed:
            failed_parts.append(
                df[mask].assign(dq_rule=rule, dq_columns=columns)
                        .rename_axis('source_row').reset_index()
            )

    def missing(*cols):
        return [c for c in cols if c not in df.columns]

    def blank(c):
        # Missing value, empty text, or "nan" text left over from .astype(str)
        s = df[c]
        return s.isna() | s.astype(str).str.strip().str.lower().isin(['', 'nan', 'none'])

    # Comparisons between two columns
    for rule, op, compare in (('greater_than', '>', lambda l, r: l > r),
                              ('greater_or_equal', '>=', lambda l, r: l >= r)):
        for left, right in data_rules.get(rule, []):
            l, r = col(left), col(right)
            label = f"{l} {op} {r}"
            if missing(l, r):
                record(rule, label, note=f"not in df: {missing(l, r)}")
                continue
            ok = compare(pd.to_numeric(df[l], errors='coerce'),
                         pd.to_numeric(df[r], errors='coerce'))
            record(rule, label, ~ok.fillna(False).astype(bool))

    # Each listed column must have a value on every row
    for c in map(col, data_rules.get('not_null', [])):
        if missing(c):
            record('not_null', c, note=f"'{c}' not in df")
            continue
        record('not_null', c, blank(c))

    # At least one column in each group must have a value (trims: else the accessory is orphaned)
    for group in data_rules.get('any_not_null', []):
        group = [col(c) for c in group]
        label = ', '.join(group)
        present = [c for c in group if c in df.columns]
        if not present:
            record('any_not_null', label, note=f"none of {group} in df")
            continue
        all_blank = pd.concat([blank(c) for c in present], axis=1).all(axis=1)
        note = f"not in df: {missing(*group)}" if missing(*group) else ''
        record('any_not_null', label, all_blank, note=note)

    # Numeric rules: a value fails if it isn't a number, or if it breaks the condition
    numeric_fails = {
        'numeric_non_zero':     lambda v: v == 0,
        'numeric_non_negative': lambda v: v < 0,
    }
    for rule, fails in numeric_fails.items():
        for c in map(col, data_rules.get(rule, [])):
            if missing(c):
                record(rule, c, note=f"'{c}' not in df")
                continue
            values = pd.to_numeric(df[c], errors='coerce')
            record(rule, c, (values.isna() | fails(values)).astype(bool))

    
    report = pd.DataFrame(results)
    failed_rows = (pd.concat(failed_parts, ignore_index=True) if failed_parts
                   else pd.DataFrame(columns=['source_row', 'dq_rule', 'dq_columns', *df.columns]))
    # Rule columns first, then the data
    failed_rows = failed_rows[['source_row', 'dq_rule', 'dq_columns',
                               *[c for c in failed_rows.columns if c not in ('source_row', 'dq_rule', 'dq_columns')]]]

    broken = report['status'].ne('PASS').sum()
    print(f"Data quality check: {len(report)} checks, {broken} with issues, "
          f"{failed_rows['source_row'].nunique()} rows affected")
    return report, failed_rows
