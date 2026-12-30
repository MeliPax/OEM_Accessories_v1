"""Standardize vehicle names with the aliases in config/models.yaml (R-28).

Moved from data_analysis.ipynb on 2026-12-30; the code is unchanged."""

from pathlib import Path
import re

import pandas as pd
import yaml


# Standardize vehicle names (data cleaning, config driven): config/models.yaml -> aliases

def standardize_vehicle_names(df, cols, config_dir='config', original_col='standardized_from'):
    """Replace the spellings listed in config/models.yaml `aliases` with the standard name, in the given text columns.

    The aliases are keywords, never whole descriptions: each one is a word or phrase replaced wherever it appears
    as whole words, case ignored, in the order of the config ("Plug-in Hybrid" before "Hybrid").
        Sportage Plug-In Hybrid EX Premium AWD -> Sportage PHEV EX Premium AWD
        Sportage Hybrid EX Premium AWD         -> Sportage HEV EX Premium AWD
    Then a standard name written twice is kept once:
        Sorento Plug-in Hybrid EX PHEV AWD -> Sorento PHEV EX PHEV AWD -> Sorento PHEV EX AWD
    Nothing else in the text changes (case, spacing and punctuation stay as they come, R-14).
    Used on both datasets: the accessory model and trim columns, and the catalogue Description.

    Returns (df, log):
      df   the columns standardized (index kept). The original values are kept next to them (G-06) in one column,
           original_col, e.g. "model: Niro HEV" (blank where nothing changed). One column for all, so no new
           "trim_..." column appears for expand_trims to read as a trim.
      log  one row per changed value (G-02): source_row (the index), column, original, standardized, rules.
    """
    cfg = yaml.safe_load((Path(config_dir) / 'models.yaml').read_text(encoding='utf-8'))
    aliases = [(str(old), str(new)) for old, new in (cfg.get('aliases') or {}).items()]
    patterns = [(re.compile(rf'(?<![\w-]){re.escape(old)}(?![\w-])', re.IGNORECASE), old, new) for old, new in aliases]
    standard_words = {w.casefold() for _, new in aliases for w in new.split()}

    def standardize(text):
        if not isinstance(text, str):
            return text, []
        s, used = text, []
        for pat, old, new in patterns:
            if pat.search(s):
                s, used = pat.sub(new, s), used + [f'{old} -> {new}']
        seen, words = set(), []
        for w in s.split(' '):
            key = w.casefold()
            if key in standard_words and key in seen:
                used.append(f'repeated {w} removed')
                continue
            seen.add(key)
            words.append(w)
        if len(words) < len(s.split(' ')):
            s = re.sub(r' {2,}', ' ', ' '.join(words)).strip()
        return s, used

    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise KeyError(f"Column(s) not in df: {missing}")
    df = df.copy()
    log = []
    for col in cols:
        values = df[col].dropna().unique()
        mapping = {v: standardize(v) for v in values}
        changed = {v: r for v, r in mapping.items() if r[0] != v}
        if not changed:
            continue
        hit = df[col].isin(list(changed))
        for idx, v in df.loc[hit, col].items():
            log.append({'source_row': idx, 'column': col, 'original': v,
                        'standardized': changed[v][0], 'rules': '; '.join(changed[v][1])})
        df.loc[hit, col] = df.loc[hit, col].map(lambda v: changed[v][0])
    log = pd.DataFrame(log, columns=['source_row', 'column', 'original', 'standardized', 'rules'])
    if original_col not in df.columns:
        df[original_col] = pd.Series(pd.NA, index=df.index, dtype='object')
    if len(log):
        note = (log.assign(n=log['column'] + ': ' + log['original'].astype(str))
                   .groupby('source_row')['n'].agg('; '.join))
        prev = df.loc[note.index, original_col]
        df.loc[note.index, original_col] = [f'{p}; {n}' if isinstance(p, str) and p else n for p, n in zip(prev, note)]

    print(f"Vehicle names standardized (config/models.yaml aliases): {log['source_row'].nunique()} rows, {len(log)} values")
    if len(log):
        summary = (log.groupby(['column', 'original', 'standardized']).size().rename('rows').reset_index())
        print(summary.to_string(index=False))
    return df, log
