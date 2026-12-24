"""Corrections layer (KIA_DATA_RULES.md R-22): confirmed fixes of known source errors, driven by a dict.

Use it right after the columns are renamed and typed, before duplicates are removed:

    from corrections import apply_corrections, CORRECTIONS
    access_corrected, excluded, change_log, correction_report = apply_corrections(raw_cleaned_df, CORRECTIONS)
    raw_cleaned_df = remove_duplicates(access_corrected)

The input df is never changed, and no column is added to it: the duplicate check compares every column,
so an extra tag column would stop copies from being removed. Every change goes to change_log instead,
with its source row (the df index), old value and new value.

Each entry in the dict:
    action       replace_text | set_value | exclude
    where        {column: condition, ...}; all must hold. A condition is a value (equal, case and outer
                 spaces ignored) or one of {'equals': v}, {'contains': text}, {'matches': regex}, {'in': [values]}
    column       the column to change (replace_text, set_value)
    find/replace replace_text: whole-token text to find (case ignored) and its replacement. Only rows whose
                 value still holds `find` are counted, so a fixed source makes the entry match nothing
    value        set_value: the new value
    expect       how many records it must change: a whole number, or 'any'. If the count differs,
                 nothing is changed and the report says why
    reason, verified_by, verified_on   why, who confirmed it, when
"""

import re

import pandas as pd

ACTIONS = ('replace_text', 'set_value', 'exclude')
REQUIRED = {'replace_text': ('column', 'find', 'replace'), 'set_value': ('column', 'value'), 'exclude': ()}
COMMON = ('action', 'where', 'expect', 'reason', 'verified_by', 'verified_on')

CORRECTIONS = {
    'C-001': {
        'action': 'replace_text',
        'column': 'description_fr',
        'where': {'part_number': 'DOH14AP100', 'description_en': {'contains': '(7P)'}},
        'find': '(6P)',
        'replace': '(7P)',
        'expect': 1,
        'reason': 'The French says 6P, but the part is the 7-passenger carpet mat (the 6P mat is DOH14AP000)',
        'verified_by': 'Pax M.',
        'verified_on': '2026-12-24',
    },
    # 'C-002': {   # R-22-Q1, to confirm: row 2146 looks like the mirror of row 2145 (French descriptions swapped)
    #     'action': 'replace_text',
    #     'column': 'description_fr',
    #     'where': {'part_number': 'DOF14AC200RBQ', 'description_en': {'contains': '(6P)'}},
    #     'find': '(7P)',
    #     'replace': '(6P)',
    #     'expect': 1,
    #     'reason': 'The French says 7P, but the part is the 6-passenger carpet mat',
    #     'verified_by': '',
    #     'verified_on': '',
    # },
    'X-001': {
        'action': 'exclude',
        'where': {'part_number': {'matches': r'^TBD$'}},
        'expect': 'any',
        'reason': 'Placeholder part number: not a real part, and it would break every step that keys on the '
                  'part number (duplicates, same-part checks, labour backfill) (R-09)',
        'verified_by': 'Pax M.',
        'verified_on': '2026-12-24',
    },
}


# ---------------------------------------------------------------- checks

def validate_corrections(df, corrections):
    """Check every entry before anything is changed. Raises ValueError listing all problems."""
    problems = []
    for cid, entry in corrections.items():
        if not isinstance(entry, dict):
            problems.append(f"{cid}: must be a dict")
            continue
        action = entry.get('action')
        if action not in ACTIONS:
            problems.append(f"{cid}: action {action!r} is not one of {ACTIONS}")
            continue
        for key in COMMON + REQUIRED[action]:
            if key not in entry or entry[key] in (None, ''):
                problems.append(f"{cid}: '{key}' is missing")
        where = entry.get('where')
        if not isinstance(where, dict) or not where:
            problems.append(f"{cid}: 'where' must name at least one column")
            where = {}
        for col, cond in where.items():
            if col not in df.columns:
                problems.append(f"{cid}: where column '{col}' is not in df")
            if isinstance(cond, dict) and (len(cond) != 1 or next(iter(cond)) not in ('equals', 'contains', 'matches', 'in')):
                problems.append(f"{cid}: where '{col}' must be a value or one of equals / contains / matches / in")
        if 'column' in REQUIRED[action] and entry.get('column') not in df.columns:
            problems.append(f"{cid}: column '{entry.get('column')}' is not in df")
        expect = entry.get('expect')
        if not (expect == 'any' or (isinstance(expect, int) and not isinstance(expect, bool) and expect >= 0)):
            problems.append(f"{cid}: expect must be a whole number or 'any', got {expect!r}")
    if problems:
        raise ValueError("Corrections not valid, nothing changed:\n  " + "\n  ".join(problems))


# ---------------------------------------------------------------- one function per job

def _text(series):
    return series.astype('string').str.strip().str.casefold()


