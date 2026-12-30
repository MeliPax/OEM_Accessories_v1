"""Export (plan 002, R-30): build the data sheets and the report sheets as DataFrames.

Moved from data_analysis.ipynb on 2026-12-30; the code is unchanged."""

import re

import pandas as pd

from .vehicles import load_vehicle_config, parse_vehicle_text


# Export (plan 002): build the data sheets and the report sheets from the notebook's DataFrames.
# Pure functions: DataFrames in, DataFrames out. write_report_workbook (next cell) writes them to one Excel file.

SEVERITY_RANK = {'error': 0, 'warning': 1, 'info': 2}


# Data sheets: VW's 9 columns + the French ones (001-D7), pipeline column -> Excel header, in this order
DATA_COLUMNS = {'part_number': 'Part', 'vehicle': 'ModelName', 'description_en': 'Description',
                'description_fr': 'DescriptionFR', 'MSRP': 'Price', 'Labour_hours': 'Hours',
                'comments_en': 'Comments', 'comments_fr': 'CommentsFR', 'Variant': 'Variant',
                'Year': 'Year', 'ModelNumber': 'Model'}


VARIANT_FIELDS = ('trim', 'package', 'appearance_package', 'seating', 'transmission', 'drivetrain', 'body_style',
                  'interior', 'exterior_colour')


def _vehicle_reader(config_dir='config'):
    """Returns two functions: vehicle(text) -> 'Sportage PHEV', variant(text) -> 'SX AWD Black'."""
    cfg = load_vehicle_config(config_dir)
    cache = {}
    def parsed(text):
        if text not in cache:
            cache[text] = parse_vehicle_text(text, cfg)
        return cache[text]
    def vehicle(text):
        p = parsed(text)
        if not p['model']:
            return text
        return p['model'] + (f" {p['submodel']}" if isinstance(p.get('submodel'), str) else '')
    def variant(text):
        p = parsed(text)
        words = [f'{p[k]} Pkg' if k == 'package' else p[k]
                 for k in VARIANT_FIELDS if isinstance(p.get(k), str) and p[k]]
        return ' '.join(words) or 'Base'
    return vehicle, variant


def add_vehicle_and_variant(df, desc_col='Description', config_dir='config'):
    """vehicle = model + submodel read through the config (the data sheet); Variant = trim, package, drivetrain …
    plus interior / colour in a standard spelling (plan 002, A2 option c): 'X-Line Limited Black'."""
    vehicle, variant = _vehicle_reader(config_dir)
    out = df.copy()
    names = out[desc_col].astype('object')
    out['vehicle'] = names.map(lambda d: vehicle(d) if isinstance(d, str) else pd.NA)
    out['Variant'] = names.map(lambda d: variant(d) if isinstance(d, str) else pd.NA)
    return out


def build_data_sheets(view):
    """One DataFrame per vehicle (all its years), in the export columns, sorted by part, year, model number."""
    sheets = {}
    for veh, g in view.groupby('vehicle', sort=True):
        # part numbers as text: some are read as numbers (9999711002) and would sort first
        g = g.sort_values(['part_number', 'Year', 'ModelNumber'], kind='stable',
                          key=lambda c: c if c.name == 'Year' else c.astype(str))
        sheets[veh] = g[list(DATA_COLUMNS)].rename(columns=DATA_COLUMNS).reset_index(drop=True)
    return sheets


def _years(values):
    ys = set()
    for y in values:
        if pd.isna(y):
            continue
        a, _, b = str(y).partition('-')                   # '2026' or '2024-2026' (a record's range)
        if a.strip().isdigit():
            lo, hi = sorted((int(a), int(b) if b.strip().isdigit() else int(a)))
            ys.update(range(lo, hi + 1))
    ys = sorted(ys)
    if not ys:
        return ''
    return f'{ys[0]}-{ys[-1]}' if len(ys) > 1 and ys == list(range(ys[0], ys[-1] + 1)) else ', '.join(map(str, ys))


def _kia_model(df):
    """The model as Kia wrote it: the original kept in standardized_from (R-28), else the model column."""
    orig = df.get('standardized_from')
    if orig is None:
        return df['model'].astype('object')
    found = orig.astype('object').fillna('').str.extract(r'model: ([^;]+)')[0]
    return found.where(found.notna(), df['model'].astype('object'))


