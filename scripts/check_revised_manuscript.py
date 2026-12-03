"""Check the revised (six-table, two-figure) manuscript objects against reproduced outputs.

Run after reproduce_full_analysis.py and check_full_analysis.py. This script fits no
models and changes no result. It:
  * maps the 130 existing numerical checks (labelled with the November 28 numbering)
    to the revised numbering and requires all of them to pass;
  * compares revised Table 4 (30-row MAE table) with a freshly recomputed MAE CSV;
  * checks the Table 1 site selection/classification and the new Section 3.3 cohort;
  * confirms that the scripts behind Figures 1 and 2 ran and that their numeric inputs
    matched the archived tables;
  * optionally (--docx) compares the manuscript's embedded figure images with the
    regenerated PNGs. The manuscript is not redistributed, so this step is optional.
"""
from pathlib import Path
import argparse, csv, gzip, io, json, zipfile, hashlib, sys

ROOT = Path(__file__).resolve().parents[1]
RENUMBER = {'Table 1': 'Table 2', 'Table 2': 'Table 3', 'Table 3': 'Table 5', 'Table 4': 'Table 6'}
FIGURES = {
    'Figure 1': ('revision_v4/figures/Figure_1_common_horizon.png', 'revision_v4/results/common_horizon_metrics.csv'),
    'Figure 2': ('extension_v6/figures/Figure_S2_geographic_horizons.png', 'extension_v6/results/common_horizon_effects.csv'),
}
GEO = {'PLYM': 'Plymouth Centre', 'TRAN': 'Wirral Tranmere', 'DERR': 'Derry Rosemount', 'SOUT': 'Southampton Centre'}


def rows(path):
    with open(path, newline='') as f:
        return list(csv.DictReader(f))


def relabel(check):
    for old, new in RENUMBER.items():
        if check.startswith(old + ' '):
            return new + check[len(old):]
    return check


