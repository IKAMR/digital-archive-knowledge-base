import argparse
import json
from pathlib import Path
from collections import Counter
from . import core, profiles, consumer

def main():
    p=argparse.ArgumentParser(description='DAKM v0.1.0-a8')
    p.add_argument('--debug',action='store_true',help='Show full traceback on errors')
    p.add_argument('--data',type=Path,default=core.ROOT/'datasets')
    p.add_argument('--depot-root',type=Path,default=core.ROOT/'local'/'depots')
    p.add_argument('--profile',default='common')
    sub=p.add_subparsers(dest='command',required=True)
    b=sub.add_parser('init-catalog');b.add_argument('--pronom',required=True);b.add_argument('--dwm',required=True);b.add_argument('--reference-root',required=True);b.add_argument('--pronom-origin',choices=['https://github.com/nationalarchives/pronom','https://github.com/IKAMR/pronom'],default='https://github.com/nationalarchives/pronom')
    sub.add_parser('list');sub.add_parser('profiles');sub.add_parser('gui',help='Open the common knowledge editor')
    c=sub.add_parser('create-profile');c.add_argument('id');c.add_argument('--name',required=True)
    e=sub.add_parser('export');e.add_argument('file',type=Path);e.add_argument('--dataset',default='all');e.add_argument('--mode',choices=['empty','existing','own','effective','professional'],default='empty');e.add_argument('--reference',action='append',default=[]);e.add_argument('--language',action='append',default=None);e.add_argument('--status',choices=['all','registered','missing','draft','reviewed','approved'],default='all');e.add_argument('--contributor',default='');e.add_argument('--source',default='');e.add_argument('--overwrite',action='store_true')
    i=sub.add_parser('import');i.add_argument('file',type=Path);i.add_argument('--apply',action='store_true');i.add_argument('--select',action='append',default=[]);i.add_argument('--accept-conflict',action='append',default=[])
    l=sub.add_parser('lookup');l.add_argument('reference');l.add_argument('--language',default='NO-BM');l.add_argument('--version');l.add_argument('--fallback',action='append',default=[]);l.add_argument('--include-drafts',action='store_true')
    q=sub.add_parser('verify-catalog');q.add_argument('--strict',action='store_true');q.add_argument('--pronom');q.add_argument('--dwm');q.add_argument('--reference-root')
    q=sub.add_parser('approve');q.add_argument('assessment_id');q.add_argument('--language',required=True);q.add_argument('--assessment-revision',type=int,required=True);q.add_argument('--translation-revision',type=int,required=True)
    b=sub.add_parser('build-bundle');b.add_argument('file',type=Path);b.add_argument('--strict',action='store_true');b.add_argument('--allow-private',action='store_true')
    q=sub.add_parser('bundle-lookup');q.add_argument('file',type=Path);q.add_argument('reference');q.add_argument('--language',default='NO-BM');q.add_argument('--version');q.add_argument('--fallback',action='append',default=[])
    a=p.parse_args(); cpath=a.data/'catalog.json';common_path=a.data/'assessments.json'
    try:
        if a.command=='gui':
            if profiles.profile_id(a.profile)!=profiles.COMMON: raise ValueError('GUI supports only the common profile')
            try:
                from .gui import launch
            except ImportError as exc:
                raise ValueError('GUI requires PySide6: py -m pip install -r requirements-gui.txt') from exc
            return launch(a.data)
        if a.command=='bundle-lookup':
            print(json.dumps(consumer.KnowledgeBase.load(a.file).lookup(a.reference,a.language,a.version,a.fallback),ensure_ascii=False,indent=2));return 0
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
        if a.command=='verify-catalog':
            report=consumer.catalogue_report(cat,a.strict)
            paths=(a.pronom,a.dwm,a.reference_root)
            if any(paths):
                if not all(paths): raise ValueError('Supply all three source checkout paths')
                origin='https://github.com/IKAMR/pronom' if any(k.startswith('https://github.com/IKAMR/pronom/') for k in cat['sources']) else 'https://github.com/nationalarchives/pronom'
                rebuilt=core.build_catalog(*paths,pronom_origin=origin)
                if rebuilt!=cat: raise ValueError('Source checkout contents or revisions differ from catalogue')
                report['source_rebuild_verified']=True
            else: report['source_rebuild_verified']=False
            print(json.dumps(report,ensure_ascii=False,indent=2))
        elif a.command=='approve':
            from . import review
            updated,changed=review.approve(cat,store,profile,a.assessment_id,a.language,a.assessment_revision,a.translation_revision)
            if changed:
                history=spath.parent/'history'/f'revision-{store["revision"]:08}.json'
                if not history.exists(): core.save(history,store)
                if profile==profiles.COMMON: core.save(spath,updated)
                else: profiles.save(spath,updated,profile)
            print('Approved locally; no publication.' if changed else 'Already approved; no changes.')
        elif a.command=='build-bundle':
            if profile!=profiles.COMMON and not a.allow_private: raise ValueError('Depot bundles are private; use --allow-private for local use')
            if a.file.suffix.lower()!='.json': raise ValueError('Use a .json bundle filename')
            protected={cpath.resolve(),common_path.resolve(),spath.resolve()}
            if a.file.resolve() in protected: raise ValueError('Bundle cannot overwrite catalogue or assessment store')
            if a.file.exists():
                previous=consumer.KnowledgeBase.load(a.file)
                if previous.profile!=profile: raise ValueError('Bundle cannot overwrite another profile')
            bundle=consumer.build_bundle(cat,common,store if profile!=profiles.COMMON else None,profile,a.strict)
            core.save(a.file,bundle);print(f'Bundle: {a.file} ({bundle["bundle_revision"]})')
        elif a.command=='list': print(profile);print(Counter(r['dataset'] for r in cat['references']));print('Assessments:',len(store['assessments']))
        elif a.command=='export' and profile==profiles.COMMON:
            from . import exchange, editor
            session=editor.Session(a.data)
            rows,manifest=exchange.export_rows(session.catalog,session.store,dataset=a.dataset,
                    mode='existing' if a.mode in ('own','effective') else a.mode,references=a.reference or None,
                    languages=a.language or core.DEFAULTS,status=a.status,contributor=a.contributor,source=a.source)
            session.assert_current()
            exchange.write(a.file,session.catalog,rows,manifest,data=a.data,overwrite=a.overwrite)
            print(f'Exported {len(rows)} rows to {a.file} ({profile})')
        elif a.command=='import' and profile==profiles.COMMON:
            from . import exchange, editor
            session=editor.Session(a.data); rows,manifest=exchange.read(a.file)
            plan=exchange.preview(session.catalog,session.store,rows,manifest); print(plan.counts())
            for item in plan.items:
                if item.status!='unchanged': print(f'{item.status}: {item.key} | {item.reference} | {item.reason}')
            if a.apply:
                if any(i.status=='conflict' for i in plan.items) and not a.select:
                    raise ValueError('Conflicts require explicit selection; review in GUI or use --select and --accept-conflict.')
                count=plan.apply(session,a.select or None,accept_conflicts=a.accept_conflict)
                print(f'Applied {count} assessments locally; no publication.' if count else 'No changes.')
            else: print('Preview only; no changes saved.')
        elif a.command=='export':
            from . import sheets
            if a.mode=='professional' or a.status!='all' or a.contributor or a.source or a.file.suffix.lower()=='.json': raise ValueError('New exchange features are common-profile only')
            if a.dataset!='all' and a.dataset not in {r['dataset'] for r in cat['references']}: raise ValueError('Unknown dataset')
            rows=core.rows_for(cat,store,a.dataset,'empty' if a.mode=='empty' else 'existing',a.reference,a.language or core.DEFAULTS)
            if not rows: raise ValueError('Empty selection')
            inherited=profile!=profiles.COMMON and a.mode=='effective'
            manifest=profiles.bind_manifest(core.make_manifest(cat,store,rows),profile,store,common if inherited else None)
            sheets.write(a.file,rows,manifest,core.reference_rows(cat,rows),profiles.inherited_rows(common,rows) if inherited else None);print(f'Exported {len(rows)} rows to {a.file} ({profile})')
        elif a.command=='import':
            from . import sheets
            if a.select or a.accept_conflict: raise ValueError('Selective exchange is common-profile only')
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
    except (ValueError,KeyError,OSError,TypeError) as exc:
        if a.debug: raise
        p.exit(1,f'Error: {exc}\n')

if __name__=='__main__': raise SystemExit(main())
