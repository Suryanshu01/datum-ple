"""Reproduce the study using an unchanged export. Reads data without running any archived code."""
import csv
import json
import math
import re
import statistics
import sys
from collections import defaultdict
from decimal import Decimal as D
from io import BytesIO
from itertools import product
from pathlib import Path
from zipfile import ZipFile

from openpyxl import load_workbook
import yaml
from audit import rectangles, gap, routes

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"entry"))
from engineering import separation, reconcile
from inspect_export import scan


def report_csv(file, rows):
    with file.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def traces(root,meta,kit,out):
    tasks=yaml.safe_load((kit/"eval/dev_set.yaml").read_text())["tasks"]
    assert set(t["id"] for t in tasks)==set(meta) and len(meta)==29
    rows=[]
    for t in tasks:
        name=t["id"]
        m=meta[name]
        folder=root/"artifacts"/name
        data=json.loads((folder/"trajectory.json").read_text())
        steps=data["steps"]
        assert len(steps)==data["final_metrics"]["total_steps"]
        files=[scan(folder/"files"/f) for f in m["files"]]
        assert all(f["ok"] for f in files)
        n=sum(len(s.get("tool_calls",[])) for s in steps)
        last=steps[-1]
        commands=last.get("tool_calls") or []
        writes=[s["step_id"] for s in steps for c in s.get("tool_calls",[])
                if c["function_name"]=="write_file" and c["arguments"].get("path","").endswith("/output/solution.py")]
        rows.append(dict(task=name,discipline=t["domain"].split()[0],reward=m["reward"],
             label=m["run"],agent=data["agent"]["name"],steps=len(steps),tools=n,files=len(files),
             final_tool=commands[-1]["function_name"] if commands else "",
             final_observed=bool(last.get("observation")) if commands else "",
             solution_write_steps=" ".join(map(str,writes)),uncached=sum(f.get("missing_caches",0) for f in files)))
    report_csv(out/"traces.csv",rows)
    groups={}
    for tag in sorted(set(r["discipline"] for r in rows)):
        rr=[r for r in rows if r["discipline"]==tag]
        groups[tag]=dict(tasks=len(rr),mean=round(statistics.mean(r["reward"] for r in rr),6),
                         full=sum(r["reward"]==1 for r in rr), partial=sum(0<r["reward"]<1 for r in rr),
                         zero_file=sum(r["reward"]==0 and r["files"]>0 for r in rr),
                         zero_empty=sum(r["reward"]==0 and r["files"]==0 for r in rr))
    budgets={}
    for n in [24,48,72,96,120,144,160]:
        finished=[r for r in rows if r["steps"]<=n and not r["final_tool"]]
        budgets[n]=dict(finished=len(finished), exposures=sum(min(r["steps"],n) for r in rows))
    return dict(disciplines=groups,files=sum(r["files"] for r in rows),total_steps=sum(r["steps"] for r in rows),
                calls=sum(r["tools"] for r in rows),last_tool=[r["task"] for r in rows if r["final_tool"]],
                mapping_matches=all(bool(r["final_tool"])==(not r["files"]) for r in rows),
                completion_at_recorded_step=budgets)


def money(root,meta,out):
    task="mv-conveyance-study"
    p=root/"artifacts"/task
    with ZipFile(p/"files"/next(iter(meta[task]["files"]))) as z:
        workbook=BytesIO(z.read("conveyance_study.xlsx"))
        report=z.read("conveyance_study_report.md").decode()
    reported=re.search(r"Total of the seven recommended designs: .{0,3}\$([0-9,]+)",report)[1].replace(",","")
    wb=load_workbook(workbook,read_only=True,data_only=False)
    items={row[0]:row for row in list(wb['Items'].values)[1:]}
    params=dict(list(wb['Markups'].values)[1:8])
    assert list(params)==['jooh_pct','hooh_pct','profit_pct','bond_rate_pct','escalation_factor','contingency_pct','sioh_pct']
    factor=math.prod((D(str(v)) if k=='escalation_factor' else 1+D(str(v))/100) for k,v in params.items())
    independent=[]
    match={}
    steps=json.loads((p/"trajectory.json").read_text())["steps"]
    step=next(s for s in steps if s["step_id"]==88)
    cmd=step["tool_calls"][0]["arguments"]["command"]
    assert "abs(t-ref)<1" in cmd
    for line in step["observation"]["results"][0]["content"].splitlines():
        fields=line.split()
        if fields[-1]=="OK":match[fields[0]]=D(fields[2])
    for i,row in enumerate(list(wb['Alternatives'].values)[1:],2):
        if row[-1]!="Y":continue
        code=row[0]
        assert row[1]==items[code][1] and row[19]==f'=Q{i}+R{i}+S{i}'
        computed=sum(D(str(v)) for v in row[6:10])*factor
        assert abs(match[code]-computed)<D("0.005")
        independent.append(dict(id=code,saved=str(items[code][8]),recomputed=str(computed)))
    assert len(independent)==len(match)==len(items)==7
    wb.close()
    report_csv(out/"estimate.csv",independent)
    ans=reconcile(independent,reported,0,"1")
    assert D(ans['largest_absolute_difference'])<1
    return dict(ans,factor=str(factor),recomputed_at_cent_precision=str(sum(match.values())))


