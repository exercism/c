#!/usr/bin/env python3
"""Task R48-T033 verification script: reference pass + mutant rejection."""

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11 fallback
    tomllib = None

ROOT = Path(__file__).resolve().parents[2]
EXERCISE = ROOT / "exercises/practice/intergalactic-transmission"
WORK = Path(__file__).resolve().parent
CANONICAL = (
    Path.home()
    / ".cache/exercism/configlet/problem-specifications"
    / "exercises/intergalactic-transmission/canonical-data.json"
)
MUTANT_TARGET = "cur <<= 7 - bit_count;"
MUTANT_REPLACEMENT = "cur <<= 0;"
REJECTING_UUID = "7630b5a9-dba1-4178-b2a0-4a376f7414e0"
REJECTING_TEST = "test_transmit_sequence_0x05_is_transmitted_as_0x0581"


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


def flatten_canonical(cases, prefix=()):
    flat = []
    for item in cases:
        if "cases" in item:
            flat.extend(flatten_canonical(item["cases"], prefix + (item["description"],)))
        else:
            full_desc = " -> ".join(prefix + (item["description"],))
            flat.append((full_desc, item))
    return flat


def function_name(description):
    if description.startswith("calculate transmit sequences -> "):
        prefix = "test_transmit_sequence_"
        rest = description[len("calculate transmit sequences -> "):]
    elif description.startswith("decode received messages -> "):
        prefix = "test_decode_message_"
        rest = description[len("decode received messages -> "):]
    else:
        prefix = "test_"
        rest = description
    slug = re.sub(r"[^a-z0-9]+", "_", rest.lower()).strip("_")
    return prefix + slug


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


def run_exercise_in_scratch(example_c_text, example_h_text, test_source, files):
    solution_c, solution_h, test_file, example_c, example_h = files
    with tempfile.TemporaryDirectory() as td:
        scratch = Path(td) / "intergalactic-transmission"
        shutil.copytree(EXERCISE, scratch)
        (scratch / example_c).write_text(example_c_text)
        (scratch / example_h).write_text(example_h_text)
        shutil.copy2(scratch / example_c, scratch / solution_c)
        shutil.copy2(scratch / example_h, scratch / solution_h)
        (scratch / test_file).write_text(test_source)

        clean = run_command(["make", "clean"], scratch)
        test = run_command(["make", "test"], scratch)
    return clean, test


def run_min_input_probe(orig_c, mutant_c, example_h_text, solution_h):
    """Run smallest 1-byte input {0x01} on original and mutant in scratch."""
    driver = (
        '#include <stdio.h>\n'
        '#include <stdint.h>\n'
        '#include "intergalactic_transmission.h"\n'
        'int main(void) {\n'
        '   const uint8_t msg[] = { 0x01 };\n'
        '   uint8_t buf[8] = {0};\n'
        '   int n = transmit_sequence(buf, msg, 1);\n'
        '   printf("len=%d bytes=", n);\n'
        '   for (int i = 0; i < n; ++i) printf("%02x", buf[i]);\n'
        '   printf("\\n");\n'
        '   return 0;\n'
        '}\n'
    )
    results = {}
    for label, impl in (("original", orig_c), ("mutant", mutant_c)):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / solution_h).write_text(example_h_text)
            (d / "impl.c").write_text(impl)
            (d / "probe.c").write_text(driver)
            comp = run_command(
                ["cc", "-std=c99", "-Wall", "-Wextra", "impl.c", "probe.c", "-o", "probe"],
                d,
            )
            if comp.returncode != 0:
                raise RuntimeError(f"Probe compile failed ({label}): {comp.stderr}")
            run_res = run_command(["./probe"], d)
            if run_res.returncode != 0:
                raise RuntimeError(f"Probe run failed ({label}): {run_res.stderr}")
            results[label] = run_res.stdout.strip()
    return results


