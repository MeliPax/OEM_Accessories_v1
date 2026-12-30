"""Export (plan 002, R-30): write the data and report sheets to one Excel file.

Moved from data_analysis.ipynb on 2026-12-30; the code is unchanged, except an unused variable (counts) removed."""

from datetime import datetime
from pathlib import Path
import re

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo
import pandas as pd

from .export_tables import add_vehicle_and_variant, build_causes, build_coverage, build_data_requests, build_data_sheets, build_summary


# Export (plan 002): write the data sheets and the report sheets to ONE Excel file.

FILL_IN = PatternFill('solid', fgColor='FFF2CC')        # columns for the reader to fill in


FILL_HEAD = PatternFill('solid', fgColor='FFD966')


STATUS_FILL = {'OK': 'C6EFCE', 'PASS': 'C6EFCE', 'Check': 'FFEB9C', 'WARN': 'FFEB9C', 'warning': 'FFEB9C',
               'Action needed': 'FFC7CE', 'FAIL': 'FFC7CE', 'error': 'FFC7CE', 'INFO': 'DDEBF7', 'info': 'DDEBF7'}


ZERO_FILL = PatternFill('solid', fgColor='F8CBAD')


TEXT_COLUMNS = {'Part', 'Part number', 'Model', 'ModelNumber'}     # written as Excel text (leading zeros kept)


SHEET_FORBIDDEN = re.compile(r'[\[\]:*?/\\]')


def _cell_value(v):
    if v is None or (not isinstance(v, (list, tuple, dict, str)) and pd.isna(v)):
        return None
    if hasattr(v, 'item'):
        return v.item()                                   # numpy scalar -> python
    return v


def _write_table(ws, df, row, table_name, fill_cols=(), dropdowns=None, links=None, status_cols=(),
                 zero_cols=(), wrap_cols=()):
    """Write df as an Excel table starting at `row` (header there). Returns the next free row."""
    cols = [str(c) for c in df.columns]
    for j, c in enumerate(cols, 1):
        cell = ws.cell(row=row, column=j, value=c)
        cell.font = Font(bold=True)
        if c in fill_cols:
            cell.fill = FILL_HEAD
    for i, rec in enumerate(df.itertuples(index=False), row + 1):
        for j, (c, v) in enumerate(zip(cols, rec), 1):
            v = _cell_value(v)
            if c in TEXT_COLUMNS and v is not None:
                v = str(v)
            cell = ws.cell(row=i, column=j, value=v)
            if c in TEXT_COLUMNS:
                cell.number_format = '@'
            if c in fill_cols:
                cell.fill = FILL_IN
            if c in status_cols and v in STATUS_FILL:
                cell.fill = PatternFill('solid', fgColor=STATUS_FILL[v])
            if c in zero_cols and v == 0:
                cell.fill = ZERO_FILL
            if c in wrap_cols:
                cell.alignment = Alignment(wrap_text=True, vertical='top')
            if links and c in links and v:
                target = links[c](v)
                if target:
                    cell.hyperlink = f"#'{target}'!A1"
                    cell.style = 'Hyperlink'
    last = row + max(len(df), 1)
    if len(df):
        ref = f'A{row}:{get_column_letter(len(cols))}{last}'
        t = Table(displayName=table_name, ref=ref)
        t.tableStyleInfo = TableStyleInfo(name='TableStyleLight9', showRowStripes=True)
        ws.add_table(t)
        for c, choices in (dropdowns or {}).items():
            if c in cols:
                letter = get_column_letter(cols.index(c) + 1)
                dv = DataValidation(type='list', formula1='"' + ','.join(choices) + '"', allow_blank=True)
                ws.add_data_validation(dv)
                dv.add(f'{letter}{row + 1}:{letter}{last}')
    else:
        ws.cell(row=row + 1, column=1, value='(none)').font = Font(italic=True, color='808080')
    # widths: header or the longest value (95th percentile), 8-60 characters
    for j, c in enumerate(cols, 1):
        lens = df.iloc[:, j - 1].map(lambda v: 0 if _cell_value(v) is None else len(str(v))) if len(df) else None
        longest = int(lens.quantile(0.95)) if lens is not None and lens.notna().any() else 0
        width = max(len(c), longest) + 2
        cur = ws.column_dimensions[get_column_letter(j)].width or 0
        ws.column_dimensions[get_column_letter(j)].width = max(cur, min(max(width, 8), 60))
    return last + 2


