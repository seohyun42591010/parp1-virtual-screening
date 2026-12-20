"""C-1 streaming preparation, PARPi inference, and bounded shortlist creation."""
import argparse
import concurrent.futures
import csv
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
try:
    import pyarrow as pa
    import pyarrow.parquet as pq
except ModuleNotFoundError:
    # Reuse the project's Arrow wheel alongside the existing CUDA model environment.
    sys.path.append(str(ROOT / ".venv/Lib/site-packages"))
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except (ImportError, ModuleNotFoundError):
        pa = pq = None
sys.path.insert(0, str(ROOT / "scripts"))

def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def atomic_json(path, data):
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
    os.replace(temp, path)

def lock(run, name=".run.lock"):
    import msvcrt
    f = open(run / name, "a+b")
    f.seek(0)
    if f.read(1) == b"":
        f.seek(0); f.write(b"0"); f.flush()
    f.seek(0)
    try:
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        f.close()
        raise RuntimeError("Another C-1 process owns this run lock")
    return f

def config(run, source, model, prep_chunk, infer_chunk, prep_workers, infer_workers):
    run.mkdir(parents=True, exist_ok=True)
    upstream = ROOT / "models/PARPi-Predict"
    code_hasher = hashlib.sha256()
    for path in sorted(upstream.rglob("*.py")):
        code_hasher.update(str(path.relative_to(upstream)).encode())
        code_hasher.update(sha(path).encode())
    c = {
        "source_path": str(source.resolve()), "source_sha256": sha(source),
        "model_sha256": sha(model), "pipeline_sha256": sha(Path(__file__)),
        "preprocess_code_sha256": sha(ROOT / "scripts/preprocess_library_b1.py"),
        "arrow_bridge_sha256": sha(ROOT / "scripts/c1_arrow.py"),
        "upstream_model_code_sha256": code_hasher.hexdigest(),
        "preprocess_env_sha256": sha(ROOT / ".venv/pyvenv.cfg"),
        "inference_env_sha256": sha(ROOT / ".venv-parpi/pyvenv.cfg"),
        "policy": "FragmentParent+Uncharger; stereochemistry preserved; Lipinski<=1",
        "chunk_rows": prep_chunk, "preprocess_workers": prep_workers,
        "inference_chunk": infer_chunk, "inference_workers": infer_workers, "batch": 128,
    }
    digest = hashlib.sha256(json.dumps(c, sort_keys=True).encode()).hexdigest()
    path = run / "config.json"
    if path.exists():
        old = json.loads(path.read_text(encoding="utf-8"))
        if old["hash"] != digest:
            raise RuntimeError("Input, model, code, or settings changed; use a new run directory")
    else:
        atomic_json(path, {"hash": digest, "config": c})
    return digest

def db_open(run):
    db = sqlite3.connect(run / "index.sqlite", timeout=60)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA busy_timeout=60000")
    db.execute("PRAGMA temp_store=FILE")
    db.execute("CREATE TABLE IF NOT EXISTS source_rows (source_row INTEGER PRIMARY KEY, chembl_id TEXT, original_smiles TEXT, parent_smiles TEXT, status TEXT, reason TEXT, lipinski_pass INTEGER)")
    db.execute("CREATE TABLE IF NOT EXISTS eligible (parent_smiles TEXT PRIMARY KEY, first_row INTEGER, chembl_id TEXT, scaffold TEXT, scaffold_group TEXT, mw REAL, hbd INTEGER, hba INTEGER, logp REAL, lipinski_violations INTEGER)")
    db.execute("CREATE TABLE IF NOT EXISTS scores (parent_smiles TEXT PRIMARY KEY, score REAL, parp5a REAL, parp5b REAL, parp2 REAL)")
    db.execute("CREATE INDEX IF NOT EXISTS eligible_scaffold ON eligible(scaffold_group)")
    db.execute("CREATE INDEX IF NOT EXISTS eligible_first_row ON eligible(first_row)")
    db.execute("CREATE INDEX IF NOT EXISTS scores_rank ON scores(score DESC, parent_smiles)")
    return db

