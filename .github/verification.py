"""Targeted component builds/tests; full unit and extended CI are explicit choices."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess

MODULES = ["services/yurlib-server", "services/yurlib-document-worker"]
WEB = "web/yurlib-web/"


def documentation(name):
    p = Path(name)
    return p.name in {"AGENTS.md", "CLAUDE.md"} or (p.suffix.lower() in {".md", ".rst", ".txt"} and
            (len(p.parts) == 1 or p.parts[0] == "docs" or name.startswith(".github/instructions/")))


def plan(root, paths, level):
    code = [p for p in paths if not documentation(p)]
    all_components = level != "targeted" and (bool(code) or not paths)
    modules = MODULES[:] if all_components else []
    for module in MODULES:
        if any(p.startswith(module + "/") for p in code) and module not in modules:
            modules.append(module)
    if any(p in {"pom.xml", "mvnw", "mvnw.cmd"} or p.startswith((".mvn/", "config/", "contracts/")) for p in code):
        modules = MODULES[:]
    tests = {m: [] for m in modules}
    classes = {Path(p).stem for p in code if p.endswith(".java")}
    for module in modules:
        for test in (root / module / "src/test").rglob("*.java"):
            text = test.read_text()
            if str(test.relative_to(root)) in paths or any(
                    re.search(r"\b" + re.escape(cls) + r"\b", text) or
                    test.stem in {cls + "Test", cls + "Tests"} for cls in classes):
                package = re.search(r"^\s*package\s+([\w.]+)\s*;", text, re.M)
                tests[module].append((package.group(1) + "." if package else "") + test.stem)
    frontend = all_components or any(p.startswith((WEB, "contracts/openapi/")) for p in code)
    web_tests = set()
    for name in code:
        if name.startswith(WEB + "src/"):
            p = Path(name)
            spec = p if p.name.endswith(".spec.ts") else p.with_name(p.stem + ".spec.ts")
            if (root / spec).is_file():
                web_tests.add(str(spec.relative_to(WEB + "src/")))
    return {"level": level, "paths": paths, "modules": modules, "tests": tests,
            "backend": bool(modules), "frontend": frontend, "web_tests": sorted(web_tests),
            "compose": all_components or any(p == "compose.yaml" or p.startswith("ops/") for p in code),
            "dependencies": any(Path(p).name in {"pom.xml", "package.json", "package-lock.json"} for p in code)}


def changed(root):
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    name = os.environ["GITHUB_EVENT_NAME"]
    level = event.get("inputs", {}).get("verification", "targeted") if name == "workflow_dispatch" else "targeted"
    if level not in {"targeted", "full-unit", "extended"}:
        raise ValueError("Unknown verification level")
    if name == "pull_request":
        base = event["pull_request"]["base"]["sha"]
    elif name == "push":
        base = event["before"]
    else:
        branch = event.get("inputs", {}).get("base", "main")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", branch):
            raise ValueError("Invalid comparison branch")
        base = "refs/remotes/origin/" + branch
    if name in {"push", "pull_request"} and (not re.fullmatch(r"[a-f0-9]{40}", base) or base == "0" * 40):
        raise ValueError("No comparison commit; select a valid base in a manual targeted run")
    base = subprocess.check_output(["git", "rev-parse", "--verify", base + "^{commit}"], cwd=root, text=True).strip()
    if name != "push":
        base = subprocess.check_output(["git", "merge-base", base, "HEAD"], cwd=root, text=True).strip()
    names = subprocess.check_output(["git", "diff", "--name-only", "-z", "--no-renames", base, "HEAD", "--"], cwd=root)
    result = plan(root, [os.fsdecode(n) for n in names.split(b"\0") if n], level)
    result["base"] = base
    result["head"] = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    return result


def commands(selection, component):
    level = selection["level"]
    if component == "backend":
        if level != "targeted":
            return [["./mvnw", "-B", "verify" if level == "extended" else "package"]]
        result = [["./mvnw", "-B", "-pl", ",".join(selection["modules"]), "-am", "-DskipTests", "package", "install:install"]]
        for module, tests in selection["tests"].items():
            if tests:
                result.append(["./mvnw", "-B", "-pl", module, "-Dtest=" + ",".join(sorted(tests)), "test"])
        return result
    if component == "frontend":
        result = [["npm", "--prefix", WEB.rstrip("/"), "ci"]]
        if level != "targeted" or selection["web_tests"]:
            cmd = ["npm", "--prefix", WEB.rstrip("/"), "test", "--", "--watch=false"]
            if level == "targeted":
                for test in selection["web_tests"]:
                    cmd.append("--include=" + test)
            result.append(cmd)
        result.append(["npm", "--prefix", WEB.rstrip("/"), "run", "build"])
        return result
    return [["docker", "compose", "config"], ["python3", "-m", "unittest", "discover", "-s", "ops/tests", "-p", "test_*.py", "-v"]]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["plan", "backend", "frontend", "compose"])
    p.add_argument("--selection", default="verification.json")
    a = p.parse_args()
    if a.action == "plan":
        selection = changed(Path.cwd())
        subprocess.run(["git", "diff", "--check", selection["base"], "HEAD"], check=True)
        Path(a.selection).write_text(json.dumps(selection, indent=2) + "\n")
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            for key in ["backend", "frontend", "compose", "dependencies"]:
                out.write(f"{key}={str(selection[key]).lower()}\n")
            out.write("level=" + selection["level"] + "\n")
            out.write("selection=" + json.dumps(selection, separators=(",", ":")) + "\n")
        print(json.dumps(selection, indent=2))
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as out:
            out.write("Verification plan (only this scope is certified):\n```json\n" + json.dumps(selection, indent=2) + "\n```\n")
    else:
        selection = json.loads(Path(a.selection).read_text())
        for cmd in commands(selection, a.action):
            print("RUN " + " ".join(cmd), flush=True)
            subprocess.run(cmd, check=True)
        if selection["level"] == "targeted":
            print("Only inferred related tests ran. Missing associations require worker evidence; full suites were not run.")


if __name__ == "__main__":
    main()