def _record_years(df):
    """The year range as entered in Kia's file (record level)."""
    return df['model_year_from'].astype('Int64').astype(str) + '-' + df['model_year_to'].astype('Int64').astype(str)


def build_causes(vehicle_parts, not_attached, view, audit, catalogue_window, all_records=None,
                 removed_copies=None, config_dir='config'):
    """One line per cause (Review sheet) and one line per affected record / row (Review detail sheet).

    Every row that isn't exported is counted under exactly one cause: its first blocking reason, in this order:
    placeholder part number, no trim, not in the catalogue, missing labour hours, missing French description.
    So Kia isn't asked for labour on a vehicle that isn't sold.
    Returns (causes, affected)."""
    vehicle, variant = _vehicle_reader(config_dir)
    causes, affected = [], []
    counters = {}

    def new_id(prefix):
        counters[prefix] = counters.get(prefix, 0) + 1
        return f'{prefix}-{counters[prefix]:03d}'

    def add_cause(prefix, category, severity, who, veh, text, action, rows=None, records=0, parts=0,
                  rows_lost=0, section=''):
        cid = new_id(prefix)
        causes.append({'Cause ID': cid, 'Category': category, 'Severity': severity, 'Who acts': who,
                       'Vehicle': veh, 'Cause': text, 'Records': int(records), 'Parts': int(parts),
                       'Trim rows not exported': int(rows_lost), 'Suggested action': action,
                       'Kia request sheet': section})
        if rows is not None:
            for r in rows.to_dict('records'):
                affected.append({'Cause ID': cid, **r})
        return cid

    def detail(df, years=None, extra=None):
        out = pd.DataFrame({
            'Excel row': (df['source_row'] + 2).astype(int).to_numpy(),
            'Part number': df['part_number'].astype(str).to_numpy(),
            'Description (EN)': df['description_en'].to_numpy(),
            'Model (as in Kia file)': _kia_model(df).to_numpy(),
            'Year': (df['Year'].astype(str).to_numpy() if years is None else years),
            'Trim': df['Trim'].astype('object').to_numpy() if 'Trim' in df.columns else '',
        })
        out['Detail'] = '' if extra is None else extra
        return out

    na = not_attached.copy()
    na['first_reason'] = na['not_attached_reason'].str.split('; ').str[0]
    na['vehicle'] = na['model'].map(vehicle)

    # 1. placeholder part numbers (X-001): per record
    tbd = na[na['first_reason'].str.startswith('placeholder')]
    for src, g in tbd.groupby('source_row'):
        r = g.iloc[0]
        add_cause('TBD', 'Placeholder part number', 'warning', 'Kia', r['vehicle'],
                  f"Part number '{r['part_number']}' on {_kia_model(g).iloc[0]} ({_years(g['Year'])}): "
                  f"{r['description_en']}",
                  'Kia to give the real part number; the record is excluded until then (X-001)',
                  rows=detail(g), records=1, parts=1, rows_lost=len(g), section='Kia - Placeholder Part Numbers')

    # 2. no trims (orphaned records): per record
    orphan = na[na['first_reason'].str.startswith('no trim')]
    for src, g in orphan.groupby('source_row'):
        r = g.iloc[0]
        add_cause('NT', 'Record without trims', 'error', 'Kia', r['vehicle'],
                  f"{r['part_number']} on {_kia_model(g).iloc[0]} ({_years(g['Year'])}) lists no trims",
                  'Kia to give the trims the part fits (R-08)',
                  rows=detail(g), records=1, parts=1, rows_lost=len(g), section='Kia - Records Without Trims')

    # 3. vehicles not in the catalogue: a whole year per model, or one trim per model and year
    nm = na[na['first_reason'].str.contains('not in catalogue')]
    year_gap = nm[nm['first_reason'].str.startswith('year not in catalogue')]
    for (model, year), g in year_gap.groupby(['model', 'Year']):
        trims = ', '.join(sorted(g['Trim'].dropna().astype(str).unique()))
        has = re.search(r'\(catalogue has ([^)]*)\)', g['first_reason'].iloc[0])
        add_cause('NS', 'Vehicle not sold', 'warning', 'Kia', g['vehicle'].iloc[0],
                  f"{_kia_model(g).iloc[0]} {year} ({trims}): model year not in the vehicle catalogue"
                  + (f" (catalogue has {has.group(1)})" if has else ''),
                  'Kia to confirm the year is not sold and remove it from these records, or correct it',
                  rows=detail(g), records=g['source_row'].nunique(), parts=g['part_number'].nunique(),
                  rows_lost=len(g), section='Kia - Vehicles Not Sold')
    trim_gap = nm[nm['first_reason'].str.startswith('trim not in catalogue')]
    for (model, year, trim), g in trim_gap.groupby(['model', 'Year', 'Trim']):
        has = re.search(r'\(catalogue has: ([^)]*)\)', g['first_reason'].iloc[0])
        add_cause('NS', 'Vehicle not sold', 'warning', 'Kia', g['vehicle'].iloc[0],
                  f"{_kia_model(g).iloc[0]} {year} '{trim}': trim not offered that year"
                  + (f" (catalogue has {has.group(1)})" if has else ''),
                  'Kia to confirm the trim is not sold, or say which trim is meant',
                  rows=detail(g), records=g['source_row'].nunique(), parts=g['part_number'].nunique(),
                  rows_lost=len(g), section='Kia - Vehicles Not Sold')

    # 4. missing labour hours: per part
    lab = na[na['first_reason'].str.startswith('missing labour')]
    for pn, g in lab.groupby('part_number'):
        add_cause('LAB', 'Missing labour hours', 'error', 'Kia', ', '.join(sorted(g['vehicle'].unique())),
                  f"{pn} {g['description_en'].iloc[0]}: no labour hours on {g['vehicle'].nunique()} vehicle(s), "
                  f"{g.groupby(['model', 'Trim']).ngroups} trim(s)",
                  'Kia to give the labour hours (per trim if they differ)',
                  rows=detail(g), records=g['source_row'].nunique(), parts=1, rows_lost=len(g),
                  section='Kia - Missing Labour Hours')

    # 5. missing French description: per part
    fr = na[na['first_reason'].str.startswith('missing French')]
    for pn, g in fr.groupby('part_number'):
        add_cause('FR', 'Missing French description', 'error', 'Kia', ', '.join(sorted(g['vehicle'].unique())),
                  f"{pn} {g['description_en'].iloc[0]}: no French description",
                  'Kia to give the French description (B3)',
                  rows=detail(g), records=g['source_row'].nunique(), parts=1, rows_lost=len(g),
                  section='Kia - Missing French Desc.')

    # 6. catalogue trims with no accessories, in years that have accessories (R-21)
    years = set(view['Year'])
    gaps = audit[(audit['status'] == 'catalogue_only') & (audit['reason'] == 'trim not listed in the accessory file')
                 & audit['year'].isin(years)]
    for g in gaps.itertuples(index=False):
        nums = catalogue_window[(catalogue_window['Description'] == g.catalogue_names)
                                & (catalogue_window['ModelYear'] == g.year)]['ModelNumber']
        rows = pd.DataFrame({'Excel row': [pd.NA], 'Part number': [''], 'Description (EN)': [''],
                             'Model (as in Kia file)': [vehicle(g.catalogue_names)], 'Year': [str(g.year)],
                             'Trim': [variant(g.catalogue_names)],
                             'Detail': [f"catalogue line '{g.catalogue_names}', model number(s) {', '.join(nums)}"]})
        add_cause('TWP', 'Trim with no accessories', 'info', 'Kia', vehicle(g.catalogue_names),
                  f"{vehicle(g.catalogue_names)} {g.year} {variant(g.catalogue_names)}: in the catalogue, "
                  f"but no accessory lists it", 'Kia to say which accessories fit this trim (or none)',
                  rows=rows, section='Kia - Trims Without Accessories')

    # 7. repeated trim in a record (R-10): per record
    vp = vehicle_parts
    rep = vp[vp['issues'].fillna('').str.contains('duplicate_trim_in_row')]
    for src, g in rep.groupby('source_row'):
        rec = vp[vp['source_row'] == src]
        trims = ', '.join(rec['Trim'].dropna().astype(str).unique())
        repeated = ', '.join(g['Trim'].dropna().astype(str).unique())
        add_cause('RT', 'Repeated trim in a record', 'warning', 'Kia', vehicle(g['model'].iloc[0]),
                  f"Excel row {src + 2}, {g['part_number'].iloc[0]}: '{repeated}' is listed twice (trims: {trims})",
                  'Kia to check whether another trim is missing (R-10)',
                  rows=detail(g.iloc[:1], years=_record_years(g.iloc[:1]).to_numpy(),
                              extra=f'repeated: {repeated}; trims listed: {trims}'),
                  records=1, parts=1, section='Kia - Repeated Trims')

    # 8. year ranges entered backwards (R-06): per record
    sw = vp[vp['years_swapped'].fillna(False).astype(bool)].drop_duplicates('source_row')
    for r in sw.itertuples(index=False):
        g = sw[sw['source_row'] == r.source_row]
        add_cause('YR', 'Year range entered backwards', 'info', 'Kia', vehicle(r.model),
                  f"Excel row {r.source_row + 2}, {r.part_number}: entered {r.model_year_from}-{r.model_year_to}, "
                  f"read as {r.model_year_from_fixed}-{r.model_year_to_fixed}",
                  'Kia to confirm and fix the source (corrected automatically, R-06)',
                  rows=detail(g, years=_record_years(g).to_numpy(),
                              extra=f'read as {r.model_year_from_fixed}-{r.model_year_to_fixed}'),
                  records=1, parts=1, section='Kia - Reversed Year Ranges')

    # 9. the same part on the same vehicle, year and trim from two records (R-24), placeholders excluded
    ok_parts = ~vp['part_number'].astype('string').str.strip().str.casefold().isin({'tbd'})
    base = vp[ok_parts & vp['Trim'].notna()].assign(
        _p=lambda d: d['part_number'].astype(str).str.strip().str.casefold(),
        _t=lambda d: d['Trim'].astype(str).str.strip().str.casefold())
    multi = base.groupby(['_p', 'model', 'Year', '_t'])['source_row'].transform('nunique') > 1
    for (p, model), g in base[multi].groupby(['_p', 'model']):
        values = [c for c in ('MSRP', 'dealer_cost', 'Labour_hours') if g.groupby(['Year', '_t'])[c].nunique(dropna=False).gt(1).any()]
        texts = [c for c in ('description_en', 'description_fr') if g.groupby(['Year', '_t'])[c].nunique(dropna=False).gt(1).any()]
        recs = g.drop_duplicates('source_row')
        if values:
            add_cause('CF', 'Conflicting values', 'warning', 'Kia', vehicle(model),
                      f"{g['part_number'].iloc[0]} on {_kia_model(g).iloc[0]}: rows {', '.join(map(str, recs['source_row'] + 2))} "
                      f"give the same fitment with different {', '.join(values)}",
                      'Kia to say which values are right (R-24)',
                      rows=detail(recs, years=_record_years(recs).to_numpy(),
                                  extra=[' | '.join(f'{c}={getattr(r, c)}' for c in values) for r in recs.itertuples()]),
                      records=len(recs), parts=1, section='Kia - Conflicting Values')
        elif texts:
            add_cause('DV', 'Description variation', 'info', 'us', vehicle(model),
                      f"{g['part_number'].iloc[0]} on {_kia_model(g).iloc[0]}: rows {', '.join(map(str, recs['source_row'] + 2))} "
                      f"differ only in {', '.join(texts)}; both kept",
                      'Review; both records stay (R-11, R-24)',
                      rows=detail(recs, years=_record_years(recs).to_numpy()), records=len(recs), parts=1)

    # 10. catalogue model numbers to check (R-18, R-26): per catalogue line
    flagged = view[view['number_check'].fillna('') != ''].drop_duplicates(['Description', 'Year'])
    for r in flagged.itertuples(index=False):
        nums = catalogue_window[(catalogue_window['Description'] == r.Description)
                                & (catalogue_window['ModelYear'] == r.Year)]['ModelNumber']
        rows_on = view[(view['Description'] == r.Description) & (view['Year'] == r.Year)]
        add_cause('CAT', 'Catalogue model numbers', 'warning', 'us', r.vehicle,
                  f"{r.Description} {r.Year}: {r.number_check} ({', '.join(nums)})",
                  'Attached; check the catalogue (styles, typos) when Style_ID is added (R-18-Q1, R-26-Q2)',
                  rows=pd.DataFrame({'Excel row': [pd.NA], 'Part number': [''], 'Description (EN)': [''],
                                     'Model (as in Kia file)': [r.vehicle], 'Year': [str(r.Year)],
                                     'Trim': [r.Variant], 'Detail': [', '.join(nums)]}),
                  parts=rows_on['part_number'].nunique())

    # 11. trims of one record read as the same vehicle, merged (R-29)
    if 'also_listed_as' in view.columns:
        mg = view[view['also_listed_as'].notna()]
        for (model, year, trim, also), g in mg.groupby(['model', 'Year', 'Trim', 'also_listed_as']):
            recs = g.drop_duplicates('source_row')
            add_cause('MRG', 'Trims merged as one vehicle', 'info', 'us', vehicle(model),
                      f"{model} {year}: '{also}' and '{trim}' are the same vehicle; one row per part kept",
                      'None (decided, R-29)', rows=detail(recs, extra=f'also listed as {also}'),
                      records=len(recs), parts=g['part_number'].nunique())

    # 12. identical records removed (R-11)
    if removed_copies is not None and len(removed_copies):
        rc = removed_copies.copy()
        rc['source_row'] = rc.index
        add_cause('CP', 'Identical copy removed', 'info', 'us', '',
                  f"{len(rc)} record(s) were exact copies of another record and were removed",
                  'None (R-11)', rows=detail(rc, years=_record_years(rc).to_numpy()), records=len(rc),
                  parts=rc['part_number'].nunique())

    causes = pd.DataFrame(causes)
    if not causes.empty:
        causes['_s'] = causes['Severity'].map(SEVERITY_RANK)
        causes = (causes.sort_values(['_s', 'Trim rows not exported', 'Records'], ascending=[True, False, False])
                        .drop(columns='_s').reset_index(drop=True))
        causes.insert(0, 'Priority', range(1, len(causes) + 1))
        for col in ('Decision', 'Reviewed by', 'Notes'):
            causes[col] = ''
    affected = pd.DataFrame(affected)
    return causes, affected


