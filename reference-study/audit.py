"""Reproduce the public Pi diagnostics, without executing any generated solution."""
import ast
from collections import Counter
import csv
from itertools import product
import json
from pathlib import Path
import statistics as stats
import sys


def routes(root,meta):
    task="data-hall-mep-routing-offset"
    file = next(iter(meta[task]["files"]))
    tree=ast.parse((root/"artifacts"/task/"files"/file).read_text())
    literals={}
    for node in tree.body:
        if not isinstance(node,ast.Assign):
            continue
        tgt=node.targets[0]
        if isinstance(tgt,ast.Tuple) and all(isinstance(n,ast.Name) for n in tgt.elts):
            if tgt.elts[0].id in ("BUS_W","TRAY_W"):
                literals.update(zip([x.id for x in tgt.elts],ast.literal_eval(node.value)))
        if isinstance(tgt,ast.Name):
            if tgt.id in ("TRAY_BUS_SEP","ENTRY"):
                literals[tgt.id]=ast.literal_eval(node.value)
            if tgt.id=="SERVICES":
                for key,val in zip(node.value.keys,node.value.values):
                    literals[ast.literal_eval(key)]=ast.literal_eval(next(x.value for x in val.keywords if x.arg=="segs"))
    return literals


def rectangles(segs,width,delta):
    # In plan, extend by half the section width normal to the segment only.
    out=[]
    for (x,y),(u,v) in segs:
        assert (x==u) != (y==v)
        dx,dy=(width/2,0) if x==u else (0,width/2)
        out.append((min(x,u)-dx,min(y,v)-dy+delta,max(x,u)+dx,max(y,v)+dy+delta))
    return out


def gap(a,b):
    # Same elevation band, use the output's largest clear axis convention.
    return max(0,a[0]-b[2],b[0]-a[2],a[1]-b[3],b[1]-a[3])


def sweep(lit,halfspan=20):
    def measure(d1,d2,widths):
        a=rectangles(lit["CT-1"],lit["TRAY_W"]*widths,d1)
        b=rectangles(lit["BW-1"],lit["BUS_W"]*widths,d2)
        return min((gap(x,y),i+1,j+1) for i,x in enumerate(a) for j,y in enumerate(b))
    data=[]
    for dt,db in product(range(-halfspan,halfspan+1),repeat=2):
        actual,i,j=measure(dt,db,1)
        thin=measure(dt,db,0)[0]
        data.append([dt,db,actual,thin,i,j])
    return data


def audit(root,out):
    out.mkdir(exist_ok=True,parents=True)
    meta=json.loads((root/"artifacts"/"manifest.json").read_text())["tasks"]
    assert len(meta)==29
    results=[]
    for task,row in sorted(meta.items()):
        score=row["reward"]
        files=len(row["files"])
        cat=("Full credit" if score==1 else "Partial credit" if score>0 else
             "Zero with file" if files else "Zero without file")
        results.append([task,score,files,cat,row["run"]])
    with (out/"public-manifest.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["task","archived_reward","file_count","group","run_label"])
        w.writerows(results)
    lit=routes(root,meta)
    obs=sweep(lit)
    with (out/"offset-sweep.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["tray_dy_mm","busway_dy_mm","face_gap_mm","center_gap_mm","tray_index","busway_index"])
        w.writerows(obs)
    floor=lit["TRAY_BUS_SEP"]
    lost=sum(1-x[1] for x in results)
    totals={"archived_mean":stats.mean(r[1] for r in results),"groups":dict(Counter(r[3] for r in results)),
            "lost":lost,"partial_share":sum(1-r[1] for r in results if r[3]=="Partial credit")/lost,
            "array_shape":[len(lit["CT-1"]),len(lit["BW-1"])],
            "entry_y":lit["ENTRY"][1],"tray_width":lit["TRAY_W"],"bus_width":lit["BUS_W"],
            "floor":floor, "nominal":next(r for r in obs if r[:2]==[0,0]),
            "min_symmetric_entry_tolerance":(floor+(lit["TRAY_W"]+lit["BUS_W"])/2)/2,
            "positions":len(obs),"center_fail":sum(r[3]<floor for r in obs),
            "face_fail":sum(r[2]<floor for r in obs),
            "opposite_8mm":next(r for r in obs if r[:2]==[8,-8]),
            "common_fail":sum(r[2]<floor for r in obs if r[0]==r[1]),
            "relative_shift_pass":sorted(set(r[0]-r[1] for r in obs if r[2]>=floor))}
    # Confirm each interval boundary independently of the grid using the custom geometry tool.
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"entry"))
    from engineering import separation
    def boxes(code,width,dy):
        return [dict(id=str(i+1),lo=[a,b,-60-height],hi=[c,d,-60])
                for height in [lit[width.replace("_W","_H")]]
                for i,(a,b,c,d) in enumerate(rectangles(lit[code],lit[width],dy))]
    def check(dy):
        return separation(boxes("CT-1","TRAY_W",dy),boxes("BW-1","BUS_W",0),floor,"y",8)
    base=check(0)
    low,high=base["negative_limit"]["value"],base["positive_limit"]["value"]
    assert all((low<=r[0]-r[1]<=high)==(r[2]>=floor) for r in obs)
    center=(low+high)/2
    totals["original"]=base
    totals["recenter_by"]=center
    totals["recentered"]=check(center)
    totals["best_integer_gap"]=max(r[2] for r in obs)
    totals["best_integer_deltas"]=sorted(set(r[0]-r[1] for r in obs if r[2]==totals["best_integer_gap"]))
    print(json.dumps(totals,indent=2))
    (out/"audit.json").write_text(json.dumps(totals,indent=2)+"\n")
    return totals


if __name__=="__main__":
    audit(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else Path(__file__).resolve().parent/"data")
