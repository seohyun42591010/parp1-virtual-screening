"""Read-only, stdlib-only dry run of the saved report inputs.

Run at repository root: python skill/scripts/verify_report_inputs.py
Optional: --output experiment/e3_5/input_verification.json (writes only this result file).
"""
import argparse
import csv
import json
import struct
import hashlib
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def csv_rows(rel):
    with (ROOT / rel).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def png_size(path):
    with path.open("rb") as f:
        h = f.read(24)
    if h[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("invalid PNG")
    return struct.unpack(">II", h[16:24])


def file_integrity(path):
    """Check PNG container integrity and return its SHA256."""
    import zlib
    digest = hashlib.sha256()
    with path.open("rb") as f:
        data = f.read()
    digest.update(data)
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("invalid PNG signature")
    pos = 8
    seen_iend = False
    while pos < len(data):
        if pos + 12 > len(data): raise ValueError("truncated PNG chunk")
        length = struct.unpack(">I", data[pos:pos+4])[0]
        end = pos + 12 + length
        if end > len(data): raise ValueError("truncated PNG payload")
        ctype = data[pos+4:pos+8]
        payload = data[pos+8:pos+8+length]
        crc = struct.unpack(">I", data[pos+8+length:end])[0]
        if zlib.crc32(ctype + payload) & 0xffffffff != crc:
            raise ValueError("PNG CRC mismatch")
        pos = end
        if ctype == b"IEND":
            seen_iend = True
            if pos != len(data): raise ValueError("trailing data after PNG IEND")
            break
    if not seen_iend: raise ValueError("missing PNG IEND")
    return digest.hexdigest()


checks = []
def add(name, status, observed, evidence):
    checks.append(dict(name=name, status=status, observed=observed, evidence=evidence))


def read(rel):
    return json.loads((ROOT/rel).read_text(encoding="utf-8-sig"))


def check_assets():
    prefix="experiment/e3_3/"
    src=read(prefix+"source_checks.json")
    spec=read(prefix+"figure_table_manifest.json")
    prov=read(prefix+"asset_provenance.json")
    tables=read(prefix+"table_sources.json")
    bad=[]; omitted=[]
    def match(rel,digest,local=False):
        p=(ROOT/rel).resolve()
        if not p.is_relative_to(ROOT) or Path(rel).is_absolute():
            bad.append(rel)
        elif local and not p.is_file():
            omitted.append(rel)
        elif not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=digest:
            bad.append(rel)
    def original(rel):
        return rel.startswith(('experiment/generation/d2/full/','experiment/activity/b1/')) or rel.endswith('.sdf')
    match(prefix+"figure_table_manifest.json",prov["manifest_sha256"])
    figures=spec["figures"]
    if set(figures)!={'D1','D2','pose','delta','flow','RMSE'} or not all(v["required"] is True for v in figures.values()):
        bad.append("figure set")
    if sorted(x["id"] for x in prov["assets"])!=sorted(figures):bad.append("provenance set")
    for a in prov["assets"]:
        f=figures[a["id"]]
        p=ROOT/a["file"]
        if (not p.is_file() or f["file"]!=a["file"] or not (ROOT/a['code']).is_file()
            or list(png_size(p))!=f["pixels"] or f["width_mm"]!=160
            or not set(f["sources"])<=a["sources"].keys()
            or not file_integrity(p)==a["sha256"]==f["sha256"]):
            bad.append(a["file"])
        for rel,digest in a["sources"].items():match(rel,digest,original(rel))
    for rel,digest in src["source_sha256"].items():match(rel,digest,original(rel))
    for rel,digest in tables.items():match(rel,digest)
    t=spec["tables"]
    if set(t)!={'leads','generated','weights','strategy','failures','risk','seeds'} or any(s not in tables for v in t.values() for s in v['sources']):
        bad.append('table sources')
    ids={r['candidate_id']:r['smiles'] for r in csv_rows('experiment/e1/candidate_summary.csv')}
    for k,rel,col,tab in [('D1','d1/final_candidates','parent_smiles','leads'),('D2','d2_1/candidate_comparison','candidate_smiles','generated')]:
        rs=csv_rows('experiment/'+rel+'.csv')
        if not figures[k]['ids']==[r['candidate_id'] for r in rs]==[r[0] for r in t[tab]['rows']] or any(ids[r['candidate_id']]!=r[col] for r in rs):
            bad.append(k+' ID/SMILES')
    if [int(row[2]) for row in t['failures']['rows']]!=[636,69,60,73,3] or t['weights']['rows'][0][1:]!=['35','40','30'] or t['seeds']['rows']!=[list(map(str,r)) for r in src['seed_totals']]:
        bad.append('preset values')
    add('e3_3_assets','fail' if bad else 'pass',dict(figures=len(figures),tables=len(t),failed=bad,identities=len(ids)),[prefix+'asset_provenance.json',prefix+'table_sources.json'])
    add('e3_3_local_originals','partial' if omitted else 'pass',sorted(set(omitted)),[prefix+'source_checks.json'])


def run():
    # Historical writing prompts are never report inputs. Retain all source checks.
    required=sorted(set(read("experiment/e3_3/submission_paths.json")) | {
        "skill/SKILL.md","skill/references/e3_3_render_and_quality.md",
        "skill/references/evidence_map.md","skill/references/figures_and_tables.md",
        "skill/references/reproducibility.md","skill/scripts/render_docx.py",
        "skill/scripts/verify_report_output.py","experiment/e3_3/solar_rebuild_instructions.md",
        "experiment/e3_3/verified_corrections.md","experiment/e3_3/report_blueprint.md",
        "experiment/e3_3/content_checklist.md","experiment/e3_1/reference_recheck.md",
        "experiment/e2_1/verified_references.md"})
    blocked=[p for p in required if p.startswith(("report/","experiment/e3_3/archive/")) or Path(p).name in
             {"plan.json","manuscript.json","generate_report.py","write_manuscript.py","quality_review_record.md"}]
    add("independent_inputs","fail" if blocked else "pass",blocked,["experiment/e3_3/submission_paths.json"])
    missing = [p for p in required if not (ROOT/p).is_file()]
    add("required_paths", "fail" if missing else "pass", dict(total=len(required), missing=missing), required)
    if missing:
        return
    check_assets()
    metrics = {r["id"]: r for r in csv_rows("experiment/e1/key_results.csv")}
    expected = {"source_rows":2897819,"parent_preprocess_valid_rows":2776799,"eligible_unique_parents":2404139,"c1_shortlist":30000,"c1_score_1_ties":191371,"c1_shortlist_scaffolds":18486,"c3_targets":2000,"c3_success":1159,"c3_failure":841,"d2_attempts":3000,"d2_valid":2361,"d2_unique":1009,"d2_eligible_unique":1007,"d2_original_matches_all":11,"d2_original_matches_eligible":10,"d2_eligible_original_nonmatch":997,"d2_predicted":1007,"d2_selected":150,"d2_dock_success":108,"d2_final":5}
    wrong = {k: dict(expected=v, actual=metrics.get(k,{}).get("value")) for k,v in expected.items() if k not in metrics or float(metrics[k]["value"]) != v}
    add("e1_funnel_metrics", "fail" if wrong else "pass", wrong or "20 frozen aggregate values agree", ["experiment/e1/key_results.csv"])
    c1=json.loads((ROOT/"experiment/c1/validation.json").read_text(encoding="utf-8"))["full"]
    b11=json.loads((ROOT/"experiment/b1_1/validation.json").read_text(encoding="utf-8"))
    a3=json.loads((ROOT/"experiment/docking/a3/validation.json").read_text(encoding="utf-8"))
    c3=json.loads((ROOT/"experiment/c3/selection_manifest.json").read_text(encoding="utf-8"))
    c31=json.loads((ROOT/"experiment/c3_1/validation.json").read_text(encoding="utf-8"))
    d1val=json.loads((ROOT/"experiment/d1/validation.json").read_text(encoding="utf-8"))
    source_observed=dict(c1_counts=c1["counts"], top_ties=c1["top_score_ties"], shortlist_scaffolds=c1["shortlist_scaffold_groups"], parpi_adjusted=b11["parpi_adjusted"]["rows"], parpi_ap=b11["parpi_adjusted"]["average_precision"], rf_rmse=b11["baseline"]["morgan_rf"]["test"]["rmse"], chemprop_rmse=b11["chemprop"]["test"]["rmse"], esol_rmse=b11["esol_mlp"]["metrics"]["test"]["rmse"], redock_range=a3["top1_range_A"], c3_counts=c3["counts"], c3_success=c31["success"], c3_failed=c31["failed"], d1_scaffolds=d1val["final_scaffolds"], d1_max_tanimoto=d1val["max_final_pairwise_tanimoto"])
    source_ok = (c1["counts"]["source_rows"]==2897819 and c1["counts"]["eligible_unique"]==2404139 and c1["top_score_ties"]==191371 and c1["shortlist_scaffold_groups"]==18486 and b11["parpi_adjusted"]["rows"]==375 and abs(b11["baseline"]["morgan_rf"]["test"]["rmse"]-1.005817239)<1e-6 and abs(b11["chemprop"]["test"]["rmse"]-1.303842286)<1e-6 and abs(b11["esol_mlp"]["metrics"]["test"]["rmse"]-0.706828684)<1e-6 and a3["top1_range_A"][0]>1.0 and a3["top1_range_A"][1]<1.03 and c3["counts"]["B"]==1000 and c3["counts"]["C"]==1000 and c31["success"]==1159 and c31["failed"]==841 and d1val["final_scaffolds"]==6 and d1val["max_final_pairwise_tanimoto"]==0.25)
    add("source_crosschecks", "pass" if source_ok else "fail", source_observed, ["experiment/c1/validation.json", "experiment/b1_1/validation.json", "experiment/docking/a3/validation.json", "experiment/c3/selection_manifest.json", "experiment/c3_1/validation.json", "experiment/d1/validation.json"])
    d1 = [r for r in csv_rows("experiment/e1/candidate_summary.csv") if r["phase"]=="D-1"]
    d2 = [r for r in csv_rows("experiment/e1/candidate_summary.csv") if r["phase"]=="D-2"]
    exp_d1 = {"C3B0014","C3B0019","C3B0751","C3C0238","C3C0251","C3C0277"}
    exp_d2 = {"D20001","D20002","D20003","D20007","D20024"}
    identity_ok = len(d1)==6 and len(d2)==5 and {r["candidate_id"] for r in d1}==exp_d1 and {r["candidate_id"] for r in d2}==exp_d2 and all(r["smiles"] and r["seed_id"] for r in d2)
    add("candidate_identity", "pass" if identity_ok else "fail", dict(d1=[r["candidate_id"] for r in d1], d2={r["candidate_id"]:r["seed_id"] for r in d2}), ["experiment/e1/candidate_summary.csv"])
    cmp = csv_rows("experiment/d2_1/candidate_comparison.csv")
    cby = {r["candidate_id"]:r for r in cmp}
    match = all(r["smiles"]==cby[r["candidate_id"]]["candidate_smiles"] and r["seed_id"]==cby[r["candidate_id"]]["seed_id"] for r in d2)
    directions = dict(rf=sum(float(r["RF_delta"])>0 for r in cmp), esol=sum(float(r["ESOL_delta"])>0 for r in cmp), affinity_worse=sum(float(r["Affinity_candidate"])>float(r["Affinity_seed"]) for r in cmp), cnnscore=sum(float(r["CNNscore_delta"])>0 for r in cmp), cnnaffinity=sum(float(r["CNNaffinity_delta"])>0 for r in cmp))
    d24 = cby["D20024"]
    direction_ok = match and directions==dict(rf=5,esol=4,affinity_worse=5,cnnscore=4,cnnaffinity=1) and abs((float(d24["Affinity_candidate"])-float(d24["Affinity_seed"]))-0.82885)<1e-4
    add("d2_direction_and_smiles", "pass" if direction_ok else "fail", dict(match=match, directions=directions, d20024_affinity_candidate_minus_seed=float(d24["Affinity_candidate"])-float(d24["Affinity_seed"])), ["experiment/e1/candidate_summary.csv", "experiment/d2_1/candidate_comparison.csv"])
    latest=json.loads((ROOT/"experiment/e3_1/figure_table_manifest.json").read_text(encoding="utf-8"))
    def manifest_path(item): return item.get("file")
    selected = latest.get("selected_figures", [])
    mandatory=[x for x in latest["figures"] if x["status"]=="required"]
    used_paths={manifest_path(x) for x in selected}
    if any(not p for p in used_paths):
        add("e3_1_figures", "fail", {"error":"selected figure missing file path"}, ["experiment/e3_1/figure_table_manifest.json"])
    else:
        checks=[]; failures=[]; warnings=[]
        def check_figure(item, required):
            rel=manifest_path(item); p=ROOT/rel
            result={"id":item.get("id"),"file":rel,"required":required}
            try:
                size=png_size(p); sha=file_integrity(p)
                result.update(pixels=size,sha256=sha,integrity="pass")
                result["dimensions_pass"]=size[0]>=900 and size[1]>=450
                if not result["dimensions_pass"]: result["error"]="PNG smaller than 900x450"
            except (OSError,ValueError) as e:
                result.update(integrity="fail",error=str(e))
            checks.append(result)
            if result.get("integrity")!="pass" or not result.get("dimensions_pass",False):
                if required: failures.append(result)
                else: warnings.append(result)
        for item in mandatory: check_figure(item, True)
        for item in latest["figures"]:
            status=item["status"]
            if status in ("recommended","optional","optional_table_preferred") and manifest_path(item) in used_paths:
                check_figure(item, False)
        # Recommended figures are preferred but a text/table alternative is valid if its cited evidence exists.
        alternatives=[]
        for item in latest["figures"]:
            if item["status"]!="recommended" or manifest_path(item) in used_paths: continue
            sources=item.get("source_data",[])
            missing=[s for s in sources if not (ROOT/s).is_file()]
            alternatives.append({"id":item.get("id"),"status":"not_selected","source_data_present":not missing,"missing_sources":missing})
            if missing: failures.append(alternatives[-1])
            else: warnings.append(alternatives[-1])
        table_checks=[]
        for t in latest.get("tables",[]):
            status=t.get("status")
            if status not in ("required","recommended","selected","alternative_required"): continue
            sources=t.get("source_data",[])
            missing=[s for s in sources if not (ROOT/s).is_file()]
            tc={"id":t.get("id"),"status":status,"source_data":sources,"missing_sources":missing,"valid":not missing}
            table_checks.append(tc)
            if missing: failures.append(tc)
        for item in latest["figures"]:
            status=item["status"]
            if status in ("optional_table_preferred","replace_with_compact_table"):
                sources=item.get("source_data",[])
                missing=[s for s in sources if not (ROOT/s).is_file()]
                tc={"id":item.get("id"),"status":status,"source_data":sources,"missing_sources":missing,"valid":not missing}
                table_checks.append(tc)
                if missing: failures.append(tc)
        status="fail" if failures else "partial" if warnings else "pass"
        add("e3_1_figures",status,{"required_figures":checks[:len(mandatory)],"selected_figure_integrity":checks[len(mandatory):],"recommended_not_selected":alternatives,"table_evidence":table_checks,"warnings":warnings,"failures":failures,"legacy_manifest_ignored":True},["experiment/e3_1/figure_table_manifest.json"])
    provenance=json.loads((ROOT/"experiment/e3_1/asset_provenance.json").read_text(encoding="utf-8"))
    import hashlib
    def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
    hashed=all(sha(ROOT/x["file"])==x["sha256"] and all(sha(ROOT/s["file"])==s["sha256"] for s in x["sources"]) for x in provenance["assets"])
    add("e3_1_figure_provenance", "pass" if hashed and len(provenance["assets"])==3 else "fail", dict(n=len(provenance["assets"]),hashes_match=hashed), ["experiment/e3_1/asset_provenance.json"])
    cur=json.loads((ROOT/"experiment/b1/curation_metrics.json").read_text(encoding="utf-8"))
    strat=json.loads((ROOT/"experiment/c2_1/selection_comparison.json").read_text(encoding="utf-8"))
    bench_a=json.loads((ROOT/"experiment/benchmark/b2/dock_A/summary.json").read_text(encoding="utf-8"))
    bench_b=json.loads((ROOT/"experiment/benchmark/b2/dock_B/summary.json").read_text(encoding="utf-8"))
    e31_ok=(cur["raw_activities"]==2872 and cur["eligible_activities"]==605 and cur["curated_unique_compounds"]==570 and cur["unique_scaffold_groups"]==250 and cur["split_counts"]=={"train":476,"test":47,"val":47} and not cur["scaffold_leakage"] and strat["method"]["B"].startswith("RF .60 + ESOL .12 + HIA .08") and bench_a["workers"]==1 and bench_b["workers"]==2 and abs(bench_a["wall_s"]-45.313)<.001 and abs(bench_b["wall_s"]-29.579)<.001 and bench_a["success"]==bench_b["success"]==8)
    add("e3_1_source_crosschecks", "pass" if e31_ok else "fail", dict(b1=cur,strategy_method=strat["method"],dock_seconds=[bench_a["wall_s"],bench_b["wall_s"]]), ["experiment/b1/curation_metrics.json","experiment/c2_1/selection_comparison.json","experiment/benchmark/b2/dock_A/summary.json","experiment/benchmark/b2/dock_B/summary.json"])
    c1config=json.loads((ROOT/"configs/c1_screening.json").read_text(encoding="utf-8"))
    d1config=json.loads((ROOT/"configs/d1_selection.json").read_text(encoding="utf-8"))
    reasons={r["reason"]:int(r["count"]) for r in csv_rows("experiment/c3_1/failure_reasons.csv")}
    lip=c1config["preprocess"]["lipinski"]
    weights=d1config["weights"]
    critical_ok=(all(s in lip for s in ("MW<=500","HBD<=5","HBA<=10","logP<=5","violations<=1")) and reasons=={"ETKDG_embed_failed":73,"SDF_structure_mismatch":60,"unassigned_double_bond_stereo":69,"unassigned_tetrahedral_stereo":636,"output_validation_invalid_pose_sdf":3} and abs(sum(weights["base"].values())-1)<1e-8 and abs(sum(weights["activity"].values())-1)<1e-8 and abs(sum(weights["toxicity"].values())-1)<1e-8 and weights["base"]["top1_CNNaffinity"]==.20 and weights["base"]["rf_pic50"]==.30)
    add("e3_1_lipinski_failures_weights", "pass" if critical_ok else "fail", dict(lipinski=lip,reasons=reasons,weights=weights), ["configs/c1_screening.json","configs/d1_selection.json","experiment/c3_1/failure_reasons.csv"])
    # The original full D-2 directory is deliberately Git-ignored. Its absence
    # cannot invalidate a report built from the compact E-1 evidence tables.
    raw = ROOT/"experiment/generation/d2/full/summary.json"
    if raw.is_file():
        s=json.loads(raw.read_text(encoding="utf-8"))
        ok=all(s[k]==v for k,v in [("generation_attempts",3000),("valid",2361),("unique",1009),("eligible_unique",1007),("predicted",1007),("dock_attempted",150),("dock_success",108),("final_candidates",5)])
        add("optional_d2_original", "pass" if ok else "fail", "local full summary cross-check" if ok else s, ["experiment/generation/d2/full/summary.json"])
        norm=csv_rows("experiment/generation/d2/full/normalized.csv")
        novelty=json.loads((ROOT/"experiment/generation/d2/full/novelty.json").read_text(encoding="utf-8"))
        final=csv_rows("experiment/generation/d2/full/final_candidates.csv")
        conn_by_iso={r["structure_key"]:r["connectivity_key"] for r in norm if r["structure_key"]}
        iso_matches=set(novelty["isomeric_matches"])
        conn_matches=set(novelty["connectivity_matches"])
        f_iso={r["structure_key"] for r in final}
        f_conn={conn_by_iso[r["structure_key"]] for r in final}
        novel_ok=len(iso_matches)==11 and len(conn_matches)==11 and len(f_iso)==5 and not(f_iso&iso_matches) and not(f_conn&conn_matches)
        add("optional_d2_final_novelty_keys", "pass" if novel_ok else "fail", dict(isomeric_source_matches=len(iso_matches), connectivity_source_matches=len(conn_matches), final_isomeric_matches=len(f_iso&iso_matches), final_connectivity_matches=len(f_conn&conn_matches)), ["experiment/generation/d2/full/normalized.csv", "experiment/generation/d2/full/novelty.json", "experiment/generation/d2/full/final_candidates.csv"])
    else:
        add("optional_d2_original", "partial", "Git-ignored full run absent; use E-1 derived tables and record limitation", ["experiment/e1/validation.json", "experiment/e1/key_results.csv"])
    models = csv_rows("experiment/e1/model_inventory.csv")
    present = {r["model"] for r in models}
    add("model_inventory", "pass" if len(models)==7 and "REINVENT4 Mol2Mol" in present else "fail", dict(n=len(models), models=sorted(present)), ["experiment/e1/model_inventory.csv"])
    admet=json.loads((ROOT/"experiment/a2/model_manifest.json").read_text(encoding="utf-8"))["models"]["admet_ai"]
    add("admet_provenance_correction", "partial" if "output_semantics" in admet else "fail", "E-1 inventory points to a2_1; authoritative output_semantics is experiment/a2/model_manifest.json/models.admet_ai", ["experiment/e1/model_inventory.csv", "experiment/a2/model_manifest.json", "skill/references/evidence_map.md"])
    add("docx_and_render", "not_tested", "Report generation and rendering intentionally deferred", ["skill/SKILL.md"])


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output", help="Optional JSON result path under repository root")
    args=parser.parse_args()
    try:
        run()
    except (OSError,ValueError,KeyError,TypeError,IndexError,struct.error) as e:
        add('input_error','fail',str(e).replace(str(ROOT),'.'),[])
    result=dict(status="fail" if any(c["status"]=="fail" for c in checks) else "partial" if any(c["status"]=="partial" for c in checks) else "pass", checks=checks)
    out=json.dumps(result,ensure_ascii=False,indent=2)
    if args.output:
        target=(ROOT/args.output).resolve()
        if not target.is_relative_to(ROOT):
            raise SystemExit("output path must stay under repository root")
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(out,encoding="utf-8")
    print(out)
    raise SystemExit(int(result['status']=='fail'))
