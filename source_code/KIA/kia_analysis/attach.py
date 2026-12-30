"""Attach model numbers to accessory rows, with the not-attached rows and the QA report (R-29).

Moved from data_analysis.ipynb on 2026-12-30; the code is unchanged."""

import pandas as pd

from .vehicles import MAX_MODEL_NUMBERS, load_vehicle_config, parse_vehicle_text


def attach_model_numbers(accessories, sku_map, audit, catalogue_window=None, config_dir='config',
                         key=('source_row', 'model', 'Year', 'Trim'),
                         exclude_part_numbers=('TBD',),
                         required=(('Labour_hours', 'missing labour hours (R-04)'),
                                   ('description_fr', 'missing French description (B3)'))):
    """Attach the catalogue model numbers to the accessory rows: the complete data view, plus a QA report.

    accessories       the accessory trim rows (vehicle_parts_df): every column is kept
    sku_map, audit    from match_vehicle_skus
    catalogue_window  the catalogue that was matched (optional): adds the coverage check

    Decisions applied (Pax M., 2026-12-29):
    - A matched row gets one output row per model number of every catalogue line it matched (one-to-many:
      interiors, drivetrains, styles). All model numbers are attached, also on lines with more than 2 numbers
      (different styles of one trim) and numbers of unusual length; those are reported in the QA, not dropped.
    - Rows that didn't match, rows with a placeholder part number (exclude_part_numbers, X-001) and rows missing a
      required value (labour hours, French description) are not attached: they go to not_attached_df with the reason.
    - One record listing two trims that read as the same vehicle (EV9 2025 "GT" and "Land AWD GT-Line Pack") gives
      one row per part + model number: the first trim (by trim column) is kept, the other is named in also_listed_as.
      The same part on the same model number from two different records stays (R-24) and is reported.

    Returns (accessory_skus_df, not_attached_df, qa_report):
      accessory_skus_df  accessory columns + Description (catalogue line), ModelNumber, catalogue_year,
                         number_check (blank = numbers OK), also_listed_as
      not_attached_df    accessory rows with no model number, with not_attached_reason
      qa_report          one row per check: check, result, status (PASS / WARN / FAIL / INFO), detail
    """
    key = list(key)
    acc = accessories.loc[:, ~accessories.columns.duplicated()]
    missing = [c for c in key if c not in acc.columns]
    if missing:
        raise KeyError(f"accessories: column(s) not in df: {missing}")
    if acc.duplicated(key).any():
        raise ValueError(f"accessories: {int(acc.duplicated(key).sum())} rows repeat {key}; one row per key is needed")

    # --- why a row is not attached (a row can have several reasons; all are listed)
    reasons = pd.Series('', index=acc.index, dtype='object')
    def note(mask, text):
        mask = pd.Series(mask, index=acc.index).fillna(False).astype(bool)
        reasons[mask] = [f'{r}; {text}' if r else text for r in reasons[mask]]
    excluded = {p.casefold() for p in exclude_part_numbers}
    note(acc['part_number'].astype('string').str.strip().str.casefold().isin(excluded),
         'placeholder part number (X-001)')
    note(acc['Trim'].isna(), 'no trim (orphaned record, R-08)')
    unmatched = audit[audit['status'] == 'accessory_only'][['model', 'year', 'trim', 'reason']]
    why = {(m, int(y), t): r for m, y, t, r in unmatched.itertuples(index=False)}
    match_reason = [why.get((m, int(y), t), '') if pd.notna(t) else ''
                    for m, y, t in acc[['model', 'Year', 'Trim']].itertuples(index=False)]
    for r in sorted(set(match_reason) - {''}):
        note([x == r for x in match_reason], r)
    for col, text in required:
        if col in acc.columns:
            note(acc[col].isna() | acc[col].astype('string').str.strip().eq(''), text)

    links = sku_map[key + ['Description', 'ModelNumber', 'catalogue_year', 'number_check']]
    has_link = acc.set_index(key).index.isin(links.set_index(key).index)
    note(~has_link & reasons.eq('').to_numpy(), 'no catalogue match')
    keep = reasons.eq('')

    not_att = acc[~keep].copy()
    not_att['not_attached_reason'] = reasons[~keep]

    view = acc[keep].merge(links, on=key, how='inner', validate='one_to_many')

    # --- one record, two trims read as the same vehicle -> one row per part + model number
    order = view['trim_source_col'].astype('string').str.extract(r'(\d+)$')[0].astype(float) \
        if 'trim_source_col' in view.columns else pd.Series(0.0, index=view.index)
    view = view.assign(_o=order.fillna(99)).sort_values(['source_row', 'ModelNumber', '_o'])
    same = ['source_row', 'part_number', 'ModelNumber']
    dropped = view[view.duplicated(same)]
    also = dropped.groupby(same)['Trim'].agg(lambda t: ', '.join(t.astype(str)))
    view = view[~view.duplicated(same)].drop(columns='_o')
    view = view.merge(also.rename('also_listed_as').reset_index(), on=same, how='left')
    view = view.sort_values(['part_number', 'model', 'Year', 'Trim', 'ModelNumber']).reset_index(drop=True)

    # --- QA checks
    qa = []
    def add(check, result, ok, detail='', level='FAIL'):
        qa.append({'check': check, 'result': result, 'status': 'PASS' if ok else level, 'detail': detail})
    def info(check, result, detail=''):
        qa.append({'check': check, 'result': result, 'status': 'INFO', 'detail': detail})

    n_in, n_keep, n_not = len(acc), int(keep.sum()), len(not_att)
    add('Reconciliation: accessory rows in = attached + not attached', f'{n_in} = {n_keep} + {n_not}',
        n_in == n_keep + n_not)
    first = not_att['not_attached_reason'].str.split('; ').str[0].str.replace(r' \(catalogue has.*', '', regex=True)
    for reason, n in first.value_counts().items():
        info(f'Not attached: {reason}', int(n),
             f"{not_att.loc[first == reason, 'part_number'].nunique()} parts (first reason per row; all reasons are in the df)")
    reached = set(map(tuple, view[key].astype('object').to_numpy())) | set(map(tuple, dropped[key].astype('object').to_numpy()))
    add('Every attached row reached the view (or is named in also_listed_as)', n_keep,
        reached == set(map(tuple, acc.loc[keep, key].astype('object').to_numpy())))
    add('Every view row has a model number and catalogue line',
        int(view[['ModelNumber', 'Description']].isna().any(axis=1).sum()),
        view[['ModelNumber', 'Description']].notna().all().all())
    add('No repeated part + model number within a record', int(view.duplicated(same).sum()),
        not view.duplicated(same).any())
    info('Trims of one record read as the same vehicle, merged', len(dropped),
         f"{dropped['part_number'].nunique()} parts; kept trim + also_listed_as")
    add('Catalogue year = accessory year', int((view['catalogue_year'] != view['Year']).sum()),
        (view['catalogue_year'] == view['Year']).all())

    cfg = load_vehicle_config(config_dir)
    pairs = view[['model', 'Description']].drop_duplicates()
    def model_of(t):
        p = parse_vehicle_text(t, cfg)
        return (p['model'], p['submodel'] if pd.notna(p['submodel']) else None)
    wrong = pairs[[model_of(m) != model_of(d) for m, d in pairs.itertuples(index=False)]]
    add('Each accessory model only reaches its own catalogue model', len(wrong), wrong.empty,
        '; '.join(f'{m} -> {d}' for m, d in wrong.head(5).itertuples(index=False)))
    num_lines = view.groupby('ModelNumber')['Description'].nunique()
    add('Each model number belongs to one catalogue line', int((num_lines > 1).sum()), (num_lines <= 1).all())

    cross = view.groupby(['part_number', 'ModelNumber'])['source_row'].nunique()
    add('Same part on the same model number from different records (R-24)', int((cross > 1).sum()),
        (cross <= 1).all(), 'part + model number pairs; kept, see R-24-Q1', level='WARN')

    over = view['number_check'].str.contains(r'\(max ', regex=True, na=False)
    add(f'Rows on catalogue lines with more than {MAX_MODEL_NUMBERS} model numbers', int(over.sum()), not over.any(),
        'attached: confirmed legitimate, different styles of one trim (Style_ID not in the catalogue extract yet): '
        + ', '.join(sorted(view.loc[over, 'Description'].unique())), level='WARN')
    odd = view['number_check'].str.contains('unusual length', na=False)
    add('Rows on a model number of unusual length', int(odd.sum()), not odd.any(),
        'attached: ' + ', '.join(sorted(view.loc[odd, 'number_check'].str.extract(r'unusual length: ([^|]+)')[0]
                                        .str.strip().unique())), level='WARN')

    for col, label in (('part_number', 'part number'), ('description_en', 'English description'),
                       ('description_fr', 'French description'), ('MSRP', 'MSRP'), ('dealer_cost', 'dealer cost'),
                       ('Labour_hours', 'labour hours')):
        if col in view.columns:
            n = int(view[col].isna().sum())
            add(f'View rows with no {label}', n, n == 0, level='WARN')
    if 'has_issue' in view.columns:
        tags = view.loc[view['has_issue'], 'issues'].str.split('; ').explode().value_counts()
        info('View rows carrying a DQ tag (has_issue)', int(view['has_issue'].sum()),
             ', '.join(f'{t}: {n}' for t, n in tags.items()))

    info('View rows (accessory row x model number)', len(view))
    info('Parts in the view', view['part_number'].nunique())
    info('Model numbers in the view', view['ModelNumber'].nunique())
    if catalogue_window is not None:
        years = set(view['Year'])
        cw = catalogue_window[catalogue_window['ModelYear'].isin(years)]
        no_parts = cw.loc[~cw['ModelNumber'].isin(set(view['ModelNumber'])), 'ModelNumber'].nunique()
        info(f"Catalogue model numbers with parts ({min(years)}-{max(years)})",
             f"{view['ModelNumber'].nunique()} of {cw['ModelNumber'].nunique()}",
             f'{no_parts} with no parts (R-21; includes numbers whose only parts were set aside)')

    qa_report = pd.DataFrame(qa, columns=['check', 'result', 'status', 'detail'])
    print("Accessory -> model number view")
    print("-" * 64)
    print(f"{len(view)} rows: {n_keep} accessory rows x their model numbers; "
          f"{view['part_number'].nunique()} parts, {view['ModelNumber'].nunique()} model numbers")
    print(f"Not attached: {n_not} accessory rows (not_attached_df)")
    print(f"QA: {(qa_report['status'] == 'PASS').sum()} pass, {(qa_report['status'] == 'WARN').sum()} warn, "
          f"{(qa_report['status'] == 'FAIL').sum()} fail, {(qa_report['status'] == 'INFO').sum()} info")
    return view, not_att, qa_report
