#!/usr/bin/env python3
"""Task R48-T035 verification script: grains correctness + fixed-domain scaling study."""

import json
import re
import shutil
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11 fallback
    tomllib = None

ROOT = Path(__file__).resolve().parents[2]
EXERCISE = ROOT / "exercises/practice/grains"
WORK = Path(__file__).resolve().parent
CANONICAL = (
    Path.home()
    / ".cache/exercism/configlet/problem-specifications"
    / "exercises/grains/canonical-data.json"
)


def parse_toml_fallback(text):
    """Strict minimal TOML parser for [uuid] tables on Python < 3.11."""
    data = {}
    current = None
    for lineno, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            if not section or section in data:
                raise ValueError(f"Invalid TOML section at line {lineno}: {raw_line}")
            data[section] = {}
            current = data[section]
            continue
        if current is None or "=" not in line:
            raise ValueError(f"Invalid TOML line {lineno}: {raw_line}")
        key, raw_val = (part.strip() for part in line.split("=", 1))
        if raw_val == "true":
            val = True
        elif raw_val == "false":
            val = False
        elif raw_val.startswith('"') and raw_val.endswith('"'):
            val = json.loads(raw_val)
        else:
            raise ValueError(f"Unsupported TOML value at line {lineno}: {raw_val}")
        current[key] = val
    return data


def load_toml(path):
    text = path.read_text()
    if tomllib is not None:
        return tomllib.loads(text)
    return parse_toml_fallback(text)


def flatten_canonical(cases):
    flat = []
    for item in cases:
        if "cases" in item:
            flat.extend(flatten_canonical(item["cases"]))
        else:
            flat.append(item)
    return flat


def run_command(command, cwd):
    return subprocess.run(command, cwd=cwd, capture_output=True, text=True)


def get_versions():
    commands = {
        "Python": ["python3", "--version"],
        "Make": ["make", "--version"],
        "C compiler": ["cc", "--version"],
    }
    versions = {}
    for label, cmd in commands.items():
        res = run_command(cmd, ROOT)
        lines = (res.stdout or res.stderr).splitlines()
        versions[label] = lines[0] if lines else f"exit {res.returncode}"
    return versions


def run_scaling_probe(example_c_text, example_h_text, solution_h):
    """Compile once and measure 5 in-process runs after asserting correctness."""
    probe_c = (
        '#define _POSIX_C_SOURCE 199309L\n'
        '#include <assert.h>\n'
        '#include <stdint.h>\n'
        '#include <stdio.h>\n'
        '#include <time.h>\n'
        '#include "grains.h"\n\n'
        'static volatile uint64_t sink;\n\n'
        'static long long ns_diff(struct timespec a, struct timespec b) {\n'
        '   return (long long)(b.tv_sec - a.tv_sec) * 1000000000LL + (b.tv_nsec - a.tv_nsec);\n'
        '}\n\n'
        'int main(void) {\n'
        '   /* Assert specification correctness before any timing. */\n'
        '   assert(square(0) == 0ULL);\n'
        '   assert(square((uint8_t)-1) == 0ULL);\n'
        '   assert(square(65) == 0ULL);\n'
        '   assert(square(1) == 1ULL);\n'
        '   assert(square(32) == 2147483648ULL);\n'
        '   assert(square(64) == 9223372036854775808ULL);\n'
        '   assert(total() == 18446744073709551615ULL);\n\n'
        '   const uint8_t squares[3] = { 1, 32, 64 };\n'
        '   for (int s = 0; s < 3; ++s) {\n'
        '      printf("square(%u)", (unsigned)squares[s]);\n'
        '      for (int rep = 0; rep < 5; ++rep) {\n'
        '         struct timespec t0, t1;\n'
        '         clock_gettime(CLOCK_MONOTONIC, &t0);\n'
        '         sink = square(squares[s]);\n'
        '         clock_gettime(CLOCK_MONOTONIC, &t1);\n'
        '         printf(" %lld", ns_diff(t0, t1));\n'
        '      }\n'
        '      printf("\\n");\n'
        '   }\n'
        '   printf("total()");\n'
        '   for (int rep = 0; rep < 5; ++rep) {\n'
        '      struct timespec t0, t1;\n'
        '      clock_gettime(CLOCK_MONOTONIC, &t0);\n'
        '      sink = total();\n'
        '      clock_gettime(CLOCK_MONOTONIC, &t1);\n'
        '      printf(" %lld", ns_diff(t0, t1));\n'
        '   }\n'
        '   printf("\\n");\n'
        '   return 0;\n'
        '}\n'
    )
    noop_c = 'int main(void) { return 0; }\n'
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d / solution_h).write_text(example_h_text)
        (d / "impl.c").write_text(example_c_text)
        (d / "probe.c").write_text(probe_c)
        (d / "noop.c").write_text(noop_c)

        t_comp0 = time.perf_counter()
        comp = run_command(
            ["cc", "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror", "impl.c", "probe.c", "-o", "probe"],
            d,
        )
        compile_ms = (time.perf_counter() - t_comp0) * 1000.0
        if comp.returncode != 0:
            raise RuntimeError(f"Probe compile failed: {comp.stderr}")

        comp_noop = run_command(["cc", "-std=c99", "-O2", "noop.c", "-o", "noop"], d)
        if comp_noop.returncode != 0:
            raise RuntimeError(f"Noop compile failed: {comp_noop.stderr}")

        startup_ms = []
        for _ in range(5):
            t_s0 = time.perf_counter()
            r = run_command(["./noop"], d)
            startup_ms.append((time.perf_counter() - t_s0) * 1000.0)
            if r.returncode != 0:
                raise RuntimeError("Noop process failed.")

        run_res = run_command(["./probe"], d)
        if run_res.returncode != 0:
            raise RuntimeError(f"Probe execution failed: {run_res.stderr}")

    timings = {}
    for line in run_res.stdout.strip().splitlines():
        parts = line.split()
        label = parts[0]
        samples = [int(x) for x in parts[1:]]
        timings[label] = {
            "samples_ns": samples,
            "median_ns": statistics.median(samples),
        }

    return {
        "compile_ms": compile_ms,
        "startup_median_ms": statistics.median(startup_ms),
        "timings": timings,
    }


