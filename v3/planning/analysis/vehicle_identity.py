"""How unique is a model number, per make? Reads the v2 vehicle DB.
Usage: python v3/planning/analysis/vehicle_identity.py <repo root>"""
import sys
import pandas as pd

root = sys.argv[1]
df = pd.read_csv(f'{root}/accy_v2/model_lookup/db/db_vehicle_models.csv', dtype=str, encoding='utf-8-sig')
print('rows', len(df), '| exact duplicate rows', df.duplicated().sum())
df = df.drop_duplicates()

# The Chrome style ID sits in `Package` (Chrome-shaped rows) or `Style_ID` (older rows); 5-7 digits.
style = lambda s: s.where(s.fillna('').str.fullmatch(r'\d{5,7}'))
df['style'] = style(df.Package).fillna(style(df.Style_ID))

rows = []
for make, g in df.groupby('Manufacturer'):
    years = g.groupby('ModelNumber').ModelYear.nunique()
    styles = g[g['style'].notna()].groupby(['ModelYear', 'ModelNumber'])['style'].nunique()
    rows.append(dict(make=make, model_numbers=len(years),
                     reused_across_years_pct=round(100 * (years > 1).mean()),
                     year_keys_with_style=len(styles),
                     shared_by_styles_pct=round(100 * (styles > 1).mean()) if len(styles) else None))
print(pd.DataFrame(rows).to_string(index=False))
