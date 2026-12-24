"""Tests for corrections.py (KIA_DATA_RULES.md R-22). Run from source_code/KIA:  python -m pytest tests -q"""

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

KIA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KIA))

from corrections import CORRECTIONS, apply_corrections, select_rows  # noqa: E402

META = {'reason': 'test', 'verified_by': 'tester', 'verified_on': '2026-12-24'}
C001 = CORRECTIONS['C-001']
X001 = CORRECTIONS['X-001']


@pytest.fixture
def df():
    return pd.DataFrame({
        'part_number':    ['DOH14AP100', 'DOF14AC200RBQ', 'DOH14AP100', 'DOH14AP000', 'TBD', 'tbd ', 'TBD-123', np.nan],
        'description_en': ['COMPLETE ASSY-CARPET MATS (7P)', 'COMPLETE ASSY-CARPET MATS (6P)', 'CARPET MATS (7P)',
                           'CARPET MATS (6P)', 'CROSS BARS', 'WINDOW VISOR', 'MUD FLAPS', np.nan],
        'description_fr': ['TAPIS DE PLANCHER (6P)', 'TAPIS DE PLANCHER (7P)', 'TAPIS DE PLANCHER (7P)',
                           'TAPIS DE PLANCHER (6P)', 'BARRES', 'DEFLECTEUR', 'BAVETTES', np.nan],
        'MSRP':           [279.81, 279.81, 279.81, 279.81, 969.80, 238.49, 50.0, 1.0],
    }, index=[2145, 2146, 2148, 2147, 2272, 2287, 2300, 2400])


def run(df, corrections):
    return apply_corrections(df, corrections)


# ---------------------------------------------------------------- replace_text (C-001)

def test_c001_fixes_only_the_7p_part(df):
    out, excluded, log, report = run(df, {'C-001': C001})
    assert out.loc[2145, 'description_fr'] == 'TAPIS DE PLANCHER (7P)'
    # the real 6P parts and the mirror record are untouched
    assert out.loc[2147, 'description_fr'] == 'TAPIS DE PLANCHER (6P)'
    assert out.loc[2146, 'description_fr'] == 'TAPIS DE PLANCHER (7P)'
    assert log[['correction_id', 'source_row', 'column', 'old_value', 'new_value']].values.tolist() == [
        ['C-001', 2145, 'description_fr', 'TAPIS DE PLANCHER (6P)', 'TAPIS DE PLANCHER (7P)']]
    assert report.loc[0, ['status', 'matched', 'changed']].tolist() == ['applied', 1, 1]


def test_input_unchanged_and_no_column_added(df):
    before = df.copy()
    out, *_ = run(df, CORRECTIONS)
    pd.testing.assert_frame_equal(df, before)
    assert list(out.columns) == list(df.columns)
    assert out.index.isin(df.index).all()


def test_rerun_on_fixed_data_does_nothing(df):
    once, *_ = run(df, {'C-001': C001})
    twice, _, log, report = run(once, {'C-001': C001})
    pd.testing.assert_frame_equal(once, twice)
    assert log.empty
    assert report.loc[0, 'status'] == 'no_match'


def test_guard_on_other_column(df):
    df.loc[2145, 'description_en'] = 'COMPLETE ASSY-CARPET MATS (6P)'   # English no longer says 7P
    out, _, log, report = run(df, {'C-001': C001})
    assert out.loc[2145, 'description_fr'] == 'TAPIS DE PLANCHER (6P)'
    assert report.loc[0, 'status'] == 'no_match' and log.empty


def test_count_mismatch_changes_nothing(df):
    broad = {**C001, 'where': {'description_fr': {'contains': '(6P)'}}}   # matches 2145 and 2147
    out, _, log, report = run(df, {'C-009': broad})
    pd.testing.assert_frame_equal(out, df)
    assert log.empty
    assert report.loc[0, ['status', 'matched', 'changed']].tolist() == ['count_mismatch', 2, 0]


def test_whole_token_only():
    d = pd.DataFrame({'part_number': ['A1'], 'description_en': ['MATS (7P) 16P'], 'description_fr': ['X 16P (6P)']})
    out, *_ = run(d, {'C-001': {**C001, 'where': {'part_number': 'A1'}}})
    assert out.loc[0, 'description_fr'] == 'X 16P (7P)'


def test_find_ignores_case():
    d = pd.DataFrame({'part_number': ['A1'], 'description_en': ['(7P)'], 'description_fr': ['tapis (6p)']})
    out, *_ = run(d, {'C-001': {**C001, 'where': {'part_number': 'A1'}}})
    assert out.loc[0, 'description_fr'] == 'tapis (7P)'


# ---------------------------------------------------------------- set_value

