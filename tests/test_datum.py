"""Offline tests. None of the fixtures are official dev tasks."""
import asyncio
import io
import json
import math
import os
from pathlib import Path
import random
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import httpx
import agent_tools
from engineering import clearance, distance, margin, separation, reconcile
from harness import Run, estimate
from inspect_export import scan
from model import Model, Repack


def call(tool, args, tag=1):
    return {"id":str(tag),"type":"function","function":{"name":tool,"arguments":json.dumps(args)}}


def response(*calls):
    return {"role":"assistant","tool_calls":[call(n,a,k+1) for k,(n,a) in enumerate(calls)]},"tool_calls"


class Geometry(unittest.TestCase):
    def test_line_tolerances_can_hide_total(self):
        rows=[dict(id=str(i),saved="50",recomputed="50.09") for i in range(7)]
        r=reconcile(rows,"350",0,"0.10")
        self.assertEqual(r["over_tolerance"],0)
        self.assertEqual(r["sum_then_round"],"351")
        self.assertEqual(r["round_then_sum"],"350")
        self.assertFalse(r["passed"])

    def test_precision_and_duplicate_keys(self):
        row=dict(id="C1",saved="-1.005",recomputed="-1.005")
        self.assertTrue(reconcile([row],"-1.01",2)["passed"])
        for bad in ([row,row], [dict(row,saved="NaN")],[dict(row,recomputed="1E99")],[]):
            with self.assertRaises(ValueError):
                reconcile(bad,"0")

    def test_cross_unit(self):
        self.assertTrue(margin(1,"ft",">=",304.8,"mm")["passed"])
        self.assertFalse(margin(1,"ft",">",304.8,"mm")["passed"])
        self.assertAlmostEqual(margin(1,"kip","<=",10,"kN")["margin"],5.5517783847395)
        self.assertTrue(margin(1.5,"%","<=",.015,"1")["passed"])

    def test_adverse(self):
        self.assertAlmostEqual(margin(4,"ft",">=",1200,"mm",.1)["margin"],-11.28)
        self.assertFalse(margin(1200,"W","<=",1.2,"kW",1)["passed"])

    def test_bad_inputs(self):
        for args in [(1,"W",">=",1,"VA"), (1,"mm","<=",1,"mm",-1), (math.inf,"A",">",2,"A"),
                     (30,"C",">=",30,"deltaC"),(True,"A",">=",1,"A")]:
            with self.assertRaises(ValueError):
                margin(*args)

    def test_midspan(self):
        r=clearance([[0,0,0],[9,0,0]],[dict(lo=[3,.15,0],hi=[4,1,2])],.1,.06)
        self.assertAlmostEqual(r["tightest"][0]["slack"],-.01)
        self.assertEqual(r["violations"],1)

    def test_corner(self):
        d,t,p=distance([0,2,0],[2,0,0],[1.2,1.2,-1],[2,2,1])
        self.assertAlmostEqual(t,.5)
        self.assertAlmostEqual(d,math.sqrt(.08))
        self.assertEqual(p,[1,1,0])

    def test_degenerate(self):
        box=dict(lo=[0,0,0],hi=[1,1,1])
        self.assertEqual(clearance([[0,0,0]]*2,[box],0,0)["violations"],1)
        self.assertEqual(clearance([[3,0,0]]*2,[box],1,1)["violations"],0)

    def test_safe_interval(self):
        def box(y):
            return {"id":str(y),"lo":[0,y,0],"hi":[90,y+5,10]}
        a=separation([box(0)],[box(-20),box(23)],10,"y",3)
        self.assertEqual(a["negative_limit"]["value"],-5)
        self.assertEqual(a["positive_limit"]["value"],8)
        self.assertFalse(a["robust_pass"])
        self.assertTrue(separation([box(0)],[box(-20),box(23)],10,"y",2.5)["robust_pass"])
        self.assertEqual(separation([box(0)],[box(12)],10,"y")["violations"],1)

    def test_axis_invariant(self):
        a=separation([{"lo":[0,0,0],"hi":[2,2,2]}],[{"lo":[9,0,0],"hi":[11,2,2]}],5,"z",100)
        self.assertTrue(a["robust_pass"])
        self.assertIsNone(a["positive_limit"])

    def test_diagonal_counterexample(self):
        a=[dict(lo=[0,0,0],hi=[1,1,1])]
        b=[dict(lo=[7,7,0],hi=[8,8,1])]
        for axis in ("x","y"):
            self.assertTrue(separation(a,b,5,axis,1)["robust_pass"])
        r=separation(a,b,5,"xy",1)
        self.assertFalse(r["robust_pass"])
        self.assertEqual(r["worst_case"]["gap"],4)
        self.assertEqual(r["max_per_axis_per_system"]["value"],.5)
        self.assertTrue(separation(a,b,5,"xy",.5)["robust_pass"])

    def test_unbounded_and_infeasible(self):
        a=[dict(lo=[0]*3,hi=[1]*3)]
        b=[dict(lo=[0,0,4],hi=[1,1,5])]
        self.assertEqual(separation(a,b,3,"xy",1e5)["limit_status"],"unbounded on selected axes")
        self.assertEqual(separation(a,b,4,"xy",0)["limit_status"],"infeasible at nominal")
        self.assertFalse(separation(a,b,3,"xyz",1)["robust_pass"])
        for k in ("yx","xx","q",""):
            with self.assertRaises(ValueError):
                separation(a,b,3,k,1)

    def test_joint_witness_random(self):
        rng=random.Random(91)
        for _ in range(200):
            sides=[]
            for i in range(2):
                lo=[rng.randint(-11,11) for _ in range(3)]
                sides.append([dict(lo=lo,hi=[d+rng.randint(1,5) for d in lo])])
            axis=rng.choice(["xy","yz","xz","xyz"])
            u=rng.randint(0,8)/2
            r=separation(*sides,2,axis,u)
            w=r["worst_case"]
            expanded=[]
            shifted=[]
            for side,shift in zip(sides,[w["first_shift"],w["second_shift"]]):
                assert all(abs(d)<=(u if k in axis else 0) for k,d in zip("xyz",shift))
                expanded.append([{key:[x+sign*(u if k in axis else 0) for k,x in zip("xyz",side[0][key])]
                                  for key,sign in (("lo",-1),("hi",1))}])
                shifted.append([{key:[x+d for x,d in zip(side[0][key],shift)] for key in ("lo","hi")}])
            self.assertEqual(w["gap"],separation(*expanded,2)["tightest"]["gap"])
            self.assertEqual(w["gap"],separation(*shifted,2)["tightest"]["gap"])

    def test_distance_random(self):
        rng=random.Random(811)
        for _ in range(170):
            a,b=([rng.uniform(-2,2) for _ in range(3)] for _ in range(2))
            lo,hi=[-.1]*3,[.6]*3
            d,t,p=distance(a,b,lo,hi)
            self.assertAlmostEqual(d,distance(b,a,lo,hi)[0],places=11)
            brute=min(math.sqrt(sum(max(-.1-x,x-.6,0)**2 for x in
                      (p+(q-p)*i/300 for p,q in zip(a,b)))) for i in range(301))
            self.assertLessEqual(d,brute+1e-11)
            self.assertLessEqual(brute,d+math.dist(a,b)/600+1e-11)


