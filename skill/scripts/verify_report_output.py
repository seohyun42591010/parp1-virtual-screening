"""Independent DOCX and PDF checks. Manual scientific and visual review remains mandatory."""
from render_docx import path,load,save,manifest,sha,needed,atomic,plan
from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from pathlib import Path
import re,hashlib,argparse,unicodedata
import pymupdf
import csv
from functools import lru_cache
from itertools import permutations

def compact(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s)).replace('−','-').replace('–','-')
def size(p,r):
    if r.font.size:return r.font.size.pt
    for style in [r.style,p.style]:
        while style:
            if style.font.size:return style.font.size.pt
            style=style.base_style
    return None

def formula_checks(text):
    """Accept complete A/B equations only. T must have one local definition."""
    text=re.sub(r'\s+(?=[ABT]\s*=)', ';',text)
    s=compact(text).upper().translate(str.maketrans('[]{}@','()()!'))
    s=re.sub(r'[×*·⋅∙]','*',s)
    s=re.sub(r'(?<=[\d)])\*(?=P\(|MEAN\(|AVG\(|평균\(|T|\()','',s)
    s=re.sub(r'(?<![\d.])0\.', '.',s)
    s=re.sub(r'(?<=\.\d\d)0+(?=[PT(]|MEAN|AVG|평균)','',s)
    # Collapse only balanced redundant parentheses, keeping the sum grouped.
    for _ in range(3):
        s=re.sub(r'(?<![A-Z])\((1-P\([A-Z]+\)|P\([A-Z]+\)|\.\d+|T|\.\d+P\([A-Z]+\))\)',r'\1',s)
    end=r'(?![A-Z0-9+*/=×(\-]|\.\d)'
    errors=[]
    def matches(label,pattern):
        starts=list(re.finditer(r'(?<![A-Z])'+label+'=',s))
        return starts and all(re.match(r'(?:'+pattern+r'|\('+pattern+r'\))'+end,s[m.end():]) for m in starts)
    if not matches('A',r'\.75P\(RF\)\+\.15P\(ESOL\)\+\.10?P\(HIA\)'):
        errors.append('formula:A')
    head=r'\.60?P\(RF\)\+\.12P\(ESOL\)\+\.08P\(HIA\)\+\.20?'
    # Replace a validated inverse mean by a single token, never a bare weight.
    for order in permutations(('AMES','HERG','DILI')):
        ps=['P('+k+')' for k in order]
        for terms,prefix in [(['1-'+p for p in ps],''),(ps,'1-')]:
            for fn in ('MEAN','AVG','평균'):
                expr=prefix+fn+'('+','.join(terms)+')'
                s=re.sub((r'(?<!\d)' if prefix else '')+re.escape(expr),'@',s)
            expr=prefix+'('+'+'.join(terms)+')/3'
            s=re.sub((r'(?<!\d)' if prefix else '')+re.escape(expr),'@',s)
    for _ in range(3):
        s=s.replace('(@)','@')
    if not matches('B',head+r'[@T]'):
        errors.append('formula:B')
    elif re.search(r'B=\(?'+head+'T',s):
        defs=list(re.finditer(r'(?<![A-Z])T=',s))
        if len(defs)!=1 or not matches('T','@') or any(
                abs(m.start()-defs[0].start())>240 for m in re.finditer(r'B=\(?'+head+'T',s)):
            errors.append('formula:T')
    return errors


@lru_cache(maxsize=1)
def changes():
    with path('experiment/d2_1/candidate_comparison.csv').open(encoding='utf-8-sig') as f:
        rows=list(csv.DictReader(f))
    return {k.upper():{x['candidate_id']:float(x[k+'_candidate'])-float(x[k+'_seed'])
                       for x in rows} for k in ('RF','ESOL','Affinity','CNNscore','CNNaffinity')}


