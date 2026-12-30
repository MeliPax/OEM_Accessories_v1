"""Vehicle config, the description parser, and matching accessories to catalogue SKUs.

Moved from data_analysis.ipynb on 2026-12-30; the code is unchanged."""

from pathlib import Path
import re

import pandas as pd
import yaml


def load_vehicle_config(config_dir='config'):
    """Read the matching vocabulary from the Kia config: models.yaml, keywords.yaml, categories.yaml and the
    accessory_readings of config/vehicles/*.yaml. Returns one dict used by parse_vehicle_text / match_vehicle_skus."""
    d = Path(config_dir)
    load = lambda p: yaml.safe_load(p.read_text(encoding='utf-8'))
    models_cfg, keywords_cfg, cats_cfg = load(d / 'models.yaml'), load(d / 'keywords.yaml'), load(d / 'categories.yaml')

    # model names, longest first: "Sorento PHEV" before "Sorento", "Niro EV" before "Niro"
    names = []
    for model, spec in models_cfg['models'].items():
        names.append((model.casefold().split(), model, None))
        for sub in ((spec or {}).get('submodels') or {}):
            names.append((f"{model} {sub}".casefold().split(), model, sub))
    names.sort(key=lambda n: -len(n[0]))

    # keyword entries: phrases before words, longest first, across all categories (keywords.yaml, HOW MATCHING WORKS)
    entries = []
    for cat, groups in keywords_cfg.items():
        for kind in ('phrases', 'words'):
            for e in (groups or {}).get(kind) or []:
                toks = str(e['match']).casefold().split()
                entries.append({'cat': cat, 'toks': toks, 'value': str(e.get('value', e['match'])),
                                'models': {m.casefold() for m in e.get('models') or []}})
    entries.sort(key=lambda e: -len(e['toks']))

    cats = cats_cfg['categories']
    used = [c for c, s in cats.items() if s.get('use_for_matching')]
    readings = []
    for p in sorted((d / 'vehicles').glob('*.yaml')):
        v = load(p)
        for r in v.get('accessory_readings') or []:
            readings.append({'model': v['model'], 'submodel': r.get('submodel'), 'years': set(r['years']),
                             'trim': r['trim'].casefold(), 'read_as': r['read_as'], 'source': p.name})
    return {'make': models_cfg['make'], 'names': names, 'entries': entries,
            'aliases': list((models_cfg.get('aliases') or {}).items()),
            'exact': [c for c in used if cats[c].get('match_rule') == 'exact' and c not in ('make', 'series')],
            'when_named': [c for c in used if cats[c].get('match_rule') == 'when_named'],
            'readings': readings}


def _clean_text(text, cfg):
    """Aliases (whole words, case ignored, in order), ( ) * , dropped, repeated words removed."""
    s = f" {text} "
    for old, new in cfg['aliases']:
        s = re.sub(rf'(?<![\w-]){re.escape(old)}(?![\w-])', new, s, flags=re.IGNORECASE)
    s = re.sub(r'[()*,]', ' ', s)
    out, seen = [], set()
    for t in s.split():
        if t.casefold() in seen:
            continue                              # "Sorento HEV EX HEV AWD" -> "Sorento HEV EX AWD"
        seen.add(t.casefold()); out.append(t)
    return out


def parse_vehicle_text(text, cfg, model=None, find_model=True):
    """Read a vehicle text into categories, using the config only.
    find_model=True: the text starts with a model name (catalogue Description, accessory model column).
    find_model=False: the text is a trim only (accessory Trim); pass the model so model-scoped keywords apply.
    Returns {'model', 'submodel', <category>: value, ..., 'unread': words no entry knows}."""
    toks = _clean_text(text, cfg)
    low = [t.casefold() for t in toks]
    res = {'model': model, 'submodel': None}
    if find_model:
        res['model'] = None
        for name_toks, m, sub in cfg['names']:
            if low[:len(name_toks)] == name_toks:
                res['model'], res['submodel'] = m, sub
                low, toks = low[len(name_toks):], toks[len(name_toks):]
                break
        if res['model'] is None:
            return {**res, 'unread': ' '.join(toks)}
    scope = (res['model'] or '').casefold()
    used = [False] * len(low)
    for e in cfg['entries']:
        if e['models'] and scope not in e['models']:
            continue
        n = len(e['toks'])
        for i in range(len(low) - n + 1):
            if not any(used[i:i + n]) and low[i:i + n] == e['toks']:
                if e['cat'] in res and res[e['cat']] != e['value']:
                    res.setdefault('conflict', []).append(f"{e['cat']}: {res[e['cat']]} / {e['value']}")
                res[e['cat']] = e['value']
                used[i:i + n] = [True] * n
    res['unread'] = ' '.join(t for t, u in zip(toks, used) if not u)
    return res