def figure_difference(docx_image, png):
    import numpy as np
    from PIL import Image
    a = Image.open(io.BytesIO(docx_image)).convert('L')
    b = Image.open(png).convert('L').resize(a.size, Image.LANCZOS)
    return float(np.abs(np.asarray(a, float) - np.asarray(b, float)).mean())


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--output', type=Path, required=True, help='directory written by reproduce_full_analysis.py')
    p.add_argument('--mae', type=Path, default=ROOT / 'results/ISRC_six_site_MAE_verified.csv',
                   help='MAE CSV to compare with Table 4 (e.g. a fresh verify_results.py --output file)')
    p.add_argument('--docx', type=Path, help='optional revised manuscript .docx for structure and figure checks')
    p.add_argument('--report', type=Path, help='optional JSON report path')
    a = p.parse_args()
    out, checks = a.output, []
    add = lambda obj, item, ok, detail='': checks.append(dict(object=obj, check=item, status='PASS' if ok else 'FAIL', detail=detail))

    # 1. Existing numerical checks under revised numbering.
    old = rows(out / 'manuscript_checks.csv')
    for r in old:
        label = relabel(r['check'])
        obj = ' '.join(label.split(' ')[:2]) if label.startswith('Table ') else 'Text'
        add(obj, label, r['status'] == 'PASS', f"computed={r['computed']} expected={r['expected']}")
    archive = {r['output']: r for r in rows(out / 'archive_comparison.csv')}

    # 2. Table 4: 30-row MAE table.
    mae = {(r['site_code'], r['evaluation_year'], r['horizon_h']): r for r in rows(a.mae)}
    values = rows(ROOT / 'provenance/REVISED_MANUSCRIPT_VALUES.csv')
    for v in values:
        if v['object'] != 'Table 4':
            continue
        r = mae[(v['site_code'], v['evaluation_year'], v['horizon_h'])]
        got = r[v['quantity']]
        ok = int(got) == int(v['manuscript_value']) if v['quantity'] == 'n_matched' else f'{float(got):.3f}' == v['manuscript_value']
        add('Table 4', f"{v['site_code']} {v['evaluation_year']} h{v['horizon_h']} {v['quantity']}", ok,
            f"computed={got} manuscript={v['manuscript_value']}")
    add('Table 4', 'row count', len(mae) == 30 and sum(v['object'] == 'Table 4' for v in values) == 120, f'{len(mae)} rows')

    # 3. Table 1: geographic selection and AURN station classification.
    selected = {r['site_id'] for r in rows(out / 'extension_v6/data/site_selection.csv') if r['selected'] == 'True'}
    add('Table 1', 'geographic sites selected by coverage rule', selected == set(GEO), ','.join(sorted(selected)))
    with gzip.open(ROOT / 'data/analysis/extension_v6/data/raw/AURN_metadata.csv.gz', 'rt') as f:
        meta = {(r['site_id'], r['parameter']): r for r in csv.DictReader(f)}
    for code, name in GEO.items():
        m = meta[(code, 'O3')]
        add('Table 1', f'{code} AURN ozone station', m['site_name'] == name and m['location_type'] == 'Urban Background',
            f"{m['site_name']}; {m['location_type']}; {m['zone']}")
    m = meta[('MY1', 'O3')]
    add('Table 1', 'MY1 AURN classification', m['location_type'] == 'Urban Traffic',
        f"{m['location_type']} (manuscript wording: urban roadside)")

    # 4. New Section 3.3 cohort statement.
    lat = [r for r in rows(out / 'revision_v4/results/new_model_contrasts.csv')
           if r['stage'] == 'latency' and r['case'] == 'MY1_2024' and r['setting'] == '0']
    text = {v['quantity']: v['manuscript_value'] for v in values if v['object'] == 'Section 3.3 text'}
    add('Text', '3.3 MY1 no-delay common origins', len(lat) == 1 and lat[0]['n'] == text['delay0_common_origins'],
        f"computed={lat[0]['n'] if lat else None}")
    add('Text', '3.3 MY1 no-delay contrast', len(lat) == 1 and f"{float(lat[0]['estimate']):.3f}" == text['delay0_contrast'],
        f"computed={lat[0]['estimate'] if lat else None}")

    # 5. Figures 1 and 2: regenerated from archive-verified numeric inputs.
    for fig, (png, source) in FIGURES.items():
        add(fig, 'figure regenerated', (out / png).is_file(), png)
        add(fig, 'plotted inputs match archived table', archive.get(source, {}).get('status') == 'PASS', source)

    # 6. Optional comparison with the manuscript file itself.
    if a.docx:
        with zipfile.ZipFile(a.docx) as z:
            xml = z.read('word/document.xml').decode()
            add('Structure', 'six tables', xml.count('<w:tbl>') == 6, str(xml.count('<w:tbl>')))
            add('Structure', 'two embedded figures', xml.count('<w:drawing>') == 2, str(xml.count('<w:drawing>')))
            for i, fig in enumerate(FIGURES, 1):
                diff = figure_difference(z.read(f'word/media/image{i}.png'), out / FIGURES[fig][0])
                add(fig, 'embedded image matches regenerated PNG (mean abs grey difference < 4/255)', diff < 4, f'{diff:.3f}/255')

    failures = [c for c in checks if c['status'] != 'PASS']
    summary = dict(checks=len(checks), failures=len(failures), docx_checked=bool(a.docx),
                   docx_sha256=hashlib.sha256(a.docx.read_bytes()).hexdigest() if a.docx else None,
                   by_object={o: sum(c['object'] == o for c in checks) for o in sorted({c['object'] for c in checks})})
    for c in failures:
        print('FAIL', c)
    print(json.dumps(summary, indent=2))
    if a.report:
        a.report.write_text(json.dumps(dict(summary=summary, checks=checks), indent=2) + '\n')
    sys.exit(1 if failures else 0)


if __name__ == '__main__':
    main()
