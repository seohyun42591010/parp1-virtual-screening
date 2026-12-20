"""Rebuild compact E-3.1 report figures from saved aggregate results only."""
import csv
import hashlib
import json
import struct
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

R = Path(__file__).resolve().parents[1]
O = R / "experiment/figures/e3_1"
O.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})

b = json.loads((R / "experiment/b1_1/validation.json").read_text(encoding="utf-8"))
models = ["Train mean", "Morgan RF", "Chemprop D-MPNN"]
keys = [b["baseline"]["train_mean"], b["baseline"]["morgan_rf"], b["chemprop"]]
val = [x["val"]["rmse"] for x in keys]
test = [x["test"]["rmse"] for x in keys]
fig, ax = plt.subplots(figsize=(7.5, 3.4))
x = np.arange(3)
ax.bar(x - .17, val, .32, label="Validation (n=47)", color="#5A7FA6")
ax.bar(x + .17, test, .32, label="Test (n=47)", color="#CB793A", hatch="//")
for pos, values in [(x-.17, val), (x+.17, test)]:
    for xx, y in zip(pos, values): ax.text(xx, y+.03, f"{y:.3f}", ha="center", fontsize=9)
ax.set_xticks(x, models)
ax.set_ylabel("RMSE (pIC50 units; lower is better)")
ax.set_ylim(0, 1.85)
ax.legend(frameon=False, ncol=2, loc="upper right")
fig.tight_layout()
fig.savefig(O / "b1_pic50_model_comparison.png", dpi=300)
plt.close(fig)

c = json.loads((R / "experiment/c2_1/selection_comparison.json").read_text(encoding="utf-8"))
ss = {s["strategy"]: s for s in c["strategies"]}
names = ["A", "B", "C <0.5"]
rows = [ss["A_existing"], ss["B_risk_weighted"], ss["C_strict_0_5"]]
fig, ax = plt.subplots(figsize=(7.5, 3.4))
xx = np.arange(3)
ax.bar(xx, [r["n"] for r in rows], color="#5A7FA6", label="Selected")
ax.bar(xx, [r["review_count"] for r in rows], color="#CB793A", hatch="//", label="Predicted risk flag")
for i, r in enumerate(rows): ax.text(i, r["n"]+35, f'{r["review_count"]}/{r["n"]}', ha="center", fontsize=9)
ax.set_xticks(xx, names)
ax.set_ylim(0, 2325)
ax.set_ylabel("Compounds (count)")
ax.legend(frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(.5,-.16))
fig.tight_layout(rect=[0,.08,1,1])
fig.savefig(O / "selection_strategy_counts.png", dpi=300)
plt.close(fig)

with (R / "experiment/d2_1/candidate_comparison.csv").open(encoding="utf-8-sig", newline="") as f:
    d = list(csv.DictReader(f))
ids = [r["candidate_id"] for r in d]
rf = [float(r["RF_delta"]) for r in d]
esol = [float(r["ESOL_delta"]) for r in d]
aff = [float(r["Affinity_candidate"]) - float(r["Affinity_seed"]) for r in d]
fig, axs = plt.subplots(3, 1, figsize=(7.2, 6.8))
for ax, vals, title, unit in zip(axs, [rf, esol, aff], ["RF pIC50", "ESOL logS", "GNINA Affinity"], ["pIC50", "log mol/L", "kcal/mol"]):
    ax.barh(ids, vals, color=["#347A69" if (v>0 and title!="GNINA Affinity") else "#B65E4F" for v in vals])
    ax.axvline(0, color="black", lw=.7)
    ax.set_title(f"{title}: candidate − seed ({unit})", loc="left", fontsize=11)
    ax.invert_yaxis()
    for j,v in enumerate(vals):
        if v < 0: ax.text(v/2, j, f"{v:+.3f}", va="center", ha="center", fontsize=8, color="white")
        else: ax.text(v+.02, j, f"{v:+.3f}", va="center", ha="left", fontsize=8)
axs[2].set_xlim(0, max(aff)+.5)
fig.text(.98,.01,"Positive RF/ESOL improves; positive Affinity worsens",ha="right",fontsize=9)
fig.tight_layout(rect=[0,.03,1,1],h_pad=1.5)
fig.savefig(O / "d2_seed_changes.png", dpi=300)
plt.close(fig)
specs = [
    ("b1_pic50_model_comparison.png", ["experiment/b1_1/validation.json"], "Extract train_mean/Morgan RF/Chemprop validation and test RMSE; no refit"),
    ("selection_strategy_counts.png", ["experiment/c2_1/selection_comparison.json"], "Extract A, B and C_strict_0_5 n and review_count; overlapping bars"),
    ("d2_seed_changes.png", ["experiment/d2_1/candidate_comparison.csv"], "RF_delta and ESOL_delta as saved; Affinity_candidate minus Affinity_seed"),
]
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
provenance=[]
for name, sources, transform in specs:
    png=O/name
    h=png.read_bytes()[:24]
    size=struct.unpack(">II",h[16:24])
    provenance.append({"file":png.relative_to(R).as_posix(),"sha256":digest(png),"pixels":size,"dpi":300,"sources":[{"file":s,"sha256":digest(R/s)} for s in sources],"transformation":transform,"measurement":"saved computed/model output; no new experiment"})
(R/"experiment/e3_1/asset_provenance.json").write_text(json.dumps({"code":"scripts/build_e3_1_assets.py","code_sha256":digest(R/"scripts/build_e3_1_assets.py"),"assets":provenance},ensure_ascii=False,indent=2),encoding="utf-8")
print("Created three aggregate figures from saved JSON/CSV; no inference or docking.")