def _read_accessory_trim(model, submodel, year, trim, cfg):
    """Apply the vehicle files' accessory_readings (whole trim text, model / year specific) before parsing."""
    for r in cfg['readings']:
        if (r['model'] == model and r['submodel'] in (None, submodel) and year in r['years']
                and trim.strip().casefold() == r['trim']):
            return r['read_as'], f"{r['source']}: {trim} -> {r['read_as']}"
    return trim, ''


MAX_MODEL_NUMBERS = 2   # a SKU may keep its old number next to the new one (Pax M. 2026-12-29); more is an error


NUMBER_OK = ('one number', 'two numbers')


def _number_check(numbers):
    """Model numbers of one catalogue line (same description and year).
    One or two numbers are accepted: Kia may switch a SKU to a new number and keep the old one, so two numbers are
    expected whether or not they look alike (HSB8J9A1JGG0NY / HSB8J9A1JBS0GG0NY, HSB8J9A1JHH380 / HSB8J9A1JBS0HH408).
    More than MAX_MODEL_NUMBERS is an error. A number that isn't 14 or 17 characters long is flagged to check."""
    nums = sorted(set(numbers))
    found = []
    if len(nums) > MAX_MODEL_NUMBERS:
        found.append(f'error: {len(nums)} model numbers (max {MAX_MODEL_NUMBERS})')
    odd = [n for n in nums if len(n) not in (14, 17)]
    if odd:
        found.append('unusual length: ' + ', '.join(odd))
    return ' | '.join(found) or NUMBER_OK[len(nums) - 1]