def main():
    errors = []
    config = json.loads((EXERCISE / ".meta/config.json").read_text())
    files_cfg = config["files"]
    solution_c = next(f for f in files_cfg["solution"] if f.endswith(".c"))
    solution_h = next(f for f in files_cfg["solution"] if f.endswith(".h"))
    test_file = next(f for f in files_cfg["test"] if f.endswith(".c"))
    example_c = next(f for f in files_cfg["example"] if f.endswith(".c"))
    example_h = next(f for f in files_cfg["example"] if f.endswith(".h"))

    # Verify learner stub remains unsolved.
    stub_src = (EXERCISE / solution_c).read_text()
    if "transmit_sequence" in stub_src or "decode_message" in stub_src:
        errors.append(f"Learner stub {solution_c} appears to be solved.")

    tests_data = load_toml(EXERCISE / ".meta/tests.toml")
    if not tests_data:
        errors.append("No entries found in tests.toml.")

    canonical_status = "not present locally (skipped)"
    canonical_map = {}
    if CANONICAL.exists():
        raw_cases = json.loads(CANONICAL.read_text())["cases"]
        flat = flatten_canonical(raw_cases)
        canonical_map = {item["uuid"]: (full_desc, item) for full_desc, item in flat}
        missing = set(canonical_map) - set(tests_data)
        extra = set(tests_data) - set(canonical_map)
        if missing:
            errors.append(f"Missing canonical UUIDs: {sorted(missing)}")
        if extra:
            errors.append(f"Extra UUIDs in tests.toml: {sorted(extra)}")
        for uuid in sorted(set(canonical_map) & set(tests_data)):
            full_desc, case = canonical_map[uuid]
            if tests_data[uuid].get("description") != full_desc:
                errors.append(f"Description mismatch for {uuid}")
            if case.get("reimplements") is not None:
                if tests_data[uuid].get("reimplements") != case["reimplements"]:
                    errors.append(f"Reimplements mismatch for {uuid}")
            elif "reimplements" in tests_data[uuid]:
                errors.append(f"Unexpected reimplements key for {uuid}")
        canonical_status = f"verified ({len(flat)} canonical cases)"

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
    for case in cases:
        fn = function_name(case["description"])
        if fn not in functions or fn not in run_tests:
            errors.append(f"Missing test function {fn} for UUID {case['uuid']}.")
            continue
        body = functions[fn]
        if case["included"]:
            enabled_body = re.sub(r"TEST_IGNORE\s*\(\s*\)\s*;", "", body)
            enabled_source = enabled_source.replace(body, enabled_body, 1)
        elif "TEST_IGNORE();" not in body:
            errors.append(f"Excluded test {fn} is not ignored.")

        canon_entry = canonical_map.get(case["uuid"], (None, {}))[1]
        evidence.append(
            f"UUID: {case['uuid']}\n"
            f"Description: {case['description']}\n"
            f"Function: {fn}\n"
            f"Input: {canon_entry.get('input', 'See test source')!r}\n"
            f"Expected: {canon_entry.get('expected', 'See test source')!r}\n"
            f"Included: {case['included']}\n"
            f"---\n"
        )

    orig_c = (EXERCISE / example_c).read_text()
    orig_h = (EXERCISE / example_h).read_text()
    if orig_c.count(MUTANT_TARGET) != 1:
        errors.append(f"Expected unique mutant target '{MUTANT_TARGET}' in {example_c}.")
    mutant_c = orig_c.replace(MUTANT_TARGET, MUTANT_REPLACEMENT, 1)

    file_tuple = (solution_c, solution_h, test_file, example_c, example_h)
    orig_clean, orig_test = run_exercise_in_scratch(orig_c, orig_h, enabled_source, file_tuple)
    mut_clean, mut_test = run_exercise_in_scratch(mutant_c, orig_h, enabled_source, file_tuple)

    orig_out = orig_test.stdout + "\n" + orig_test.stderr
    mut_out = mut_test.stdout + "\n" + mut_test.stderr
    orig_plain = re.sub(r"\x1b\[[0-9;]*m", "", orig_out)
    mut_plain = re.sub(r"\x1b\[[0-9;]*m", "", mut_out)

    orig_summary = re.search(
        r"(\d+)\s+Tests?\s+(\d+)\s+Failures?\s+(\d+)\s+Ignored?",
        orig_plain,
        re.IGNORECASE,
    )
    mut_summary = re.search(
        r"(\d+)\s+Tests?\s+(\d+)\s+Failures?\s+(\d+)\s+Ignored?",
        mut_plain,
        re.IGNORECASE,
    )

    if orig_clean.returncode != 0:
        errors.append("Original make clean failed.")
    if orig_test.returncode != 0:
        errors.append("Original make test failed.")
    orig_total = 0
    if orig_summary is None:
        errors.append("Original Unity summary not found.")
    else:
        orig_total, orig_fail, orig_ign = map(int, orig_summary.groups())
        if orig_total == 0:
            errors.append("Zero-test run detected on original reference.")
        if orig_total != len(cases):
            errors.append(f"Expected {len(cases)} original tests; got {orig_total}.")
        if orig_fail != 0:
            errors.append(f"Original reference had {orig_fail} failures.")
        if orig_ign != len(excluded):
            errors.append(f"Expected {len(excluded)} ignored tests; got {orig_ign}.")

    if mut_clean.returncode != 0:
        errors.append("Mutant make clean failed.")
    if mut_test.returncode == 0:
        errors.append("Mutant unexpectedly passed make test (expected non-zero exit).")
    if mut_summary is None:
        errors.append("Mutant Unity summary not found.")
    else:
        mut_total, mut_fail, _ = map(int, mut_summary.groups())
        if mut_total != len(cases):
            errors.append(f"Expected {len(cases)} mutant tests; got {mut_total}.")
        if mut_fail == 0:
            errors.append("Mutant reported 0 failures; expected rejection.")

    if f"{REJECTING_TEST}:FAIL" not in mut_plain:
        errors.append(f"Named rejecting test {REJECTING_TEST} did not fail on mutant.")

    probe = run_min_input_probe(orig_c, mutant_c, orig_h, solution_h)
    if probe["original"] != "len=2 bytes=0081":
        errors.append(f"Unexpected original 0x01 probe output: {probe['original']}")
    if probe["mutant"] != "len=2 bytes=0003":
        errors.append(f"Unexpected mutant 0x01 probe output: {probe['mutant']}")

    versions = get_versions()
    (WORK / "test-inputs.txt").write_text("\n".join(evidence))
    (WORK / "tool-versions.txt").write_text(
        "\n".join(f"{k}: {v}" for k, v in versions.items()) + "\n"
    )

    report = (
        f"Total canonical cases: {len(cases)}\n"
        f"Included cases: {len(included)}, Excluded cases: {len(excluded)}\n"
        f"Executed cases (original): {orig_total}\n"
        f"Canonical metadata check: {canonical_status}\n"
        f"Learner stub unsolved: {'yes' if 'transmit_sequence' not in stub_src else 'no'}\n"
        f"Mutant: '{MUTANT_TARGET}' -> '{MUTANT_REPLACEMENT}'\n"
        f"Rejecting UUID: {REJECTING_UUID} ({REJECTING_TEST})\n"
        f"Smallest spec 1-byte probe {{0x01}}: original=({probe['original']}) vs mutant=({probe['mutant']})\n"
        f"Original make test exit code: {orig_test.returncode}\n"
        f"Mutant make test exit code: {mut_test.returncode}\n\n"
        f"ORIGINAL TEST OUTPUT:\n{orig_out}\n"
        f"MUTANT TEST OUTPUT:\n{mut_out}\n"
        f"ERRORS:\n" + ("\n".join(errors) if errors else "None") + "\n"
    )
    (WORK / "checker-results.txt").write_text(report)
    print(report)

    if errors:
        raise SystemExit(1)

    print("INTERGALACTIC TRANSMISSION MUTATION VALIDATION PASSED")


if __name__ == "__main__":
    main()
