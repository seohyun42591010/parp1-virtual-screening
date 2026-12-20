"""Render ordered JSON blocks. Paths are relative to the repository, not cwd."""
import argparse, json, re, hashlib
from pathlib import Path
from docx import Document
from docx.shared import Pt, Mm, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from PIL import ImageFont

ROOT=Path(__file__).resolve().parents[2]
E=ROOT/'experiment/e3_3'
FONT='맑은 고딕'
def path(s):
    p=(ROOT/s).resolve()
    if Path(s).is_absolute() or not p.is_relative_to(ROOT): raise ValueError(s)
    return p

def load(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,data): p.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf8')
def manifest():
    p=E/'figure_table_manifest.json'
    if sha(p)!=load(E/'asset_provenance.json')['manifest_sha256']: raise ValueError('manifest hash')
    return load(p)
def flag(parent,name,**attrs):
    el=OxmlElement('w:'+name)
    for k,v in attrs.items(): el.set(qn('w:'+k),str(v))
    parent.append(el)
    return el
def font(r,size,bold=False):
    r.font.name=FONT
    r.font.size=Pt(size)
    r.bold=bold
    r._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),FONT)
    return r
def atomic(s): return bool(re.fullmatch(r'[A-Za-z0-9.+%−/<>=≤≥:,–×-]+',s))
def needed(s,header=False):
    face=ImageFont.truetype('malgunbd.ttf' if header else 'malgun.ttf',40)
    return max(face.getlength(x) for x in s.split())*25.4/288+3
def grid(doc,t):
    rows=[t['columns'],*t['rows']]
    widths=t['mm']
    if not t['rows'] or abs(sum(widths)-160)>.1 or min(widths)<12: raise ValueError('table width')
    tab=doc.add_table(rows=0,cols=len(widths))
    tab.autofit=False
    tab.style='Table Grid'
    pr=tab._tbl.tblPr
    tw=pr.find(qn('w:tblW'))
    tw.set(qn('w:type'),'dxa')
    tw.set(qn('w:w'),str(Mm(160).twips))
    pad=flag(pr,'tblCellMar')
    for side in ['top','bottom','left','right']: flag(pad,side,w=65,type='dxa')
    borders=flag(pr,'tblBorders')
    for side in ['top','bottom','left','right','insideH','insideV']: flag(borders,side,val='single',sz=5,color='B9CAD4')
    for col,w in zip(tab.columns,widths): col.width=Mm(w)
    for i,values in enumerate(rows):
        if len(values)!=len(widths): raise ValueError('column count')
        row=tab.add_row()
        props=row._tr.get_or_add_trPr()
        flag(props,'cantSplit')
        if not i: flag(props,'tblHeader')
        for cell,s,w in zip(row.cells,values,widths):
            if not isinstance(s,str) or not s.strip() or '\n' in s or needed(s,not i)>w: raise ValueError(f'cell does not fit {s} ({w} mm)')
            cell.width=Mm(w)
            cp=cell._tc.get_or_add_tcPr()
            flag(cp,'shd',fill='DCEAF2' if not i else 'F3F7FA' if i%2==0 else 'FFFFFF')
            if atomic(s): flag(cp,'noWrap')
            p=cell.paragraphs[0]
            p.alignment=1 if not i else 2 if re.match(r'^[−+\d-]',s) else 0
            pf=p.paragraph_format
            pf.keep_with_next=not i
            pf.space_before=pf.space_after=Pt(1)
            pf.line_spacing=1.1
            font(p.add_run(s),10,not i)
    return tab

def plan(m):
    sections=m['plan']
    ids=[s['id'] for s in sections]
    if len(ids)!=len(set(ids)) or not ids: raise ValueError('plan ids')
    for s in sections:
        if not s['claim'].strip() or s['pages']<=0 or not isinstance(s['evidence'],list) or not s['evidence'] or not s['primary'].strip(): raise ValueError('plan incomplete')
        for f in s['evidence']:
            if not path(f).is_file(): raise FileNotFoundError(f)
    return ids

