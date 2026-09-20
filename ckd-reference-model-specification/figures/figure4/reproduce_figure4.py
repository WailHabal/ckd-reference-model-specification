#!/usr/bin/env python3
"""Reproduce the revised, mean-based CKD Figure 4 from frozen scenario outputs.

Usage:
  python reproduce_figure4.py --source source_data/CKD_Wail_All_Prespecified_Scenario_Results.csv --out .

No models are fitted. Each small marker is a scenario mean. Each large marker
is the equally weighted arithmetic mean of the scenario means in that group.
A/B are unconnected grouped dot plots. C/D use pale min-to-max strips, not CIs.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import shutil
import subprocess
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from matplotlib.ticker import FormatStrFormatter
from matplotlib import font_manager
import cairosvg
from PIL import Image

STEM = "CKD_Figure_4"
VERSION = "v3"
FACTORS = [
    ("alternative_baseline_shapes", "baseline shape"),
    ("event_prevalence", "prevalence"),
    ("missingness", "missingness"),
    ("panel_dimension", "panel size"),
    ("sample_size", "sample size"),
    ("signal_reliability_rho_W", "signal reliability"),
    ("spline_n_knots", "spline knots"),
]
CONDITIONS = [(0.,0.),(.8,0.),(0.,.3),(.8,.3)]
PALETTE = dict(cream="#FBF8F4", rose="#C77984", carmine="#9E1F3F",
               deep="#6E1028", ink="#382D2D", axis="#968B80", zero="#B4AAA0")
# Shapes and colours consistently identify additive, XGBoost, and interaction terms.
STYLES = {
    "A1-A0": ("rose", "s", r"$A_1-A_0$"),
    "A2-A1": ("rose", "s", r"$A_2-A_1$"),
    "A0-L": ("rose", "s", r"$A_0-L$"),
    "X1-X0": ("carmine", "o", r"$X_1-X_0$"),
    "X2-X1": ("carmine", "o", r"$X_2-X_1$"),
    "signal_interaction": ("deep", "^", r"$I_s$"),
}
SVGNS = "http://www.w3.org/2000/svg"
XLINK = "http://www.w3.org/1999/xlink"

def blend(fg: str, bg: str, weight: float) -> str:
    f = np.array([int(fg[i:i+2],16) for i in (1,3,5)])
    b = np.array([int(bg[i:i+2],16) for i in (1,3,5)])
    c = np.rint(weight*f+(1-weight)*b).astype(int)
    return "#" + "".join(f"{x:02x}" for x in c)

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def group_summary(df: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    return df.groupby(group_cols,dropna=False,sort=False).agg(
        n_scenarios=("scenario_id","nunique"),
        arithmetic_mean=("mean","mean"), median_for_audit_only=("mean","median"),
        minimum_scenario_mean=("mean","min"),maximum_scenario_mean=("mean","max")
    ).reset_index()

def panel(letter: str, width: float, height: float, left: float,
          bottom: float, right: float, top: float):
    # Each panel is a separate Matplotlib figure; SVG composition preserves vectors.
    fig = plt.figure(figsize=(width,height),dpi=180,facecolor="white")
    ax = fig.add_axes([left/width,bottom/height,
                       (width-left-right)/width,(height-bottom-top)/height])
    ax.set_facecolor(PALETTE["cream"])
    for spine in ax.spines.values():
        spine.set_linewidth(.6)
        spine.set_color(PALETTE["axis"])
    ax.tick_params(axis="both",labelsize=8.3,width=.65,length=3,
                   color=PALETTE["axis"],labelcolor=PALETTE["ink"],pad=3)
    fig.text(.035,.963,letter,ha="left",va="top",fontsize=16,
             weight="bold",color=PALETTE["ink"])
    return fig,ax

def key(fig, estimands, columns):
    handles=[]
    for e in estimands:
        color_key,marker,label=STYLES[e]
        handles.append(Line2D([],[],linestyle="None",marker=marker,
            markerfacecolor=PALETTE[color_key],markeredgecolor="white",
            markeredgewidth=.45,markersize=5.6,label=label))
    return fig.legend(handles=handles,ncol=columns,frameon=False,fontsize=8.7,
        handletextpad=.5,columnspacing=1.2,handlelength=.8,borderaxespad=0,
        loc="center",bbox_to_anchor=(.60,.94))

def add_means(ax, df, estimands, conditions, selector):
    offsets=np.linspace(-.12,.12,len(estimands))
    for offset,e in zip(offsets,estimands):
        ck,m,_=STYLES[e]; color=PALETTE[ck]
        for x,condition in enumerate(conditions):
            rows=selector(df,condition)
            rows=rows[rows.estimand==e].sort_values("scenario_id")
            values=rows["mean"].to_numpy(float)
            # Fixed symmetric symbol offsets are graphical only and deterministic.
            jitter=np.linspace(-.042,.042,len(values))
            ax.scatter(x+offset+jitter,values,s=8.0,marker=m,
                c=blend(color,PALETTE["cream"],.43),edgecolors="none",zorder=3)
            ax.scatter(x+offset,float(np.mean(values)),s=34,marker=m,c=color,
                edgecolors=PALETTE["cream"],linewidths=.65,zorder=5)

def factor_plot(ax, df, estimands):
    offsets=[0.] if len(estimands)==1 else [-.16,.16]
    for e,off in zip(estimands,offsets):
        ck,marker,_=STYLES[e]; col=PALETTE[ck]
        for j,(f,label) in enumerate(FACTORS):
            rows=df[(df.factor==f)&(df.estimand==e)].sort_values("scenario_id")
            vals=rows["mean"].to_numpy(float)
            lo,hi=float(vals.min()),float(vals.max())
            y=j+off
            ax.add_patch(Rectangle((lo,y-.115),hi-lo,.23,
                         facecolor=blend(col,PALETTE["cream"],.18),
                         edgecolor="none",zorder=1))
            jit=np.linspace(-.04,.04,len(vals))
            ax.scatter(vals,y+jit,s=9.5,marker=marker,
                c=blend(col,PALETTE["cream"],.68),edgecolors="none",zorder=3)
            ax.scatter(float(vals.mean()),y,s=32,marker=marker,c=col,
                edgecolors=PALETTE["cream"],linewidths=.65,zorder=5)
    ax.axvline(0,color=PALETTE["zero"],lw=.7,ls=(0,(3,3)),zorder=0)
    ax.set_ylim(6.5,-.5)
    ax.set_yticks(range(7))
    ax.set_xlabel("Mean AUROC contrast",fontsize=9.4,labelpad=5,color=PALETTE["ink"])
    ax.xaxis.set_major_formatter(FormatStrFormatter("%.2f"))

def checks_and_svg(fig,ax,legend,letter):
    fig.canvas.draw()
    renderer=fig.canvas.get_renderer()
    ab=ax.get_window_extent(renderer)
    lb=legend.get_window_extent(renderer)
    assert not ab.overlaps(lb), f"Legend intersects panel {letter} axes"
    cb=fig.bbox
    assert cb.contains(lb.x0,lb.y0) and cb.contains(lb.x1,lb.y1), f"Legend clips in {letter}"
    outside=[]
    for t in fig.findobj(matplotlib.text.Text):
        if not t.get_visible() or not t.get_text(): continue
        bb=t.get_window_extent(renderer)
        if bb.x0 < cb.x0-1 or bb.y0 < cb.y0-1 or bb.x1 > cb.x1+1 or bb.y1 > cb.y1+1:
            outside.append(t.get_text())
    # Matplotlib's hidden offset text and tick duplicates are excluded above.
    assert not outside, (letter,"Text outside panel canvas",outside)
    b=io.StringIO()
    with matplotlib.rc_context({"svg.hashsalt":f"ckd_f4_{VERSION}_{letter}"}):
        fig.savefig(b,format="svg",metadata={"Date":None,"Creator":"CKD figure reporting script"})
    plt.close(fig)
    return b.getvalue(), {
        "legend_outside_plot":True,"visible_text_within_canvas":True,
        "axis_bbox_pixels":list(map(float,ab.bounds)),
        "legend_bbox_pixels":list(map(float,lb.bounds))
    }

def compose(svgs,positions,width_pt,height_pt):
    ET.register_namespace("",SVGNS)
    ET.register_namespace("xlink",XLINK)
    root=ET.Element(f"{{{SVGNS}}}svg",{
        "width":f"{width_pt}pt","height":f"{height_pt}pt",
        "viewBox":f"0 0 {width_pt} {height_pt}","version":"1.1"})
    for key_name,raw in svgs.items():
        node=ET.fromstring(raw)
        ids={el.attrib["id"]:f"{key_name}_{el.attrib['id']}"
             for el in node.iter() if "id" in el.attrib}
        for el in node.iter():
            for k,v in list(el.attrib.items()):
                if k=="id": el.attrib[k]=ids[v]
                elif k.endswith("href") and v.startswith("#") and v[1:] in ids:
                    el.attrib[k]="#"+ids[v[1:]]
                else:
                    el.attrib[k]=re.sub(r"url\(#([^)]+)\)",lambda m:f"url(#{ids.get(m.group(1),m.group(1))})",v)
        x,y=positions[key_name]
        g=ET.SubElement(root,f"{{{SVGNS}}}g",{"transform":f"translate({x} {y})"})
        for child in list(node):g.append(child)
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)

def main(source: str|Path,output: str|Path) -> dict:
    source=Path(source); output=Path(output)
    if not source.is_file(): raise FileNotFoundError(source)
    output.mkdir(parents=True,exist_ok=True)
    plotdir=output/"plot_data";plotdir.mkdir(exist_ok=True)
    data=pd.read_csv(source)
    subset=data[(data.metric=="AUROC") &
                (data.estimand_group=="ordered_or_factorial_contrast")].copy()
    a=subset[(subset.module=="proxy_sensitivity")&subset.estimand.isin(["A1-A0","X1-X0"])].copy()
    b=subset[(subset.module=="signal_contamination")&subset.estimand.isin(["A2-A1","X2-X1","signal_interaction"])].copy()
    cd=subset[(subset.module=="one_factor")&subset.estimand.isin(["A0-L","X1-X0","X2-X1"])].copy()
    assert (a.scenario_id.nunique(),b.scenario_id.nunique(),cd.scenario_id.nunique())==(36,16,22)
    assert (len(a),len(b),len(cd))==(72,48,66)
    assert not pd.concat([a,b,cd]).duplicated(["scenario_id","estimand"]).any()
    assert np.isfinite(pd.concat([a,b,cd])["mean"].to_numpy()).all()
    assert (pd.concat([a,b,cd]).scenario_status=="COMPLETE").all()
    assert a.groupby(["rho_P","estimand"]).size().eq(9).all()
    assert b.groupby(["rho_P","rho_ZS","estimand"]).size().eq(4).all()
    vals=b.pivot(index="scenario_id",columns="estimand",values="mean")
    interaction_residual=float(np.max(np.abs(vals["X2-X1"]-vals["A2-A1"]-vals["signal_interaction"])))
    assert interaction_residual<1e-12
    cols=["scenario_id","gamma","beta","rho_P","rho_ZS","factor","factor_level",
          "estimand","mean","sd","mcse","n","successful_replicates"]
    a[cols].to_csv(plotdir/"panel_A_scenario_means.csv",index=False)
    b[cols].to_csv(plotdir/"panel_B_scenario_means.csv",index=False)
    cd[cols].to_csv(plotdir/"panels_C_D_scenario_means.csv",index=False)
    group_summary(a,["rho_P","estimand"]).to_csv(plotdir/"panel_A_arithmetic_means.csv",index=False)
    group_summary(b,["rho_P","rho_ZS","estimand"]).to_csv(plotdir/"panel_B_arithmetic_means.csv",index=False)
    group_summary(cd,["factor","estimand"]).to_csv(plotdir/"panels_C_D_ranges_and_means.csv",index=False)

    fonts={f.name for f in font_manager.fontManager.ttflist}
    chosen=next((f for f in ["Arial","Arimo","Liberation Sans","DejaVu Sans"] if f in fonts),"DejaVu Sans")
    plt.rcParams.update({"font.family":chosen,"font.size":9,"svg.fonttype":"path",
        "text.color":PALETTE["ink"],"mathtext.fontset":"custom",
        "mathtext.rm":chosen,"mathtext.it":f"{chosen}:italic",
        "mathtext.bf":f"{chosen}:bold","axes.unicode_minus":True})
    svgs={};qa={}
    # A
    f,ax=panel("A",3.6,3.1,.62,.46,.16,.50)
    add_means(ax,a,["A1-A0","X1-X0"],[0.,.5,.8,.9],
              lambda df,c: df[df.rho_P==c])
    ax.set_xlim(-.45,3.45);ax.set_ylim(-.029,.003)
    ax.set_xticks(range(4),["0.0","0.5","0.8","0.9"])
    ax.set_yticks([0,-.005,-.010,-.015,-.020,-.025])
    ax.yaxis.set_major_formatter(FormatStrFormatter("%.3f"))
    ax.set_xlabel(r"Proxy–baseline correlation  $\rho_P$",fontsize=9.0,labelpad=5)
    ax.set_ylabel("Mean AUROC contrast",fontsize=9.3,labelpad=4)
    ax.axhline(0,color=PALETTE["zero"],lw=.7,ls=(0,(3,3)),zorder=0)
    leg=key(f,["A1-A0","X1-X0"],2)
    svgs["A"],qa["A"]=checks_and_svg(f,ax,leg,"A")
    # B
    f,ax=panel("B",3.6,3.1,.57,.46,.12,.50)
    add_means(ax,b,["A2-A1","X2-X1","signal_interaction"],CONDITIONS,
              lambda df,c: df[(df.rho_P==c[0])&(df.rho_ZS==c[1])])
    ax.set_xlim(-.45,3.45);ax.set_ylim(-.005,.073)
    ax.set_xticks(range(4),["0 / 0","0.8 / 0","0 / 0.3","0.8 / 0.3"])
    ax.set_yticks([0,.01,.02,.03,.04,.05,.06,.07])
    ax.yaxis.set_major_formatter(FormatStrFormatter("%.2f"))
    ax.set_xlabel(r"$\rho_P$ / $\rho_{ZS}$",fontsize=9.4,labelpad=5)
    ax.set_ylabel("Mean AUROC contrast",fontsize=9.3,labelpad=4)
    ax.axhline(0,color=PALETTE["zero"],lw=.7,ls=(0,(3,3)),zorder=0)
    leg=key(f,["A2-A1","X2-X1","signal_interaction"],3)
    svgs["B"],qa["B"]=checks_and_svg(f,ax,leg,"B")
    # C
    f,ax=panel("C",3.6,3.5,1.14,.47,.16,.47)
    factor_plot(ax,cd,["X1-X0"])
    ax.set_yticks(range(7),[x[1] for x in FACTORS])
    ax.set_xlim(-.0265,.0015);ax.set_xticks([-.02,-.01,0.])
    leg=key(f,["X1-X0"],1)
    svgs["C"],qa["C"]=checks_and_svg(f,ax,leg,"C")
    # D
    f,ax=panel("D",3.6,3.5,.57,.47,.12,.47)
    factor_plot(ax,cd,["A0-L","X2-X1"])
    ax.tick_params(axis="y",labelleft=False)
    ax.set_xlim(-.0015,.0285);ax.set_xticks([0.,.01,.02])
    leg=key(f,["A0-L","X2-X1"],2)
    svgs["D"],qa["D"]=checks_and_svg(f,ax,leg,"D")

    vector=compose(svgs,{"A":(0,0),"B":(259.2,0),"C":(0,223.2),"D":(259.2,223.2)},518.4,475.2)
    assert b"<image" not in vector
    svgpath=output/f"{STEM}_{VERSION}.svg";svgpath.write_bytes(vector)
    pdfpath=output/f"{STEM}_{VERSION}_vector.pdf"
    cairosvg.svg2pdf(bytestring=vector,write_to=str(pdfpath))
    epspath=output/f"{STEM}_{VERSION}.eps"
    exe=shutil.which("pdftops")
    if exe is None: raise RuntimeError("EPS export requires pdftops from Poppler.")
    run=subprocess.run([exe,"-eps",str(pdfpath),str(epspath)],capture_output=True,text=True,timeout=30)
    if run.returncode: raise RuntimeError(run.stderr)
    pngpath=output/f"{STEM}_600dpi_{VERSION}.png"
    pngbytes=cairosvg.svg2png(bytestring=vector,output_width=4320,output_height=3960)
    with Image.open(io.BytesIO(pngbytes)) as img:
        image=img.convert("RGB")
        image.save(pngpath,dpi=(600,600),optimize=True)
        image.save(output/f"{STEM}_600dpi_{VERSION}.jpg",quality=98,subsampling=0,dpi=(600,600))
    eps=epspath.read_text(errors="replace")
    # Poppler defines image procedures in its prolog even for vector-only pages.
    pagebody=eps.split("%%Page:",1)[-1]
    bitmap_calls=re.findall(r"(?m)^\s*(?:[0-9 ]+\s+)?(?:pdfIm|pdfImM|image|colorimage)\b",pagebody)
    assert not bitmap_calls,bitmap_calls
    result={
        "figure":"Figure 4","version":VERSION,"source_sha256":sha(source),
        "source_filename":source.name,"font":chosen,
        "dimensions_inches":[7.2,6.6],"dimensions_pixels":[4320,3960],
        "nominal_dpi":600,"panel_count":4,"panel_labels":["A","B","C","D"],
        "panel_titles":False,"panels_A_B_connecting_lines":False,
        "aggregation":"Equally weighted arithmetic mean of scenario means; not replicate-weighted",
        "n_scenarios_by_module":{"proxy_sensitivity":36,"signal_contamination":16,"one_factor":22},
        "n_displayed_scenario_contrasts":186,"n_summary_symbols":41,
        "line_intervals_drawn":False,"one_factor_range_encoding":"Pale filled min-to-max strips with individual scenario means",
        "shared_C_D_factor_order":[x[1] for x in FACTORS],
        "interaction_max_abs_algebraic_residual":interaction_residual,
        "styles":{e:{"colour":PALETTE[c],"marker":m} for e,(c,m,l) in STYLES.items()},
        "svg_contains_raster_image":False,"eps_page_contains_bitmap_call":bool(bitmap_calls),
        "layout_checks":qa,"model_refits":0,"simulation_reruns":0,
        "files":{p.name:sha(p) for p in [svgpath,pdfpath,epspath,pngpath,output/f"{STEM}_600dpi_{VERSION}.jpg"]},
    }
    (output/"figure4_validation.json").write_text(json.dumps(result,indent=2))
    return result

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,default=Path(__file__).parent/"source_data"/"CKD_Wail_All_Prespecified_Scenario_Results.csv")
    parser.add_argument("--out",type=Path,default=Path(__file__).parent)
    args=parser.parse_args()
    print(json.dumps(main(args.source,args.out),indent=2))
