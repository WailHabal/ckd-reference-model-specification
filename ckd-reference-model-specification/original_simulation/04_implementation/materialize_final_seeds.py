from __future__ import annotations
import csv, gzip, hashlib, itertools, json
from pathlib import Path
import yaml
from ckd_sim.seeds import derive_seed64


def fmt(x):
    if isinstance(x,float): return f"{x:.6g}".replace("-","m").replace(".","p")
    return str(x).replace(" ","_")

def scenario_list(grid):
    out=[]
    pm=grid["primary_mechanistic"]["grid"]
    for g,b in itertools.product(pm["gamma"],pm["beta"]): out.append(("primary_mechanistic",f"primary_g{fmt(g)}_b{fmt(b)}"))
    ps=grid["proxy_sensitivity"]
    for g,b,rp in itertools.product(ps["gamma"],ps["beta"],ps["rho_P"]): out.append(("proxy_sensitivity",f"proxy_g{fmt(g)}_b{fmt(b)}_rp{fmt(rp)}"))
    ss=grid["signal_contamination_sensitivity"]
    for g,b,rp,rzs in itertools.product(ss["gamma"],ss["beta"],ss["rho_P"],ss["rho_ZS"]):
        out.append(("signal_contamination",f"contam_g{fmt(g)}_b{fmt(b)}_rp{fmt(rp)}_rzs{fmt(rzs)}"))
    for factor,vals in grid["one_factor_sensitivities"].items():
        for v in vals: out.append(("one_factor",f"one_{factor}_{fmt(v)}"))
    out.append(("empirical_anchor","empirical_anchor_v1p1p0"))
    return out

def main(package):
    pk=Path(package); anchor_path=pk/"05_anchor/empirical_anchor_parameters_v1.1.0.json"
    anchor=json.loads(anchor_path.read_text())
    if anchor.get("status")!="ACCEPTED" or not anchor["hard_acceptance"]["pass"]:
        raise SystemExit("Anchor acceptance gate has not passed; final seeds are prohibited.")
    anchor_sha=hashlib.sha256(anchor_path.read_bytes()).hexdigest()
    manifest_path=pk/"07_validation/PRE_CALIBRATION_PROTOCOL_AND_CODE_MANIFEST.sha256"
    protocol_sha=hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    literal="CKD-COMPARATOR-v1.1.0-FINAL"
    digest=hashlib.sha256(f"{protocol_sha}|{anchor_sha}|{literal}".encode()).hexdigest()
    final_master=f"{literal}-{digest}"
    bootstrap_master=f"CKD-COMPARATOR-v1.1.0-BOOT-{hashlib.sha256((digest+'|BOOT').encode()).hexdigest()}"
    grid=yaml.safe_load((pk/"03_protocol/scenario_grid.yaml").read_text())
    scenarios=scenario_list(grid)
    outdir=pk/"06_seeds"; outdir.mkdir(exist_ok=True)
    index_path=outdir/"final_seed_index_v1.1.0.csv.gz"
    fields=["module","scenario_id","replicate_id","train_seed","evaluation_seed","model_seed","cluster_seed","fold_seed","bootstrap_seed"]
    with gzip.open(index_path,"wt",newline="",encoding="utf-8",compresslevel=9) as fh:
        w=csv.DictWriter(fh,fieldnames=fields); w.writeheader()
        for module,sid in scenarios:
            for rid in range(1,1001):
                row={"module":module,"scenario_id":sid,"replicate_id":rid}
                for col,component in [("train_seed","train"),("evaluation_seed","evaluation"),("model_seed","model"),("cluster_seed","cluster"),("fold_seed","folds")]:
                    row[col]=derive_seed64(final_master,module,sid,rid,component)
                row["bootstrap_seed"]=derive_seed64(bootstrap_master,module,sid,rid,"bootstrap")
                w.writerow(row)
    index_sha=hashlib.sha256(index_path.read_bytes()).hexdigest()
    registry={
      "object_name":"Final scientific seed registry","version":"1.1.0","status":"FROZEN; UNUSED",
      "derivation":"first 8 bytes of SHA-256(master|namespace|scenario_id|replicate_id|component_id|replacement_index), big endian",
      "protocol_manifest_sha256":protocol_sha,"anchor_sha256":anchor_sha,
      "final_master":final_master,"bootstrap_master":bootstrap_master,
      "scenario_count":len(scenarios),"maximum_replicates_per_scenario":1000,
      "materialised_rows":len(scenarios)*1000,"seed_index_file":index_path.name,"seed_index_sha256":index_sha,
      "final_scientific_seeds_used":False,
      "modules":{m:sum(1 for x in scenarios if x[0]==m) for m in sorted(set(x[0] for x in scenarios))}
    }
    reg_path=outdir/"final_seed_registry_v1.1.0.json"; reg_path.write_text(json.dumps(registry,indent=2)+"\n")
    (outdir/"final_seed_registry_v1.1.0.json.sha256").write_text(f"{hashlib.sha256(reg_path.read_bytes()).hexdigest()}  {reg_path.name}\n")
    # Update the governing seed registry only in the prospectively defined post-anchor fields.
    gov_path=pk/"03_protocol/seed_registry.json"; gov=json.loads(gov_path.read_text())
    gov["status"]="FINAL SEED MASTER AND INDEX FROZEN; UNUSED"
    gov["masters"]["final"]=final_master; gov["masters"]["bootstrap"]=bootstrap_master
    gov["materialised_registry"]={"path":"../06_seeds/final_seed_registry_v1.1.0.json","sha256":hashlib.sha256(reg_path.read_bytes()).hexdigest(),"seed_index_sha256":index_sha}
    gov["final_scientific_seeds_used"]=False
    gov_path.write_text(json.dumps(gov,indent=2)+"\n")
    print(json.dumps(registry,indent=2))

if __name__=="__main__":
    import argparse
    ap=argparse.ArgumentParser(); ap.add_argument("--package",required=True); a=ap.parse_args(); main(a.package)