def geometry(root,meta,out):
    lit=routes(root,meta)
    g=lit["TRAY_BUS_SEP"]
    def box(rs,h):
        return [dict(id=str(i+1),lo=[a,b,-60-h],hi=[c,d,-60]) for i,(a,b,c,d) in enumerate(rs)]
    def length(r):
        return sum(math.dist(x,y) for x,y in r)
    data=[]
    for name,d,e in [("Original",0,0),("Spread only",5,0),("Spread and east return",5,3.5)]:
        tray=rectangles(lit["CT-1"],lit["TRAY_W"],-d/2)
        bus_route=lit['BW-1']
        end=max(x for s in bus_route for x,y in s)
        moved=[[(x+e if x==end else x,y) for x,y in s] for s in bus_route]
        bus=rectangles(moved,lit["BUS_W"],d/2)
        args=(box(tray,lit['TRAY_H']),box(bus,lit['BUS_H']),g)
        z=separation(*args,"xy",9.)
        low=separation(*args,"y")["negative_limit"]["value"]
        high=separation(*args,"y")["positive_limit"]["value"]
        lim=z["max_per_axis_per_system"]["value"]
        assert separation(*args,"xy",lim)["robust_pass"] and not separation(*args,"xy",lim+.001)["robust_pass"]
        # Independent direct enumeration over all 41^4 combinations via multiplicities.
        # Each relative coordinate d occurs exactly 41-|d| times.
        counts=[0,0,0]
        for x,y in product(range(-40,41),repeat=2):
            minimum=min(gap((a+x,b+y,c+x,f+y),r) for a,b,c,f in tray for r in bus)
            # Independently validate the minimum against translated face intervals.
            bad=any(v[0]-u[2]-g<x<v[2]-u[0]+g and v[1]-u[3]-g<y<v[3]-u[1]+g for u in tray for v in bus)
            assert bad==(minimum<g)
            count=(41-abs(x))*(41-abs(y))
            counts[0]+=count
            counts[1]+=count*bad
            counts[2]+=count*(bad and low<=y<=high)
        assert counts[0]==41**4
        data.append(dict(design=name,spread_mm=d,east_return_mm=e,added_length_mm=length(moved)-length(bus_route),
                         y_limit_mm=min(high,-low)/2,xy_limit_mm=lim,nominal_mm=z["tightest"]["gap"],
                         worst_at_9mm=z["worst_case"]["gap"],placements=counts[0],failures=counts[1],
                         missed_by_y_only=counts[2]))
    report_csv(out/"placement.csv",data)
    return data


def efficiency():
    with (HERE/"data/kaggle-models.csv").open() as f:r=list(csv.DictReader(f))
    names=sorted(set(k["model"] for k in r))
    assert len(names)==11 and len(set((k["model"],k["harness"]) for k in r))==77
    delta={}
    for name in names:
        scores={q["harness"]:D(q["mean_score"]) for q in r if q["model"]==name}
        delta[name]=scores['Hermes']-scores['Pi']
    rr=[k for k in r if k["usd_per_task"]]
    frontier=[]
    for t in sorted(rr,key=lambda v:(D(v['usd_per_task']),-D(v['mean_score']))):
        if not frontier or D(t["mean_score"])>D(frontier[-1]["mean_score"]):
            frontier.append(t)
    return dict(priced=len(rr),matched=len(delta),higher=sum(x>0 for x in delta.values()),
                lower=sum(x<0 for x in delta.values()),same=sum(x==0 for x in delta.values()),
                median_delta=float(statistics.median(delta.values())),frontier=frontier)


def main(root,kit,out):
    out.mkdir(parents=True,exist_ok=True)
    meta=json.loads((root/"artifacts/manifest.json").read_text())["tasks"]
    results=dict(archive=traces(root,meta,kit,out),estimate=money(root,meta,out),
                 geometry=geometry(root,meta,out),cost=efficiency())
    (out/"evidence.json").write_text(json.dumps(results,indent=2)+"\n")
    print(json.dumps(dict(results,cost={k:v for k,v in results["cost"].items() if k!="frontier"}),indent=2))


if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]) if len(sys.argv)>3 else HERE/'data')
