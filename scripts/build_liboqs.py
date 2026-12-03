#!/usr/bin/env python3
"""Build a pinned dependency from a caller-supplied, hash-verified source archive."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from crucible_schemes.build_provenance import collect_liboqs

COMMIT = "5a1a854b0dc9f2141bdc771c555ee60c37950183"
ARCHIVE = "83c6e6cff490638312e1e20ed5de593fb5d7bfab162235f6238f519d6a1feafb"
# catalogue.read is the dependency-artifact reader in benchmark/reference/shared
# workflows. Bound the complete formatted record, including source inventories.
# The smaller frozen profile.json limit is not a dependency-artifact limit.
MAX_ARTIFACT_BYTES = 16_000_000
ALGORITHMS = ["ml_kem_512","ml_kem_768","ml_kem_1024",
              "frodokem_640_shake","frodokem_976_shake","frodokem_1344_shake",
              "hqc_1","hqc_3","hqc_5", "ntruprime_sntrup761",
              "classic_mceliece_348864","classic_mceliece_460896",
              "classic_mceliece_6688128","classic_mceliece_6960119","classic_mceliece_8192128"]


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_artifact(path, record):
    payload = (json.dumps(record, indent=2, sort_keys=True) + "\n").encode("utf-8")
    if len(payload) > MAX_ARTIFACT_BYTES:
        raise ValueError(
            f"liboqs artifact.json would be {len(payload):,} bytes; the dependency reader "
            f"allows at most {MAX_ARTIFACT_BYTES:,}. No receipt was written. Reduce duplication "
            "in the retained provenance without dropping compiler/backend identities, then "
            "rebuild in a new output directory.")
    Path(path).write_bytes(payload)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if sha(a.archive)!=ARCHIVE: raise SystemExit("Source archive hash mismatch")
    root=a.output.resolve();root.mkdir(parents=True,exist_ok=False)
    with tarfile.open(a.archive) as archive:
        archive.extractall(root/"source",filter="data")
    source=root/"source"/("liboqs-"+COMMIT);build=root/"build"
    if any(x.is_symlink() for x in source.rglob("*")): raise SystemExit("Symlinked source is unsupported")
    inventory=[{"path":str(x.relative_to(source)),"sha256":sha(x)} for x in sorted(source.rglob("*")) if x.is_file()]
    flags=["-DCMAKE_BUILD_TYPE=Release","-DCMAKE_EXPORT_COMPILE_COMMANDS=ON",
           "-DOQS_USE_OPENSSL=OFF","-DOQS_DIST_BUILD=OFF",
           "-DOQS_OPT_TARGET=generic","-DBUILD_SHARED_LIBS=OFF","-DOQS_BUILD_ONLY_LIB=OFF",
           "-DOQS_MINIMAL_BUILD="+";".join("KEM_"+x for x in ALGORITHMS)]
    commands=[["cmake","-S",str(source),"-B",str(build),*flags],
              ["cmake","--build",str(build),"--target","oqs","kat_kem","--parallel","4"]]
    for command in commands: subprocess.run(command,check=True)
    if any(sha(source/x["path"])!=x["sha256"] for x in inventory): raise SystemExit("Source changed during build")
    lib=build/"lib/liboqs.a"
    provenance=collect_liboqs(build,source)
    compiler=provenance["compilers"]["C"]
    result={"format":"crucible-dependency-build-v1","source_commit":COMMIT,"source_archive_sha256":ARCHIVE,
            "source_url":"https://codeload.github.com/open-quantum-safe/liboqs/tar.gz/"+COMMIT,
            "library":str(lib),"library_sha256":sha(lib),"include":str(build/"include"),"commands":commands,
            "compiler":f'{compiler["compiler_id"]} {compiler["compiler_version"]} ({compiler["compiler"]})',
            "cmake":subprocess.check_output(["cmake","--version"],text=True),"build_provenance":provenance,
            "system":platform.platform(),"sources":inventory,"builder_sha256":sha(__file__),
            "provenance_collector_sha256":sha(ROOT/"crucible_schemes/build_provenance.py"),
            "conformance":"KAT executable built; a matching known-answer check is recorded separately"}
    write_artifact(root/"artifact.json",result)
    print(json.dumps({k:result[k] for k in ("library","library_sha256","include")}))


if __name__=="__main__":main()