def preflight(m):
    ids=plan(m)
    if ids!='intro models screen dock lead expand discussion sources'.split():
        raise ValueError('check section ids against report_blueprint.md')
    budget=sum(s['pages'] for s in m['plan'])
    if budget>20:raise ValueError('plan exceeds 20 pages')
    print(ids,budget,'review compression' if budget>14 else '')
    if 'blocks' in m:
        used=[b['id'] for b in m['blocks'] if b['type'] in ('figure','table')]
        if len(used)!=len(set(used)):raise ValueError('duplicated asset')
        figures={b['id'] for b in m['blocks'] if b['type']=='figure'}
        if not {'D1','D2'}<=figures:raise ValueError('missing structure figure')

def render(m,out):
    if out.exists() or out.suffix!='.docx': raise ValueError('new .docx path required')
    ids=plan(m)
    spec=manifest()
    doc=Document()
    sec=doc.sections[0]
    sec.page_width,sec.page_height=Mm(210),Mm(297)
    sec.left_margin=sec.right_margin=Mm(25)
    sec.top_margin=sec.bottom_margin=Mm(22)
    normal=doc.styles['Normal']
    normal.font.name=FONT
    normal.font.size=Pt(11)
    normal.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),FONT)
    normal.paragraph_format.line_spacing=1.18
    normal.paragraph_format.space_after=Pt(5)
    footer=sec.footer.paragraphs[0]
    footer.alignment=1
    flag(footer._p,'fldSimple',instr='PAGE')
    def para(s,size=11,bold=False,keep=False,style='Normal'):
        if not s.strip() or '\n' in s: raise ValueError('one paragraph per block')
        p=doc.add_paragraph(style=style)
        p.paragraph_format.keep_with_next=keep
        p.paragraph_format.keep_together=bold or size<11
        r=font(p.add_run(s),size,bold)
        if bold:r.font.color.rgb=RGBColor.from_string('153D56')
        return p
    para(m['title'],18,True,True)
    para(m['abstract'])
    seen=[];counts={'table':0,'figure':0}
    for block in m['blocks']:
        section=block['section']
        if not seen or seen[-1]!=section:seen.append(section)
        kind=block['type']
        if kind in ('heading','p','list','ref'):
            heading=kind=='heading'
            para(block['text'],14 if heading else 11,heading,heading,'Heading 1' if heading else 'List Bullet' if kind=='list' else 'Normal')
            continue
        counts[kind]+=1
        key=block['id']
        caption=('그림' if kind=='figure' else '표')+f" {counts[kind]}. "+block['caption']
        if kind=='figure':
            f=spec['figures'][key]
            src=path(f['file'])
            if f['section']!=section or sha(src)!=f['sha256']:raise ValueError(key)
            p=doc.add_paragraph()
            p.alignment=1
            p.paragraph_format.keep_with_next=True
            pic=p.add_run().add_picture(str(src),width=Mm(f['width_mm']))
            pic._inline.docPr.set('descr',key)
            para(caption,10,style='Caption')
        else:
            t=spec['tables'].get(key) or block['data']
            if t.get('section',section)!=section:raise ValueError(key)
            para(caption,10,True,True,'Caption')
            grid(doc,t)
    if ids!=seen: raise ValueError('section order differs from plan')
    out.parent.mkdir(parents=True,exist_ok=True)
    doc.save(out)

def export(doc):
    import win32com.client
    pdf=doc.with_suffix('.pdf')
    if pdf.exists(): raise FileExistsError(pdf)
    app=win32com.client.DispatchEx('Word.Application')
    try:
        app.Visible=False
        app.DisplayAlerts=0
        w=app.Documents.Open(str(doc),ReadOnly=True,AddToRecentFiles=False)
        try:
            w.Repaginate()
            w.ExportAsFixedFormat(str(pdf),17)
        finally: w.Close(False)
    finally: app.Quit()
    return pdf

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('manuscript')
    a.add_argument('output',nargs='?')
    a.add_argument('--pdf',action='store_true')
    args=a.parse_args()
    m=load(path(args.manuscript))
    preflight(m)
    if args.output:
        doc=path(args.output)
        render(m,doc)
        if args.pdf:print(export(doc))