def _hints(all_records, parts):
    """Known labour hours of each part anywhere in the whole file: '0.3 h: EV6 (2022-2024)'."""
    if all_records is None:
        return {}
    k = all_records[all_records['part_number'].isin(parts) & all_records['Labour_hours'].notna()]
    out = {}
    for pn, g in k.groupby('part_number'):
        bits = []
        for (model, hours), h in g.groupby(['model', 'Labour_hours']):
            ys = pd.concat([h['model_year_from'], h['model_year_to']])
            bits.append(f'{hours:g} h: {model} ({_years(range(int(ys.min()), int(ys.max()) + 1))})')
        out[pn] = '; '.join(bits[:4]) + ('; …' if len(bits) > 4 else '')
    return out


def build_data_requests(causes, affected, not_attached, all_records=None, config_dir='config'):
    """One table per Kia section: {sheet name: (title, instructions, DataFrame, fill-in columns, drop-downs)}.
    Built from the causes Kia acts on, so a request id is the cause id in the Review sheet."""
    vehicle, _ = _vehicle_reader(config_dir)
    kia = causes[causes['Who acts'] == 'Kia'] if not causes.empty else causes
    det = affected.merge(kia[['Cause ID', 'Category']], on='Cause ID') if not affected.empty else affected
    sections = {}

    def by_cat(cat):
        return det[det['Category'] == cat] if not det.empty else det

    # Missing labour hours: one request per part, plus the per-trim detail
    na = not_attached.copy()
    na['first_reason'] = na['not_attached_reason'].str.split('; ').str[0]
    lab = na[na['first_reason'].str.startswith('missing labour')]
    lab_ids = dict(zip(kia.loc[kia['Category'] == 'Missing labour hours', 'Cause'].str.split(' ').str[0],
                       kia.loc[kia['Category'] == 'Missing labour hours', 'Cause ID']))
    hints = _hints(all_records, lab['part_number'].unique())
    rows = []
    for pn, g in lab.groupby('part_number'):
        g = g.assign(kia_model=_kia_model(g))
        fits = ' | '.join(f"{m}: {', '.join(sorted(t['Trim'].astype(str).unique()))}"
                          for m, t in g.groupby('kia_model'))
        rows.append({'Request ID': lab_ids.get(pn, ''), 'Part number': pn, 'Description (EN)': g['description_en'].iloc[0],
                     'Fits (model: trims)': fits, 'Years': _years(g['Year']),
                     'Excel rows': ', '.join(map(str, sorted(g['source_row'].unique() + 2))),
                     'Known labour hours elsewhere in the file': hints.get(pn, ''),
                     'Same hours on every model and trim? (Yes/No)': '', 'Labour hours': '', 'Kia comments': ''})
    sections['Kia - Missing Labour Hours'] = (
        'Missing labour hours: one request per part',
        'Fill in the labour hours. If they are the same on every model and trim, answer Yes and give one value. '
        "If they differ, answer No and fill in the sheet 'Kia - Labour Hours by Trim'.",
        pd.DataFrame(rows), ['Same hours on every model and trim? (Yes/No)', 'Labour hours', 'Kia comments'],
        {'Same hours on every model and trim? (Yes/No)': ['Yes', 'No']})
    lab = lab.assign(kia_model=_kia_model(lab))
    trim_rows = (lab.groupby(['part_number', 'kia_model', 'Trim'])
                    .agg(desc=('description_en', 'first'), years=('Year', _years),
                         excel=('source_row', lambda s: ', '.join(map(str, sorted(s.unique() + 2)))))
                    .reset_index())
    sections['Kia - Labour Hours by Trim'] = (
        'Missing labour hours, by model and trim',
        'Use only when the hours differ by model or trim (answer No on the previous sheet).',
        pd.DataFrame({'Request ID': trim_rows['part_number'].map(lab_ids).fillna(''),
                      'Part number': trim_rows['part_number'], 'Description (EN)': trim_rows['desc'],
                      'Model (as in Kia file)': trim_rows['kia_model'], 'Trim': trim_rows['Trim'].astype(str),
                      'Years': trim_rows['years'], 'Excel rows': trim_rows['excel'], 'Labour hours': ''}),
        ['Labour hours'], {})

    def simple(cat, sheet, title, note, cols_from, fill, drop=None):
        d = by_cat(cat)
        if d.empty:
            sections[sheet] = (title, note, pd.DataFrame(), fill, drop or {})
            return
        t = d.rename(columns={'Cause ID': 'Request ID'})[['Request ID', *cols_from]].copy()
        for f in fill:
            t[f] = ''
        sections[sheet] = (title, note, t.drop_duplicates().reset_index(drop=True), fill, drop or {})

    simple('Missing French description', 'Kia - Missing French Desc.', 'Missing French description',
           'Give the French description of each part.',
           ['Part number', 'Description (EN)', 'Model (as in Kia file)', 'Year', 'Excel row'], ['Description (FR)'])
    # one line per record, not per year / trim
    for cat in ('Missing French description',):
        s = sections['Kia - Missing French Desc.']
        if not s[2].empty:
            t = s[2].groupby(['Request ID', 'Part number', 'Description (EN)'], as_index=False).agg(
                **{'Models (as in Kia file)': ('Model (as in Kia file)', lambda m: ', '.join(sorted(set(m)))),
                   'Years': ('Year', _years), 'Excel rows': ('Excel row', lambda r: ', '.join(map(str, sorted(set(r)))))})
            t['Description (FR)'] = ''
            sections['Kia - Missing French Desc.'] = (s[0], s[1], t, s[3], s[4])

    def per_record(cat, sheet, title, note, fill, drop=None, keep_trim=False):
        d = by_cat(cat)
        if d.empty:
            sections[sheet] = (title, note, pd.DataFrame(), fill, drop or {})
            return
        agg = {'Part number': ('Part number', 'first'), 'Description (EN)': ('Description (EN)', 'first'),
               'Model (as in Kia file)': ('Model (as in Kia file)', 'first'), 'Years': ('Year', _years)}
        if keep_trim:
            agg['Trims listed'] = ('Trim', lambda t: ', '.join(dict.fromkeys(t.dropna().astype(str))))
        agg['Detail'] = ('Detail', 'first')
        t = d.groupby(['Cause ID', 'Excel row'], as_index=False).agg(**agg).rename(columns={'Cause ID': 'Request ID'})
        if not t['Detail'].astype(str).str.strip().ne('').any():
            t = t.drop(columns='Detail')
        for f in fill:
            t[f] = ''
        sections[sheet] = (title, note, t, fill, drop or {})

    per_record('Record without trims', 'Kia - Records Without Trims', 'Records without trims',
               'These records list no trim, so they fit no vehicle. Give the trims each part fits.',
               ['Applicable trims'])
    per_record('Placeholder part number', 'Kia - Placeholder Part Numbers', 'Placeholder part numbers (TBD)',
               'These records have no real part number and are excluded. Give the part number.',
               ['Part number to use'], keep_trim=True)
    per_record('Repeated trim in a record', 'Kia - Repeated Trims', 'A trim listed twice in one record',
               'Each record lists the same trim twice. Is another trim missing?', ['Missing trim (if any)'])
    per_record('Year range entered backwards', 'Kia - Reversed Year Ranges', 'Year ranges entered backwards',
               'The From year is after the To year. We read them the other way round; please confirm and fix '
               'the source.', ['Confirmed? (Yes/No)'], {'Confirmed? (Yes/No)': ['Yes', 'No']})

    # Vehicles not sold: one request per cause, with the parts list on its own sheet
    ns = kia[kia['Category'] == 'Vehicle not sold'] if not kia.empty else kia
    answers = ['Not sold: remove from these records', 'It is another trim (say which)', 'It is sold: catalogue is missing it', 'Other']
    sections['Kia - Vehicles Not Sold'] = (
        'Vehicles in the accessory file that are not in the vehicle catalogue',
        "Each request groups the records that name this vehicle. The parts are listed on 'Kia - Not Sold, Parts List'.",
        pd.DataFrame({'Request ID': ns['Cause ID'], 'Vehicle and problem': ns['Cause'],
                      'Records': ns['Records'], 'Parts': ns['Parts'], 'Answer': '', 'Details (e.g. the right trim)': ''}),
        ['Answer', 'Details (e.g. the right trim)'], {'Answer': answers})
    d = by_cat('Vehicle not sold')
    sections['Kia - Not Sold, Parts List'] = (
        'Records naming a vehicle that is not sold (detail of the previous sheet)', '',
        d.rename(columns={'Cause ID': 'Request ID'}).drop(columns=['Category', 'Detail'], errors='ignore')
         .reset_index(drop=True) if not d.empty else pd.DataFrame(), [], {})

    d = by_cat('Trim with no accessories')
    sections['Kia - Trims Without Accessories'] = (
        'Trims in the vehicle catalogue that no accessory lists',
        'Which accessories fit these trims? Give the part numbers (or "none").',
        pd.DataFrame({'Request ID': d['Cause ID'], 'Vehicle': d['Model (as in Kia file)'], 'Year': d['Year'],
                      'Trim': d['Trim'], 'Catalogue line and model numbers': d['Detail'],
                      'Accessories that fit (part numbers)': ''}) if not d.empty else pd.DataFrame(),
        ['Accessories that fit (part numbers)'], {})

    d = by_cat('Conflicting values')
    sections['Kia - Conflicting Values'] = (
        'Same part and vehicle with different values',
        'Two records give the same part, vehicle, year and trim with different values. Which is right?',
        d.rename(columns={'Cause ID': 'Request ID', 'Detail': 'Values'}).drop(columns='Category')
         .assign(**{'Correct values': ''}).reset_index(drop=True) if not d.empty else pd.DataFrame(),
        ['Correct values'], {})
    return sections


