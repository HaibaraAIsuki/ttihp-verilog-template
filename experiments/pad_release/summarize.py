"""Create a compact machine-readable PDF-independent pad-release evidence record."""
import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[2]


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def summarize(physical, paths, clock, release):
    r=physical/"runs/wokwi"
    metrics=json.loads((r/"final/metrics.json").read_text())
    timing=json.loads(paths.read_text())
    result={"core_sha256":digest(physical/"src/ppe_engine.v"),
            "gds_sha256":digest(next((physical/"tt_submission").glob("*.gds"))),
            "clock_ns":clock,
            "raw_data_can_change_on_release_edge":not release,
            "metrics":{k:metrics.get(k) for k in [
                "design__instance__area__stdcell","design__instance__area__class:macro",
                "design__max_slew_violation__count","design__max_cap_violation__count",
                "design__max_fanout_violation__count","route__drc_errors",
                "design__lvs_error__count","antenna__violating__nets","route__wirelength",
                "timing__setup__ws","timing__hold__ws"]},
            "data_transition_after_oe_fall_ns":[]}
    power="\n".join(p.read_text(errors="replace") for p in r.glob("*-openroad-irdropreport/*.log"))
    result["power_verified"]={key:f"All shapes on net {key} are connected" in power for key in ["VPWR","VGND"]}
    for raw in timing:
        row={"corner":raw["corner"],"model":raw["model"],"lane":raw["lane"]}
        # Independent late/early arrival times give a conservative interval.
        for edge,key in [("fall","uio_out"),("rise","uio_out_rise")]:
            shift=clock if release else 0
            row[edge]=[round(shift+raw[key+"_min"]-raw["uio_oe_max"],6),
                       round(shift+raw[key+"_max"]-raw["uio_oe_min"],6)]
        result["data_transition_after_oe_fall_ns"].append(row)
    return result


def render(data,path):
    """Plot conservative modeled data/enable separation with explicit panel axes."""
    labels=["fast","typical","slow"]
    corners=["nom_fast_1p32V_m40C","nom_typ_1p20V_25C","nom_slow_1p08V_125C"]
    v=[('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1020 365" role="img">'
        '<title>Routed GPIO output-data transition relative to output-enable release</title>'
        '<desc>Left panel models a same-cycle release. Right panel models one cycle of data hold.</desc>'),
       '<rect width="1020" height="365" fill="#fff"/>',
       '<g font-family="Arial,sans-serif" fill="#102338">',
       '<text x="30" y="38" font-size="24" font-weight="700">When does output data change after release?</text>',
       '<text x="30" y="65" font-size="15">Nanoseconds at the project boundary. Intervals span all four lanes and both data directions.</text>']
    pairs=[("v4c","Same-cycle update",-1.05,.08,"#ab4d17"),("v4d","Registered hold",18.5,20.0,"#08766c")]
    for panel,(variant,title,start,end,color) in enumerate(pairs):
        x=30+panel*500; x0=x+85; x1=x+455
        def sx(a): return x0+(a-start)/(end-start)*(x1-x0)
        v+=[f'<text x="{x}" y="109" font-size="18" font-weight="700">{variant} · {title}</text>']
        for i,(lab,cor) in enumerate(zip(labels,corners)):
            rows=[r for r in data[variant]["data_transition_after_oe_fall_ns"] if r["corner"]==cor and r["model"]=="spef"]
            lo=min(min(r["rise"][0],r["fall"][0]) for r in rows)
            hi=max(max(r["rise"][1],r["fall"][1]) for r in rows)
            y=150+i*52; a,b=sx(lo),sx(hi)
            v+=[f'<text x="{x}" y="{y+5}" font-size="14">{lab}</text>',
                f'<line x1="{x0}" x2="{x1}" y1="{y}" y2="{y}" stroke="#e1e6eb"/>',
                f'<line x1="{a:.2f}" x2="{b:.2f}" y1="{y}" y2="{y}" stroke="{color}" stroke-width="6" stroke-linecap="round"/>',
                f'<text x="{(a+b)/2:.2f}" y="{y-11}" text-anchor="middle" font-size="13">{lo:.3f} to {hi:.3f}</text>']
        for tick in ([-1,-.75,-.5,-.25,0] if panel==0 else [18.5,19,19.5,20]):
            a=sx(tick);v+=[f'<line x1="{a:.2f}" x2="{a:.2f}" y1="274" y2="281" stroke="#8091a0"/>',
                           f'<text x="{a:.2f}" y="299" text-anchor="middle" font-size="13">{tick:g}</text>']
    v+=['<text x="30" y="338" font-size="14">Negative values mean data can change while OE is still active. Positive values mean data follows OE. Each panel uses its own axis.</text>',
        '</g></svg>']
    path.write_text("\n".join(v)+"\n")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline",type=Path,required=True)
    p.add_argument("--candidate",type=Path,required=True)
    p.add_argument("--baseline-paths",type=Path,required=True)
    p.add_argument("--candidate-paths",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--svg",type=Path)
    a=p.parse_args()
    data={"v4c":summarize(a.baseline,a.baseline_paths,20,False),
          "v4d":summarize(a.candidate,a.candidate_paths,20,True)}
    a.out.write_text(json.dumps(data,indent=2)+"\n")
    if a.svg:render(data,a.svg)


if __name__=="__main__":
    main()
