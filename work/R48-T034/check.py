#!/usr/bin/env python3
"""Task R48-T034 verification script: before/after refactor parity on rational-numbers."""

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
EXERCISE = ROOT / "exercises/practice/rational-numbers"
WORK = Path(__file__).resolve().parent
CANONICAL = (
    Path.home()
    / ".cache/exercism/configlet/problem-specifications"
    / "exercises/rational-numbers/canonical-data.json"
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


def flatten_canonical(cases, prefix=()):
    flat = []
    for item in cases:
        if "cases" in item:
            flat.extend(flatten_canonical(item["cases"], prefix + (item["description"],)))
        else:
            full_desc = " -> ".join(prefix + (item["description"],))
            flat.append((full_desc, item))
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


def run_in_scratch(example_c_text, example_h_text, enabled_test_source, files_tuple):
    solution_c, solution_h, test_file, example_c, example_h = files_tuple
    with tempfile.TemporaryDirectory() as td:
        scratch = Path(td) / "rational-numbers"
        shutil.copytree(EXERCISE, scratch)
        (scratch / example_c).write_text(example_c_text)
        (scratch / example_h).write_text(example_h_text)
        shutil.copy2(scratch / example_c, scratch / solution_c)
        shutil.copy2(scratch / example_h, scratch / solution_h)
        (scratch / test_file).write_text(enabled_test_source)

        clean = run_command(["make", "clean"], scratch)
        test = run_command(["make", "test"], scratch)
    return clean, test


def probe_expreal(example_c_text, example_h_text, solution_h):
    """Compare exact float outputs of exp_real on the three canonical expreal cases."""
    driver = (
        '#include <stdio.h>\n'
        '#include "rational_numbers.h"\n'
        'int main(void) {\n'
        '   printf("%.9g %.9g %.9g\\n",\n'
        '          exp_real(8, (rational_t){ 4, 3 }),\n'
        '          exp_real(9, (rational_t){ -1, 2 }),\n'
        '          exp_real(2, (rational_t){ 0, 1 }));\n'
        '   return 0;\n'
        '}\n'
    )
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d / solution_h).write_text(example_h_text)
        (d / "impl.c").write_text(example_c_text)
        (d / "probe.c").write_text(driver)
        comp = run_command(
            ["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "impl.c", "probe.c", "-lm", "-o", "probe"],
            d,
        )
        if comp.returncode != 0:
            raise RuntimeError(f"expreal probe compile failed: {comp.stderr}")
        res = run_command(["./probe"], d)
        if res.returncode != 0:
            raise RuntimeError(f"expreal probe run failed: {res.stderr}")
        return res.stdout.strip()


def extract_test_statuses(plain_output):
    return re.findall(r":(test_\w+):(PASS|FAIL|IGNORE)", plain_output)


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
    stub_c = (EXERCISE / solution_c).read_text()
    stub_h = (EXERCISE / solution_h).read_text()
    if "reduce" in stub_c or "exp_real" in stub_c or "rational_t" in stub_h:
        errors.append("Learner stub appears to be modified/solved.")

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
    run_tests = re.findall(r"RUN_TEST\s*\(\s*\n?\s*(test_\w+)\s*\)", source_test)

    if len(run_tests) != len(cases):
        errors.append(
            f"Mismatch: {len(cases)} TOML cases vs {len(run_tests)} RUN_TEST entries."
        )

    enabled_source = source_test
    evidence = []
    for case, fn in zip(cases, run_tests):
        if fn not in functions:
            errors.append(f"Missing definition for RUN_TEST({fn}).")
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

    after_c = (EXERCISE / example_c).read_text()
    example_h_text = (EXERCISE / example_h).read_text()
    if "nth_root(float radicand, int16_t root_degree)" not in after_c:
        errors.append("Expected refactored nth_root signature in .meta/example.c.")

    # Load baseline example.c from git main if available for before/after parity check.
    before_res = run_command(
        ["git", "show", f"main:exercises/practice/rational-numbers/{example_c}"],
        ROOT,
    )
    before_c = before_res.stdout if before_res.returncode == 0 else None

    file_tuple = (solution_c, solution_h, test_file, example_c, example_h)
    after_clean, after_test = run_in_scratch(after_c, example_h_text, enabled_source, file_tuple)
    after_out = after_test.stdout + "\n" + after_test.stderr
    after_plain = re.sub(r"\x1b\[[0-9;]*m", "", after_out)

    after_summary = re.search(
        r"(\d+)\s+Tests?\s+(\d+)\s+Failures?\s+(\d+)\s+Ignored?",
        after_plain,
        re.IGNORECASE,
    )

    if after_clean.returncode != 0:
        errors.append("make clean failed.")
    if after_test.returncode != 0:
        errors.append(f"make test failed with exit code {after_test.returncode}.")

    executed_total = 0
    if after_summary is None:
        errors.append("Unity test summary was not found.")
    else:
        executed_total, failures, ignored = map(int, after_summary.groups())
        if executed_total == 0:
            errors.append("Zero-test run detected.")
        if executed_total != len(cases):
            errors.append(f"Expected {len(cases)} tests; got {executed_total}.")
        if failures != 0:
            errors.append(f"Unity reported {failures} failures.")
        if ignored != len(excluded):
            errors.append(f"Expected {len(excluded)} ignored tests; got {ignored}.")

    after_probe = probe_expreal(after_c, example_h_text, solution_h)
    parity_summary = "skipped (git main baseline unavailable)"
    if before_c is not None:
        before_clean, before_test = run_in_scratch(
            before_c, example_h_text, enabled_source, file_tuple
        )
        before_plain = re.sub(
            r"\x1b\[[0-9;]*m", "", before_test.stdout + "\n" + before_test.stderr
        )
        if before_clean.returncode != 0 or before_test.returncode != 0:
            errors.append("Baseline (before refactor) make test failed.")
        elif extract_test_statuses(before_plain) != extract_test_statuses(after_plain):
            errors.append("Before/after per-test Unity statuses do not match.")
        before_probe = probe_expreal(before_c, example_h_text, solution_h)
        if before_probe != after_probe:
            errors.append(
                f"Before/after exp_real probe mismatch: {before_probe} vs {after_probe}"
            )
        parity_summary = f"verified identical ({len(cases)} Unity statuses; exp_real={after_probe})"

    versions = get_versions()
    (WORK / "test-inputs.txt").write_text("\n".join(evidence))
    (WORK / "tool-versions.txt").write_text(
        "\n".join(f"{k}: {v}" for k, v in versions.items()) + "\n"
    )

    report = (
        f"Total canonical cases: {len(cases)}\n"
        f"Included: {len(included)}, Excluded: {len(excluded)}\n"
        f"Executed cases: {executed_total}\n"
        f"Canonical metadata check: {canonical_status}\n"
        f"Before/after behavioral parity: {parity_summary}\n"
        f"Learner stub unsolved: {'yes' if 'reduce' not in stub_c else 'no'}\n"
        f"make clean exit code: {after_clean.returncode}\n"
        f"make test exit code: {after_test.returncode}\n\n"
        f"TEST OUTPUT:\n{after_out}\n"
        f"ERRORS:\n" + ("\n".join(errors) if errors else "None") + "\n"
    )
    (WORK / "checker-results.txt").write_text(report)
    print(report)

    if errors:
        raise SystemExit(1)

    print("RATIONAL NUMBERS REFACTOR VALIDATION PASSED")


if __name__ == "__main__":
    main()
