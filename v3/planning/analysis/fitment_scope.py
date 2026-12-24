"""How specific is fitment? For each part and model-year in the latest v2 outputs: does it cover
every vehicle, whole trims, or only some vehicles of a trim? Usage: python fitment_scope.py <repo root>"""
import pandas as pd, glob, os, sys
root = sys.argv[1]
def latest(o):
    fs = sorted(glob.glob(f'{root}/accy_v2/output/ready_to_upload/{o}/*.xlsx'), key=os.path.getmtime)
    return fs[-1]
src = {
 'hyundai': (latest('hyundai'), ['Model','Package'], 'Trim'),
 'genesis': (latest('genesis'), ['Model','Package'], 'Trim'),
 'mitsubishi': (latest('mitsubishi'), ['Model','Style'], 'Trim'),
 'mazda': (latest('mazda'), ['Model','Package'], 'Model'),     # trim-like = 6-char model code
 'honda': (f'{root}/ready_to_upload/2026/Honda/Honda_Accessories-Upload_file-2026-11-03_13-34-45.xlsx', ['Model'], 'Model_name'),
}
out = []; WT=[]
for oem, (f, vkey, trim) in src.items():
    x = pd.ExcelFile(f)
    sheets = [s for s in x.sheet_names if not s.startswith('_') and not s.endswith('_FR') and s != 'REPORT']
    d = pd.concat([x.parse(s, dtype=str).assign(sheet=s) for s in sheets])
    d = d[d.Part.notna()]
    d['veh'] = d[vkey].fillna('').agg('|'.join, axis=1)
    c = {'model_wide':0,'whole_trims':0,'within_trim':0}
    vpt = []; samples = []
    for (sh, yr), g in d.groupby(['sheet','Year']):
        allv = set(g.veh); trims = g.groupby(trim).veh.agg(set)
        vpt += [len(v) for v in trims]
        for p, gp in g.groupby('Part'):
            v = set(gp.veh)
            if v == allv: c['model_wide'] += 1
            elif all(t <= v or not (t & v) for t in trims): c['whole_trims'] += 1
            else:
                c['within_trim'] += 1
                WT.append((oem, gp.Description.iloc[0]))
                if len(samples) < 2:
                    part_trim = [(t, len(trims[t] & v), len(trims[t])) for t in trims.index if trims[t] & v and not trims[t] <= v]
                    samples.append(f'{sh} {yr} {p}: ' + ', '.join(f'{t} {a}/{b}' for t, a, b in part_trim[:2]))
    n = sum(c.values())
    out.append(dict(oem=oem, part_model_years=n, **{k: f'{round(100*v/n)}%' for k, v in c.items()},
                    vehicles_per_trim=round(sum(vpt)/len(vpt),1), sample='; '.join(samples)))
pd.set_option('display.max_colwidth', 120); pd.set_option('display.width', 250)
print(pd.DataFrame(out).to_string(index=False))
import re
w = pd.DataFrame(WT, columns=['oem','desc'])
def kind(s):
    s = str(s).lower()
    if re.search(r'paint|touch-up|touch up|pen|colour|color|\(\w{2,3}\)$', s): return 'paint / colour'
    if re.search(r'awd|fwd|2wd|4wd|hybrid|hev|phev|ev\b|turbo|long range|standard range', s): return 'powertrain / drivetrain'
    if re.search(r'wheel|tire|tyre|rim|lug|tpms', s): return 'wheels / tires'
    return 'other'
w['kind'] = w.desc.map(kind)
print(w.groupby(['oem','kind']).size().unstack(fill_value=0))
print(w[w.kind=='other'].groupby('oem').desc.apply(lambda s: list(s.unique()[:6])).to_string())