def write_report_workbook(path, layout):
    """layout: list of sheets, in order. Each sheet: {'name', 'blocks': [{'title', 'note', 'df', options…}],
    'freeze': bool}. One Excel table per block. Returns {sheet: data rows}."""
    wb = Workbook()
    wb.remove(wb.active)
    used, counts, n_table = set(), {}, 0
    for sheet in layout:
        name = SHEET_FORBIDDEN.sub(' ', sheet['name'])
        assert len(name) <= 31, f'sheet name over 31 characters: {name}'
        assert name.lower() not in used, f'sheet name used twice: {name}'
        used.add(name.lower())
        ws = wb.create_sheet(name)
        row, rows = 1, 0
        for b in sheet['blocks']:
            if b.get('title'):
                ws.cell(row=row, column=1, value=b['title']).font = Font(bold=True, size=13)
                row += 1
            if b.get('note'):
                ws.cell(row=row, column=1, value=b['note']).font = Font(italic=True, color='595959')
                row += 1
            row += 1 if (b.get('title') or b.get('note')) else 0
            if sheet.get('freeze') and len(sheet['blocks']) == 1:
                ws.freeze_panes = ws.cell(row=row + 1, column=1)
            n_table += 1
            row = _write_table(ws, b['df'], row, f"T{n_table}_{re.sub(r'[^A-Za-z0-9]', '', name)[:20]}",
                               fill_cols=b.get('fill_cols', ()), dropdowns=b.get('dropdowns'),
                               links=b.get('links'), status_cols=b.get('status_cols', ()),
                               zero_cols=b.get('zero_cols', ()), wrap_cols=b.get('wrap_cols', ()))
            rows += len(b['df'])
        counts[name] = rows
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return counts


