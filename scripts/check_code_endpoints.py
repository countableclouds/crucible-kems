#!/usr/bin/env python3
"""Check the two published code-family endpoints, or audit archived substitutions.

No downloads or dependency rebuilds. Endpoint checks use separate upstream KAT
and derived-adapter processes; source-audit only reads the pinned source archive
and retained receipts. Neither mode changes historical evidence.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import re
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from crucible_schemes import catalogue as c, evidence
from scripts.build_code_research import macro

COMMIT = "5a1a854b0dc9f2141bdc771c555ee60c37950183"
ARCHIVE = "83c6e6cff490638312e1e20ed5de593fb5d7bfab162235f6238f519d6a1feafb"
BUILDER = "54d54db92e8b99051746c0e02fdb7c4740f5144b7d1126c3ae24f511ecc8c82d"
KAT_TABLE = "172820c5d6410fe7b5957315fc212d4dd818113cad958f0e35d3af85cb61a62e"
FAMILIES = {
    "hqc": ("modeled-research-v3", "hqc/pqc-hqc_hqc-1_ref", "HQC-1",
            "e4d4adea4b171d6bb3061478c32626f050dc5785337b6e5911336f22f35b0369"),
    "classic-mceliece": ("length-research-v1", "classic_mceliece/pqclean_mceliece348864_clean",
                        "Classic-McEliece-348864", "220ba9d3a28facb5f750a480e61b4ba2cd77948627ddb6290c4d30ff1d6b63ca"),
}
FIELDS = ("public_key", "private_key", "ciphertext", "shared_secret")
HARNESS = ROOT / "tests/fixtures/code-endpoints/adapter_kat.c"
ADAPTER = ROOT / "implementations/code_research_adapter.c"
ABI = ROOT / "evaluation/kemkit/ce_kem.h"


def sha(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def inventory(rows):
    result = {}
    for row in rows:
        name = row["path"]
        require(name not in result and not Path(name).is_absolute() and
                ".." not in Path(name).parts and str(Path(name)) == name,
                "Invalid or duplicate inventory path")
        result[name] = row["sha256"]
    return result


def verify_files(root, rows):
    expected = inventory(rows)
    for name, digest in expected.items():
        require(sha(c.local_file(Path(root), name)) == digest, "Source changed: " + name)
    return expected


def pinned(record):
    require(record["source_commit"] == COMMIT and record["source_archive_sha256"] == ARCHIVE,
            "Dependency is not the pinned source release")


def parse_kat(raw, expected_digest, sizes):
    normalized = raw.replace(b"\r\n", b"\n")
    require(hashlib.sha256(normalized).hexdigest() == expected_digest,
            "Upstream KAT does not match the pinned known answer")
    fields = {}
    for line in normalized.decode("ascii").splitlines():
        if " = " in line:
            key, value = line.split(" = ", 1)
            require(key not in fields, "Duplicate KAT field")
            fields[key] = value
    result = b""
    for name, field in zip(FIELDS, ("pk", "sk", "ct", "ss")):
        value = bytes.fromhex(fields[field])
        require(len(value) == sizes[name], "Unexpected KAT field length: " + field)
        result += value
    return result


def check_endpoint(scheme, dependency, oqs_dependency, output):
    release, _, algorithm, endpoint = FAMILIES[scheme]
    config = c.select(c.construction(scheme, release), configuration=endpoint)
    dependency, oqs_dependency, output = map(lambda p: Path(p).resolve(), (dependency, oqs_dependency, output))
    dep, base = c.read(dependency), c.read(oqs_dependency)
    pinned(dep); pinned(base)
    require(dep["format"] == "crucible-parameterized-native-build-v1" and
            (dep["scheme"], dep["release"], dep["configuration"], dep["parameters"]) ==
            (scheme, release, endpoint, config["parameters"]), "Wrong endpoint dependency")
    require(dep["builder_sha256"] == BUILDER, "Unrecognized parameter-specialization builder")
    source = oqs_dependency.parent / "source" / ("liboqs-" + COMMIT)
    derived = Path(dep["include"])
    base_library, library = Path(base["library"]), Path(dep["library"])
    require(dep["libraries"] == [str(library), str(base_library)] and
            dep["base_library_sha256"] == base["library_sha256"], "Dependency library binding mismatch")
    require(dep["includes"] == [str(derived), base["include"], str(source / "src/common/pqclean_shims")],
            "Dependency include binding mismatch")
    require(sha(library) == dep["library_sha256"] and sha(base_library) == base["library_sha256"],
            "Dependency library changed")
    derived_files = verify_files(derived, dep["source_files"])
    require(derived_files == {str(p.relative_to(derived)): sha(p) for p in derived.rglob("*") if p.is_file()},
            "Derived source inventory is incomplete")
    upstream_files = inventory(base["sources"])
    drbg = source / "src/common/rand/rand_nist.c"
    helpers = source / "tests/test_helpers.c"
    helper_header = source / "tests/test_helpers.h"
    table = source / "tests/KATs/kem/kats.json"
    require(all(sha(p) == upstream_files[str(p.relative_to(source))] for p in (drbg, helpers, helper_header)) and sha(table) == KAT_TABLE,
            "Pinned KAT source changed")
    header_files = {str(p.relative_to(Path(base["include"]))): sha(p)
                    for p in sorted(Path(base["include"]).rglob("*.h"))}
    require(header_files, "Missing liboqs headers")
    kat_binary = oqs_dependency.parent / "build/tests/kat_kem"
    identities = {p: sha(p) for p in (dependency, oqs_dependency, library, base_library,
                                     drbg, helpers, helper_header, table, kat_binary, ADAPTER, ABI, HARNESS)}
    output.mkdir(parents=True, exist_ok=False)
    binary = output / "adapter-kat"
    command = ["cc", "-std=c11", "-O3", "-Wall", "-Wextra", "-Werror",
               "-I", str(ABI.parent), "-I", str(derived), "-I", base["include"], "-I", str(source / "tests"),
               str(HARNESS), str(ADAPTER), str(drbg), str(helpers), str(library), str(base_library), "-o", str(binary)]
    subprocess.run(command, check=True, capture_output=True, timeout=60)
    # Never link the upstream reference wrapper into the derived executable.
    baseline = subprocess.run([str(kat_binary), algorithm], check=True, capture_output=True, timeout=60).stdout
    expected_hash = c.read(table)[algorithm]["single"]
    expected = parse_kat(baseline, expected_hash, config["sizes"])
    actual = subprocess.run([str(binary), algorithm], check=True, capture_output=True, timeout=60).stdout
    require(actual == expected, "Derived adapter differs from the published endpoint KAT")
    require(all(sha(p) == digest for p, digest in identities.items()), "Input changed during endpoint check")
    verify_files(derived, dep["source_files"])
    require(header_files == {str(p.relative_to(Path(base["include"]))): sha(p)
                            for p in sorted(Path(base["include"]).rglob("*.h"))}, "Headers changed during check")
    aliases = [(str(ROOT), "{repository}"), (str(oqs_dependency.parent), "{oqs}"),
               (str(dependency.parent), "{derived}"), (str(output), "{output}")]
    def display(value):
        for path, label in sorted(aliases, key=lambda item: len(item[0]), reverse=True):
            value = value.replace(path, label)
        return value
    return {"scheme": scheme, "release": release, "configuration": endpoint, "status": "passed",
            "cases": 1, "compared_fields": list(FIELDS), "compared_bytes": len(actual),
            "transcript_sha256": hashlib.sha256(actual).hexdigest(), "upstream_kat_sha256": expected_hash,
            "dependency_sha256": identities[dependency], "oqs_dependency_sha256": identities[oqs_dependency],
            "derived_library_sha256": identities[library], "base_library_sha256": identities[base_library],
            "derived_source_inventory_sha256": c.digest(derived_files), "oqs_headers_sha256": c.digest(header_files),
            "drbg_sha256": identities[drbg], "kat_helpers_sha256": identities[helpers],
            "kat_helpers_header_sha256": identities[helper_header], "kat_binary_sha256": identities[kat_binary],
            "checker_binary_sha256": sha(binary), "command": [display(x) for x in command]}


def specialized_sources(scheme, config, original, profiles):
    """Reconstruct only the frozen builder's textual substitutions; do not compile."""
    source = dict(original); params = config["parameters"]
    if scheme == "hqc":
        row = profiles[params["secret_weight"]]
        fields = {"secret_weight": "weight", **{x: x for x in params if x != "secret_weight"}}
        require(all(params[k] == row[v] for k, v in fields.items()), "HQC tuple/profile mismatch")
        require(row["rs_dimension"] == 16 and row["rs_length"] == 16 + 2 * row["rs_delta"] and
                row["rm_length"] == 128 * row["rm_repetitions"] and
                row["code_length"] == row["rs_length"] * row["rm_length"] and
                1 <= row["rs_delta"] <= 15 and 1 <= row["rm_repetitions"] <= 3 and
                row["barrett_mu"] == 2**32 // row["n"] and
                row["rejection_threshold"] == (2**24 // row["n"]) * row["n"], "HQC parameter relation mismatch")
        values = {"PARAM_N": row["n"], "PARAM_N1": row["rs_length"], "PARAM_N2": row["rm_length"],
                  "PARAM_N1N2": row["code_length"], "PARAM_OMEGA": row["weight"],
                  "PARAM_OMEGA_R": row["encryption_weight"], "PARAM_OMEGA_E": row["error_weight"],
                  "PARAM_DELTA": row["rs_delta"], "PARAM_G": 2 * row["rs_delta"] + 1,
                  "PARAM_SECURITY": 0, "PARAM_DFR_EXP": 128, "PARAM_N_MU": row["barrett_mu"],
                  "UTILS_REJECTION_THRESHOLD": row["rejection_threshold"]}
        text = source["parameters.h"].decode()
        for name, value in values.items(): text = macro(text, name, value)
        text, count = re.subn(r"#define RS_POLY_COEFS.*?(?=\n\n#define SEED_BYTES)",
                             "#define RS_POLY_COEFS " + ", ".join(map(str, row["rs_generator"])), text, flags=re.S)
        require(count == 1, "RS polynomial substitution mismatch")
        source["parameters.h"] = text.encode()
        names = ("CRYPTO_PUBLICKEYBYTES", "CRYPTO_SECRETKEYBYTES", "CRYPTO_CIPHERTEXTBYTES")
        header = '#define PQCHQC_NAMESPACE_PREFIX PQCHQC_HQC1_C_\n#include "api.h"\n'
        functions = ("crypto_kem_keypair", "crypto_kem_enc", "crypto_kem_dec")
        sizes = (32 + (row["n"] + 7) // 8, 112 + (row["n"] + 7) // 8,
                 (row["n"] + 7) // 8 + row["code_length"] // 8 + 16, 32)
    else:
        n = params["n"]; tau = 64
        while tau * n < 64 * 4096: tau *= 2
        require(params["m"] == 12 and params["t"] == 64 and 768 < n <= 3488 and n % 8 == 0 and
                params["fixed_weight_sampling_batch"] == tau, "McEliece parameter relation mismatch")
        source["params.h"] = macro(source["params.h"].decode(), "SYS_N", n).encode()
        require(source["encrypt.c"].count(b"SYS_T * 2") == 4, "FixedWeight substitution shape changed")
        source["encrypt.c"] = source["encrypt.c"].replace(b"SYS_T * 2", str(tau).encode())
        names = tuple("PQCLEAN_MCELIECE348864_CLEAN_CRYPTO_" + x for x in
                      ("PUBLICKEYBYTES", "SECRETKEYBYTES", "CIPHERTEXTBYTES"))
        header = '#include "api.h"\n'
        functions = tuple("PQCLEAN_MCELIECE348864_CLEAN_" + x for x in
                          ("crypto_kem_keypair", "crypto_kem_enc", "crypto_kem_dec"))
        sizes = (768 * (n - 768) // 8, 40 + 128 + 5888 + n // 8, 96, 32)
    require(dict(zip(FIELDS, sizes)) == config["sizes"], "Serialized-size formula mismatch")
    text = source["api.h"].decode()
    for key, name in zip(FIELDS[:3 if scheme == "hqc" else 2], names):
        text = macro(text, name, config["sizes"][key])
    source["api.h"] = text.encode()
    header += "".join(f"#define {key} {value}\n" for key, value in
                      zip(("PK_BYTES", "SK_BYTES", "CT_BYTES", "KEYGEN", "ENCAPS", "DECAPS"), (*names, *functions)))
    source["construction.h"] = ('#define EXPECTED_CONFIGURATION "' + config["id"] + '"\n' + header).encode()
    return {name: hashlib.sha256(data).hexdigest() for name, data in source.items()}


def audit_sources(archive, runs):
    require(sha(archive) == ARCHIVE, "Source archive hash mismatch")
    require(sha(ROOT / "scripts/build_code_research.py") == BUILDER, "Frozen builder changed")
    profiles_path = ROOT / "upstream/crucible/data/hqc_model_profiles.json"
    profiles = {row["weight"]: row for row in c.read(profiles_path)["profiles"]}
    checked = []; counts = {}; total = 0
    with tarfile.open(archive) as handle:
        for scheme, (release, family, _, _) in FAMILIES.items():
            prefix = "liboqs-" + COMMIT + "/src/kem/" + family + "/"
            original = {member.name[len(prefix):]: handle.extractfile(member).read()
                        for member in handle.getmembers() if member.isfile() and member.name.startswith(prefix)}
            require(original, "Source archive lacks the pinned family")
            definition = c.construction(scheme, release); counts[scheme] = 0
            for config in definition["configurations"]:
                run = Path(runs) / config["id"]
                evidence.audit_run(run / "record.json")
                receipt = evidence.json_from(run / "receipt.json")
                dependencies = [x["record"] for x in receipt["build"]["dependency_evidence"]
                                if x["record"].get("configuration") == config["id"]]
                require(len(dependencies) == 1, "Expected one configuration-bound dependency")
                dep = dependencies[0]; pinned(dep)
                require(dep["builder_sha256"] == BUILDER and dep["parameters"] == config["parameters"],
                        "Archived dependency identity mismatch")
                expected = specialized_sources(scheme, config, original, profiles)
                require(expected == inventory(dep["source_files"]), "Archived source substitution mismatch: " + config["id"])
                counts[scheme] += 1; total += len(expected)
                checked.append({"configuration": config["id"], "receipt_sha256": receipt["sha256"],
                                "dependency_sha256": c.digest(dep), "sources_sha256": c.digest(expected)})
    return {"configurations": counts, "source_files_checked": total, "checked_builds_sha256": c.digest(checked),
            "builder_sha256": BUILDER, "profiles_sha256": sha(profiles_path),
            "scope": "Offline reconstruction of recorded source inventories and parameter/size relations. "
                     "Not a binary rebuild, executable conformance, DFR proof or side-channel review."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    endpoints = modes.add_parser("endpoints", help="Run one pinned KAT through each endpoint adapter")
    endpoints.add_argument("--oqs-dependency", type=Path, required=True)
    endpoints.add_argument("--hqc-dependency", type=Path, required=True)
    endpoints.add_argument("--mceliece-dependency", type=Path, required=True)
    endpoints.add_argument("--output", type=Path, required=True)
    audit = modes.add_parser("source-audit", help="Reconstruct the 116 archived research source inventories")
    audit.add_argument("--archive", type=Path, required=True)
    audit.add_argument("--runs", type=Path, default=ROOT / "evidence/runs/linux-reference-v2")
    audit.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    record = {"format": "crucible-code-" + args.mode + "-v1", "checker_sha256": sha(__file__),
              "source_commit": COMMIT, "source_archive_sha256": ARCHIVE}
    if args.mode == "source-audit":
        record.update(audit_sources(args.archive, args.runs)); path = args.output
    else:
        require(not args.output.exists(), "Output directory already exists")
        record.update({"adapter_sha256": sha(ADAPTER), "abi_sha256": sha(ABI), "harness_sha256": sha(HARNESS),
                       "kat_table_sha256": KAT_TABLE, "system": platform.platform(), "machine": platform.machine(),
                       "compiler": subprocess.check_output(["cc", "--version"], text=True),
                       "scope": "One deterministic complete pk/sk/ct/ss comparison per published endpoint through "
                                "the research adapter, with an isolated upstream known-answer process. "
                                "No reduced-tuple/full-route conformance, DFR, side-channel or performance claim; "
                                "does not retroactively validate archived measurement executables."})
        record["results"] = [check_endpoint(scheme, dependency, args.oqs_dependency, args.output / scheme)
                             for scheme, dependency in (("hqc", args.hqc_dependency),
                                                        ("classic-mceliece", args.mceliece_dependency))]
        path = args.output / "record.json"
    record["sha256"] = c.digest(record)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as handle: handle.write(json.dumps(record, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": "passed", "record": str(path)}))


if __name__ == "__main__":
    main()
