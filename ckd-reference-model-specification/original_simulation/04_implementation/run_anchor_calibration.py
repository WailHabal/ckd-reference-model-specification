from __future__ import annotations
import argparse, csv, hashlib, json, time
from pathlib import Path
import yaml
from ckd_sim.calibration import evaluate_candidate, sobol_candidates
from ckd_sim.seeds import derive_seed32

PARAMS = ["lambda_anchor","gamma_anchor","tau_U","theta_age","theta_sex","beta","rho_W","rho_P"]

def load(pk: Path):
    targets=json.loads((pk/"02_empirical/empirical_calibration_targets_v1.0.json").read_text())
    model=yaml.safe_load((pk/"03_protocol/model_definitions.yaml").read_text())
    cal=yaml.safe_load((pk/"03_protocol/anchor_calibration.yaml").read_text())
    seeds=json.loads((pk/"03_protocol/seed_registry.json").read_text())
    return targets,model,cal,seeds

def row(stage, idx, result, elapsed):
    r={"stage":stage,"candidate_index":idx,"elapsed_seconds":elapsed,"objective":result.objective,
       "hard_pass":result.acceptance["pass"]}
    r.update({k:result.params.get(k) for k in PARAMS})
    m=result.summary["metrics"]
    for arm in ["L","A0","X0","X2","O"]:
        for metric in ["AUROC","Brier","log_loss"]: r[f"{arm}_{metric}"]=m[arm][metric]
    r["S-L"]=m["A0"]["AUROC"]-m["L"]["AUROC"]
    r["B-S"]=m["X0"]["AUROC"]-m["A0"]["AUROC"]
    r["F-B"]=m["X2"]["AUROC"]-m["X0"]["AUROC"]
    return r

def eval_one(params, reps, ns, eval_n, ctx):
    t0=time.time()
    res=evaluate_candidate(params,range(reps),ctx[0],ctx[1],ctx[2],ctx[3],ns,2778,eval_n)
    return res,time.time()-t0