def export_accessories_report(view, not_attached, qa_report, audit, vehicle_parts, catalogue_window,
                              records_read, all_records=None, removed_copies=None, year_rows=None,
                              source_file='', catalogue_file='', min_year=None, max_year=None,
                              output_dir='output', run_id=None, config_dir='config'):
    """Build every sheet and write ONE workbook: summary and report sheets first, then the Kia request sheets,
    then one data sheet per vehicle. Returns (path, sheets) where sheets = {sheet name: DataFrame written}."""
    run_id = run_id or f"kia_accessories_{datetime.now():%Y%m%d_%H%M%S}"
    view = add_vehicle_and_variant(view, config_dir=config_dir)
    data = build_data_sheets(view)
    causes, affected = build_causes(vehicle_parts, not_attached, view, audit, catalogue_window,
                                    all_records=all_records, removed_copies=removed_copies, config_dir=config_dir)
    requests = build_data_requests(causes, affected, not_attached, all_records=all_records, config_dir=config_dir)
    coverage = build_coverage(view, catalogue_window, config_dir=config_dir)
    flow, health = build_summary(view, not_attached, vehicle_parts, causes, coverage, qa_report, records_read,
                                 copies_removed=0 if removed_copies is None else len(removed_copies),
                                 year_rows=year_rows, config_dir=config_dir)

    # --- export checks (added to the QA sheet)
    checks = []
    def check(name, ok, result, detail=''):
        checks.append({'check': name, 'result': result, 'status': 'PASS' if ok else 'FAIL', 'detail': detail})
    data_rows = sum(len(d) for d in data.values())
    check('Data sheets hold every exported row', data_rows == len(view), f'{data_rows} = {len(view)}')
    lost_counted = int(causes['Trim rows not exported'].sum()) if not causes.empty else 0
    check('Every row not exported is counted under exactly one cause', lost_counted == len(not_attached),
          f'{lost_counted} = {len(not_attached)}')
    flow_end = int(flow.loc[flow['Step'] == 'Trim rows exported', 'Rows'].iloc[0])
    flow_sum = len(vehicle_parts) + int(flow.loc[flow['Step'].str.startswith('Not exported'), 'Rows'].sum())
    check('Row flow adds up (trim rows - not exported = exported)', flow_sum == flow_end, f'{flow_sum} = {flow_end}')
    ids = set(causes['Cause ID']) if not causes.empty else set()
    req_ids = {i for _, _, df, _, _ in requests.values() if len(df) and 'Request ID' in df for i in df['Request ID'] if i}
    check('Every Kia request id is a cause in the Review sheet', req_ids <= ids, f'{len(req_ids)} request ids')
    gaps = causes[causes['Category'] == 'Trim with no accessories'] if not causes.empty else causes
    zeros = int(coverage.drop(columns=['Vehicle', 'Variant']).eq(0).sum().sum())
    check('Coverage zeros = trims with no accessories (Kia request)', zeros == len(gaps), f'{zeros} = {len(gaps)}')
    long = [v for v in data if len(f'Data - {v}') > 31]
    check('Every vehicle fits a sheet name (31 characters)', not long, ', '.join(long) or 'all fit')
    qa_all = pd.concat([qa_report.assign(source='attach (R-29)'),
                        pd.DataFrame(checks).assign(source='export (plan 002)')], ignore_index=True)
    qa_all = qa_all.assign(_o=qa_all['status'].map({'FAIL': 0, 'WARN': 1, 'PASS': 2, 'INFO': 3})) \
                   .sort_values('_o', kind='stable').drop(columns='_o').reset_index(drop=True)

    # --- layout: summary, QA, coverage, review, Kia requests, data
    req_layout, overview = [], []
    for sheet, (title, note, df, fill, drop) in requests.items():
        overview.append({'Sheet': sheet, 'What we need': title, 'Requests / rows': len(df)})
        if len(df):
            req_layout.append({'name': sheet, 'freeze': True, 'blocks': [
                {'title': title, 'note': note, 'df': df, 'fill_cols': fill, 'dropdowns': drop,
                 'wrap_cols': ('Fits (model: trims)', 'Vehicle and problem', 'Known labour hours elsewhere in the file')}]})
    overview = pd.DataFrame(overview)
    sheet_names = (['Run Summary', 'QA Checks', 'Parts Coverage by Trim', 'Review - Issues by Cause',
                    'Review - Affected Rows', 'Kia Requests - Overview'] + [s['name'] for s in req_layout]
                   + [f'Data - {v}' for v in data])
    guide_text = {'Run Summary': 'This page: the run, the row flow and the health of each vehicle',
                  'QA Checks': 'Every check of the run, failures first',
                  'Parts Coverage by Trim': 'Parts per vehicle, trim and year; 0 = trim with no parts, — = not sold',
                  'Review - Issues by Cause': 'One line per cause, by priority; record decisions here',
                  'Review - Affected Rows': 'Every record or row behind each cause (filter on Cause ID)',
                  'Kia Requests - Overview': 'The requests for Kia, one sheet per section'}
    guide = pd.DataFrame({'Sheet': sheet_names,
                          'What it holds': [guide_text.get(s, 'Request to Kia' if s.startswith('Kia') else
                                                           'Data: accessories with model numbers, all years')
                                            for s in sheet_names]})
    run = pd.DataFrame({'Item': ['Run id', 'Created', 'Accessory file', 'Vehicle catalogue', 'Model years',
                                 'Overall QA'],
                        'Value': [run_id, f'{datetime.now():%Y-%m-%d %H:%M}', source_file, catalogue_file,
                                  f"{min_year}" + (f"-{max_year}" if max_year else ' and later'),
                                  'FAIL' if (qa_all['status'] == 'FAIL').any() else
                                  ('WARN' if (qa_all['status'] == 'WARN').any() else 'PASS')]})
    link = lambda v: v if v in sheet_names else None
    layout = [
        {'name': 'Run Summary', 'blocks': [
            {'title': 'Kia accessories: run summary', 'df': run, 'status_cols': ('Value',)},
            {'title': 'Sheets in this file', 'df': guide, 'links': {'Sheet': link}},
            {'title': 'Where the rows went', 'note': 'Negative = rows that left at that step. The flow adds up '
                                                    '(see QA Checks).', 'df': flow, 'links': {'See sheet': link}},
            {'title': 'Health by vehicle', 'note': 'Action needed = data missing (labour, French, trims); '
                                                  'Check = rows not exported for other reasons, or trims with no parts.',
             'df': health, 'status_cols': ('Status',), 'links': {'Data sheet': link}, 'wrap_cols': ('Main issue',)}]},
        {'name': 'QA Checks', 'freeze': True, 'blocks': [
            {'title': 'QA checks', 'df': qa_all, 'status_cols': ('status',), 'wrap_cols': ('detail',)}]},
        {'name': 'Parts Coverage by Trim', 'freeze': True, 'blocks': [
            {'title': 'Parts per vehicle, trim and year', 'note': '0 (orange) = the trim exists but no accessory '
             'lists it; — = the trim is not in the catalogue that year.', 'df': coverage,
             'zero_cols': tuple(c for c in coverage.columns if c not in ('Vehicle', 'Variant'))}]},
        {'name': 'Review - Issues by Cause', 'freeze': True, 'blocks': [
            {'title': 'Issues by cause', 'note': 'Sorted by severity, then rows not exported. Fill in Decision, '
             "Reviewed by and Notes. 'Who acts: Kia' causes are also on the Kia request sheets.", 'df': causes,
             'status_cols': ('Severity',), 'fill_cols': ('Decision', 'Reviewed by', 'Notes'),
             'dropdowns': {'Decision': ['Accept', 'Ask Kia', 'Correct', 'Ignore']},
             'links': {'Kia request sheet': link}, 'wrap_cols': ('Cause',)}]},
        {'name': 'Review - Affected Rows', 'freeze': True, 'blocks': [
            {'title': 'Records and rows behind each cause', 'note': 'Excel row = the row in the Kia file.',
             'df': affected}]},
        {'name': 'Kia Requests - Overview', 'blocks': [
            {'title': 'Requests for Kia', 'note': 'Each sheet lists what we need; fill in the shaded columns. '
             'Request ID = Cause ID in the Review sheet. Sections with 0 rows have no sheet.', 'df': overview,
             'links': {'Sheet': link}}]},
        *req_layout,
        *[{'name': f'Data - {v}', 'freeze': True, 'blocks': [{'df': d}]} for v, d in data.items()],
    ]
    path = Path(output_dir) / f'{run_id}.xlsx'
    write_report_workbook(path, layout)
    sheets = {s['name']: (s['blocks'][0]['df'] if len(s['blocks']) == 1 else [b['df'] for b in s['blocks']])
              for s in layout}

    print(f"Written: {path.as_posix()}")
    print(f"  {len(data)} data sheets, {data_rows} data rows; {len(causes)} causes; "
          f"{sum(len(r[2]) > 0 for r in requests.values())} Kia request sheets")
    print(f"  QA: {(qa_all['status'] == 'FAIL').sum()} fail, {(qa_all['status'] == 'WARN').sum()} warn")
    return path, sheets