def delta_checks(text):
    """Bind direction and comparisons within one candidate and one metric."""
    issues=set()
    for sentence in re.split(r'(?<!\d)\.|\.(?!\d)|[;!?]',compact(text).upper()):
        if 'D2' not in sentence:continue
        # Allow a predicate before its subject, e.g. "ΔAffinity 최대 악화는 ID".
        sentence=re.sub(r'(CNNAFFINITY|CNNSCORE|AFFINITY|ESOL|RF)([^,;D]{0,22}?(?:최대|최소|유일|가장큰)[^,;D]{0,10}?)(D2\d{4})',
                        r'\3\1\2',sentence)
        for part in re.split(r'(?=D2\d{4})',sentence):
            who=part[:6]
            if who not in changes()['RF']:continue
            if not re.search('RF|ESOL|AFFINITY|CNN',part):
                # A signed value can identify the metric only when unambiguous.
                number=re.search(r'[+-]\d*\.\d+',part)
                if number:
                    keys=[k for k,v in changes().items() if rounded(number[0],v[who])]
                    if len(keys)==1:part=who+keys[0]+part[6:]
            part=re.sub(r'(유일하게|유일한|최대|최소)(Δ?(?:CNNAFFINITY|CNNSCORE|AFFINITY|ESOL|RF))',r'\2\1',part)
            terms=list(re.finditer(r'CNNAFFINITY|CNNSCORE|AFFINITY|ESOL|RF',part))
            for i,term in enumerate(terms):
                k=term.group()
                vals=changes()[k]
                chunk=part[term.end():terms[i+1].start() if i+1<len(terms) else None][:55]
                if re.search(r'아니|않|없',chunk):continue
                negative=re.search('하락|감소|저하',chunk)
                positive=re.search('상승|증가',chunk)
                worse='악화' in chunk
                better='개선' in chunk
                high=re.search('최대|가장(?:크|큰|컸|많|높|심)',chunk)
                low=re.search('최소|가장(?:작|적|낮)',chunk)
                unique='유일' in chunk
                if not (negative or positive or worse or better or high or low or unique or
                        'Δ' in part[:term.start()] or '변화량' in chunk):continue
                down=negative or (better if k=='AFFINITY' else worse)
                up=positive or (worse if k=='AFFINITY' else better)
                v=vals[who]
                if down and v>=0 or up and v<=0:issues.add('delta_direction:'+who+':'+k)
                if unique and sum((a>0)==(v>0) for a in vals.values())!=1:
                    issues.add('delta_unique:'+who+':'+k)
                if high or low:
                    choose=max if high else min
                    if down:choose=min if high else max
                    if v!=choose(vals.values()):issues.add('delta_extreme:'+who+':'+k)
                num=re.search(r'([+-]\d*\.\d+)',chunk)
                if num and not rounded(num.group(),v):issues.add('delta_value:'+who+':'+k)
    return sorted(issues)


def rounded(token,value):
    # Allow a preceding rounding step at the next decimal place.
    places=len(token.split('.')[-1])
    return places>=2 and abs(float(token)-value)<=.55*10**(-places)+1e-12


def drug_checks(text):
    """Read a labelled triplet or a triplet following a shared ordered header."""
    data=load(path('experiment/d1/reference_docking_validation.json'))
    names={r['compound_id']:r['top1'] for r in data}
    s=compact(text).upper()
    for key,alias in zip(('OLAPARIB','NIRAPARIB','RUCAPARIB','TALAZOPARIB'),
                         ('올라파립','니라파립','루카파립','탈라조파립')):
        s=s.replace(alias,key)
    fields={'AFFINITY':'affinity_kcal_mol','CNNSCORE':'CNNscore','CNNAFFINITY':'CNNaffinity'}
    tokens=r'CNNAFFINITY|CNNSCORE|AFFINITY'
    found=set()
    errors=set()
    hits=list(re.finditer('|'.join(names),s))
    for i,h in enumerate(hits):
        drug=h.group()
        part=s[h.end():hits[i+1].start() if i+1<len(hits) else None][:145]
        part=re.split(r'다\.|;|[!?]',part)[0]
        labels=list(re.finditer(tokens,part))
        numbers=r'(?<!\d)[+-]?\d*\.\d+'
        if len(labels)>=3:
            keys=[x.group() for x in labels[:3]]
            vals=[re.search(numbers,part[x.end():labels[n+1].start() if n+1<len(labels) else None])
                  for n,x in enumerate(labels[:3])]
            if not all(vals):continue
            vals=[x.group() for x in vals]
        else:
            keys=re.findall(tokens,s[max(0,h.start()-340):h.start()])[-3:]
            vals=re.findall(numbers,part)[:3]
        if set(keys)!=set(fields) or len(vals)!=3:continue
        if all(rounded(v,names[drug][fields[k]]) for k,v in zip(keys,vals)):
            found.add(drug)
        else:errors.add('reference_value:'+drug)
    return sorted(errors|{'reference_missing:'+k for k in names.keys()-found})