def test_set_value(df):
    entry = {'action': 'set_value', 'column': 'MSRP', 'where': {'part_number': 'DOH14AP000'},
             'value': 300.0, 'expect': 1, **META}
    out, _, log, _ = run(df, {'C-010': entry})
    assert out.loc[2147, 'MSRP'] == 300.0
    assert out['MSRP'].dtype == df['MSRP'].dtype
    assert log.loc[0, ['old_value', 'new_value']].tolist() == [279.81, 300.0]


def test_set_value_wrong_type_is_refused(df):
    entry = {'action': 'set_value', 'column': 'MSRP', 'where': {'part_number': 'DOH14AP000'},
             'value': 'three hundred', 'expect': 1, **META}
    with pytest.raises(ValueError, match="doesn't fit column 'MSRP'"):
        run(df, {'C-012': entry})


# ---------------------------------------------------------------- exclude (X-001)

def test_x001_excludes_placeholders_only(df):
    out, excluded, log, report = run(df, {'X-001': X001})
    assert sorted(excluded.index) == [2272, 2287]          # 'TBD' and 'tbd ' (case and spaces ignored)
    assert 2300 in out.index                                # 'TBD-123' is not a placeholder
    assert 2400 in out.index                                # a blank part number is not this rule's job
    assert (excluded['excluded_by'] == 'X-001').all()
    assert len(out) + len(excluded) == len(df)
    assert log['new_value'].eq('record excluded').all() and len(log) == 2
    assert report.loc[0, 'status'] == 'applied'


def test_exclude_with_nothing_to_exclude():
    d = pd.DataFrame({'part_number': ['A1']})
    out, excluded, log, report = run(d, {'X-001': X001})
    assert len(out) == 1 and excluded.empty and log.empty
    assert report.loc[0, 'status'] == 'no_match'


# ---------------------------------------------------------------- validation: bad entries change nothing

@pytest.mark.parametrize('bad, message', [
    ({'action': 'rename'}, "action 'rename'"),
    ({'column': 'description_xx'}, "column 'description_xx' is not in df"),
    ({'where': {'colour': 'red'}}, "where column 'colour'"),
    ({'where': {'part_number': {'like': 'DOH'}}}, 'equals / contains / matches / in'),
    ({'expect': 'one'}, 'expect must be'),
    ({'verified_by': ''}, "'verified_by' is missing"),
])
def test_invalid_entry_raises_before_any_change(df, bad, message):
    before = df.copy()
    with pytest.raises(ValueError, match=re.escape(message)):
        run(df, {'X-001': X001, 'C-BAD': {**C001, **bad}})
    pd.testing.assert_frame_equal(df, before)


# ---------------------------------------------------------------- downstream

def test_correction_lets_dedupe_remove_the_copy(df):
    # if the English were aligned too, rows 2145 and 2148 become identical and drop_duplicates removes one
    align_en = {'action': 'set_value', 'column': 'description_en', 'where': {'part_number': 'DOH14AP100'},
                'value': 'CARPET MATS (7P)', 'expect': 2, **META}
    out, *_ = run(df, {'C-001': C001, 'C-011': align_en})
    assert len(out[out['part_number'] == 'DOH14AP100'].drop_duplicates()) == 1


def test_select_rows_handles_blanks(df):
    mask = select_rows(df, {'part_number': {'in': ['doh14ap100']}, 'description_en': {'contains': '7p'}})
    assert mask.dtype == bool and sorted(df.index[mask]) == [2145, 2148]


# ---------------------------------------------------------------- the real April 2026 file

SOURCE = KIA / 'datasets' / 'KIA 202604 Accessories Application Chart.xlsx'


@pytest.mark.skipif(not SOURCE.exists(), reason='source file not present')
def test_real_file():
    raw = pd.read_excel(SOURCE, sheet_name='Accy List', dtype=str)
    raw.columns = [re.sub(r'\s+', ' ', c).strip() for c in raw.columns]
    df = raw.rename(columns={'Part Number': 'part_number', 'Accessory Description (EN)': 'description_en',
                             'Accessory Description (FR)': 'description_fr'})
    out, excluded, log, report = apply_corrections(df, CORRECTIONS)
    assert report.set_index('correction_id')['status'].to_dict() == {'C-001': 'applied', 'X-001': 'applied'}
    fixes = log[log['action'] != 'exclude']
    assert fixes[['source_row', 'old_value', 'new_value']].values.tolist() == [
        [2145, 'TAPIS DE PLANCHER (6P)', 'TAPIS DE PLANCHER (7P)']]
    assert sorted(excluded.index) == [2271, 2272, 2287, 2288, 2291]
    assert set(excluded['Model']) == {'K4 Hatchback'}
    assert len(out) == len(df) - 5
    assert not out['part_number'].str.strip().str.casefold().eq('tbd').any()