class Exports(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p=Path(self.tmp.name)

    def test_missing_blank_symlink(self):
        a=self.p/"a"
        self.assertFalse(scan(a)["ok"])
        a.touch()
        self.assertFalse(scan(a)["ok"])
        a.write_text("valid")
        b=self.p/"b"
        b.symlink_to(a)
        self.assertFalse(scan(b)["ok"])

    def test_zip_members(self):
        path=self.p/"issue.zip"
        for name,data in [("../bad.txt","x"),("bad.py","("),("bad.json","[NaN]"),("empty.pdf","%PDF-")]:
            with zipfile.ZipFile(path,"w") as f:
                f.writestr(name,data)
            self.assertFalse(scan(path)["ok"])
        with zipfile.ZipFile(path,"w") as f:
            f.writestr("basis.csv","id,force\nB01,40\n")
        self.assertTrue(scan(path)["ok"])
        self.assertIn("basis.csv",scan(path)["detail"])

    def test_wrong_office_container(self):
        p=self.p/"mock.xlsx"
        with zipfile.ZipFile(p,"w") as z:
            z.writestr("any.txt","not actually a workbook")
        self.assertFalse(scan(p)["ok"])

    def test_python(self):
        p=self.p/"design.py"
        p.write_text("raise RuntimeError('do not run during inspection')")
        self.assertTrue(scan(p)["ok"])


class Fake:
    mcp_servers=[]
    instruction="Prepare an engineering memo on the pressure test."
    final_message=""

    def __init__(self,workdir):
        self.workdir=workdir
        self.logs=[]
        self.uses=[]

    def time_left(self):
        return 2000

    async def log(self,v):
        self.logs.append(v)

    async def usage(self,*a):
        self.uses.append(a)

    async def exec(self,cmd,timeout_sec=120):
        # Receives only this module's explicit fixtures, never live model output.
        p=subprocess.run(["bash","-c",cmd],cwd=self.workdir,capture_output=True,text=True,timeout=10)
        return {"exit_code":p.returncode,"output":p.stdout+p.stderr}

    async def write_file(self,path,data,append=False):
        p=Path(self.workdir)/path
        with p.open("a" if append else "w") as f:
            f.write(data)
        return p.stat().st_size


class Scripted:
    name="scripted"
    limit=28000
    def __init__(self,*steps):
        self.steps=iter(steps)
        self.contexts=[]

    async def ask(self,history,tools):
        self.contexts.append(json.loads(json.dumps(history)))
        return next(self.steps)


class Agent(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.s=Fake(self.tmp.name)
        e=patch.dict(os.environ,{"DATUM_TURNS":"30","DATUM_REVIEW":"1","DATUM_REPLAY":"1",
                                  "MODEL_NAME":"test","MODEL_BASE_URL":"http://127.0.0.1/v1","MODEL_API_KEY":"offline"})
        e.start()
        self.addCleanup(e.stop)

    async def test_replay_recovers_changed_export(self):
        write=("write",dict(path="memo.txt",text="100 kPa"))
        test=("verify",dict(name="limit",source="schedule 1",command="grep -Fx '100 kPa' memo.txt"))
        finish=("finish",dict(paths=["memo.txt"],summary="Verified at 100 kPa."))
        m=Scripted(response(write,test),
                   response(("write",dict(path="memo.txt",text="100 Pa")),finish),
                   response(write,finish),response(("shell",dict(command="cat memo.txt")),finish))
        run=Run(self.s,m)
        self.assertEqual(await run.loop(),"Verified at 100 kPa.")
        self.assertIn("Failed exported checks",str(m.contexts[2]))
        self.assertIn("fresh context",str(m.contexts[-1]))
        self.assertNotIn("grep -Fx",str(m.contexts[-1]))
        self.assertTrue(run.review)
        self.assertEqual(run.rejections,1)
        self.assertEqual((Path(self.tmp.name)/"memo.txt").read_text(),"100 kPa")

    async def test_reject_missing(self):
        f=("finish",dict(paths=["missing.txt"],summary="All done"))
        m=Scripted(*[response(f) for _ in range(4)])
        ans=await Run(self.s,m).loop()
        self.assertIn("Unresolved",ans)
        self.assertNotIn("All done",ans)

    async def test_missing_path_cannot_disappear(self):
        runner=Run(self.s,Scripted())
        self.assertIsNone(await runner.candidate(["memo.txt"],"Issued."))
        runner.rejections=3
        self.assertIn("memo.txt",await runner.candidate([],"Issued."))

    async def test_missing_description(self):
        t=agent_tools.Tools(self.s,False)
        t.catalog["app/lookup"]=(None,{"name":"lookup"})
        self.assertEqual(await t.find_app("lookup"),{"app/lookup":""})

    async def test_workbook_warning_once_per_version(self):
        f=io.BytesIO()
        with zipfile.ZipFile(f,"w") as z:
            z.writestr("[Content_Types].xml","<Types/>")
            z.writestr("xl/workbook.xml",'<workbook xmlns="urn:sheet"><sheet name="Report"/></workbook>')
            z.writestr("xl/worksheets/sheet1.xml",'<worksheet xmlns="urn:sheet"><c><f>1+1</f><v/></c><c t="e"><v>#REF!</v></c></worksheet>')
        path=Path(self.tmp.name)/"report.zip"
        with zipfile.ZipFile(path,"w") as z:
            for n in range(50):
                z.writestr("x"*76+str(n)+".txt","a")
            z.writestr("rollup.xlsx",f.getvalue())
        r=scan(path)
        self.assertEqual(r["missing_caches"],1)
        self.assertEqual(r["error_cells"],1)
        self.assertNotIn("uncached",r["detail"])
        run=Run(self.s,Scripted())
        run.t.actions=1
        with patch.dict(os.environ,{"DATUM_REVIEW":"0"}):
            self.assertIsNone(await run.candidate(["report.zip"],"Candidate"))
            self.assertIn("missing formula caches",run.history[-1]["content"])
            self.assertEqual(await run.candidate(["report.zip"],"Limitations stated"),"Limitations stated")

    async def test_compact(self):
        r=Run(self.s,Scripted())
        r.t.note="preserve this fact"
        for n in range(20):
            r.history += [response(("shell",dict(command="pwd")))[0],dict(role="tool",tool_call_id="1",content="a"*10000)]
        r.compact()
        self.assertEqual(r.history[1]["content"],self.s.instruction)
        self.assertIn(r.t.note,str(r.history))
        self.assertLess(estimate(r.history),140000)
        for i,m in enumerate(r.history):
            if m["role"]=="tool":
                self.assertEqual(r.history[i-1]["role"],"assistant")

    async def test_bad_arguments_and_recall(self):
        t=agent_tools.Tools(self.s,False)
        broken=call("shell",{})
        broken["function"]["arguments"]="{"
        self.assertIn("Malformed",await t.handle(broken))
        self.assertEqual(broken["function"]["arguments"],"{}")
        t.remember("row 1\nrow 2\nrow 3")
        self.assertEqual(await t.dispatch("recall",dict(number=2,search="2")),"row 2")
        self.assertIn("dimension mismatch",await t.handle(call("margin",dict(source="fixture",value=2,unit="m",relation=">",limit=1,limit_unit="A"))))

    async def test_retry_usage_and_signature(self):
        data=response(("shell",dict(command="ls")))[0]
        data["tool_calls"][0]["extra_content"]={"google":{"thought_signature":"fixture"}}
        replies = iter([httpx.Response(429),httpx.Response(200,json={"choices":[{"message":data,
            "finish_reason":"tool_calls"}],"usage":{"prompt_tokens":80,"completion_tokens":7,
            "prompt_tokens_details":{"cached_tokens":25}}})])
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda req:next(replies))) as c:
            with patch("model.asyncio.sleep"):
                out,_=await Model(self.s,c).ask([],[])
        self.assertEqual(self.s.uses,[("test",80,7,25)])
        self.assertEqual(out,data)

    async def test_no_blind_400_retry(self):
        count=0
        def handler(req):
            nonlocal count
            count+=1
            return httpx.Response(400,text="context length exceeded")
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            with self.assertRaises(Repack):
                await Model(self.s,c).ask([],[])
        self.assertEqual(count,1)

    async def test_cutoff_no_side_effects(self):
        first,_=response(("write",dict(path="bad",text="partial")))
        self.s.instruction="Copy the supplied text."
        m=Scripted((first,"length"),response(("write",dict(path="ok",text="good")),("finish",dict(paths=["ok"],summary="done"))))
        self.assertEqual(await Run(self.s,m).loop(),"done")
        self.assertFalse((Path(self.tmp.name)/"bad").exists())


if __name__=="__main__":
    unittest.main()
