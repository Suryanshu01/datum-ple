"""Self-contained read-only inspector, sent to the task via stdin. No extraction."""
import ast
import csv
import hashlib
import io
import json
import os
import stat
import sys
import zipfile
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree as ET


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def details(name, stream, level=0):
    ext = Path(name).suffix.lower()
    stream.seek(0)
    if ext in (".zip", ".xlsx", ".docx", ".pptx", ".xlsm"):
        with zipfile.ZipFile(stream) as z:
            names = [a.filename for a in z.infolist() if not a.is_dir()]
            require(names, "empty archive")
            require(len(names) <= 15000 and sum(i.file_size for i in z.infolist()) < 512*2**20,
                    "over inspection budget, inspect manually")
            require(len(names) == len(set(names)), "duplicate entries")
            for i in z.infolist():
                n = i.filename
                require(not PurePosixPath(n).is_absolute() and ".." not in PurePosixPath(n).parts
                        and "\\" not in n and not stat.S_ISLNK(i.external_attr >> 16),
                        f"unsafe or linked archive member {n}")
            bad = z.testzip()
            require(not bad, f"bad CRC in {bad}")
            if ext == ".zip":
                inner = {}
                if level == 0:
                    budget = 80*2**20
                    for n in names[:80]:
                        size = z.getinfo(n).file_size
                        if size > min(16*2**20, budget):
                            continue
                        budget -= size
                        if Path(n).suffix.lower() in (".xlsx",".xlsm",".docx",".pptx",".py",".json",".pdf",".ifc",".csv"):
                            try:
                                inner[n] = details(n, io.BytesIO(z.read(n)), level+1)
                            except Exception as e:
                                raise ValueError(f"{n}: {e}") from e
                return dict(n=len(names), members=names[:100], checked=inner)
            require("[Content_Types].xml" in names, "missing Office content types")
            if ext in (".xlsx", ".xlsm"):
                xml = ET.fromstring(z.read("xl/workbook.xml"))
                sheets = [x.attrib.get("name") for x in xml.iter() if x.tag.endswith("}sheet")]
                require(sheets, "workbook has no sheets")
                formulas = errors = uncached = 0
                for n in names:
                    if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"):
                        with z.open(n) as fh:
                            for _, c in ET.iterparse(fh):
                                if c.tag.endswith("}c"):
                                    if c.get("t") == "e":
                                        errors += 1
                                    if c.find("{*}f") is not None:
                                        formulas += 1
                                        if not c.findtext("{*}v"):
                                            uncached += 1
                                    c.clear()
                return dict(sheets=sheets, formulas=formulas, uncached=uncached, cell_errors=errors)
            doc = "word/document.xml" if ext == ".docx" else "ppt/presentation.xml"
            root = ET.fromstring(z.read(doc))
            return dict(main=doc, nodes=sum(1 for _ in root.iter()),
                        media=sum("/media/" in n for n in names))
    if ext == ".py":
        tree = ast.parse(stream.read())
        return dict(statements=len(tree.body), functions=[n.name for n in tree.body if isinstance(n, ast.FunctionDef)][:40])
    if ext == ".json":
        obj = json.load(stream, parse_constant=lambda x: require(False, "non-finite JSON number"))
        return dict(top=type(obj).__name__, keys=list(obj)[:32] if isinstance(obj,dict) else None)
    if ext == ".csv":
        reader = csv.reader(io.TextIOWrapper(stream, encoding="utf-8-sig", newline=""))
        h = next(reader)
        widths = {}
        for row in reader:
            widths[len(row)] = widths.get(len(row), 0)+1
        return dict(headers=h[:30], row_widths=widths)
    if ext == ".pdf":
        require(b"%PDF-" in stream.read(1024), "missing PDF header")
        stream.seek(max(0,stream.seek(0,2)-4096))
        require(b"%%EOF" in stream.read(), "no PDF end marker")
        return dict(pdf="header and EOF checked")
    if ext in (".ifc", ".stp", ".step"):
        require(b"ISO-10303-21;" in stream.read(4096).upper(), "no STEP header")
        stream.seek(max(0,stream.seek(0,2)-4096))
        require(b"END-ISO-10303-21;" in stream.read().upper(), "truncated STEP file")
        return dict(step="envelope checked, verify actual placement/shape separately")
    return {"check":"size and digest only"}


def scan(path):
    out = {"path":str(path), "ok":False}
    try:
        p = Path(path)
        require(p.is_file() and not p.is_symlink(), "expected a regular file, no symlink")
        out["bytes"] = p.stat().st_size
        require(out["bytes"] > 0, "empty file")
        with p.open("rb") as f:
            digest = hashlib.sha256()
            for block in iter(lambda:f.read(512*1024),b""):
                digest.update(block)
            out["sha256"] = digest.hexdigest()
            info = details(p.name, f)
        # Keep workbook flags outside the clipped member inventory.
        sheets = [info, *info.get("checked", {}).values()]
        for key,source in (("missing_caches","uncached"),("error_cells","cell_errors")):
            total = sum(s.get(source,0) for s in sheets)
            if total:
                out[key] = total
        out["detail"] = json.dumps(info, ensure_ascii=False)[:3400]
        out["ok"] = True
    except Exception as exc:
        out["error"] = f"{type(exc).__name__}: {exc}"[:400]
    return out


if __name__ == "__main__":
    for path in sys.argv[1:]:
        print(json.dumps(scan(path), ensure_ascii=False), flush=True)
