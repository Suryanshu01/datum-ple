"""Task-only actions, selective MCP discovery, exports and repeatable checks."""
import base64
import json
import re
import secrets
import shlex
from collections import OrderedDict, Counter
from pathlib import Path

import taskbridge
from engineering import UNITS, margin, clearance, separation, reconcile

HERE = Path(__file__).resolve().parent
INSPECT = (HERE/"inspect_export.py").read_text()
RENDER = (HERE/"render_page.py").read_text()
S, F, I = {"type":"string"}, {"type":"number"}, {"type":"integer"}
FILES = {"type":"array", "items":S}
VEC = {"type":"array", "items":F}


BOXES = {"type":"array","items":{"type":"object","properties":{"lo":VEC,"hi":VEC,"id":S},"required":["lo","hi"]}}


def tool(tool_name, desc, required="", **fields):
    return {"type":"function", "function":{"name":tool_name, "description":desc,
            "parameters":{"type":"object", "properties":fields, "required":required.split()}}}


def functions(mcp, visual):
    tools = [
        tool("shell","Bash in task workdir. Files persist across calls. No network. Use for inventory, targeted extraction, Python, solvers and builds. Default 120 s, maximum 600 s.", "command", command=S, seconds=I),
        tool("write","Write UTF-8 in the task container, creating parent directories. Optional append for long scripts.", "path text", path=S, text=S, append={"type":"boolean"}),
        tool("recall","Read another slice of a previous tool result by observation number. start is a zero-based character offset. Optional literal search returns matching lines.", "number", number=I, start=I, search=S),
        tool("checkpoint","Replace the durable progress note. Preserve source locators, units, hard limits, candidate files, remaining work and reproduction commands. summary is the short honest status if interrupted.", "note summary", note=S, summary=S),
        tool("margin","Adverse-endpoint unit check. Provide a limit, <=, >=, < or >, and optional absolute uncertainty in the measured unit. Include the source location. Supported units: "+", ".join(UNITS),
             "source value unit relation limit limit_unit",source=S, value=F, unit=S, relation=S, limit=F, limit_unit=S, uncertainty=F),
        tool("reconcile","Check saved amounts against independent recalculations. Use decimal strings without separators, one unit, unique IDs, inclusive line_tolerance and a reported total. Sum before rounding half away from zero to digits decimal places. Separately reports line rounding.",
             "source rows reported digits",source=S,reported=S,digits=I,line_tolerance=S,
             rows={"type":"array","items":{"type":"object","properties":{"id":S,"saved":S,"recomputed":S},"required":["id","saved","recomputed"]}}),
        tool("clearance","Euclidean 3D check of straight segments against axis-aligned boxes. points = xyz vertices. Use ONE unit and frame, radius includes insulation, gap adds minimum separation. Reports nearest segment and slack. Provide source location.",
             "source points boxes radius gap",source=S, points={"type":"array","items":VEC},
             boxes=BOXES,radius=F,gap=F),
        tool("separation","3D box pairs. For x, y or z find the safe translation interval. For xy, xz, yz or xyz, test simultaneous movement and return the limiting tolerance and a worst-case pair with shifts. tolerance is an independent ± shift per system per selected axis. Include actual widths in consistent units. Only for largest-clear-axis rules.",
             "source first second minimum axis",source=S,first=BOXES,second=BOXES,minimum=F,axis=S,tolerance=F),
        tool("audit","Reopen regular output files. Check real archive members, file integrity and table structure. Send individual file paths, not directories.", "paths",paths=FILES),
        tool("verify","Register and immediately execute an idempotent read-only bash test on DELIVERED bytes. Exit nonzero on a breach; print measured values and margins. Use a short stable name; reusing it replaces that test. Give an exact source for the rule. Never use for actions or mutating commands.", "name source command",name=S,source=S,command=S),
        tool("finish","Propose the final response. Give every actual delivery file in paths; use [] only for app-only or text-only delivery. Exclude working files. Make this the last tool call.", "paths summary",paths=FILES,summary=S),
    ]
    if visual:
        tools.append(tool("view","View a PDF page (one-based) or image. For a detailed crop use region=[left,top,right,bottom] normalized 0..1 from upper left. Pass a file in the task.", "path",path=S,page=I,region=VEC))
    if mcp:
        tools += [
            tool("find_app","Search the connected task apps by keywords. Use an empty query for an index. Set exact to a qualified server/tool name to see its full schema.",query=S,exact=S),
            tool("app","Invoke a qualified server/tool from find_app. args_json is an object encoded as a JSON string. Check the schema first.", "name args_json",name=S,args_json=S),
        ]
    return tools


