import hashlib
import json
from pathlib import Path
import subprocess
from interval import ROOT


def encode(o):
    return json.dumps(o,sort_keys=True,allow_nan=False,separators=(",",":"))


def save(p,o):
    with Path(p).open("x") as f:
        f.write(json.dumps(o,sort_keys=True,indent=2,allow_nan=False)+"\n")


def read(p):
    return json.loads(Path(p).read_text())


def digest(p):
    h=hashlib.sha256()
    with Path(p).open("rb") as f:
        for block in iter(lambda:f.read(1<<20),b""):
            h.update(block)
    return h.hexdigest()


def manifest(name):
    subprocess.run(["sha256sum","--quiet","-c",name],cwd=ROOT,check=True)