def verify_part(file, receipt, digest):
    if not receipt.exists():
        if file.exists():
            raise RuntimeError(f"Unreceipted output needs inspection: {file}")
        return None
    r = json.loads(receipt.read_text(encoding="utf-8"))
    if r["config_hash"] != digest or not file.exists() or sha(file) != r["sha256"]:
        raise RuntimeError(f"Chunk hash/config mismatch: {file}")
    if pq is not None and pq.read_metadata(file).num_rows != r["rows"]:
        raise RuntimeError(f"Chunk row count mismatch: {file}")
    return r

def insert_prepared(db, rows):
    with db:
        db.executemany("INSERT OR IGNORE INTO source_rows VALUES (?,?,?,?,?,?,?)", [
            (r["source_row"], r.get("chembl_id"), r.get("original_smiles"), r.get("parent_smiles"),
             r["status"], r.get("reason"), int(bool(r.get("lipinski_pass")))) for r in rows])
        db.executemany("INSERT OR IGNORE INTO eligible VALUES (?,?,?,?,?,?,?,?,?,?)", [
            (r["parent_smiles"], r["source_row"], r["chembl_id"], r.get("scaffold"), r.get("scaffold_group"),
             r.get("mw"), r.get("hbd"), r.get("hba"), r.get("logp"), r.get("lipinski_violations"))
            for r in rows if r["status"] == "ok" and r.get("lipinski_pass")])

def convert_piece(piece):
    from preprocess_library_b1 import convert
    return [convert(i, *(line if len(line) == 2 else ("", ""))) if len(line) == 2 else
            {"source_row": i, "chembl_id": "", "original_smiles": "", "status": "excluded", "reason": "malformed_row"}
            for i, line in piece]