def build_coverage(view, catalogue_window, config_dir='config'):
    """Vehicle x variant x year: number of parts on each catalogue trim. 0 = the trim exists but gets no parts;
    '—' = the trim isn't in the catalogue that year. Only the years that have accessories."""
    years = sorted(set(view['Year']))
    cat = add_vehicle_and_variant(catalogue_window[catalogue_window['ModelYear'].isin(years)])
    cat = cat[['vehicle', 'Variant', 'ModelYear']].drop_duplicates()
    parts = view.groupby(['vehicle', 'Variant', 'Year'])['part_number'].nunique()
    grid = cat.assign(parts=[int(parts.get((v, t, y), 0)) for v, t, y in cat.itertuples(index=False)])
    grid = grid.pivot_table(index=['vehicle', 'Variant'], columns='ModelYear', values='parts', aggfunc='max')
    grid = grid.astype('object').where(grid.notna(), '—')
    grid.columns = [str(c) for c in grid.columns]
    return grid.reset_index().rename(columns={'vehicle': 'Vehicle'})


def _first_reason(not_attached):
    """The blocking reason of each row, without its details: 'trim not in catalogue', 'missing labour hours (R-04)'."""
    return (not_attached['not_attached_reason'].str.split('; ').str[0]
            .str.replace(r' \(catalogue has.*', '', regex=True).str.replace(r' for \d{4}$', '', regex=True))