def short(s, n=16000):
    if len(s) <= n:
        return s
    return s[:n*3//4] + "\n[…clipped…]\n" + s[-n//4:]


def script(code,*args):
    return "python3 -I - " + shlex.join([str(x) for x in args]) + " <<'DATUM_PY'\n"+code+"\nDATUM_PY"


def show(r):
    return f"exit={r.get('exit_code')} timed_out={r.get('timed_out',False)} truncated={r.get('truncated',False)}\n{r.get('output','')}"


def paths(items):
    if not isinstance(items,list) or len(items)>100 or any(not isinstance(s,str) or not s or "\0" in s for s in items):
        raise ValueError("provide at most 100 file paths as an array")
    return list(dict.fromkeys(items))


class Tools:
    def __init__(self, session, visual):
        self.s = session
        self.visual = visual
        self.actions = 0
        self.schemas = functions(bool(session.mcp_servers), visual)
        self.available = {t["function"]["name"] for t in self.schemas}
        self.catalog, self.clients = {}, {}
        self.checks, self.observations = {}, OrderedDict()
        self.count, self.note, self.images = 0, "", []
        self.last, self.facts, self.pending = [], [], None
        self.errors, self.repeat = [], Counter()

    def remember(self, result):
        self.count += 1
        raw = result if isinstance(result,str) else json.dumps(result, ensure_ascii=False, default=str)
        self.observations[self.count] = raw[:600000]
        while len(self.observations)>100 or sum(map(len,self.observations.values()))>5_000_000:
            self.observations.popitem(last=False)
        return f"[observation {self.count}, {len(raw)} chars]\n"+short(raw)

    async def discover(self):
        for server in self.s.mcp_servers:
            label = server["name"]
            if label in self.clients:
                continue
            try:
                client = taskbridge.MCPClient(self.s, server["url"], client="datum", timeout_sec=120)
                await client.initialize()
                catalog = await client.list_tools()
                self.clients[label] = client
                for t in catalog:
                    self.catalog[label+"/"+t["name"]] = (client,t)
            except (taskbridge.MCPError, taskbridge.TaskError, ValueError) as e:
                self.errors.append(f"App discovery failed for {label}: {str(e)[:160]}")

    async def find_app(self, query="", exact=""):
        await self.discover()
        if exact:
            return self.catalog[exact][1]
        words = set(re.findall(r"[a-z0-9]+",query.lower()))
        def rank(name):
            label = name.lower()
            txt = (self.catalog[name][1].get("description") or "").lower()
            return sum((4 if w in label else 1 if w in txt else 0) for w in words)
        matches = sorted(self.catalog, key=rank, reverse=True)
        if not words:
            return {"count":len(matches), "names":matches, "warnings":self.errors[-2:]}
        return {n:(self.catalog[n][1].get("description") or "")[:180] for n in matches[:22] if rank(n)} or {"tip":"Try fewer keywords or an empty query","warnings":self.errors[-2:]}

    def image(self, mime, data):
        if not self.visual:
            return "image omitted in text mode"
        if mime not in ("image/png","image/jpeg","image/webp") or len(data)>7_500_000 or len(self.images)>=3:
            return "image omitted; request a smaller crop separately"
        self.images.append({"type":"image_url","image_url":{"url":"data:"+mime+";base64,"+data}})
        return "image follows"

    async def app(self, name, args_json):
        await self.discover()
        client, desc = self.catalog[name]
        args = json.loads(args_json) if isinstance(args_json,str) else args_json
        if not isinstance(args,dict):
            raise ValueError("expected an object")
        reply = await client.call_tool(desc["name"],args)
        content = []
        for part in reply.get("content",[]):
            if part.get("type") == "image":
                content.append(self.image(part["mimeType"],part["data"]))
            else:
                content.append(part.get("text",part))
        return {"isError":reply.get("isError",False),"content":content,"structured":reply.get("structuredContent")}

    async def view(self, path, page=1, region=None):
        out = "/tmp/datum-"+secrets.token_hex(8)+".png"
        region = region or [0,0,1,1]
        try:
            r = await self.s.exec(script(RENDER,path,int(page),json.dumps(region),out),60)
            if r["exit_code"]:
                if path.lower().endswith((".jpg",".jpeg",".png")) and region==[0,0,1,1]:
                    mime = "image/png" if path.lower().endswith(".png") else "image/jpeg"
                    return self.image(mime, base64.b64encode(await self.s.read_file(path)).decode())
                return show(r)
            raw = await self.s.read_file(out)
            return r["output"] + self.image("image/png",base64.b64encode(raw).decode())
        finally:
            await self.s.exec("rm -f -- "+shlex.quote(out),10)

    async def audit(self, files):
        rows = []
        names = paths(files)
        for i in range(0,len(names),10):
            group = names[i:i+10]
            r = await self.s.exec(script(INSPECT,*group),120)
            try:
                result = [json.loads(s) for s in r["output"].splitlines()]
                if r["exit_code"] or r.get("truncated") or [v["path"] for v in result]!=group:
                    raise ValueError()
                rows.extend(result)
            except (ValueError,KeyError,TypeError):
                rows.append({"ok":False,"paths":group,"error":short(show(r),700)})
        return rows

    async def verify(self, name, source, command):
        if not name.strip() or not source.strip() or not command.strip():
            raise ValueError("nonempty name, source, and command required")
        if len(self.checks)>=10 and name not in self.checks:
            raise ValueError("combine checks, maximum ten")
        r = await self.s.exec(command,120)
        item = dict(name=name[:120],source=source[:400],passed=r.get("exit_code")==0 and not r.get("timed_out"),
                    evidence=short(show(r),1400))
        self.checks[name] = command,item
        await self.s.log(f"datum verify index={list(self.checks).index(name)} pass={int(item['passed'])}")
        return item

    async def replay(self):
        results=[]
        for key,(cmd,old) in list(self.checks.items()):
            if self.s.time_left() is not None and self.s.time_left()<135:
                results.append({"name":key,"passed":False,"reason":"unverified at deadline"})
                break
            results.append(await self.verify(key, old["source"],cmd))
        return results

    async def dispatch(self, name, a):
        if name not in self.available:
            raise ValueError(f"unavailable tool {name}")
        if name=="shell":
            return show(await self.s.exec(a["command"],min(600,max(1,int(a.get("seconds",120))))))
        if name=="write":
            n = await self.s.write_file(a["path"],a["text"],a.get("append",False) is True)
            return {"path":a["path"],"bytes":n}
        if name=="recall":
            raw = self.observations[int(a["number"])]
            q = a.get("search","").lower()
            if q:
                raw = "\n".join(line for line in raw.splitlines() if q in line.lower())
            i = max(0,int(a.get("start",0)))
            return raw[i:i+15000]
        if name=="checkpoint":
            self.note = short(a["note"],9000)
            self.s.final_message = short(a["summary"],5000)
            return "Checkpoint saved for this session."
        if name in ("margin","clearance","separation","reconcile"):
            params = a.copy()
            source = params.pop("source").strip()
            if not source:
                raise ValueError("source locator required")
            result = {"margin":margin,"clearance":clearance,"separation":separation,"reconcile":reconcile}[name](**params)
            self.facts.append({"source":source[:300],"result":short(json.dumps(result),600)})
            return result
        if name=="audit":
            self.last = await self.audit(a["paths"])
            return self.last
        if name=="finish":
            if not a["summary"].strip():
                raise ValueError("state the result")
            self.pending = paths(a["paths"]),a["summary"]
            return "Candidate received."
        return await {"find_app":self.find_app, "app":self.app, "view":self.view, "verify":self.verify}[name](**a)

    async def handle(self, call):
        fn = call["function"]
        name = fn["name"]
        try:
            a = fn.get("arguments","{}")
            a = json.loads(a) if isinstance(a,str) else a
            if not isinstance(a,dict):
                raise ValueError()
            fn["arguments"] = json.dumps(a, allow_nan=False, ensure_ascii=False)
        except (TypeError,ValueError):
            fn["arguments"] = "{}"
            return self.remember("Malformed arguments. Resend a JSON object, splitting large writes.")
        try:
            key = (name,fn["arguments"][:1500])
            self.repeat[key] += 1
            result = await self.dispatch(name,a)
            if name in ("shell","write","view","verify","app","audit"):
                self.actions+=1
            if self.repeat[key]>=3 and name in ("shell","find_app","view"):
                result = "Repeated action. Check whether the state changed; otherwise try a different method.\n"+str(result)
            return self.remember(result)
        except (taskbridge.TaskError, taskbridge.MCPError, KeyError, ValueError, AttributeError,
                TypeError, IndexError, OverflowError, UnicodeError) as exc:
            return self.remember(f"Tool failed: {type(exc).__name__}: {str(exc)[:600]}. Correct the input or use another method.")