def match_vehicle_skus(accessories, catalogue, config_dir='config',
                       acc_cols=('model', 'Year', 'Trim'),
                       cat_cols=('Description', 'ModelYear', 'ModelNumber')):
    """Match accessory vehicles to catalogue SKUs on model + submodel + year + trim (one-to-many).

    The accessory file names the model in one column and the trim in another; the catalogue has both inside
    Description ("Carnival HEV EX"). Both sides are read with the config (models.yaml aliases, keywords.yaml,
    the vehicle files' accessory_readings) into categories, then compared with categories.yaml's match_rule:
      exact       model, submodel, trim, package, appearance_package must be equal (also when one side has none)
      when_named  seating, drivetrain, transmission, body_style compared only when both sides name them
    Interior, exterior colour, battery range and PE are never compared, so one accessory trim can match several
    catalogue lines (colours, drivetrains) and each line can carry several model numbers. All are attached.
    A text with a word the config doesn't know is not matched (reason 'not read'): a trim is never guessed.

    Returns (audit, sku_map):
      audit    one row per accessory (model, year, trim) value and per catalogue line no accessory reached
               status:  matched | accessory_only | catalogue_only;  reason says why it didn't match
      sku_map  one row per accessory row x model number: source_row, part_number, model, Year, Trim,
               catalogue Description, ModelNumber, catalogue_year, number_check (blank = numbers OK)
    """
    cfg = load_vehicle_config(config_dir)
    a_model, a_year, a_trim = acc_cols
    c_desc, c_year, c_num = cat_cols
    for df, cols, side in ((accessories, acc_cols, 'accessories'), (catalogue, cat_cols, 'catalogue')):
        missing = [c for c in cols if c not in df.columns]
        if missing:
            raise KeyError(f"{side}: column(s) not in df: {missing}")
    keys = cfg['exact'][1:]                    # after model: submodel, trim, package, appearance_package
    named = cfg['when_named']

    # --- catalogue: one row per line (description + number, case ignored: R-18), read into categories
    cat = catalogue.loc[:, ~catalogue.columns.duplicated()][[c_desc, c_year, c_num]].copy()
    cat.columns = ['desc', 'year', 'number']
    cat['year'] = pd.to_numeric(cat['year'], errors='coerce')
    cat = cat.dropna(subset=['desc', 'year', 'number'])
    cat['year'] = cat['year'].astype(int)
    n0 = len(cat)
    cat = cat.loc[~cat.assign(d=cat['desc'].str.strip().str.casefold(),
                              n=cat['number'].str.strip().str.casefold()).duplicated(['d', 'n', 'year'])]
    print("Vehicle SKU match report (model + year + trim, read with config/)")
    print("-" * 64)
    print(f"Catalogue: {n0} rows, {n0 - len(cat)} repeated description + model number removed, {len(cat)} SKUs")
    lines = cat.groupby(['desc', 'year'])['number'].agg(list).reset_index()
    parsed = pd.DataFrame([parse_vehicle_text(t, cfg) for t in lines['desc']])
    lines = pd.concat([lines, parsed.reindex(columns=['model', *keys, *named, 'unread'])], axis=1)
    lines['number_check'] = lines['number'].map(_number_check)

    # a model number on more than one line or year is a catalogue issue (R-18)
    nums = cat.assign(k=cat['number'].str.casefold()).groupby('k').agg(lines=('desc', 'nunique'), years=('year', 'nunique'))
    reused = set(nums.index[(nums['lines'] > 1) | (nums['years'] > 1)])
    if reused:
        lines['number_check'] = [' | '.join([x for x in (c if c not in NUMBER_OK else '', 'error: number on other lines') if x])
                                 if any(n.casefold() in reused for n in ns) else c
                                 for c, ns in zip(lines['number_check'], lines['number'])]
    cat_ok = lines[lines['model'].notna() & lines['unread'].eq('')]

    # --- accessories: one row per (model, year, trim) value, read into categories
    acc_df = accessories.loc[:, ~accessories.columns.duplicated()]
    acc_df = acc_df[acc_df[a_trim].notna() & acc_df[a_model].notna()]
    rec_col = 'source_row' if 'source_row' in acc_df.columns else None
    acc = (acc_df.groupby([a_model, a_year, a_trim])
                 .agg(rows=(a_trim, 'size'), **({'records': (rec_col, 'nunique')} if rec_col else {}))
                 .reset_index())
    skipped = len(accessories) - len(acc_df)
    if skipped:
        print(f"Accessories: {skipped} rows with no model or trim skipped (orphaned records, set aside earlier)")

    def same(av, cv):
        return (pd.isna(av) and pd.isna(cv)) or av == cv

    rows, links = [], []
    for a in acc.itertuples(index=False):
        model_txt, year, trim_txt = getattr(a, a_model), int(getattr(a, a_year)), getattr(a, a_trim)
        m = parse_vehicle_text(model_txt, cfg)
        read_txt, reading = _read_accessory_trim(m['model'], m['submodel'], year, trim_txt, cfg)
        t = parse_vehicle_text(read_txt, cfg, model=m['model'], find_model=False)
        want = {**{k: t.get(k) for k in keys if k != 'submodel'}, 'submodel': m['submodel'],
                **{k: t.get(k) for k in named}}
        unread = ' '.join(x for x in (m['unread'] if m['model'] else model_txt, t['unread']) if x)
        base = {'model': model_txt, 'year': year, 'trim': trim_txt,
                'read_as': ' '.join(f"{k}={want[k]}" for k in ['submodel', *keys[1:], *named] if pd.notna(want.get(k))),
                'reading': reading, 'accessory_rows': a.rows, 'records': getattr(a, 'records', None)}
        if m['model'] is None or unread:
            rows.append({**base, 'status': 'accessory_only',
                         'reason': f"not read: '{unread}' is not in the config" if m['model'] else 'not read: model not in models.yaml'})
            continue
        pool = cat_ok[(cat_ok['model'] == m['model'])]
        same_year = pool[pool['year'] == year]
        hit = same_year[[all(same(want[k], getattr(c, k)) for k in keys)
                         and all(pd.isna(want[k]) or pd.isna(getattr(c, k)) or want[k] == getattr(c, k) for k in named)
                         for c in same_year.itertuples(index=False)]]
        if len(hit):
            numbers = [n for ns in hit['number'] for n in ns]
            rows.append({**base, 'status': 'matched', 'reason': '',
                         'catalogue_lines': len(hit), 'model_numbers': len(numbers),
                         'catalogue_names': ' | '.join(hit['desc']),
                         'number_check': ' | '.join(sorted(set(hit['number_check']) - set(NUMBER_OK)))})
            links += [(model_txt, year, trim_txt, d, n, y, chk)
                      for d, ns, y, chk in zip(hit['desc'], hit['number'], hit['year'], hit['number_check']) for n in ns]
            continue
        sub = pool[pool['submodel'].fillna('').eq(m['submodel'] or '')]
        if sub.empty:
            reason = 'model not in catalogue'
        elif year not in set(sub['year']):
            reason = f"year not in catalogue (catalogue has {sub['year'].min()}-{sub['year'].max()})"
        else:
            offered = sub[sub['year'] == year]
            names = sorted({' '.join(str(c[k]) for k in ('trim', 'package') if pd.notna(c[k])) for _, c in offered.iterrows()})
            reason = f"trim not in catalogue for {year} (catalogue has: {', '.join(names)})"
        rows.append({**base, 'status': 'accessory_only', 'reason': reason})

    # --- catalogue lines no accessory reached
    reached = {(d, y) for _, y, _, d, *_ in links}
    acc_years = {(parse_vehicle_text(mn, cfg)['model'], parse_vehicle_text(mn, cfg)['submodel'], int(y))
                 for mn, y in acc[[a_model, a_year]].drop_duplicates().itertuples(index=False)}
    for c in lines.itertuples(index=False):
        if (c.desc, c.year) in reached:
            continue
        if c.model is None or c.unread:
            reason = f"not read: '{c.unread}' is not in the config"
        elif (c.model, c.submodel if pd.notna(c.submodel) else None, c.year) in acc_years:
            reason = 'trim not listed in the accessory file'
        else:
            reason = 'no accessories for this model and year'
        rows.append({'model': c.desc, 'year': c.year, 'trim': '', 'status': 'catalogue_only', 'reason': reason,
                     'catalogue_lines': 1, 'model_numbers': len(c.number), 'catalogue_names': c.desc,
                     'number_check': '' if c.number_check in NUMBER_OK else c.number_check})

    audit = (pd.DataFrame(rows).reindex(columns=['status', 'model', 'year', 'trim', 'read_as', 'reason', 'records',
                                                 'accessory_rows', 'catalogue_lines', 'model_numbers', 'catalogue_names',
                                                 'number_check', 'reading'])
               .sort_values(['status', 'model', 'year', 'trim']).reset_index(drop=True))
    for c in ('records', 'accessory_rows', 'catalogue_lines', 'model_numbers'):
        audit[c] = audit[c].astype('Int64')

    link_df = pd.DataFrame(links, columns=[a_model, a_year, a_trim, c_desc, c_num, 'catalogue_year', 'number_check'])
    link_df['number_check'] = link_df['number_check'].where(~link_df['number_check'].isin(NUMBER_OK), '')
    keep = [c for c in ('source_row', 'part_number', a_model, a_year, a_trim) if c in acc_df.columns]
    sku_map = acc_df[keep].merge(link_df, on=[a_model, a_year, a_trim], how='inner')

    # --- report
    acc_a, cat_a = audit[audit['status'] != 'catalogue_only'], audit[audit['status'] == 'catalogue_only']
    n_m = (acc_a['status'] == 'matched').sum()
    rows_m = acc_a.loc[acc_a['status'] == 'matched', 'accessory_rows'].sum()
    print(f"Accessory (model, year, trim) values: {len(acc_a)}")
    if len(acc_a):
        print(f"  matched:        {n_m} ({n_m / len(acc_a):.0%}), {int(rows_m)} of {int(acc_a['accessory_rows'].sum())} accessory rows")
        print(f"    to one catalogue line: {(acc_a['catalogue_lines'] == 1).sum()}, to several (colours, drivetrains): {(acc_a['catalogue_lines'] > 1).sum()}")
        un = acc_a[acc_a['status'] == 'accessory_only']
        if len(un):
            print(f"  not matched:    {len(un)}, {int(un['accessory_rows'].sum())} accessory rows")
            print(un['reason'].str.replace(r' \(.*', '', regex=True).value_counts().to_string())
    print(f"Catalogue lines with no accessories: {len(cat_a)} of {len(lines)}")
    if len(cat_a):
        print(cat_a['reason'].value_counts().to_string())
    errors = lines['number_check'].str.contains(f'(max {MAX_MODEL_NUMBERS})', regex=False)
    print(f"Catalogue lines with more than {MAX_MODEL_NUMBERS} model numbers (error): {int(errors.sum())}")
    print(f"Catalogue lines with a model number of unusual length (to check): "
          f"{int(lines['number_check'].str.contains('unusual length').sum())}")
    if lines['number_check'].str.contains('number on other lines').any():
        print(f"Model numbers on more than one line or year (error): "
              f"{int(lines['number_check'].str.contains('number on other lines').sum())} lines")
    print(f"SKU map: {len(sku_map)} rows (accessory row x model number), "
          f"{sku_map[c_num].nunique()} model numbers")
    return audit, sku_map