def build_summary(view, not_attached, vehicle_parts, causes, coverage, qa_report, records_read,
                  copies_removed=0, year_rows=None, config_dir='config'):
    """Row flow (adds up) and health by vehicle."""
    vehicle, _ = _vehicle_reader(config_dir)
    first = _first_reason(not_attached)
    flow = [('Records read from the accessory file', records_read, ''),
            ('Identical copies removed (R-11)', -copies_removed, 'Review - Issues by Cause'),
            ('Records kept', records_read - copies_removed, '')]
    if year_rows is not None:
        flow.append(('Year rows in the window (one row per record and year)', year_rows, ''))
    flow.append(('Trim rows (one row per record, year and trim)', len(vehicle_parts), ''))
    sheet_for = {'placeholder part number': 'Kia - Placeholder Part Numbers',
                 'no trim': 'Kia - Records Without Trims', 'year not in catalogue': 'Kia - Vehicles Not Sold',
                 'trim not in catalogue for': 'Kia - Vehicles Not Sold',
                 'missing labour hours': 'Kia - Missing Labour Hours',
                 'missing French description': 'Kia - Missing French Desc.'}
    for reason, n in first.value_counts().items():
        where = next((s for k, s in sheet_for.items() if reason.startswith(k)), 'Review - Affected Rows')
        flow.append((f'Not exported: {reason}', -int(n), where))
    attached = len(vehicle_parts) - len(not_attached)
    flow.append(('Trim rows exported', attached, ''))
    flow.append(('Data rows written (trim rows x model numbers)', len(view), 'Data - …'))
    flow = pd.DataFrame(flow, columns=['Step', 'Rows', 'See sheet'])

    vp = vehicle_parts.assign(vehicle=vehicle_parts['model'].map(vehicle))
    na = not_attached.assign(vehicle=not_attached['model'].map(vehicle))
    zero = coverage.melt(id_vars=['Vehicle', 'Variant'], var_name='Year', value_name='parts')
    zero = zero[zero['parts'].eq(0)].groupby('Vehicle').size()
    health = []
    for veh in sorted(set(vp['vehicle'])):
        v = view[view['vehicle'] == veh]
        c = causes[causes['Vehicle'].astype(str).str.split(', ').map(lambda vs: veh in vs)] if not causes.empty else causes
        lost = int((na['vehicle'] == veh).sum())
        if not c.empty and (c['Severity'] == 'error').any():
            status = 'Action needed'
        elif lost or int(zero.get(veh, 0)) or (not c.empty and (c['Severity'] == 'warning').any()):
            status = 'Check'
        else:
            status = 'OK'
        reasons = first[na['vehicle'] == veh].value_counts()
        top = '; '.join(f'{r}: {n} rows' for r, n in reasons.head(2).items())
        if not top and zero.get(veh, 0):
            top = f'{int(zero[veh])} catalogue trim(s) with no parts'
        health.append({'Vehicle': veh, 'Status': status, 'Years': _years(vp.loc[vp['vehicle'] == veh, 'Year']),
                       'Parts exported': v['part_number'].nunique(), 'Model numbers': v['ModelNumber'].nunique(),
                       'Data rows': len(v), 'Trim rows not exported': lost,
                       'Catalogue trims with no parts': int(zero.get(veh, 0)),
                       'Causes': len(c), 'Main issue': top,
                       'Data sheet': f'Data - {veh}'})
    health = pd.DataFrame(health)
    return flow, health
