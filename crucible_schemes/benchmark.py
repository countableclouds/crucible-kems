"""Explicit trusted-local native evaluation; no hidden downloads or stage changes."""
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
from . import catalogue as c
from .materialize import prepare
from . import orchestration


# New self-contained native implementations use the exact declaration "none".
# Retain the existing test-fixture declaration without interpreting arbitrary prose.
SELF_CONTAINED_DEPENDENCIES = {"none", "Self-contained test code"}


def preflight_tools(profile="serialized-native-honest-v3"):
    """Check bounded tool availability without compiling or executing scheme code."""
    from .runners import kit
    _, native, _ = kit(profile)
    system = platform.system()
    if system not in ("Darwin", "Linux"):
        raise ValueError("Native measurement requires macOS or Linux; inspection commands need only Python")
    # Tool probes can create caches (for example xcrun_db); keep them out of the
    # source checkout and the eventual immutable measurement directory.
    with tempfile.TemporaryDirectory(prefix="crucible-tool-preflight-") as directory:
        probe=Path(directory)
        try:
            compiler = native.run_command(["cc", "--version"], probe, timeout=10).decode().strip()
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            raise ValueError("Cannot run cc under the native runner's fixed PATH. Install/select Clang as cc; "
                             "see docs/REPRODUCING.md#toolchain-setup") from error
        if "clang" not in compiler.lower():
            raise ValueError("The native runner requires Clang selected as cc on its fixed PATH; CC and shell-only "
                             "PATH overrides do not select it. See docs/REPRODUCING.md#toolchain-setup")
        if shutil.which("size") is None:
            raise ValueError("Native measurement needs the size tool for executable-footprint records; "
                             "install the system development tools (binutils on Linux)")
        if system == "Darwin":
            try:
                native.run_command(["xcrun", "--show-sdk-version"], probe, timeout=10)
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                raise ValueError("Native measurement needs a working macOS SDK selected by xcrun; "
                                 "install/select the Clang development toolchain") from error


def dependency_inputs(dependency, config, backend):
    """Validate an explicit local dependency, or use a self-contained adapter."""
    if dependency is None:
        if backend.get("compiled_parameters"):
            raise ValueError("Compiled parameters require a configuration-bound dependency")
        if backend.get("kind") != "native" or backend.get("dependency") not in SELF_CONTAINED_DEPENDENCIES:
            declaration = (' A self-contained native implementation must explicitly declare "dependency": "none".'
                           if backend.get("kind") == "native" else "")
            raise ValueError("This implementation requires --dependency ARTIFACT.json (or --dependency-map): "
                             + str(backend.get("dependency", "no explicit self-contained declaration"))
                             + ". See docs/REPRODUCING.md for pinned dependency builds." + declaration)
        return [], [], []
    from .runners import kit
    contract,_,_=kit("serialized-native-honest-v3")
    dep=c.read(dependency)
    if "configuration" in dep and dep["configuration"]!=config["id"]:
        raise ValueError("Dependency compiled for a different configuration")
    if backend.get("compiled_parameters") and (dep.get("configuration")!=config["id"] or c.canonical(dep.get("parameters"))!=c.canonical(config["parameters"])):
        raise ValueError("Compiled parameters require a dependency bound to the exact tuple")
    library=Path(dep.get("library", ""))
    includes=[Path(x) for x in dep.get("includes",[dep.get("include", "")])]
    if not library.is_file() or not includes or any(not x.is_dir() for x in includes):
        raise ValueError("Dependency record must provide existing library and include paths")
    if contract.file_hash(library)!=dep["library_sha256"]:
        raise ValueError("Dependency library hash mismatch")
    libraries=[Path(x) for x in dep.get("libraries",[str(library)])]
    return includes,libraries,[dependency]


def run(definition, config, output, dependency=None, *, workers=5, warmups=3, trials=20, memory_trials=5,
        profile="serialized-native-honest-v3", implementation=None, phase_timings=None):
    from .runners import kit
    from .implementations import select
    contract,native,receipts=kit(profile)
    snapshot=select(definition,implementation,configuration=config["id"])
    dependency_inputs(dependency,config,snapshot["backend"])
    preflight_tools(profile)
    out=Path(output).resolve();out.mkdir(parents=True,exist_ok=False)
    timings=phase_timings if phase_timings is not None else orchestration.record()
    with orchestration.phase(timings,"materialize_and_validate"):
        prepared=prepare(definition,config,out/"package",implementation=implementation)
        backend=c.read(out/"package/implementation.json")["backend"]
        includes,libraries,evidence=dependency_inputs(dependency,config,backend)
        package=contract.load(out/"package")
    with orchestration.phase(timings,"native_build"):
        build=native.build(package,out/"build",includes,libraries,evidence)
    with orchestration.phase(timings,"native_collection"):
        receipt=native.collect(package,build,native.sampling(workers,warmups,trials,memory_trials))
    with (out/"receipt.json").open("x") as f:json.dump(receipt,f,indent=2,sort_keys=True);f.write("\n")
    summary=receipts.validate(receipt,True)
    all_complete=all(y["complete"] for x in summary.values() for y in x["computation"].values())
    # Complete executable footprint, never mislabeled the scheme's incremental code size.
    command=["size",build["binary"]]
    footprint=subprocess.run(command,capture_output=True,text=True)
    record={"format":"crucible-benchmark-record-v1","scheme":definition["scheme"],"release":definition["release"],
        "configuration":config["id"],"parameters":config["parameters"],"package_id":prepared["package_id"],"implementation":prepared["implementation"],
        "receipt_sha256":contract.file_hash(out/"receipt.json"),"payload_sha256":receipt["sha256"],
        "status":"measured" if all_complete else "incomplete", "verification":"local-run; not independent reproduction",
        "conformance":"Adapter hook and honest exchanges in receipt; independent vectors are separate evidence",
        "executable_footprint":{"binary_file_bytes":Path(build["binary"]).stat().st_size,"section_tool":command,
            "section_tool_output":footprint.stdout if footprint.returncode==0 else None,
            "scope":"Entire linked measurement executable, including harness and dependencies; excludes dynamically loaded shared libraries"},
        "summary":summary}
    with (out/"record.json").open("x") as f:json.dump(record,f,indent=2,sort_keys=True);f.write("\n")
    from .evidence import compress
    compress(out/"receipt.json")
    return {"record":str(out/"record.json"),"status":record["status"],"configuration":config["id"],
            "orchestration":timings}
