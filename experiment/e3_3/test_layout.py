"""Synthetic layout tests only, never a report."""
import sys,tempfile,shutil,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'skill/scripts'))
from render_docx import *
from verify_report_output import audit,science
import pymupdf
def table(n):
    return dict(columns=['검사 ID','부호값','확인 항목'],mm=[46,38,76],rows=[[f'Z{n:02}{i:04}',f'{(-1)**i*(i+.456):+.3f}','조판 시험'] for i in range(n)])
m=dict(title='조판 기능 시험 전용',abstract='합성 예시와 기존 그림의 배치 검사입니다.',plan=[],blocks=[])
for sec,key,n in [('lead','D1',3),('expand','D2',54)]:
    i=len(m['plan'])+1
    m['plan'].append(dict(id=sec,claim='조판 확인',pages=1,primary=key,evidence=['experiment/e3_3/figure_table_manifest.json']))
    m['blocks']+= [dict(type='heading',section=sec,text=f'시험 {i}'),dict(type='p',section=sec,text=f'그림 {i}과 표 {i}의 배치와 소수점 표기를 검사합니다.'),dict(type='figure',section=sec,id=key,caption='기존 자산의 배치 확인'),dict(type='table',section=sec,id='test'+key,caption='임의의 시험 값',data=table(n))]
out=E/'layout_tests';out.mkdir(exist_ok=True)
cases={'internal':'교수자 제공','curation':'IC50 < 1 nM로 비정상적으로 강한','lipinski':'2,404,139개는 Lipinski 적용 전',
       'strategy':'37/2,000=2.34%', 'redock':'−13.431 ~ −13.440', 'weights':'모든 시나리오에서 도킹 합계 35%',
       'direction':'D20024 Affinity +0.829 개선', 'failure_stage':'838건 GNINA 실행 실패'}
for rule,example in cases.items():
    assert rule in science(example),rule
assert not science('동일 parent pIC50 범위 > 1. 37/1,582=2.34%. −13.440~−13.414. D20024 Affinity +0.829 악화.')
for t in manifest()['tables'].values():
    grid(Document(),t)
try:grid(Document(),{**table(2),'mm':[12,44,104]})
except ValueError as e: assert 'does not fit' in str(e)
else:raise AssertionError('narrow column accepted')
save(out/'regression.json',dict(detected=list(cases),presets_checked=list(manifest()['tables']),narrow_column_rejected=True))
with tempfile.TemporaryDirectory(dir=out) as temp:
    root=Path(temp)
    # Check the production CLI contract from outside the repository.
    base=dict(claim="조판 시험",pages=1,primary="시험 단락",evidence=["experiment/e3_3/source_checks.json"])
    planfile=root/'plan.json'
    save(planfile,dict(plan=[dict(base,id=k) for k in 'intro models screen dock lead expand discussion sources'.split()]))
    def cli(script,*args):
        return subprocess.run([sys.executable,'-E','-X','utf8',str(ROOT/'skill/scripts'/script),*[str(x.relative_to(ROOT)) for x in args]],cwd=ROOT.parent,capture_output=True,encoding='utf8')
    dry=cli('render_docx.py',planfile)
    assert dry.returncode==0,dry.stderr
    # One artificial width probe per preset, no scientific claims or real candidate scores.
    probe=load(planfile)
    probe.update(title='열 폭 시험',abstract='합성 자료',blocks=[])
    ntable=nfig=0
    for sec in probe['plan']:
        sid=sec['id']
        probe['blocks'].append(dict(section=sid,type='p',text='시험 '+sid))
        for key,t in manifest()['tables'].items():
            if t['section']!=sid:continue
            ntable+=1
            row=[max(col,key=lambda x:needed(x)) for col in zip(*t['rows'])]
            row=[''.join('8' if c.isdigit() else 'Z' if c.isascii() and c.isalpha() else c for c in val) for val in row]
            probe['blocks'].extend([dict(section=sid,type='p',text=f'표 {ntable} 시험'),dict(section=sid,type='table',id='probe_'+key,caption='열 폭 시험',data=dict(columns=t['columns'],rows=[row],mm=t['mm']))])
        if sid in ('lead','expand'):
            nfig+=1
            probe['blocks'].extend([dict(section=sid,type='p',text=f'그림 {nfig} 시험'),dict(section=sid,type='figure',id='D'+str(nfig),caption='배치 시험')])
    save(root/'probe.json',probe)
    run=cli('render_docx.py',root/'probe.json',root/'probe.docx')
    assert run.returncode==0,run.stderr
    pdfprobe=export(root/'probe.docx')
    widths=audit(probe,root/'probe.docx',pdfprobe,fixture=True)
    save(out/'widths.json',widths)
    assert widths['automatic']=='pass',widths['errors']
    f=root/'normal.docx'
    render(m,f)
    d=Document(f)
    d.paragraphs[1].runs[0].font.size=None
    d.save(f)
    bad=root/'negative.docx'
    d.paragraphs[1].add_run(' 교수 제공. D20024 Affinity +0.829 개선.').font.size=Pt(10)
    t=d.tables[0]
    t.cell(1,0).paragraphs[0].runs[0].font.size=Pt(8)
    for tag in ['tblHeader','cantSplit']:
        for x in t._tbl.xpath('.//w:'+tag):x.getparent().remove(x)
    t.cell(1,0).width=Mm(4)
    el=d.inline_shapes[-1]._inline.getparent()
    el.getparent().remove(el)
    d.save(bad)
    for doc in [f,bad]:
        pdf=export(doc)
        result=audit(m,doc,pdf,fixture=True)
        save(out/(doc.stem+'.json'),result)
        print(doc.name,result['automatic'],len(result['pages']),result['errors'][:12])
        for p in (doc,pdf):shutil.copy2(p,out/p.name)
        if doc==f:
            save(root/'fixture.json',m)
            gate=cli('verify_report_output.py',root/'fixture.json',doc,pdf,root/'gate.json')
            assert gate.returncode==1 and (root/'gate.json').exists(),gate.stderr
            rejects=load(root/'gate.json')['errors']
            assert 'plan:sections' in rejects and 'references' in rejects and 'docx:formula:A' in rejects
            assert len(list((root/'gate.pages').glob('*.png')))==len(result['pages'])
            save(out/'cli.json',dict(preflight=dry.returncode,fixture_as_report_rejected=gate.returncode,errors=rejects))
            with pymupdf.open(pdf) as pages:
                for i,p in enumerate(pages):
                    p.get_pixmap(matrix=pymupdf.Matrix(1.15,1.15)).save(out/f'page{i+1}.png')
normal=load(out/'normal.json')
assert normal['automatic']=='pass' and any(x.get('end_page',0)>x.get('page',0) for x in normal['locations'])
errors=load(out/'negative.json')['errors']
for err in ['internal','direction','body_font','table_font','repeat_header','row_split','cell_width','required_structure']:
    assert any(err in s for s in errors),err
