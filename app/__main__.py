import argparse
import json
from pathlib import Path
from collections import Counter
from . import core, sheets, profiles

def main():
    p=argparse.ArgumentParser(description='DAKM v0.1.0-a3')
    p.add_argument('--data',type=Path,default=core.ROOT/'datasets')
    p.add_argument('--depot-root',type=Path,default=core.ROOT/'local'/'depots')
    p.add_argument('--profile',default='common')
    sub=p.add_subparsers(dest='command',required=True)
    b=sub.add_parser('init-catalog');b.add_argument('--pronom',required=True);b.add_argument('--dwm',required=True);b.add_argument('--reference-root',required=True);b.add_argument('--pronom-origin',choices=['https://github.com/nationalarchives/pronom','https://github.com/IKAMR/pronom'],default='https://github.com/nationalarchives/pronom')
    sub.add_parser('list');sub.add_parser('profiles')
    c=sub.add_parser('create-profile');c.add_argument('id');c.add_argument('--name',required=True)
    e=sub.add_parser('export');e.add_argument('file',type=Path);e.add_argument('--dataset',default='all');e.add_argument('--mode',choices=['empty','existing','own','effective'],default='empty');e.add_argument('--reference',action='append',default=[]);e.add_argument('--language',action='append',default=None)
    i=sub.add_parser('import');i.add_argument('file',type=Path);i.add_argument('--apply',action='store_true')
    l=sub.add_parser('lookup');l.add_argument('reference');l.add_argument('--language',default='NO-BM');l.add_argument('--version');l.add_argument('--fallback',action='append',default=[]);l.add_argument('--include-drafts',action='store_true')
    a=p.parse_args(); cpath=a.data/'catalog.json';common_path=a.data/'assessments.json'
    try:
        profile=profiles.profile_id(a.profile)
        if a.command=='create-profile': print(profiles.create(a.depot_root,a.id,a.name));return 0
        if a.command=='profiles':
            print(profiles.COMMON)
            for path in sorted(a.depot_root.glob('*/profile.json')): print(core.read(path)['id'],core.read(path)['name'])
            return 0
        common=core.migrate(core.read(common_path)) if common_path.exists() else core.empty_assessments()
        if common.get('profile',profiles.COMMON)!=profiles.COMMON: raise ValueError('Invalid common store identity')
        if profile==profiles.COMMON: spath,store=common_path,common
        else: spath,store=profiles.load(a.depot_root,profile)
        if a.command=='init-catalog':
            if profile!=profiles.COMMON: raise ValueError('Initialize the shared catalogue with common profile')
            cat=core.build_catalog(a.pronom,a.dwm,a.reference_root,a.pronom_origin)
            stores=[common]+[profiles.load(a.depot_root,core.read(x)['id'])[1] for x in a.depot_root.glob('*/profile.json')]
            for st in stores:
                if set(k for x in st['assessments'] for k in [x['reference'],*x.get('additional_targets',[]),*x.get('related_references',[])])-set(core.ref_map(cat)): raise ValueError('New catalogue would orphan assessments')
            core.save(cpath,cat)
            if not spath.exists(): core.save(spath,store)
            print('Reference catalogue initialized.');print(Counter(r['dataset'] for r in cat['references']));return 0
        cat=core.read(cpath)
        if not cat['references']: raise ValueError('Run init-catalog first')
        if a.command=='list': print(profile);print(Counter(r['dataset'] for r in cat['references']));print('Assessments:',len(store['assessments']))
        elif a.command=='export':
            if a.dataset!='all' and a.dataset not in {r['dataset'] for r in cat['references']}: raise ValueError('Unknown dataset')
            rows=core.rows_for(cat,store,a.dataset,'empty' if a.mode=='empty' else 'existing',a.reference,a.language or core.DEFAULTS)
            if not rows: raise ValueError('Empty selection')
            inherited=profile!=profiles.COMMON and a.mode=='effective'
            manifest=profiles.bind_manifest(core.make_manifest(cat,store,rows),profile,store,common if inherited else None)
            sheets.write(a.file,rows,manifest,core.reference_rows(cat,rows),profiles.inherited_rows(common,rows) if inherited else None);print(f'Exported {len(rows)} rows to {a.file} ({profile})')
        elif a.command=='import':
            rows,manifest=sheets.read(a.file);profiles.check_manifest(manifest,profile,store,common)
            if profile==profiles.COMMON and any(r[17] in ('inherit','suppress') for r in rows): raise ValueError('inherit/suppress are depot-only')
            result,counts,pending=core.apply_import(cat,store,manifest,rows);print(counts)
            if a.apply and pending:
                history=spath.parent/'history'/f'revision-{store["revision"]:08}.json'
                if not history.exists():core.save(history,store)
                if profile==profiles.COMMON: core.save(spath,result)
                else: profiles.save(spath,result,profile)
                print(f'Applied locally as drafts to {profile}. No publication.')
            else: print('Preview only; no changes saved.' if not a.apply else 'No changes.')
        elif a.command=='lookup':
            if a.reference not in core.ref_map(cat): raise ValueError('Unknown reference')
            print(json.dumps(profiles.effective(common,store if profile!=profiles.COMMON else core.empty_assessments(),a.reference,a.language,a.version,a.fallback,a.include_drafts),ensure_ascii=False,indent=2))
        return 0
    except (ValueError,KeyError,OSError) as exc:
        p.exit(1,f'Error: {exc}\n')

if __name__=='__main__': raise SystemExit(main())