def dedup(cands):
    out=[]; seen=set()
    for c in cands:
        k=tuple(round(float(c[x]),10) for x in PARAMS)
        if k not in seen: seen.add(k); out.append(c)
    return out

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--package",required=True); args=ap.parse_args()
    pk=Path(args.package); outdir=pk/"05_anchor"; outdir.mkdir(exist_ok=True)
    targets,model,cal,seeds=load(pk); ctx=(targets,model,cal,seeds)
    bounds=cal["free_parameters"]; opt=cal["optimizer"]
    pilot=dict(opt["pilot_centre"]); pilot.pop("status",None); pilot.update({"rho_ZS":0.0,"n_proxy":10,"n_noise":34})
    history=[]; candidates_with_results=[]

    # Stage 1: baseline Sobol + pilot centre, panel fixed.
    s1=opt["stage_1_baseline_sobol"]
    names=s1["parameters"]
    sb={k:bounds[k] for k in names}
    seed=derive_seed32(seeds["masters"]["calibration"],s1["seed_namespace"],"search",0,"sobol")
    coarse=sobol_candidates(sb,int(s1["candidates"])-1,seed)
    stage1=[]
    fixed=dict(s1["fixed_panel"])
    first={k:pilot[k] for k in names}; first.update(fixed); first.update({"rho_ZS":0.0,"n_proxy":10,"n_noise":34})
    stage1.append(first)
    for c in coarse:
        c.update(fixed); c.update({"rho_ZS":0.0,"n_proxy":10,"n_noise":34}); stage1.append(c)
    for i,c in enumerate(stage1):
        res,elapsed=eval_one(c,int(s1["common_random_replicates"]),s1["seed_namespace"],int(s1["evaluation_n"]),ctx)
        rr=row("stage1",i,res,elapsed); history.append(rr); candidates_with_results.append((res.objective,c,res,"stage1"))
        print(f"stage1 {i+1}/{len(stage1)} objective={res.objective:.4f} pass={res.acceptance['pass']}",flush=True)
    retained=sorted(candidates_with_results,key=lambda x:x[0])[:int(s1["retain"])]

    # Stage 2: panel Sobol for retained baselines.
    s2=opt["stage_2_joint_sobol"]; panel_names=s2["parameters"]; pb={k:bounds[k] for k in panel_names}
    seed=derive_seed32(seeds["masters"]["calibration"],s2["seed_namespace"],"search",0,"sobol")
    panel_draws=sobol_candidates(pb,int(s2["panel_candidates_per_retained_baseline"])-1,seed)
    panel_draws=[{k:pilot[k] for k in panel_names}]+panel_draws
    stage2_results=[]
    idx=0
    for _,base,_,_ in retained:
        for pc in panel_draws:
            c={k:base[k] for k in ["lambda_anchor","gamma_anchor","tau_U","theta_age","theta_sex"]}
            c.update(pc); c.update({"rho_ZS":0.0,"n_proxy":10,"n_noise":34})
            res,elapsed=eval_one(c,int(s2["common_random_replicates"]),s2["seed_namespace"],int(s2["evaluation_n"]),ctx)
            rr=row("stage2",idx,res,elapsed); history.append(rr); stage2_results.append((res.objective,c,res,"stage2")); idx+=1
            print(f"stage2 {idx}/{len(retained)*len(panel_draws)} objective={res.objective:.4f} pass={res.acceptance['pass']}",flush=True)
    center=sorted(stage2_results,key=lambda x:x[0])[0][1]
    all_results=candidates_with_results+stage2_results

    # Stage 3: deterministic coordinate descent around current best.
    s3=opt["stage_3_local_coordinate"]
    for rnd,frac in enumerate(s3["fractions_of_parameter_range"],start=1):
        ccands=[dict(center)]
        for name in PARAMS:
            lo=float(bounds[name]["lower"]); hi=float(bounds[name]["upper"]); step=(hi-lo)*float(frac)
            for sign in (-1,1):
                c=dict(center); c[name]=min(hi,max(lo,float(c[name])+sign*step)); ccands.append(c)
        ccands=dedup(ccands); round_results=[]
        for i,c in enumerate(ccands):
            c.update({"rho_ZS":0.0,"n_proxy":10,"n_noise":34})
            ns=f"{s3['seed_namespace']}.round{rnd}"
            res,elapsed=eval_one(c,int(s3["common_random_replicates"]),ns,int(s3["evaluation_n"]),ctx)
            rr=row(f"stage3_round{rnd}",i,res,elapsed); history.append(rr); round_results.append((res.objective,dict(c),res,f"stage3_round{rnd}"))
            print(f"stage3 round{rnd} {i+1}/{len(ccands)} objective={res.objective:.4f} pass={res.acceptance['pass']}",flush=True)
        all_results.extend(round_results)
        center=sorted(round_results,key=lambda x:x[0])[0][1]

    # Stage 3 adjudication: top five plus pilot centre under 30 independent replicates.
    sadj=opt["stage_3_adjudication"]
    ranked=sorted(all_results,key=lambda x:x[0])
    adjudication_candidates=dedup([x[1] for x in ranked[:int(sadj["candidates"])-1]]+[pilot])
    adj_results=[]
    for i,c in enumerate(adjudication_candidates):
        c.update({"rho_ZS":0.0,"n_proxy":10,"n_noise":34})
        res,elapsed=eval_one(c,int(sadj["independent_replicates"]),sadj["seed_namespace"],int(sadj["evaluation_n"]),ctx)
        rr=row("stage3_adjudication",i,res,elapsed); history.append(rr); adj_results.append((res.objective,dict(c),res,"stage3_adjudication"))
        print(f"adjudication {i+1}/{len(adjudication_candidates)} objective={res.objective:.4f} pass={res.acceptance['pass']}",flush=True)
    passing=[x for x in adj_results if x[2].acceptance["pass"]]
    selected=sorted(passing if passing else adj_results,key=lambda x:x[0])[0]

    # Stage 4 independent confirmation.
    s4=opt["stage_4_confirmation"]
    final_res,elapsed=eval_one(selected[1],int(s4["independent_replicates"]),s4["seed_namespace"],int(s4["evaluation_n"]),ctx)
    history.append(row("stage4_confirmation",0,final_res,elapsed))
    print(f"confirmation objective={final_res.objective:.4f} pass={final_res.acceptance['pass']}",flush=True)

    # Outputs.
    hist_path=outdir/"anchor_calibration_history_v1.1.0.csv"
    keys=[]
    for r in history:
        for k in r:
            if k not in keys: keys.append(k)
    with hist_path.open("w",newline="",encoding="utf-8") as fh:
        w=csv.DictWriter(fh,fieldnames=keys); w.writeheader(); w.writerows(history)
    obj={
      "object_name":"Quanzhou aggregate-parametric empirical anchor parameters",
      "version":"1.1.0","status":"ACCEPTED" if final_res.acceptance["pass"] else "FAILED_ACCEPTANCE_GATE",
      "governing_protocol":"03_protocol/simulation_protocol.yaml",
      "parameters":final_res.params,"alpha":final_res.summary["alpha"],
      "confirmation_replicates":final_res.summary["replicates"],
      "confirmation_summary":final_res.summary,"objective_rms":final_res.objective,
      "objective_components":final_res.components,"hard_acceptance":final_res.acceptance,
      "selection_stage":selected[3],"search_history_file":hist_path.name,
      "calibration_seed_master":seeds["masters"]["calibration"],
      "final_scientific_seeds_used":False
    }
    param_path=outdir/"empirical_anchor_parameters_v1.1.0.json"
    param_path.write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    sha=hashlib.sha256(param_path.read_bytes()).hexdigest()
    (outdir/"empirical_anchor_parameters_v1.1.0.json.sha256").write_text(f"{sha}  {param_path.name}\n")
    validation={"status":obj["status"],"anchor_sha256":sha,"objective":final_res.objective,
                "hard_acceptance":final_res.acceptance,"final_seeds_may_be_materialised":bool(final_res.acceptance["pass"])}
    (outdir/"anchor_validation_v1.1.0.json").write_text(json.dumps(validation,indent=2)+"\n")
    if not final_res.acceptance["pass"]:
        raise SystemExit(2)

if __name__=="__main__": main()
