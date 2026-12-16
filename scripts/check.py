#!/usr/bin/env python3
"""Start jdtls on a project folder, wait for the import, and print the diagnostics.

Usage: check.py <jdtls install dir> <project dir> [seconds to wait after ServiceReady]

No editor is involved, so the result shows what jdtls itself does.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

jdtls_home = Path(sys.argv[1]).resolve()
project = Path(sys.argv[2]).resolve()
settle = float(sys.argv[3]) if len(sys.argv) > 3 else 30

launcher = next((jdtls_home / "plugins").glob("org.eclipse.equinox.launcher_*.jar"))
work = Path(tempfile.mkdtemp(prefix="jdtls-check-"))
config = work / "config"
shutil.copytree(jdtls_home / "config_linux", config)

proc = subprocess.Popen(
    [
        "java",
        "-Declipse.application=org.eclipse.jdt.ls.core.id1",
        "-Dosgi.bundles.defaultStartLevel=4",
        "-Declipse.product=org.eclipse.jdt.ls.core.product",
        "-Xmx2g",
        "--add-modules=ALL-SYSTEM",
        "--add-opens", "java.base/java.util=ALL-UNNAMED",
        "--add-opens", "java.base/java.lang=ALL-UNNAMED",
        "-jar", str(launcher),
        "-configuration", str(config),
        "-data", str(work / "workspace"),
    ],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=open(work / "stderr.log", "wb"),
)

lock = threading.Lock()
diagnostics = {}
ready = threading.Event()
next_id = [0]


def send(msg):
    body = json.dumps(msg).encode()
    with lock:
        proc.stdin.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
        proc.stdin.flush()


def request(method, params):
    next_id[0] += 1
    send({"jsonrpc": "2.0", "id": next_id[0], "method": method, "params": params})


def reader():
    out = proc.stdout
    while True:
        length = None
        while True:
            line = out.readline()
            if not line:
                return
            line = line.strip()
            if not line:
                break
            if line.lower().startswith(b"content-length:"):
                length = int(line.split(b":")[1])
        msg = json.loads(out.read(length))
        method = msg.get("method")
        if method == "language/status" and msg["params"].get("type") == "ServiceReady":
            ready.set()
        elif method == "textDocument/publishDiagnostics":
            diagnostics[msg["params"]["uri"]] = msg["params"]["diagnostics"]
        elif "id" in msg and method:  # server -> client request: answer with null
            send({"jsonrpc": "2.0", "id": msg["id"], "result": None})


threading.Thread(target=reader, daemon=True).start()

request("initialize", {
    "processId": os.getpid(),
    "rootUri": project.as_uri(),
    "workspaceFolders": [{"uri": project.as_uri(), "name": project.name}],
    "capabilities": {"workspace": {"configuration": True}},
    "initializationOptions": {
        "extendedClientCapabilities": {"progressReportProvider": False},
        "settings": {"java": {"import": {"gradle": {
            "enabled": True,
            "annotationProcessing": {"enabled": True},
        }}}},
    },
})
time.sleep(1)
send({"jsonrpc": "2.0", "method": "initialized", "params": {}})

if not ready.wait(600):
    print("jdtls did not become ready; see", work / "stderr.log")
    sys.exit(2)
time.sleep(settle)

errors = 0
for uri, items in sorted(diagnostics.items()):
    for d in items:
        if d.get("severity") == 1:
            errors += 1
            line = d["range"]["start"]["line"] + 1
            print(f"ERROR {uri.split('/src/')[-1]}:{line}: {d['message']}")
for fp in sorted(project.rglob(".factorypath")):
    print("factorypath:", fp.relative_to(project))
print(f"errors={errors}")
proc.kill()
