"""Common track-agnostic functions used by the test generator."""
import argparse
import collections.abc
import json
import os
import pathlib
import re
import subprocess
import sys
import tomllib

import jinja2


def problem_spec_dir() -> pathlib.Path:
    """Detect and return the problem specs."""
    cache_dir = os.getenv("XDG_CACHE_HOME", os.getenv("HOME") + "/.cache")
    specs = pathlib.Path(cache_dir) / "exercism/configlet/problem-specifications"
    if specs.exists():
        return specs
    raise LookupError("Could not find problem specs")


def flatten_cases(cases: list[dict], included: list[str]) -> list[tuple[list[str], dict]]:
    """Recursive flatten test cases, returning individual cases with parent descriptions."""
    for case_or_group in cases:
        if "cases" in case_or_group:
            for groups, child_case in flatten_cases(case_or_group["cases"], included):
                yield ([case_or_group["description"]] + groups, child_case)
        else:
            if case_or_group["uuid"] in included:
                yield ([], case_or_group)


def get_test_uuids(exercise: pathlib.Path) -> list[str]:
    """Return UUIDs of included test cases from tests.toml."""
    with open(exercise / ".meta" / "tests.toml", "rb") as f:
        tests = tomllib.load(f)

    reimplemented = {
        test["reimplements"]
        for test in tests.values()
        if test.get("include", True) and "reimplements" in test
    }

    return [
        uuid for uuid, details in tests.items()
        if details.get("include", True) and uuid not in reimplemented
    ]


def update_test_case(case: dict, groups: list[str]) -> None:
    """Update test case data in place for use by the templates."""
    case["descriptions"] = groups + [case["description"]]
    case["expect_error"] = isinstance(case["expected"], dict) and "error" in case["expected"]
    if case["expect_error"]:
        case["expect_error_msg"] = case["expected"]["error"]

    if len(case.get("input", {}).values()) == 1:
        case["given"] = next(iter(case["input"].values()))


def get_cases(
    specs: pathlib.Path,
    exercise: pathlib.Path,
    update_func: collections.abc.Callable[[dict], None],
) -> list[dict]:
    """Return flattened, filtered cases with additional metadata attached."""
    canonical_path = specs / "exercises" / exercise.name / "canonical-data.json"
    with open(canonical_path, "r", encoding="utf-8") as f:
        canonical = json.load(f)

    cases = []
    for groups, case in flatten_cases(canonical["cases"], get_test_uuids(exercise)):
        update_func(case, groups)
        cases.append(case)
    return cases


def get_grouped_cases(
    specs: pathlib.Path,
    exercise: pathlib.Path,
    update_func: collections.abc.Callable[[dict], None],
) -> list[dict]:
    """Return filtered cases, in the original nested hierarchy, with additional metadata attached."""
    canonical_path = specs / "exercises" / exercise.name / "canonical-data.json"
    with open(canonical_path, "r", encoding="utf-8") as f:
        canonical = json.load(f)

    cases = canonical["cases"]
    for groups, case in flatten_cases(cases, get_test_uuids(exercise)):
        update_func(case, groups)
    return cases


def tojson(data, separators=(',', ':'), indent=None) -> str:
    """Filter `tojson` that JSON encodes a string with flexible settings."""
    return json.dumps(data, separators=separators, indent=indent)


def camel_to_kebab(name: str) -> str:
    """Filter `camel_to_kebab` that converts a camel case string to snake case."""
    return re.sub(r"([a-z])([A-Z])", (lambda m: f"{m.group(1)}-{m.group(2).lower()}"), name)


def camel_to_screaming(name: str) -> str:
    """Filter `camel_to_screaming` that converts a camel case string to screaming case."""
    return name[0].upper() + name[1:]


def camel_to_snake(name: str) -> str:
    """Filter `camel_to_snake` that converts a camel case string to snake case."""
    return re.sub(r"([a-z])([A-Z])", (lambda m: f"{m.group(1)}_{m.group(2).lower()}"), name)


def jinja_env(exercise: pathlib.Path) -> jinja2.Environment:
    """Return a configured Jinja env with filters added."""
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(["bin", exercise / ".meta"]))
    env.filters["tojson"] = tojson
    env.filters["camel_to_kebab"] = camel_to_kebab
    env.filters["camel_to_screaming"] = camel_to_screaming
    env.filters["camel_to_snake"] = camel_to_snake
    return env


def argparser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--pull",
        action="store_true",
        help="Run `git pull` on the problem specs repo",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check if the generated tests are up-to-date",
    )
    parser.add_argument(
        "--problem-specifications",
        required=False,
        type=pathlib.Path,
        help="Path to the problem specifications. Defaults to the configlet's location.",
    )
    parser.add_argument(
        "exercises",
        nargs="*",
        help="exercises to generate tests; if none supplied, generate all"
    )
    return parser


def get_exercises(default: list[str], template_pattern: str | None = None) -> list[pathlib.Path]:
    """Return the exercises which have a template."""
    exercises = default
    if not template_pattern:
        template_pattern = "*/.meta/template.j2"
    # Generate all exercises with templates if none are specified as args.
    if not exercises:
        exercises = sorted(
            {
                i.parent.parent
                for i in pathlib.Path("exercises/practice").glob(template_pattern)
            }
        )
    else:
        # Turn strings to paths and make them relative to the practice exercises.
        out = []
        practice = pathlib.Path("exercises/practice")
        for exercise in exercises:
            path = pathlib.Path(exercise)
            if not path.is_relative_to(practice):
                path = practice / path
            out.append(path)
        exercises = out

    return exercises


def generator_loop(
    generate_func: collections.abc.Callable[[pathlib.Path, pathlib.Path, bool], bool],
    template_pattern: str | None = None,
) -> None:
    """Main generator loop; call generate for each exercise."""
    args = argparser().parse_args()
    specs = args.problem_specifications or problem_spec_dir()
    if args.pull:
        subprocess.check_call(["git", "pull"], cwd=specs)

    new_content = False
    for exercise in get_exercises(args.exercises, template_pattern):
        exercise_path = pathlib.Path(exercise)
        if not exercise_path.exists():
            raise ValueError(f"Exercise {exercise_path} does not exist")
        is_new = generate_func(specs, exercise_path, args.check)
        if args.check and is_new:
            print(f"Generated tests for {exercise_path.name!r} are not up to date.")
        new_content = new_content or is_new

    if args.check and new_content:
        sys.exit(1)


