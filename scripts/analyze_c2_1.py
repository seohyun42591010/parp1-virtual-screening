"""Read-only C-2 analysis; writes only C-2.1 artifacts and never runs a model."""
import csv
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "experiment/activity/c2/full"
OUT = ROOT / "experiment/c2_1"
ACT = ROOT / "experiment/activity/c2_1"
FIG = ROOT / "experiment/figures/c2_1"
for p in (OUT, ACT, FIG):
    p.mkdir(parents=True, exist_ok=True)
TOX = ["admet_AMES", "admet_hERG", "admet_DILI"]
KEY = ["rf_pic50", "esol_mlp_log_mol_l", "admet_Solubility_AqSolDB", "admet_HIA_Hou"]
DESCRIPTORS = ["admet_molecular_weight", "admet_logP", "admet_tpsa", "admet_hydrogen_bond_acceptors", "admet_hydrogen_bond_donors"]
THRESHOLDS = [0.3, 0.5, 0.7, 0.9]

def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1048576), b""):
            h.update(b)
    return h.hexdigest()

def save(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf8")

def pick(d, count, used, scaffold_count):
    # Same 80/20 priority/novel-scaffold rule and per-scaffold cap as C-2.
    target_ranked = round(count * 0.8)
    result = []
    for i in d.index:
        sc = d.at[i, "scaffold_group"]
        if i not in used and scaffold_count.get(sc, 0) < 2:
            result.append(i); used.add(i); scaffold_count[sc] = scaffold_count.get(sc, 0) + 1
            if len(result) >= target_ranked:
                break
    for i in d.index:
        if len(result) >= count:
            break
        sc = d.at[i, "scaffold_group"]
        if i not in used and scaffold_count.get(sc, 0) == 0:
            result.append(i); used.add(i); scaffold_count[sc] = 1
    for i in d.index:
        if len(result) >= count:
            break
        sc = d.at[i, "scaffold_group"]
        if i not in used and scaffold_count.get(sc, 0) < 2:
            result.append(i); used.add(i); scaffold_count[sc] = scaffold_count.get(sc, 0) + 1
    return result

def selected(d, strategy, eligible=None):
    pool = d if eligible is None else d.loc[eligible].copy()
    if eligible is not None:
        pool = pool.sort_values(["priority_a", "rank", "parent_smiles"], ascending=[False, True, True]).reset_index(drop=True)
    elif strategy == "B":
        pool = pool.sort_values(["priority_b", "rank", "parent_smiles"], ascending=[False, True, True]).reset_index(drop=True)
    else:
        pool = pool.sort_values(["priority_a", "rank", "parent_smiles"], ascending=[False, True, True]).reset_index(drop=True)
    used, sc = set(), {}
    p = pick(pool, 1000, used, sc)
    r = pick(pool, 1000, used, sc)
    primary = pool.loc[p].copy(); reserve = pool.loc[r].copy()
    primary["candidate_group"] = "primary"; reserve["candidate_group"] = "reserve"
    return primary, reserve

def describe(frame, name):
    arr = frame[TOX].to_numpy(float)
    count = (arr >= 0.5).sum(axis=1)
    rows = []
    for col in TOX:
        s = frame[col]
        rows.append({"cohort": name, "endpoint": col.removeprefix("admet_"), "n": len(s), "min": s.min(), "q1": s.quantile(.25), "mean": s.mean(), "median": s.median(), "q3": s.quantile(.75), "max": s.max(), "ge_0_5_count": int((s >= .5).sum()), "ge_0_5_fraction": (s >= .5).mean()})
    counts = {"cohort": name, "n": len(frame), "at_least_1": int((count >= 1).sum()), "at_least_2": int((count >= 2).sum()), "all_3": int((count == 3).sum()), "none": int((count == 0).sum())}
    return rows, counts

def summary(frame, name, base_ids):
    arr = frame[TOX].to_numpy(float)
    flags = (arr >= .5).any(axis=1)
    ids = set(frame.parent_smiles)
    numeric = {c: {"median": float(frame[c].median()), "q1": float(frame[c].quantile(.25)), "q3": float(frame[c].quantile(.75))} for c in KEY}
    return {"strategy": name, "n": len(frame), "primary": int((frame.candidate_group == "primary").sum()), "reserve": int((frame.candidate_group == "reserve").sum()), "review_count": int(flags.sum()), "review_fraction": float(flags.mean()) if len(frame) else None, "all_three_below_0_5": int((arr < .5).all(axis=1).sum()), "unique_scaffolds": int(frame.scaffold_group.nunique()), "overlap_with_existing_count": len(ids & base_ids), "overlap_with_existing_fraction": len(ids & base_ids) / len(ids) if ids else None, "known_parpi_activity_count": int(frame.known_PARPI_activity.sum()), "official_upstream_train_overlap_count": int(frame.official_upstream_train_overlap.sum()), "curated_train_overlap_count": int(frame.curated_train_overlap.sum()), "curated_val_or_test_overlap_count": int(frame.curated_val_test_overlap.sum()), "metrics": numeric}

def main():
    manifest = json.loads((SOURCE / "run_manifest.json").read_text())
    complete = json.loads((SOURCE / "complete.json").read_text())
    selection = json.loads((SOURCE / "selection_manifest.json").read_text())
    assert manifest["status"] == "complete" and manifest["parts_complete"] == 938 and manifest["total"] == complete["rows"] == 30000
    assert manifest["identity"] == complete["identity"]
    pred_path = SOURCE / "predictions.csv"
    assert sha(pred_path) == complete["predictions_sha256"] == selection["prediction_sha256"]
    part_rows = 0; part_hashes = []
    for i in range(938):
        part = SOURCE / f"part_{i:05d}.csv"
        receipt = json.loads(part.with_suffix(".json").read_text())
        assert receipt["identity"] == complete["identity"] and receipt["sha256"] == sha(part)
        assert receipt["rows"] == (16 if i == 937 else 32)
        part_rows += receipt["rows"]
        part_hashes.append(receipt["sha256"])
    assert part_rows == 30000
    d = pd.read_csv(pred_path)
    assert len(d) == 30000 and d.parent_smiles.is_unique and d["rank"].is_unique and d["rank"].sort_values().tolist() == list(range(1, 30001))
    assert not d.isna().any().any() and len(d.columns) == 115
    assert d[TOX].ge(0).all().all() and d[TOX].le(1).all().all()
    assert all(c in d for c in [f"{t}_drugbank_approved_percentile" for t in TOX])
    prior_p = pd.read_csv(SOURCE / "primary_1000.csv"); prior_r = pd.read_csv(SOURCE / "reserve_1000.csv")
    assert len(prior_p) == len(prior_r) == 1000 and not set(prior_p.parent_smiles) & set(prior_r.parent_smiles)
    for existing in (prior_p, prior_r):
        merged = existing.merge(d[["parent_smiles"] + TOX], on="parent_smiles", suffixes=("_listed", "_source"), validate="one_to_one")
        assert len(merged) == 1000
        for t in TOX:
            assert np.allclose(merged[f"{t}_listed"], merged[f"{t}_source"], atol=1e-7)
    prior = pd.concat([prior_p.assign(candidate_group="primary"), prior_r.assign(candidate_group="reserve")], ignore_index=True)
    prior_flags = prior[TOX].ge(.5).any(axis=1)
    assert prior_flags.sum() == selection["selected_risk_review_count"] == 1963
    assert prior.scaffold_group.nunique() == selection["selected_unique_scaffolds"] == 1768
    save("integrity.json", {"status": "passed", "rows": len(d), "columns": len(d.columns), "missing_cells": int(d.isna().sum().sum()), "duplicate_smiles": int(d.parent_smiles.duplicated().sum()), "parts_hashed": len(part_hashes), "part_rows": part_rows, "prediction_sha256": sha(pred_path), "primary_sha256": sha(SOURCE / "primary_1000.csv"), "reserve_sha256": sha(SOURCE / "reserve_1000.csv"), "review_count_recomputed": int(prior_flags.sum()), "scaffold_count_recomputed": int(prior.scaffold_group.nunique()), "raw_vs_percentile": "analysis uses admet_AMES/admet_hERG/admet_DILI; _drugbank_approved_percentile columns excluded"})

    curated = pd.read_csv(ROOT / "experiment/activity/b1/parp1_curated.csv")
    split = dict(zip(curated.smiles, curated.split))
    d["curated_train_overlap"] = d.parent_smiles.map(split).eq("train")
    d["curated_val_test_overlap"] = d.parent_smiles.map(split).isin(["val", "test"])
    d["rf_percentile"] = d.rf_pic50.rank(pct=True, method="average")
    d["esol_percentile"] = d.esol_mlp_log_mol_l.rank(pct=True, method="average")
    d["hia_percentile"] = d.admet_HIA_Hou.rank(pct=True, method="average")
    for t in TOX:
        d[f"{t}_risk_percentile"] = d[t].rank(pct=True, method="average")
    d["toxicity_reduction_score"] = 1 - d[[f"{t}_risk_percentile" for t in TOX]].mean(axis=1)
    d["priority_a"] = .75*d.rf_percentile + .15*d.esol_percentile + .10*d.hia_percentile
    d["priority_b"] = .60*d.rf_percentile + .12*d.esol_percentile + .08*d.hia_percentile + .20*d.toxicity_reduction_score
    base_ids = set(prior.parent_smiles)
    ap, ar = selected(d, "A")
    assert ap.parent_smiles.tolist() == prior_p.parent_smiles.tolist() and ar.parent_smiles.tolist() == prior_r.parent_smiles.tolist(), "A did not reproduce original C-2 selection"
    selections = {"A_existing": (ap, ar), "B_risk_weighted": selected(d, "B")}
    eligibility = {}
    for threshold in (.3, .5, .7):
        mask = d[TOX].lt(threshold).all(axis=1)
        eligibility[str(threshold)] = int(mask.sum())
        selections[f"C_strict_{str(threshold).replace('.', '_')}"] = selected(d, "C", mask)
    metrics = []
    all_groups = {"all_30000": d, "existing_primary": prior_p, "existing_reserve": prior_r}
    for name, frame in all_groups.items():
        rows, counts = describe(frame, name)
        metrics.extend(rows)
        all_groups[name] = frame
        if name == "all_30000": all_count = counts
        elif name == "existing_primary": primary_count = counts
        else: reserve_count = counts
    pd.DataFrame(metrics).to_csv(OUT / "endpoint_distribution.csv", index=False)
    pd.DataFrame([all_count, primary_count, reserve_count]).to_csv(OUT / "endpoint_joint_counts.csv", index=False)
    sensitivity = []
    for name, frame in all_groups.items():
        for threshold in THRESHOLDS:
            n = frame[TOX].ge(threshold).sum(axis=1)
            sensitivity.append({"cohort": name, "threshold": threshold, "n": len(frame), "at_least_1": int((n>=1).sum()), "at_least_2": int((n>=2).sum()), "all_3": int((n==3).sum()), "all_3_below": int((n==0).sum())})
    pd.DataFrame(sensitivity).to_csv(OUT / "threshold_sensitivity.csv", index=False)
    correlations = []
    for x in KEY + DESCRIPTORS:
        for t in TOX:
            rho, pval = spearmanr(d[x], d[t])
            correlations.append({"feature": x, "toxicity_endpoint": t, "spearman_rho": float(rho), "p_value": float(pval)})
    pd.DataFrame(correlations).to_csv(OUT / "spearman_correlations.csv", index=False)
    sel_summaries = []
    for name, (p, r) in selections.items():
        frame = pd.concat([p, r], ignore_index=True)
        assert frame.parent_smiles.is_unique and frame.scaffold_group.value_counts().max() <= 2
        cols = ["candidate_group", "rank", "parent_smiles", "chembl_id", "scaffold_group", "selection_path", "parp1_score", "rf_pic50", "esol_mlp_log_mol_l", "admet_HIA_Hou", "admet_AMES", "admet_hERG", "admet_DILI", "admet_Solubility_AqSolDB", "priority_a", "priority_b", "toxicity_reduction_score", "known_PARPI_activity", "official_upstream_train_overlap", "curated_train_overlap", "curated_val_test_overlap"]
        frame[cols].to_csv(ACT / f"{name}_candidates.csv", index=False)
        sel_summaries.append(summary(frame, name, base_ids))
    save("selection_comparison.json", {"strategies": sel_summaries, "strict_eligible_counts": eligibility, "method": {"A": "RF .75 + ESOL .15 + HIA .10", "B": "RF .60 + ESOL .12 + HIA .08 + mean(1 - full_30000_raw_toxicity_percentile) .20", "C": "All AMES/hERG/DILI raw probabilities below threshold; A ranking among eligible; no forced fill", "percentile_reference": "all 30000 C-1 shortlist compounds", "diversity": "80% priority + 20% new scaffold, maximum two per scaffold across primary and reserve"}})

    reference = pd.read_csv(ROOT / "experiment/c2/reference_drugs.csv")
    assert len(reference) == 4 and reference.compound_id.is_unique
    for c in KEY + TOX:
        if c in reference:
            reference[f"{c}_full_cohort_percentile"] = reference[c].map(lambda v: (d[c] <= v).mean())
    reference.to_csv(OUT / "reference_comparison.csv", index=False)
    save("chemprop_audit.json", {"c2_full_inference": False, "evidence": "scripts/c2_pipeline.py scores RF, ESOL, ADMET only; no Chemprop columns or Chemprop part files in C-2 full output", "prior_b1_1_inference": "checkpoint and test/smoke predictions exist from B-1.1", "decision": "comparison-only; no C-2 full-cohort Chemprop inference"})

    # Six report figures, all derived from stored predictions.
    colors = ["#4477AA", "#EE6677", "#228833"]
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.5))
    for ax, col, color in zip(axes, TOX, colors):
        ax.hist(d[col], bins=np.linspace(0, 1, 41), color=color); ax.axvline(.5, color="black", ls="--", lw=1)
        ax.set(title=col.removeprefix("admet_"), xlabel="Predicted positive probability", ylabel="Compounds")
    fig.tight_layout(); fig.savefig(FIG / "01_endpoint_distributions.png", dpi=180); plt.close(fig)
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.5))
    for ax, col in zip(axes, TOX):
        ax.hist(d[col], bins=np.linspace(0,1,26), density=True, histtype="step", label="All 30k")
        ax.hist(prior[col], bins=np.linspace(0,1,26), density=True, histtype="step", label="Existing 2k")
        ax.set(title=col.removeprefix("admet_"), xlabel="Predicted positive probability", ylabel="Density")
    axes[0].legend(); fig.tight_layout(); fig.savefig(FIG / "02_all_vs_existing.png", dpi=180); plt.close(fig)
    labels = [s["strategy"] for s in sel_summaries]
    vals = [s["review_fraction"] for s in sel_summaries]
    fig, ax = plt.subplots(figsize=(9, 4)); bars=ax.bar(labels, vals, color="#4477AA")
    for b,v in zip(bars,vals): ax.text(b.get_x()+b.get_width()/2,v+.01,f"{v:.1%}",ha="center",fontsize=8)
    ax.set(ylabel="At least one endpoint >= 0.5", ylim=(0,1.08)); ax.tick_params(axis="x",rotation=25)
    fig.tight_layout(); fig.savefig(FIG / "03_strategy_review_rate.png", dpi=180); plt.close(fig)
    fig, ax = plt.subplots(figsize=(7, 5))
    risk = d[TOX].mean(axis=1)
    ax.hexbin(d.rf_pic50, risk, gridsize=45, mincnt=1, cmap="Blues")
    for name,(p,r) in selections.items():
        frame = pd.concat([p,r]); ax.scatter(frame.rf_pic50.median(),frame[TOX].mean(axis=1).median(),s=70,label=name)
    ax.set(xlabel="RF predicted pIC50", ylabel="Mean predicted toxicity probability"); ax.legend(fontsize=7)
    fig.tight_layout(); fig.savefig(FIG / "04_activity_toxicity_tradeoff.png", dpi=180); plt.close(fig)
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.scatter(prior.rf_pic50,prior[TOX].mean(axis=1),s=8,alpha=.25,label="Existing candidates")
    for _, row in reference.iterrows():
        ref_risk = row[TOX].mean()
        ax.scatter(row.rf_pic50,ref_risk,s=80,edgecolor="black")
        ax.annotate(row.compound_id,(row.rf_pic50,ref_risk),fontsize=8)
    ax.set(xlabel="RF predicted pIC50",ylabel="Mean predicted toxicity probability")
    fig.tight_layout(); fig.savefig(FIG / "05_reference_comparison.png", dpi=180); plt.close(fig)
    fig, ax = plt.subplots(figsize=(9, 4)); ax.bar(labels,[s["unique_scaffolds"] for s in sel_summaries],color="#228833")
    ax.set(ylabel="Unique scaffold groups"); ax.tick_params(axis="x",rotation=25)
    fig.tight_layout(); fig.savefig(FIG / "06_scaffold_diversity.png", dpi=180); plt.close(fig)
    print(json.dumps({"integrity": "passed", "review_recomputed": int(prior_flags.sum()), "strict_eligible": eligibility, "strategies": [{"name": s["strategy"], "n": s["n"], "review": s["review_count"], "scaffolds": s["unique_scaffolds"]} for s in sel_summaries]}))

if __name__ == "__main__":
    main()