def citation_checks(blocks):
    refs=[x['text'].strip() for x in blocks if x['type']=='ref']
    body=' '.join(x.get('text','') for x in blocks if x['type'] in ('p','list') and x.get('section')!='sources')
    nums=[re.match(r'\[(\d+)\]',x) for x in refs]
    if any(nums):
        ids=[int(x[1]) for x in nums if x]
        cited=[]
        for group in re.findall(r'\[([\d,–\- ]+)\]',body):
            for token in re.split(',',group):
                pair=re.fullmatch(r'\s*(\d+)(?:\s*[-–]\s*(\d+))?\s*',token)
                if not pair:return ['citation_review']
                a,b=int(pair[1]),int(pair[2] or pair[1])
                if b<a or b-a>len(refs):return ['citation_range']
                cited.extend(range(a,b+1))
        if not cited or set(cited)!=set(ids) or len(set(ids))!=len(refs):return ['citation_link']
        if any('인용순' in compact(x.get('text','')) for x in blocks) and list(dict.fromkeys(cited))!=ids:
            return ['citation_order']
    else:
        for ref in refs:
            name=re.match(r'[A-Za-z가-힣]+',ref)
            year=re.search(r'(?<!\d)(?:19|20)\d{2}(?!\d)',ref)
            if not name or not year or not re.search(name[0]+r'(?:\s+et\s+al\.)?[^.;]{0,26}'+year[0],body,re.I):
                return ['citation_review']
    return []

