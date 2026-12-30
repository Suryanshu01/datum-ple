"""Test pinned PLE images, without a model, task inputs or secrets.

Local use: python3 docker_check.py [--prototype] [--static]
For the separate, model-backed local check, add --live on a configured machine.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import uuid

KIT = "40357c967e22240509792623c54ffd4a61e044d3"
REPO = "Suryanshu01/datum-ple"
SUBMISSION = "30d4262d37a76a2b1478fb10e3018a4ee4bbc669"
PROTOTYPE = "962b4d29f745ba5390bdcb20ef9a61bab00c8520"
PYTHON = "/opt/harness/venv/bin/python"

# No task instructions are sent. The health probe tests WebSocket transport,
# an RFC 6455 ping/pong, and a second independent connection.
PROBE = """
import time
from websockets.sync.client import connect
deadline = time.monotonic() + 115
for i in range(2):
    while True:
        try:
            with connect('ws://127.0.0.1:8765', open_timeout=3, close_timeout=2) as ws:
                if not ws.ping().wait(5):
                    raise RuntimeError('No pong')
            break
        except OSError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(.25)
print('PASS: two WebSocket connections, two pong responses')
"""


def run(*argv, cwd=None, capture=False, timeout=2100):
    return subprocess.run(list(map(str, argv)), cwd=cwd, check=True, text=True,
                          stdout=subprocess.PIPE if capture else None, timeout=timeout).stdout


def checkout(path, repo, sha):
    run("git", "init", "-q", path)
    run("git", "-C",path,"fetch","--quiet","--no-tags","--depth=1",
        "https://github.com/" + repo + ".git",sha)
    run("git", "-C",path,"checkout","--quiet","--detach",sha)
    if run("git","-C",path,"rev-parse","HEAD",capture=True).strip() != sha:
        raise RuntimeError("Checkout mismatch")
    print("Verified",repo,sha,flush=True)


def get_image(log):
    m = re.search(r"serve image (plebench-serve:[0-9a-f]{16})\b", log)
    if not m:
        raise ValueError("The build did not report a PLE image tag")
    return m[1]


def listen(image, cmd, check_pi):
    name = "datum-listener-" + uuid.uuid4().hex[:12]
    try:
        run("docker","run","--detach","--name",name,"--network","none",
            "--platform","linux/amd64","--user","1000:1000","--read-only",
            "--tmpfs","/tmp:rw,exec,nosuid,size=1g,mode=1777",
            "--tmpfs","/home/harness:rw,exec,nosuid,size=1g,uid=1000,gid=1000",
            "--cap-drop","ALL","--security-opt","no-new-privileges",
            "--memory","4g","--cpus","2","--pids-limit","512","-e","PORT=8765",
            image,"bash","-c",cmd,timeout=60)
        run("docker","exec",name,PYTHON,"-B","-c",PROBE,timeout=130)
        if check_pi:
            run("docker","exec",name,"/opt/harness/src/node_modules/.bin/pi",
                "--offline","--version",timeout=30)
    except Exception:
        subprocess.run(["docker","logs","--tail","30",name],check=False,timeout=20)
        raise
    finally:
        subprocess.run(["docker","rm","--force",name],check=False,timeout=20)


def verify(kit,entry,prototype,static,live):
    def cli(*args,capture=False):
        return run("uv","run","--python","3.12","python","-B","-m","kit",*args,
                   cwd=kit,capture=capture)
    cli("validate",entry)
    if not prototype:
        review=json.loads(cli("artifacts",entry,"--json",capture=True))
        print(json.dumps({k:review[k] for k in ("accepted","counts","warnings","provenance")},indent=2),flush=True)
        if not review["accepted"] or review["provenance"]["edited"]:
            raise RuntimeError("Review the archive before proceeding")
    else:
        print("Prototype only. No development outputs are claimed.",flush=True)
        run("uv","run","--no-project","--python","3.12","--with-requirements","requirements.txt",
            "python","-B","-m","unittest","discover","-s","tests",cwd=entry)
    if static:
        print("Static checks finished. Docker and inference were skipped.")
        return
    log = cli("build",entry,capture=True)
    print(log,flush=True)
    cmd = run("uv","run","--python","3.12","python","-B","-c",
              "import sys; from kit import spec; print(spec.fill(spec.load(sys.argv[1]).serve,8765))",
              entry,cwd=kit,capture=True).strip()
    listen(get_image(log),cmd,not prototype)
    print("Docker packaging and listener checks complete. No model has been called.",flush=True)
    if live:
        print("Running official kit check with your configured model proxy.",flush=True)
        cli("check",entry)
    else:
        print("Full kit check, MCP and benchmark scoring have not been run.")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prototype", action="store_true",help="test the separate custom agent")
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--static",action="store_true",help="omit Docker and inference")
    mode.add_argument("--live",action="store_true",help="also use the configured model proxy, which may incur charges")
    a=p.parse_args()
    if a.live and (a.prototype or os.getenv("GITHUB_ACTIONS") or not all(os.environ.get(k) for k in ("MODEL_PROXY_URL","MODEL_PROXY_KEY"))):
        p.error("--live is local-only and requires the submitted Pi entry and a configured MODEL_PROXY_URL and MODEL_PROXY_KEY")
    for exe in ["git","uv"] + ([] if a.static else ["docker"]):
        if not shutil.which(exe):
            p.error(exe + " is required for this mode")
    if not a.static:
        run("docker","version","--format","Server {{.Server.Version}}",timeout=35)
        print(run("docker","info","--format","Docker CPUs {{.NCPU}}, memory {{.MemTotal}} bytes",capture=True,timeout=35),flush=True)
    with tempfile.TemporaryDirectory(prefix="datum-check-") as wd:
        kit=Path(wd).resolve()/"ple"
        entry=kit.parent/"entry"
        checkout(kit,"google-research/ple",KIT)
        checkout(entry,REPO,PROTOTYPE if a.prototype else SUBMISSION)
        verify(kit,entry,a.prototype,a.static,a.live)


if __name__=="__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        if exc.stdout:
            print(exc.stdout,file=sys.stderr)
        raise SystemExit(f"Command failed with exit status {exc.returncode}")