def main():
    errors = []
    config = json.loads((EXERCISE / ".meta/config.json").read_text())
    files_cfg = config["files"]
    solution_c = next(f for f in files_cfg["solution"] if f.endswith(".c"))
    solution_h = next(f for f in files_cfg["solution"] if f.endswith(".h"))
    test_file = next(f for f in files_cfg["test"] if f.endswith(".c"))
    example_c = next(f for f in files_cfg["example"] if f.endswith(".c"))
    example_h = next(f for f in files_cfg["example"] if f.endswith(".h"))

    # Confirm learner stub remains unsolved.
    stub_src = (EXERCISE / solution_c).read_text()
    if "square(" in stub_src or "total(" in stub_src:
        errors.append(f"Learner stub {solution_c} appears to be solved.")

    tests_data = load_toml(EXERCISE / ".meta/tests.toml")
    if not tests_data:
        errors.append("No entries found in tests.toml.")

    canonical_status = "not present locally (skipped)"
    canonical_map = {}
    if CANONICAL.exists():
        raw_cases = json.loads(CANONICAL.read_text())["cases"]
        flat = flatten_canonical(raw_cases)
        canonical_map = {item["uuid"]: item for item in flat}
        missing = set(canonical_map) - set(tests_data)
        extra = set(tests_data) - set(canonical_map)
        if missing:
            errors.append(f"Missing canonical UUIDs: {sorted(missing)}")
        if extra:
            errors.append(f"Extra UUIDs in tests.toml: {sorted(extra)}")
        canonical_status = f"verified ({len(flat)} canonical UUIDs match)"

    cases = [
        {
            "uuid": uuid,
            "description": entry["description"],
            "included": entry.get("include", True) is not False,
        }
        for uuid, entry in tests_data.items()
    ]
    included = [c for c in cases if c["included"]]
    excluded = [c for c in cases if not c["included"]]
    if not included:
        errors.append("Zero included cases found.")

    source_test = (EXERCISE / test_file).read_text()
    pattern = re.compile(
        r"static\s+void\s*\n?\s*(test_\w+)\s*\(\s*void\s*\)\s*\{.*?\n\}",
        re.DOTALL,
    )
    functions = {m.group(1): m.group(0) for m in pattern.finditer(source_test)}
    run_tests = re.findall(r"RUN_TEST\s*\(\s*(test_\w+)\s*\)", source_test)

    if len(run_tests) != len(cases):
        errors.append(
            f"Mismatch: {len(cases)} TOML cases vs {len(run_tests)} RUN_TEST entries."
        )

    enabled_source = source_test
    evidence = []
    for case, fn in zip(cases, run_tests):
        if fn not in functions:
            errors.append(f"Missing test function {fn} for UUID {case['uuid']}.")
            continue
        body = functions[fn]
        if case["included"]:
            enabled_body = re.sub(r"TEST_IGNORE\s*\(\s*\)\s*;", "", body)
            enabled_source = enabled_source.replace(body, enabled_body, 1)
        elif "TEST_IGNORE();" not in body:
            errors.append(f"Excluded test {fn} is not ignored.")

        canon_entry = canonical_map.get(case["uuid"], {})
        evidence.append(
            f"UUID: {case['uuid']}\n"
            f"TOML Description: {case['description']}\n"
            f"Function: {fn}\n"
            f"Input: {canon_entry.get('input', 'See test source')!r}\n"
            f"Expected: {canon_entry.get('expected', 'See test source')!r}\n"
            f"Included: {case['included']}\n"
            f"---\n"
        )

    example_c_text = (EXERCISE / example_c).read_text()
    example_h_text = (EXERCISE / example_h).read_text()

    with tempfile.TemporaryDirectory() as td:
        scratch = Path(td) / "grains"
        shutil.copytree(EXERCISE, scratch)
        shutil.copy2(scratch / example_c, scratch / solution_c)
        shutil.copy2(scratch / example_h, scratch / solution_h)
        (scratch / test_file).write_text(enabled_source)

        clean = run_command(["make", "clean"], scratch)
        test = run_command(["make", "test"], scratch)

    output = test.stdout + "\n" + test.stderr
    clean_output = clean.stdout + "\n" + clean.stderr
    plain_output = re.sub(r"\x1b\[[0-9;]*m", "", output)
    summary = re.search(
        r"(\d+)\s+Tests?\s+(\d+)\s+Failures?\s+(\d+)\s+Ignored?",
        plain_output,
        re.IGNORECASE,
    )

    if clean.returncode != 0:
        errors.append("make clean failed.")
    if test.returncode != 0:
        errors.append(f"make test failed with exit code {test.returncode}.")

    executed_total = 0
    if summary is None:
        errors.append("Unity test summary not found.")
    else:
        executed_total, failures, ignored = map(int, summary.groups())
        if executed_total == 0:
            errors.append("Zero-test run detected.")
        if executed_total != len(cases):
            errors.append(f"Expected {len(cases)} tests; got {executed_total}.")
        if failures != 0:
            errors.append(f"Unity reported {failures} failures.")
        if ignored != len(excluded):
            errors.append(f"Expected {len(excluded)} ignored tests; got {ignored}.")

    scaling = run_scaling_probe(example_c_text, example_h_text, solution_h)
    versions = get_versions()

    (WORK / "test-inputs.txt").write_text("\n".join(evidence))
    (WORK / "tool-versions.txt").write_text(
        "\n".join(f"{k}: {v}" for k, v in versions.items()) + "\n"
    )

    timing_lines = [
        f"Compilation (cc -O2): {scaling['compile_ms']:.2f} ms",
        f"No-op process startup median (5 reps): {scaling['startup_median_ms']:.2f} ms",
    ]
    for label, stats in scaling["timings"].items():
        timing_lines.append(
            f"{label}: samples_ns={stats['samples_ns']} median_ns={stats['median_ns']}"
        )

    report = (
        f"Total canonical cases: {len(cases)}\n"
        f"Included: {len(included)}, Excluded: {len(excluded)}\n"
        f"Executed cases: {executed_total}\n"
        f"Canonical metadata check: {canonical_status}\n"
        f"Learner stub unsolved: {'yes' if 'square(' not in stub_src else 'no'}\n"
        f"make clean exit code: {clean.returncode}\n"
        f"make test exit code: {test.returncode}\n\n"
        f"IN-PROCESS TIMING & OVERHEAD (correctness asserted first):\n"
        + "\n".join(timing_lines)
        + f"\n\nMAKE CLEAN OUTPUT:\n{clean_output}\n"
        f"TEST OUTPUT:\n{output}\n"
        f"ERRORS:\n" + ("\n".join(errors) if errors else "None") + "\n"
    )
    (WORK / "checker-results.txt").write_text(report)
    print(report)

    if errors:
        raise SystemExit(1)

    print("GRAINS COMPLEXITY AND REFERENCE VALIDATION PASSED")


if __name__ == "__main__":
    main()