def prepare(run, source, digest, max_chunks, chunk_size, workers):
    db = db_open(run); directory = run / "preprocessed"; directory.mkdir(exist_ok=True)
    start = time.monotonic(); total = new = skipped = 0; chunk = []
    def process(chunk, number):
        nonlocal new, skipped
        file = directory / f"part_{number:06d}.parquet"; receipt = file.with_suffix(".json")
        existing = verify_part(file, receipt, digest)
        if existing:
            rows = pq.read_table(file).to_pylist(); skipped += 1
        else:
            pieces = [chunk[i:i+100] for i in range(0,len(chunk),100)]
            rows = [r for part in pool.map(convert_piece,pieces) for r in part] if pool else convert_piece(chunk)
            temp = file.with_suffix(".parquet.tmp")
            pq.write_table(pa.Table.from_pylist(rows), temp, compression="zstd")
            if pq.read_metadata(temp).num_rows != len(rows): raise RuntimeError("Temporary Parquet incomplete")
            os.replace(temp, file)
            atomic_json(receipt, {"config_hash": digest, "rows": len(rows), "first_row": chunk[0][0],
                                  "last_row": chunk[-1][0], "sha256": sha(file)})
            new += 1
        if len(rows) != len(chunk) or rows[0]["source_row"] != chunk[0][0] or rows[-1]["source_row"] != chunk[-1][0]:
            raise RuntimeError("Resume row mapping mismatch")
        insert_prepared(db, rows)
        count = db.execute("SELECT COUNT(*) FROM eligible").fetchone()[0]
        rate = chunk[-1][0] / max(time.monotonic()-start,.001)
        expected = 2897819 if source.name == "chembl_37_id_smiles.txt" else None
        print(json.dumps({"stage":"prepare","chunks_done":new+skipped,"rows_seen":chunk[-1][0],
                          "eligible_unique":count,"rows_per_s":round(rate,1),
                          "eta_s":round((expected-chunk[-1][0])/rate) if expected else None,
                          "elapsed_s":round(time.monotonic()-start,1),"disk_free_gb":round(shutil.disk_usage(run).free/1e9,1)}), flush=True)
    pool = concurrent.futures.ProcessPoolExecutor(max_workers=workers) if workers > 1 else None
    try:
      with source.open(encoding="utf-8-sig", newline="") as f:
          rd = csv.reader(f, delimiter="\t")
          if next(rd) != ["chembl_id","smiles"]: raise RuntimeError("Source header mismatch")
          for i, line in enumerate(rd, 1):
              chunk.append((i,line)); total = i
              if len(chunk) == chunk_size:
                  process(chunk, (i-1)//chunk_size); chunk=[]
                  if max_chunks and new+skipped >= max_chunks: break
          else:
              if chunk: process(chunk, (total-1)//chunk_size)
              atomic_json(run / "prepare_complete.json", {"source_rows":total,
                  "indexed_rows":db.execute("SELECT COUNT(*) FROM source_rows").fetchone()[0],
                  "valid_rows":db.execute("SELECT COUNT(*) FROM source_rows WHERE status='ok'").fetchone()[0],
                  "eligible_rows":db.execute("SELECT COUNT(*) FROM source_rows WHERE status='ok' AND lipinski_pass=1").fetchone()[0],
                  "eligible_unique":db.execute("SELECT COUNT(*) FROM eligible").fetchone()[0],
                  "chunks":new+skipped,"config_hash":digest})
    finally:
      if pool: pool.shutdown()
    db.close()

def infer(run, model_path, digest, max_chunks, chunk_size, shard, shards):
    if not (run / "prepare_complete.json").exists(): raise RuntimeError("Preparation incomplete")
    import torch
    if not torch.cuda.is_available(): raise RuntimeError("CUDA unavailable; no automatic CPU fallback")
    sys.path.insert(0, str(ROOT / "models/PARPi-Predict"))
    from fpgnn.tool import load_args, load_model
    from fpgnn.data import MoleData, MoleDataSet
    from fpgnn.train import predict
    args = load_args(str(model_path)); model = load_model(str(model_path), True)
    model.eval(); db = db_open(run); directory = run / "predictions"; directory.mkdir(exist_ok=True)
    start=time.monotonic(); new=skipped=number=0; last_row=0
    initial_scored=db.execute("SELECT COUNT(*) FROM scores").fetchone()[0]
    while True:
        batch=db.execute("SELECT parent_smiles,first_row FROM eligible WHERE first_row>? ORDER BY first_row LIMIT ?",(last_row,chunk_size)).fetchall()
        if not batch: break
        last_row=batch[-1][1]
        current=number; number+=1
        if current % shards != shard: continue
        number_part=current; smiles=[x[0] for x in batch]
        file=directory/f"part_{number_part:06d}.parquet"; receipt=file.with_suffix(".json")
        existing=verify_part(file,receipt,digest)
        if existing:
            count=db.execute("SELECT COUNT(*) FROM scores WHERE parent_smiles IN (%s)" % ",".join("?"*len(smiles)),smiles).fetchone()[0]
            if count==len(smiles):
                rows=None
            else:
                export=file.with_suffix(".resume.jsonl")
                subprocess.run([str(ROOT/".venv/Scripts/python.exe"),str(ROOT/"scripts/c1_arrow.py"),"export",str(file),str(export)],check=True)
                rows=[json.loads(x) for x in export.read_text(encoding="utf8").splitlines()]
                export.unlink()
            skipped+=1
        else:
            data=MoleDataSet([MoleData([s],args) for s in smiles])
            if any(x.mol is None for x in data): raise RuntimeError("Invalid prepared SMILES")
            for attempt,batch_size in enumerate((128,64,32)):
                try:
                    values=predict(model,data,batch_size,None)
                    if attempt:
                        print(json.dumps({"stage":"infer","chunk":number_part,"oom_fallback_batch":batch_size,"retries":attempt}),flush=True)
                    break
                except torch.cuda.OutOfMemoryError:
                    torch.cuda.empty_cache()
                    if attempt==2: raise
                    print(json.dumps({"stage":"infer","chunk":number_part,"oom_retry":attempt+1,"next_batch":(64,32)[attempt]}),flush=True)
            rows=[]
            for s,v in zip(smiles,values):
                if len(v)!=4 or any(not (isinstance(x,(float,int)) and 0<=x<=1) for x in v):
                    raise RuntimeError("Invalid PARPi output")
                rows.append({"parent_smiles":s,"parp5a":v[0],"parp1_score":v[1],"parp5b":v[2],"parp2":v[3]})
            source=file.with_suffix(".write.jsonl")
            source.write_text("".join(json.dumps(r)+"\n" for r in rows),encoding="utf8")
            temp=file.with_suffix(".parquet.tmp")
            subprocess.run([str(ROOT/".venv/Scripts/python.exe"),str(ROOT/"scripts/c1_arrow.py"),"write",str(source),str(temp)],check=True)
            source.unlink()
            os.replace(temp,file);atomic_json(receipt,{"config_hash":digest,"rows":len(rows),"sha256":sha(file),"first_smiles":smiles[0],"last_smiles":smiles[-1]});new+=1
        if rows is not None:
            if [r["parent_smiles"] for r in rows]!=smiles:raise RuntimeError("Prediction order mismatch")
            with db:
                db.executemany("INSERT OR IGNORE INTO scores VALUES (?,?,?,?,?)",[(r["parent_smiles"],r["parp1_score"],r["parp5a"],r["parp5b"],r["parp2"]) for r in rows])
        done_count=db.execute("SELECT COUNT(*) FROM scores").fetchone()[0]
        total_count=db.execute("SELECT COUNT(*) FROM eligible").fetchone()[0]
        rate=max(0,done_count-initial_scored)/max(time.monotonic()-start,.001)
        print(json.dumps({"stage":"infer","shard":shard,"shards":shards,"chunks_done_this_shard":new+skipped,"scored_unique":done_count,"total_unique":total_count,
                          "elapsed_s":round(time.monotonic()-start,1),"throughput_s":round(rate,1),
                          "eta_s":round((total_count-done_count)/rate) if rate else None,
                          "disk_free_gb":round(shutil.disk_usage(run).free/1e9,1)}),flush=True)
        if max_chunks and new+skipped>=max_chunks:break
    if db.execute("SELECT COUNT(*) FROM scores").fetchone()[0] == db.execute("SELECT COUNT(*) FROM eligible").fetchone()[0]:
        atomic_json(run/"infer_complete.json",{"scored_unique":db.execute("SELECT COUNT(*) FROM scores").fetchone()[0],"config_hash":digest})
    db.close()

def select(run, digest):
    if not (run/"infer_complete.json").exists():raise RuntimeError("Inference incomplete")
    final=run/"full_complete.json"
    if final.exists():
        receipt=json.loads(final.read_text(encoding="utf8"))
        if receipt["config_hash"] != digest or sha(run/"shortlist.csv") != receipt["shortlist_sha256"]:
            raise RuntimeError("Completed shortlist changed")
        print(json.dumps({"stage":"select","skipped_complete":True,"shortlist":receipt["shortlist_rows"]}),flush=True)
        return
    db=db_open(run); n=db.execute("SELECT COUNT(*) FROM scores").fetchone()[0]
    if n!=db.execute("SELECT COUNT(*) FROM eligible").fetchone()[0]:raise RuntimeError("Missing scores")
    db.execute("CREATE TEMP TABLE global_top AS SELECT parent_smiles FROM scores ORDER BY score DESC,parent_smiles LIMIT 25000")
    global_rows=db.execute("SELECT s.parent_smiles,s.score,e.chembl_id,e.first_row,e.scaffold_group FROM scores s JOIN eligible e USING(parent_smiles) JOIN global_top g USING(parent_smiles) ORDER BY s.score DESC,s.parent_smiles").fetchall()
    diversity=db.execute("WITH ranked AS (SELECT s.parent_smiles,s.score,e.chembl_id,e.first_row,e.scaffold_group, ROW_NUMBER() OVER (PARTITION BY e.scaffold_group ORDER BY s.score DESC,s.parent_smiles) AS rn FROM scores s JOIN eligible e USING(parent_smiles) WHERE s.parent_smiles NOT IN (SELECT parent_smiles FROM global_top)) SELECT parent_smiles,score,chembl_id,first_row,scaffold_group FROM ranked WHERE rn=1 ORDER BY score DESC,parent_smiles LIMIT 5000").fetchall()
    selected={r[0]:(r,"global") for r in global_rows}
    for r in diversity:selected.setdefault(r[0],(r,"diversity"))
    if len(selected)<min(30000,n):
        for r in db.execute("SELECT s.parent_smiles,s.score,e.chembl_id,e.first_row,e.scaffold_group FROM scores s JOIN eligible e USING(parent_smiles) ORDER BY s.score DESC,s.parent_smiles LIMIT 30000"):
            selected.setdefault(r[0],(r,"fill"))
            if len(selected)>=min(30000,n):break
    known=set(pd_read_smiles(ROOT/"experiment/activity/b1/parp1_curated.csv","smiles"))
    from rdkit import Chem
    from rdkit.Chem.MolStandardize import rdMolStandardize
    upstream_train=set()
    for raw in pd_read_smiles(ROOT/"experiment/activity/b1/upstream_partition/train_PARP-1.csv","canonical_smiles"):
        try:
            mol=Chem.MolFromSmiles(raw)
            mol=rdMolStandardize.Uncharger().uncharge(rdMolStandardize.FragmentParent(mol))
            upstream_train.add(Chem.MolToSmiles(mol,isomericSmiles=True))
        except Exception:
            pass
    path=run/"shortlist.csv";temp=path.with_suffix(".csv.tmp")
    with temp.open("w",newline="",encoding="utf8") as f:
        w=csv.writer(f);w.writerow(["rank","parent_smiles","parp1_score","chembl_id","first_row","scaffold_group","selection_path","known_PARPI_activity","official_upstream_train_overlap"])
        for rank,(r,origin) in enumerate(sorted(selected.values(),key=lambda x:(-x[0][1],x[0][0])),1):w.writerow([rank,*r,origin,int(r[0] in known),int(r[0] in upstream_train)])
    os.replace(temp,path)
    atomic_json(run/"full_complete.json",{"status":"complete","source_rows":json.loads((run/"prepare_complete.json").read_text())["source_rows"],
                "eligible_unique":n,"shortlist_rows":len(selected),"shortlist_sha256":sha(path),"config_hash":digest,
                "max_score":db.execute("SELECT MAX(score) FROM scores").fetchone()[0],
                "top_score_ties":db.execute("SELECT COUNT(*) FROM scores WHERE score=(SELECT MAX(score) FROM scores)").fetchone()[0]})
    db.close()
    print(json.dumps({"stage":"complete","scored_unique":n,"shortlist":len(selected)}),flush=True)

def pd_read_smiles(path, column):
    with path.open(encoding="utf8",newline="") as f:
        return [r[column] for r in csv.DictReader(f)]

def main():
    p=argparse.ArgumentParser();p.add_argument("stage",choices=["prepare","infer","select"])
    p.add_argument("--run",required=True);p.add_argument("--source",required=True);p.add_argument("--max-chunks",type=int,default=0)
    p.add_argument("--prep-chunk",type=int,default=5000);p.add_argument("--infer-chunk",type=int,default=1000)
    p.add_argument("--prep-workers",type=int,default=8);p.add_argument("--infer-workers",type=int,default=2)
    p.add_argument("--shard",type=int,default=0)
    a=p.parse_args();run=Path(a.run).resolve();source=Path(a.source).resolve();model=ROOT/"models/PARPi-Predict/trained_model/model.pt"
    if not (1<=a.prep_workers<=16 and 1<=a.infer_workers<=2 and 0<=a.shard<a.infer_workers):raise ValueError("Invalid worker configuration")
    run.mkdir(parents=True,exist_ok=True)
    lock_name=f".infer_{a.shard}.lock" if a.stage=="infer" else ".run.lock"
    with lock(run,lock_name):
        digest=config(run,source,model,a.prep_chunk,a.infer_chunk,a.prep_workers,a.infer_workers)
        if shutil.disk_usage(run).free<5_000_000_000:raise RuntimeError("Less than 5 GB disk free")
        if a.stage=="prepare":prepare(run,source,digest,a.max_chunks,a.prep_chunk,a.prep_workers)
        elif a.stage=="infer":infer(run,model,digest,a.max_chunks,a.infer_chunk,a.shard,a.infer_workers)
        else:select(run,digest)
if __name__=="__main__":main()