def science(text):
    rules={
      'gpu_count':r'GPU(?:가|를|는)?8(?:개|대)(?!의?리간드)|8(?:개|대)의?GPU(?!worker)',
      'tie_population':r'(?:3만|30,?000)(?:개|종)?(?:의|선별|후보|모집단|목록|내부|중|안|에서|에|내|구조|화합물){1,8}(?:(?!전체추론|2,?404,?139|다\.).){0,20}(?:191,?371|동점.{0,12}191,?371)',
      'absolute_cutoff':r'(?:p?IC50|절대활성도)(?:값|절대값|를|을|가|이|기준|의|은|는)*(?:[<>≤≥]?\d+(?:nM|이상|이하|미만|초과)?|절대값)(?:인|인경우|로|을|를|기준으로|화합물|종)*(?:제외|절단|필터)(?!하지|하지않|은없)',
      'qc_violations':r'Lipinski(?:조건|의|규칙|을|에서|위반|이|가|을|한|개수|수|은|는)*(?:1개|한개|3개)(?:를|를한|만|인|위반|한|으로|물질|인경우|1종|을){0,8}제외',
      'hia_boundary':r'HIA(?:가|는|값|=|:|이|의|예측값)*0\.50[9]?(?:은|는|로|가|이)?(?:임상적|임상|검증된|흡수|의|으로)*(?:경계|역치|기준치)(?!(?:선|수준|값)?(?:[이가]?아니|[이가]?아님|로볼수없))',
      'stereo_origin':r'703(?:건|개)?(?:\([0-9+건]+\))?(?:은|이|을|모두)*정규화(?:로|에서|때문|과정에서)(?:설명|발생|생성|추가|유발)|정규화(?:로|과정에서).{0,10}703건.{0,4}(?:발생|추가)',
      'audit_style':r'개인정보.{0,6}만들지않|과제지침을?준수|(?:strategy|leads|risk)표(?:\(|에서|에|는|와)',
      'internal':r'교수(?:님|자)?(?:이|가|께서)?제공|혼동금지|기술하지않으며|판독가능해야함|본문표에는넣지않는다|E-1inventory|receipt감사|Struktur|지침준수|보고서끝',
      'curation':r'IC50<1nM.{0,22}(?:강한|제외)|571(?:종|개)?.{0,6}중복제거전|중복제거전.{0,15}571종|570개(?:화합물)?(?:전부|모두)를?학습',
      'lipinski':r'2,?404,?139.{0,26}Lipinski(?:필터)?적용전|Lipinski(?:필터)?적용전.{0,12}2,?404,?139',
      'strategy':r'C(?:전략|strict|엄격).{0,12}2,?000개구성|37/2,?000.{0,3}2.34%|37/1,?582.{0,3}1.85%|2,?000개구성과A기존목록간중복은37개\(2.34%|B=A\+|B=0?\.75|A=0?\.60|[AB]=0?\.\d+[×*]?RF',
      'redock':r'-13\.431(?:~|-)-13\.440|-13\.440(?:~|-)-13\.431|4종모두새로도킹',
      'weights':r'모든시나리오.{0,15}도킹.{0,5}35%|도킹(?:총)?(?:가중치)?35/35/35',
      'failure_stage':r'GNINA(?:에)?(?:투입한|시도)150|150개(?:를|모두)GNINA에?투입|(?:42|838|841)건(?:은|모두)?GNINA(?:실행|프로세스)실패|GNINA가3D',
      'direction':r'D20024.{0,44}0\.829(?:kcal/mol)?(?:로|만큼|의|씩|점|\(|가|은){0,2}개선|(?<!CNN)Affinity(?:가|는)?(?:모두|전원|5/5|5개모두)개선|QC에서제외되어[^.]{0,12}비중복',
      'style':r'짧은목록|도킹친밀도|Affinity전원악화|parent농도범위갈등|파일의?수정시각|미확인정보를?만들지않|내부감사기록',
      'cnn_unit':r'(?:CNNaffinity|CNNa|CNNscore|CNNs)(?:의?단위|는|은|가|값|예측값|[:=(\[]|[+\-\d.]){0,20}kcal/mol(?!이?아니|이?아님)|(?:CNNaffinity|CNNa)[·,/와및]+Affinity(?:는|단위|[:(])*kcal/mol|(?<!CNN)Affinity(?:의?단위|는|[:(=])*pK',
      'delta_sign':r'Affinity_delta_lower_better|(?:Δ(?:Affinity)?|변화량)(?:=|:|은|는)(?:출발(?:분자|물질)?|seed)-(?:생성)?(?:후보|candidate)|D20024.{0,24}-0\.829|(?<!CNN)Affinity(?:의)?(?:Δ|변화량?)?(?:가|는|이|은)?(?:>0|양수|증가|양의값)(?:일때|이면|는|는곧|은|가|일수록|로|시|:|은곧)*개선|(?<!CNN)Affinity(?:의)?(?:Δ|변화량?)?(?:가|는|이|은)?(?:<0|음수|감소)(?:일때|이면|는|은|가|일수록|로|시|:)*악화',
      'dock_denominator':r'(?:골격|scaffold)(?:의|별|기준|성공|도킹|군|비율|률|수|은|는|이|가|각각|:|=|B군?){0,10}(?:64\.7|51\.2)%|(?:64\.7|51\.2)%(?:는|의|인|가)(?:성공군|실패군)?(?:골격|scaffold)(?:의)?(?:비율|성공률)|B군?(?:의)?(?:도킹)?성공률(?:은|:|=)?51\.2%|C군?(?:의)?(?:도킹)?성공률(?:은|:|=)?64\.7%',
      'inference_population':r'PARPi(?:-Predict)?(?:점수|모델)?(?:로|가|는|에서)(?:원본|전체|ChEMBL|입력|라이브러리|의)*(?:2,?897,?819|2,?776,?799|2,?404,?274|원본전체)(?:행|개|종|모두|전체|을|를|에|대해)*(?:추론|평가|예측)|(?:2,?897,?819|2,?776,?799|2,?404,?274|원본전체)(?:행|개|종|모두|전체|을|를|에|대해|에서|대상으로)*PARPi(?:-Predict)?(?:로|를|모델로|점수|의)*(?:추론|평가|예측|적용|산출)',
      'curation_count':r'(?:남은|남긴|나머지|최종|제외후|제외한뒤|제외하고,?)571(?:종|개|화합물)|571(?:종|개)parent각각에pIC50중앙값|570(?:개|종)화합물(?:을|로)(?:RF|모델을)?학습(?:하였다|했다)',
      'rank_definition':r'P\(x\).{0,18}(?:보다낮은|더낮은|미만인|보다작은).{0,16}(?:개수|화합물수|구조수|비율)',
      'hia_risk':r'HIA\)?(?:를|는|도|만|를포함해|예측\(.{0,10}\)을)(?:세|3개|독성|예측|원시|네번째|위험|지표|의|하나|중){1,9}(?:로|이다|다|에포함)(?!보지|사용하지|간주하지|보면안)',
      'reference_run':r'C-?3(?:의|단계의|에서)?(?:Olaparib)?재도킹|Olaparib.{0,12}C-?3에서재도킹',
      'match_population':r'(?:11/1,?009|10/1,?007|11종|10종)(?:\)|이|은|모두|가|개|과|는|의|구조|가운데){0,5}(?:출발(?:군|분자|구조)|seed)(?:와|과|에)(?:정확히)?(?:일치|중복)|(?:출발(?:군|분자|구조)|seed)(?:와|과)(?:의|정확히|일치|중복|한|구조|가|는|수|:|=)*(?:11/1,?009|10/1,?007|11종|10종)|(?:2,?897,?819행|원본전체)(?:전부|모두|전체|에서|을|와|과|에대해)*(?:구조대조|구조비교)(?:가가능|를완료|를수행)',
      'risk_max':r'R=(?:mean|avg|평균|min)\(|R=max\([^)]*HIA|0\.5\(R후보-R출발\)',
      'seed_column':r'_seed(?:열|칼럼|컬럼)(?!이없|은없|은CSV)|동일행의_seed',
      'measurement':r'(?:모든|전체)(?:수치|결과|값)(?:가|는|은|이)(?:모두|가상|모델|계산)*예측(?!(?:값|치)?이?아니|(?:값|치)?이?아님)',
      'match_denominator':r'(?<!\d)(?:11/1,?007|10/1,?009)(?!\d)',
      'risk_threshold':r'(?:위험플래그|플래그기준)(?:는|가|=|:|세위험중|하나라도|원시위험중)*(?:>0\.5|≥0\.6)|세(?:원시)?위험(?:값)?모두≤0\.5',
      'c3_stereo':r'정규화후이중결합(?:은|이)?2건으로(?:조정|감소)|사면체(?:입체)?미지정703건',
      'wrong_target':r'(?:2,?897,?819|2,?776,?799|2,?404,?274)(?:행|개)(?:에만|에대해|에모두|에)PARPi(?:-Predict)?(?:실제|모델|로)*추론|(?:ChEMBL)?원본전체(?:를|에)(?:PARPi(?:-Predict)?로?)?추론(?:했다|하였다|$)',
      'failure_attribution':r'GNINA(?:가|의|에서)(?:3D|입체)구조(?:를|생성에|준비에)*실패|SDF(?:불일치|구조불일치)60(?:건|개)(?:에서)?(?:모두|전부).{0,12}추가입체태그',
    }
    s=compact(text)
    errors=delta_checks(text)+[k for k,v in rules.items() if re.search(v,s,re.I)]
    if re.search(r'\b(?:literature|Struktur|Box)\b',re.sub(r'https?://\S+|\S+[/\\]\S+','',text)):
        errors.append('internal_language')
    return errors

