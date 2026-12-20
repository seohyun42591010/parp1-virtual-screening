"""Dry run. No git writes. Execute on Windows with Word installed."""
import hashlib,json,shutil,subprocess,sys,tempfile
from pathlib import Path

R=Path(__file__).resolve().parents[2]
E=R/'experiment/e3_7'
def read(rel):return json.loads((R/rel).read_text(encoding='utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stage_paths():
    paths=set(read('experiment/e3_3/submission_paths.json'))
    # Keep the legacy selected, required and provenance assets independently of report placement.
    paths.update(x['file'] for x in read('experiment/e1/figure_table_manifest.json')['figures'] if x['status']=='selected')
    prior=read('experiment/e3_1/figure_table_manifest.json')
    paths.update(x['file'] for x in prior['figures'] if x['status']=='required')
    paths.update(x['file'] for x in prior.get('selected_figures',[]))
    for version in ('e3_1','e3_3'):
        paths.update(a['file'] for a in read(f'experiment/{version}/asset_provenance.json')['assets'])
    return sorted(paths)

def execute(stage,*args):
    p=subprocess.run([sys.executable,'-I','-B','-X','utf8',str(stage/args[0]),*args[1:]],cwd=stage.parent,capture_output=True,text=True,encoding='utf8',timeout=180)
    if p.stderr:print(p.stderr[-1200:])
    return p

def main():
    files=stage_paths()
    git=subprocess.run(['git','check-ignore','--stdin'],input='\n'.join(files)+'\n',cwd=R,text=True,capture_output=True)
    if git.returncode not in (0,1):raise RuntimeError(git.stderr)
    ignored=set(git.stdout.splitlines())
    summary=dict(files=[],ignored_or_missing=[],hash_mismatches=[],controls={},negative_exit_codes={})
    protected=[s.split()[0][1:] for s in (R/'.gitattributes').read_text().splitlines() if s.endswith(' -text')]
    attrs=subprocess.run(['git','check-attr','text','--',*protected],cwd=R,text=True,capture_output=True,check=True)
    assert set(protected)<=set(files) and set(attrs.stdout.splitlines())=={p+': text: unset' for p in protected}
    summary['byte_preserved_paths']=len(protected)
    with tempfile.TemporaryDirectory(prefix='e37_submission_') as tmp:
        stage=Path(tmp)
        for rel in files:
            p=R/rel
            if (not p.resolve().is_relative_to(R) or not (stage/rel).resolve().is_relative_to(stage)
                or rel.startswith(('experiment/generation/d2/full/','models/','report/','experiment/e3_3/archive/'))
                or p.name in ('manuscript.json','plan.json','write_manuscript.py','generate_report.py','quality_review_record.md')
                or p.suffix.lower() in ('.docx','.pdf')):raise ValueError(rel)
            if rel in ignored or not p.is_file():
                summary['ignored_or_missing'].append(rel)
                continue
            dst=stage/rel
            dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(p,dst)
            if sha(dst)!=sha(p):summary['hash_mismatches'].append(rel)
            summary['files'].append(dict(path=rel,bytes=p.stat().st_size,sha256=sha(p)))
        summary['report_absent']=not (stage/'report').exists()
        verify='skill/scripts/verify_report_inputs.py'
        proc=execute(stage,verify)
        result=json.loads(proc.stdout)
        summary.update(verifier_status=result['status'],verifier_checks={c['name']:c['status'] for c in result['checks']},staged_files=len(summary['files']),total_bytes=sum(x['bytes'] for x in summary['files']))
        ok=summary['report_absent'] and not (proc.returncode or summary['ignored_or_missing'] or summary['hash_mismatches']) and result['status'] in ('pass','partial')
        if ok:
            assets=read('experiment/e3_3/figure_table_manifest.json')['figures']
            for rel in [x['file'] for x in assets.values()]+['experiment/figures/e3_1/selection_strategy_counts.png']:
                p=stage/rel
                orig=p.read_bytes()
                p.unlink()
                miss=execute(stage,verify)
                p.write_bytes(orig[:-10])
                corrupt=execute(stage,verify)
                p.write_bytes(orig)
                summary['controls'][rel]=[json.loads(x.stdout)['status'] for x in (miss,corrupt)]
                summary['negative_exit_codes'][rel]=[x.returncode for x in (miss,corrupt)]
                ok &= all(x.returncode!=0 for x in (miss,corrupt)) and summary['controls'][rel]==['fail','fail'] and sha(p)==sha(R/rel)
            run=execute(stage,'experiment/e3_3/test_layout.py')
            summary['word_tests']=run.stdout.splitlines()
            summary['word_exit_code']=run.returncode
            ok &= run.returncode==0
            if run.returncode==0:
                folder=stage/'experiment/e3_3/layout_tests'
                summary['layout']={}
                for k in ['normal','negative','widths','regression','cli']:
                    item=json.loads((folder/(k+'.json')).read_text(encoding='utf8'))
                    summary['layout'][k]=dict(status=item['automatic'],pages=len(item['pages']),errors=item['errors']) if 'automatic' in item else item
                ok &= not (stage/'report').exists()
    summary['status']='pass' if ok else 'fail'
    E.mkdir(exist_ok=True)
    (E/'submission_dry_run.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
    print({k:v for k,v in summary.items() if k not in ('files','layout')})
    return int(not ok)

if __name__=='__main__':sys.exit(main())
