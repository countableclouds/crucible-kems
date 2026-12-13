"""Regenerate the synthetic fixture set and its per-setting KAT digests."""
from pathlib import Path
import json
import hashlib
import sys
import subprocess

BASE = Path(__file__).resolve().parent
SETUPS = BASE.parents[2]/"schemes/qfesta-kem/constructions/qfesta-split-v1/setup/settings.json"


def data():
    for setting in json.loads(SETUPS.read_text()):
        t, e = setting["scale"], setting["a"]
        w = (e+5)//8
        source = hashlib.shake_256(b"Crucible/QFESTA-Split/v1/KAT" + bytes([t])).digest(64+w)
        m = int.from_bytes(source[64:],"big") % 2**(e-2)
        yield t,source[:64],m.to_bytes(w,"big")


def run(driver):
    tests = list(data())
    req = "".join(f"{t} {s.hex()} {m.hex()}\n" for t,s,m in tests)
    out = subprocess.run([str(driver)], text=True, input=req,
                         stdout=subprocess.PIPE,check=True).stdout.splitlines()
    if len(out)!=len(tests):
        raise ValueError("Transcript count mismatch")
    for (t,s,m),raw in zip(tests,out):
        u,*v = raw.split()
        if int(u)!=t or len(v)!=5:
            raise ValueError("Unexpected transcript")
        yield {"scale":t,"seed":s.hex(),"message":m.hex(),
               **dict(zip(("pk","sk","ct","key","truncated_ct_fallback"),v))}


def hashes(rows):
    return [{"scale":r["scale"], **{k:hashlib.sha256(bytes.fromhex(v)).hexdigest()
             for k,v in r.items() if k!="scale"}} for r in rows]


if __name__ == "__main__":
    rows = list(run(sys.argv[1]))
    transcript = json.dumps(hashes(rows),indent=2)+"\n"
    reference = BASE/"kat-sha256.json"
    if len(sys.argv)>2 and sys.argv[2]=="--generate":
        reference.write_text(transcript)
    elif transcript != reference.read_text():
        raise SystemExit("Synthetic transcript mismatch")
    print(json.dumps(rows,indent=2))