def caption_checks(key,caption):
    if key=='RMSE' and re.search(r'ESOL|logS|용해도',caption,re.I):return ['rmse_task_review']
    if key not in ('leads','generated'):return []
    s=compact(caption)
    # Associate units with their own column, not a nearby score in the same caption.
    fields={'Affinity':r'(?<!CNN)Affinity','CNNaffinity':r'CNNaffinity|CNNa(?!ff)','CNNscore':r'CNNscore|CNNs(?!core)'}
    units={'Affinity':'kcal/mol','CNNaffinity':'pK','CNNscore':r'0[-~]1'}
    errors=[]
    for name,field in fields.items():
        if not re.search('(?:'+field+r')(?:(?!Affinity|CNN|kcal/mol|pK).){0,18}'+units[name],s,re.I):
            errors.append('caption_unit:'+key+':'+name)
    if key=='generated' and '_seed' in s:errors.append('seed_column')
    return errors

def manuscript_checks(m,spec):
    """Report block locations separately from the empirical input checks."""
    errors=[]
    for key in ('title','abstract'):
        errors.extend(key+':'+v for v in science(m[key]))
    for i,b in enumerate(m['blocks']):
        s=b.get('caption',b.get('text',''))
        issues=science(s)
        if b['type'] in ('table','figure'):issues+=caption_checks(b['id'],s)
        errors.extend(f'blocks[{i}]:'+v for v in issues)
    for kind in ('figure','table'):
        used=[b['id'] for b in m['blocks'] if b['type']==kind]
        if sorted(used)!=sorted(spec[kind+'s']):errors.append(kind+'_inventory')
    return errors