def select_rows(df, where):
    """Rows where every condition in `where` holds (case and outer spaces ignored). Returns a boolean Series."""
    mask = pd.Series(True, index=df.index)
    for col, cond in where.items():
        values = _text(df[col])
        if isinstance(cond, dict):
            op, arg = next(iter(cond.items()))
        else:
            op, arg = 'equals', cond
        if op == 'equals':
            hit = values.eq(str(arg).strip().casefold())
        elif op == 'in':
            hit = values.isin([str(a).strip().casefold() for a in arg])
        elif op == 'contains':
            hit = values.str.contains(str(arg).casefold(), regex=False)
        else:   # matches
            hit = values.str.contains(arg, regex=True, flags=re.IGNORECASE)
        mask &= hit.fillna(False).astype(bool)
    return mask


def _token(find):
    # whole token: not glued to a letter or digit ("6P" won't match inside "16P")
    return re.compile(rf'(?<![0-9A-Za-z]){re.escape(find)}(?![0-9A-Za-z])', re.IGNORECASE)


def replace_text(df, rows, column, find, replace):
    """Replace `find` with `replace` in `column` on `rows`. Returns the new values (index = rows)."""
    pattern = _token(find)
    return df.loc[rows, column].astype(str).map(lambda v: pattern.sub(replace, v))


def set_value(df, rows, column, value):
    """The new values for `column` on `rows` (all the same value)."""
    return pd.Series([value] * len(rows), index=rows)


def exclude_rows(df, rows):
    """Split df into (kept, excluded) by row labels."""
    return df.drop(index=rows), df.loc[rows]


# ---------------------------------------------------------------- the dispatcher

def apply_corrections(df, corrections):
    """Apply the confirmed corrections and exclusions, in dict order.

    Returns (corrected, excluded, change_log, report):
      corrected    df with the fixes applied and excluded records removed (same columns, same index)
      excluded     the removed records, with excluded_by and exclude_reason
      change_log   one row per changed value or excluded record: correction_id, source_row, action,
                   column, old_value, new_value, reason, verified_by, verified_on
      report       one row per entry: correction_id, action, status, matched, changed, note
                   status: applied | no_match (nothing to do, maybe fixed at the source) |
                           count_mismatch (matched a different number than expected: nothing changed)
    """
    validate_corrections(df, corrections)
    out = df.copy()
    excluded_parts, log, report = [], [], []

    for cid, e in corrections.items():
        action = e['action']
        rows = out.index[select_rows(out, e['where'])]
        if action == 'replace_text':   # only rows that still hold the text to fix
            holds = out.loc[rows, e['column']].astype('string').str.contains(_token(e['find']), na=False)
            rows = rows[holds.fillna(False).to_numpy(dtype=bool)]
        n, expect = len(rows), e['expect']

        if n == 0:
            status, note = 'no_match', 'nothing matched: fixed at the source? review this entry'
        elif expect != 'any' and n != expect:
            status, note = 'count_mismatch', f'matched {n}, expected {expect}: nothing changed, narrow "where"'
        else:
            status, note = 'applied', ''
        changed = 0
        meta = {'reason': e['reason'], 'verified_by': e['verified_by'], 'verified_on': e['verified_on']}

        if status == 'applied':
            if action == 'exclude':
                out, gone = exclude_rows(out, rows)
                excluded_parts.append(gone.assign(excluded_by=cid, exclude_reason=e['reason']))
                log += [{'correction_id': cid, 'source_row': r, 'action': action, 'column': '',
                         'old_value': '', 'new_value': 'record excluded', **meta} for r in rows]
                changed = n
            else:
                col = e['column']
                old = out.loc[rows, col].copy()
                new = (replace_text(out, rows, col, e['find'], e['replace']) if action == 'replace_text'
                       else set_value(out, rows, col, e['value']))
                try:   # keep the column's type: a text value can't go into a number column
                    new = new.astype(out[col].dtype)
                except (ValueError, TypeError):
                    raise ValueError(f"{cid}: value {new.iloc[0]!r} doesn't fit column '{col}' "
                                     f"({out[col].dtype}); nothing changed") from None
                out.loc[rows, col] = new
                for r in rows:
                    if str(old[r]) != str(new[r]):
                        changed += 1
                        log.append({'correction_id': cid, 'source_row': r, 'action': action, 'column': col,
                                    'old_value': old[r], 'new_value': new[r], **meta})
        report.append({'correction_id': cid, 'action': action, 'status': status,
                       'matched': n, 'changed': changed, 'note': note})

    log_cols = ['correction_id', 'source_row', 'action', 'column', 'old_value', 'new_value',
                'reason', 'verified_by', 'verified_on']
    change_log = pd.DataFrame(log, columns=log_cols)
    report = pd.DataFrame(report, columns=['correction_id', 'action', 'status', 'matched', 'changed', 'note'])
    excluded = (pd.concat(excluded_parts) if excluded_parts
                else df.iloc[0:0].assign(excluded_by=pd.Series(dtype=object), exclude_reason=pd.Series(dtype=object)))

    print("Corrections report")
    print("-" * 60)
    print(f"Records in:        {len(df)}")
    print(f"Values corrected:  {int((change_log['action'] != 'exclude').sum())}")
    print(f"Records excluded:  {len(excluded)}")
    print(f"Records out:       {len(out)}")
    print(report.to_string(index=False))
    return out, excluded, change_log, report
