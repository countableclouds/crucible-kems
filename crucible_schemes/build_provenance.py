"""Bounded, allowlisted provenance from a completed liboqs CMake build.

Read generated configuration as data. Never execute CMake files, compiler
commands, or a shell, and never copy the process environment or arbitrary cache
entries into a public receipt.
"""
import hashlib
import json
from pathlib import Path
import re


MAX_CONFIG_BYTES = 1024 * 1024
MAX_COMMAND_BYTES = 8 * 1024 * 1024
MAX_TRANSLATION_UNITS = 10_000
CACHE_KEYS = {
    "CMAKE_BUILD_TYPE", "CMAKE_GENERATOR", "CMAKE_SYSTEM_NAME",
    "CMAKE_SYSTEM_PROCESSOR", "CMAKE_SYSROOT", "CMAKE_TOOLCHAIN_FILE",
    "CMAKE_OSX_ARCHITECTURES", "CMAKE_OSX_DEPLOYMENT_TARGET", "CMAKE_OSX_SYSROOT",
    "BUILD_SHARED_LIBS",
}
COMPILER_FIELDS = ("COMPILER", "COMPILER_ID", "COMPILER_VERSION",
                   "COMPILER_TARGET", "COMPILER_ARCHITECTURE_ID",
                   "COMPILER_FRONTEND_VARIANT", "PLATFORM_ID", "SIZEOF_DATA_PTR")


def _read(path, limit):
    with path.open("rb") as handle:
        raw = handle.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Build provenance input exceeds size limit: " + path.name)
    return raw.decode("utf-8"), hashlib.sha256(raw).hexdigest()


def _cache_key(key, value):
    oqs_option = (key in {"OQS_OPT_TARGET", "OQS_MINIMAL_BUILD", "OQS_ALGS_ENABLED"} or
                  key.startswith("OQS_") and value in {"ON", "OFF", "TRUE", "FALSE", "0", "1"})
    return (key in CACHE_KEYS or oqs_option or
            re.fullmatch(r"CMAKE_(?:C|CXX|ASM)_(?:COMPILER(?:_TARGET|_LAUNCHER)?|FLAGS(?:_[A-Z]+)?)", key))


def collect_liboqs(build, source):
    """Retain effective config and generated library compile recipes inline.

    These are configured build inputs, not a claim about runtime dispatch or
    equal optimization across algorithms. Inline records survive dependency
    relocation; absolute paths describe the original build location.
    """
    build, source = Path(build).resolve(), Path(source).resolve()
    inputs = []

    def read(path, limit=MAX_CONFIG_BYTES):
        text, digest = _read(path, limit)
        inputs.append({"path": str(path.relative_to(build)), "sha256": digest})
        return text

    cache = {}
    for line in read(build / "CMakeCache.txt").splitlines():
        match = re.fullmatch(r"([A-Za-z_][A-Za-z_0-9]*):[A-Z_]+=(.*)", line)
        if match and _cache_key(match[1], match[2]):
            cache[match[1]] = match[2]

    compilers = {}
    for language in ("C", "CXX", "ASM"):
        paths = sorted((build / "CMakeFiles").glob("*/CMake" + language + "Compiler.cmake"))
        if not paths and language != "C":
            continue
        if len(paths) != 1:
            raise ValueError("Expected one generated CMake compiler identity for " + language)
        text = read(paths[0])
        fields = {}
        for field in COMPILER_FIELDS:
            name = "CMAKE_" + language + "_" + field
            match = re.search(r"set\(" + name + r' "((?:[^"\\]|\\.)*)"\)', text)
            if match:
                fields[field.lower()] = re.sub(r'\\([\\"])', r'\1', match[1])
        # CMake can leave the ASM version empty even when it identifies the
        # assembler driver (for example AppleClang); retain that missing value.
        required = ("compiler", "compiler_id", "compiler_version") if language == "C" else ("compiler", "compiler_id")
        if any(not fields.get(field) for field in required):
            raise ValueError("Incomplete generated CMake compiler identity for " + language)
        compilers[language] = fields

    defines = {}
    for line in read(build / "include/oqs/oqsconfig.h").splitlines():
        enabled = re.fullmatch(r"\s*#define\s+(OQS_[A-Za-z_0-9]+)(?:\s+(.*?))?\s*", line)
        disabled = re.fullmatch(r"\s*/\*\s*#undef\s+(OQS_[A-Za-z_0-9]+)\s*\*/\s*", line)
        if enabled:
            defines[enabled[1]] = enabled[2] or ""
        elif disabled:
            defines[disabled[1]] = None
    if not any(key.startswith("OQS_ENABLE_KEM_") for key in defines):
        raise ValueError("Generated liboqs configuration has no KEM backend definitions")

    database = json.loads(read(build / "compile_commands.json", MAX_COMMAND_BYTES))
    if not isinstance(database, list) or not database or len(database) > MAX_TRANSLATION_UNITS:
        raise ValueError("Invalid compilation database size")
    units = []
    for row in database:
        if not isinstance(row, dict) or any(not isinstance(row.get(k), str) or not row[k] for k in ("directory", "file")):
            raise ValueError("Invalid compilation database entry")
        file = Path(row["file"])
        if not file.is_absolute():
            file = Path(row["directory"]) / file
        # liboqs library sources live under src/. Exclude generated recipes for
        # tests and examples, which are not part of the measured static library.
        if not file.resolve().is_relative_to(source / "src"):
            continue
        command, arguments = row.get("command"), row.get("arguments")
        if command is not None and (not isinstance(command, str) or not command):
            raise ValueError("Invalid compilation command")
        if arguments is not None and (not isinstance(arguments, list) or not arguments or
                                      any(not isinstance(arg, str) for arg in arguments)):
            raise ValueError("Invalid compilation arguments")
        if command is None and arguments is None:
            raise ValueError("Missing compilation command")
        if "output" in row and not isinstance(row["output"], str):
            raise ValueError("Invalid compilation output")
        units.append({key: row[key] for key in ("directory", "file", "command", "arguments", "output") if key in row})
    if not units:
        raise ValueError("Compilation database has no liboqs library translation units")
    result = {"format": "crucible-cmake-build-provenance-v1", "compilers": compilers,
              "cache": cache, "oqsconfig": defines, "translation_units": units,
              "inputs": inputs,
              "scope": "Effective generated configuration and library compilation recipes; "
                       "not runtime-dispatch attestation or a portable-C guarantee. "
                       "Absolute paths refer to the original build."}
    if len(json.dumps(result).encode("utf-8")) > MAX_COMMAND_BYTES:
        raise ValueError("Build provenance record exceeds size limit")
    return result
