import argparse
from pathlib import Path
from collections import Counter
from . import core, sheets

def main():
    p=argparse.ArgumentParser(description='DAKM v0.1.0-a2')
    p.add_argument('--data',type=Path,default=core.ROOT/'datasets')
    sub=p.add_subparsers(dest='command',required=True)
    b=sub.add_parser('init-catalog');b.add_argument('--pronom',required=True);b.add_argument('--dwm',required=True);b.add_argument('--reference-root',required=True);b.add_argument('--pronom-origin',choices=['https://github.com/nationalarchives/pronom','https://github.com/IKAMR/pronom'],default='https://github.com/nationalarchives/pronom')
    sub.add_parser('list')
    e=sub.add_parser('export');e.add_argument('file',type=Path);e.add_argument('--dataset',default='all');e.add_argument('--mode',choices=['empty','existing'],default='empty');e.add_argument('--reference',action='append',default=[]);e.add_argument('--language',action='append',default=None)
    i=sub.add_parser('import');i.add_argument('file',type=Path);i.add_argument('--apply',action='store_true')
    a=p.parse_args(); cpath=a.data/'catalog.json';spath=a.data/'assessments.json'
    try:
        store=core.migrate(core.read(spath)) if spath.exists() else core.empty_assessments()
        if a.command=='init-catalog':
            cat=core.build_catalog(a.pronom,a.dwm,a.reference_root,a.pronom_origin)
            if store['assessments'] and set(k for x in store['assessments'] for k in [x['reference'],*x.get('additional_targets',[]),*x.get('related_references',[])])-set(core.ref_map(cat)): raise ValueError('New catalogue would orphan assessments')
            core.save(cpath,cat)
            if not spath.exists(): core.save(spath,store)
            print('Reference catalogue initialized.');print(Counter(r['dataset'] for r in cat['references']));return 0
        cat=core.read(cpath)
        if not cat['references']: raise ValueError('Run init-catalog first')
        if a.command=='list': print(Counter(r['dataset'] for r in cat['references']));print('Assessments:',len(store['assessments']))
        elif a.command=='export':
            if a.dataset!='all' and a.dataset not in {r['dataset'] for r in cat['references']}: raise ValueError('Unknown dataset')
            rows=core.rows_for(cat,store,a.dataset,a.mode,a.reference,a.language or core.DEFAULTS)
            if not rows: raise ValueError('Empty selection')
            sheets.write(a.file,rows,core.make_manifest(cat,store,rows),core.reference_rows(cat,rows));print(f'Exported {len(rows)} rows to {a.file}')
        elif a.command=='import':
            rows,manifest=sheets.read(a.file);result,counts,pending=core.apply_import(cat,store,manifest,rows);print(counts)
            if a.apply and pending:
                history=a.data/'history'/f'revision-{store["revision"]:08}.json'
                if not history.exists():core.save(history,store)
                core.save(spath,result);print('Applied locally as drafts. No publication.')
            else: print('Preview only; no changes saved.' if not a.apply else 'No changes.')
        return 0
    except (ValueError,KeyError,OSError) as exc:
        p.exit(1,f'Error: {exc}\n')

if __name__=='__main__': raise SystemExit(main())