def definitions(text):
    """Check the report notation specified in verified_corrections, independently per medium."""
    s=compact(text).replace('×','').replace('*','').replace('＝','=')
    s=re.sub(r'([=+])\.',r'\g<1>0.',s)
    missing=[]
    if not re.search(r'Δ=(?:생성)?후보(?:물질|분자)?-출발(?:물질|분자|구조)?',s):missing.append('delta_definition')
    if not any(sorted(re.split('[,·/]',x.lower()))==['ames','dili','herg'] for x in re.findall(r'R=max\(([^)]{1,50})\)',s,re.I)):
        missing.append('risk_definition')
    if 'S=ΔRF+0.35ΔESOL+0.25ΔHIA+0.5(R출발-R후보)' not in s:missing.append('selection_formula')
    if 'S+0.2ΔCNNaffinity' not in s:missing.append('priority_formula')
    if not re.search(r'(?:D20024.{0,45}\+0\.829|\+0\.829.{0,18}D20024)',s):missing.append('D20024_delta')
    if not re.search(r'(?:PARPi(?:-Predict)?.{0,36}2,?404,?139|2,?404,?139.{0,36}PARPi(?:-Predict)?)',s,re.I):
        missing.append('eligible_inference')
    return missing

def audit(m,docfile,pdf,fixture=False):
    spec=manifest()
    d=Document(docfile)
    errors=[]; review=[]; locations=[]
    def check(ok,msg):
        if not ok: errors.append(msg)
    def enabled(e,tag):
        return any(x.get(qn('w:val')) not in ('0','false','off') for x in e.xpath('.//w:'+tag))
    blocks=m['blocks']
    ids=plan(m)
    abstract_chars=len(m['abstract'].strip())
    if not fixture:
        if not 600<=abstract_chars<=800:review.append('abstract_length:'+str(abstract_chars))
        errors.extend('json:'+x for x in manuscript_checks(m,spec))
        check(set(ids)>=set('intro models screen dock lead expand discussion sources'.split()),'plan:sections')
        errors.extend('json:'+x for x in citation_checks(blocks))
        review.extend(['citation_identity','model_scope_and_resources','delta_context','reference_interpretation','asset_repetition'])
        for i,b in enumerate(blocks):
            s=compact(b.get('text',''))
            if re.search(r'B=',s):
                near=blocks[max(i-1,0):i+2]
                linked=';'.join(x.get('text','') for x in near if x.get('section')==b['section'])
                if any(e!='formula:A' for e in formula_checks(linked)):
                    errors.append(f'json:blocks[{i}]:formula_link')
                    review.append(f'formula_not_verified:{i}')
        check(any(x['type']=='ref' for x in blocks),'references')
    paras=d.paragraphs
    text='\n'.join(x.text for x in paras if x.style.name!='Caption')
    for sec in d.sections:
        check(abs(sec.page_width.mm-210)<.2 and abs(sec.page_height.mm-297)<.2,'A4')
        check(all(abs(m.mm-w)<.5 for m,w in [(sec.left_margin,25),(sec.right_margin,25),(sec.top_margin,22),(sec.bottom_margin,22)]),'margins')
        check(any(re.search(r'\bPAGE\b',v) for v in sec.footer._element.xpath('.//w:fldSimple/@w:instr|.//w:instrText/text()')),'PAGE')
    check(not d._element.xpath('.//w:br[@w:type="page"]|.//w:pageBreakBefore[not(@w:val="0")]'),'page_break')
    def fonts(p,role):
        for r in p.runs:
            if not r.text.strip():continue
            n=size(p,r)
            check(n is not None and (n==11 if role=='body' else n>=9),role+'_font:'+str(n))
    for i,p in enumerate(paras):
        if i and not p.style.name.startswith('Heading'):fonts(p,'caption' if p.style.name=='Caption' else 'body')
    body=list(d.iter_inner_content())
    tables=[b for b in blocks if b['type']=='table']
    figs=[b for b in blocks if b['type']=='figure']
    check(len(tables)==len(d.tables),'table_count')
    check(len(figs)==len(d.inline_shapes),'figure_count')
    expected={'D1','D2'}
    embedded=set()
    for b,shape in zip(figs,d.inline_shapes):
        key=b['id']; asset=spec['figures'][key]
        rid=shape._inline.graphic.graphicData.pic.blipFill.blip.embed
        digest=hashlib.sha256(d.part.related_parts[rid].blob).hexdigest()
        check(digest==asset['sha256']==sha(path(asset['file'])),'image_hash:'+key)
        check(abs(shape.width.mm-asset['width_mm'])<.5,'picture_width:'+key)
        if digest==asset['sha256']: embedded.add(key)
    check(expected<=embedded,'required_structure')
    if not fixture:check(embedded==set(spec['figures']),'required_figures')
    for i,(b,t) in enumerate(zip(tables,d.tables),1):
        key=b['id']; preset=spec['tables'].get(key) or b['data']
        values=[[cell.text for cell in row.cells] for row in t.rows]
        check(values==[preset['columns'],*preset['rows']],'source_table:'+key)
        tw=t._tbl.xpath('./w:tblPr/w:tblW[@w:type="dxa"]/@w:w')
        check(len(tw)==1 and abs(float(tw[0])*25.4/1440-160)<.5,'table_width:'+key)
        check(not t.autofit and abs(sum(c.width.mm for c in t.columns)-160)<.5,'grid_width:'+key)
        check(enabled(t.rows[0]._tr,'tblHeader'),'repeat_header:'+key)
        for n,row in enumerate(t.rows):
            check(enabled(row._tr,'cantSplit'),'row_split:'+key)
            for j,c in enumerate(row.cells):
                check(j<len(preset['mm']) and abs(c.width.mm-preset['mm'][j])<.2 and abs(c.width.mm-t.columns[j].width.mm)<.2 and c.width.mm>=needed(c.text,not n),'cell_width:'+key)
                if atomic(c.text):check(enabled(c._tc,'noWrap'),'no_wrap:'+key)
                for p in c.paragraphs:fonts(p,'table')
    doc_text='\n'.join(d._element.xpath('.//w:t/text()'))
    errors.extend('docx:'+e for e in science(doc_text))
    counts={'figure':0,'table':0}
    offset=2
    check([p.text for p in paras[:2]]==[m['title'],m['abstract']],'title_abstract')
    captions=[]
    for b in blocks:
        k=b['type']; loc=dict(section=b['section'],kind=k,body_index=offset,id=b.get('id'))
        locations.append(loc)
        if offset>=len(body):errors.append('missing_block');break
        if k in counts:
            counts[k]+=1
            label=('그림' if k=='figure' else '표')+' '+str(counts[k])
            cap=label+'. '+b['caption']
            check(re.search(r'(?<![가-힣A-Za-z])'+label.replace(' ',r'\s*')+r'(?!\d)',text),'unreferenced:'+label)
            ci=offset+int(k=='figure')
            check(ci<len(body) and getattr(body[ci],'text','')==cap,'caption:'+label)
            if k=='figure':
                check(body[offset]._element.xpath('.//wp:inline') if not isinstance(body[offset],Table) else False,'figure_order')
                if b['id']=='delta':check(not re.search('CNNscore|CNNaffinity',cap,re.I),'delta_panels')
            else: check(offset+1<len(body) and isinstance(body[offset+1],Table),'table_order')
            captions.append((k,counts[k],cap,b,loc));offset+=2
        else:
            check(getattr(body[offset],'text',None)==b['text'],'text_order:'+str(offset));offset+=1
    check(offset==len(body),'block_count')
    pages=[];strings=[];images=[];lines=[]
    if pdf and pdf.is_file():
        with pymupdf.open(pdf) as opened:
            check(0<len(opened)<=20,'page_limit')
            for n,p in enumerate(opened,1):
                s=p.get_text()
                strings.append(s)
                errors.extend('pdf:'+e for e in science(s))
                check(abs(p.rect.width-595)<2 and abs(p.rect.height-842)<2,'PDF_A4')
                check(any(w[4]==str(n) and w[1]>780 for w in p.get_text('words')),'pdf_page_number:'+str(n))
                boxes=[x for x in p.get_text('blocks') if x[1]<785]
                pics=p.get_image_info()
                images.append(pics)
                bottom=max([0]+[x[3] for x in boxes]+[x['bbox'][3] for x in pics])
                if bottom<420:review.append('space:'+str(n))
                pages.append(dict(page=n,images=len(pics),bottom=round(bottom),visual='pending'))
                lines.append([(compact(w[4]),w[:4]) for w in p.get_text('words') if w[1]<785])
        for b,loc in zip(blocks,locations):
            if 'text' in b:
                hits=[i+1 for i,s in enumerate(strings) if compact(b['text'])[:22] in compact(s)]
                if len(hits)==1:loc['page']=hits[0]
                else: review.append('locate:'+str(loc['body_index']))
        seen_pictures=[]
        for k,n,cap,b,loc in captions:
            hits=[i for i,s in enumerate(strings) if compact(cap) in compact(s)]
            check(len(hits)==1,'pdf_caption:'+cap[:20])
            if not hits:continue
            page=hits[0];loc['page']=page+1
            if k=='figure':
                seen_pictures.append(page)
                check(len(images[page])>=seen_pictures.count(page),'detached_image:'+b['id'])
                continue
            t=spec['tables'].get(b['id']) or b['data']
            cursor=page;last=-1
            for row in t['rows']:
                found=False
                for pi in range(cursor,len(lines)):
                    for s,box in lines[pi]:
                        if not compact(row[0]).startswith(s) or (pi==cursor and box[1]<=last+1):continue
                        band=['']*len(row)
                        for v,r in lines[pi]:
                            if abs(r[1]-box[1])>=3:continue
                            x=(r[0]+r[2])/2*25.4/72-24
                            for j,w in enumerate(t['mm']):
                                if 0<=x<w:
                                    band[j]+=v
                                    break
                                x-=w
                        if band[0]==compact(row[0]) and all(compact(x)==band[j] for j,x in enumerate(row) if atomic(x)):
                            if pi>cursor or last<0:
                                check(all(compact(h) in compact(strings[pi]) for h in t['columns']),'pdf_header:'+b['id'])
                                if last<0:check(pi==page,'detached_table:'+b['id'])
                            cursor,last=pi,box[1];found=True;break
                    if found:break
                check(found,'pdf_row_or_token:'+b['id']+':'+row[0])
            loc['end_page']=cursor+1
        if len(pages)>14:review.append('compression')
    else: review.append('PDF missing')
    if not fixture:
        prose='\n'.join([m['title'],m['abstract']]+[b.get('text',b.get('caption','')) for b in blocks])
        for source,s in [('json',prose),('docx',doc_text),('pdf','\n'.join(strings))]:
            if s:
                errors.extend(source+':'+x for x in definitions(s)+formula_checks(s)+drug_checks(s))
        required=['2,872','605','571','570','476','47','250','375','0.824','2,897,819','2,776,799','121,020','2,404,139','191,371','18,486','30,000','1,582','1,877','1,963','647','512','838','841','703','705','701','1,159','0.973','0.955','3,000','2,361','1,009','1,007','997','150','108','42','+0.829']
        if 'flow' in embedded:
            # The two flow rows are raster data checked by hash, not PDF text.
            required=[v for v in required if v not in ('2,404,139','3,000','2,361','1,009','1,007','997','1,159')]
        required+=sum((spec['figures'][k]['ids'] for k in expected),[])
        required+=['0.7717','0.9309','0.9644','0.3333','0.6489','1.006','0.707','-13.440','-13.414','37','2.34%']
        if 'RMSE' not in embedded:required+=['1.156','1.575','0.640','0.910','1.304']
        if 'weights' not in [b['id'] for b in tables]:required+=['35%','40%','30%']
        for source,s in [('docx',doc_text),('pdf','\n'.join(strings))]:
            if not s:continue
            plain=compact(s).replace(',','')
            for v in required:
                if v.replace(',','') not in plain:errors.append(source+':value:'+v)
    review.extend(e for e in errors if 'formula:' in e or 'citation_review' in e)
    return dict(automatic='fail' if errors else 'pass' if pages else 'partial',overall='fail' if errors else 'partial',errors=sorted(set(errors)),review=review,abstract_chars=abstract_chars,counts=counts,pages=pages,locations=locations,plan=m['plan'],docx_sha256=sha(docfile),pdf_sha256=sha(pdf) if pages else None,manual=['science','coverage','style','readability','compression','evidence'])

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for k in ['manuscript','docx','pdf','result']:parser.add_argument(k)
    a=parser.parse_args()
    result=audit(load(path(a.manuscript)),path(a.docx),path(a.pdf))
    dest=path(a.result)
    if dest.suffix!='.json' or dest.exists():raise FileExistsError(dest)
    save(dest,result)
    if result['pages']:
        folder=dest.with_suffix('.pages')
        folder.mkdir()
        with pymupdf.open(path(a.pdf)) as pages:
            for i,p in enumerate(pages,1):
                p.get_pixmap(matrix=pymupdf.Matrix(2,2)).save(folder/f'{i:02}.png')
    print(result['automatic'],result['errors'])
    raise SystemExit(int(bool(result['errors'])))
