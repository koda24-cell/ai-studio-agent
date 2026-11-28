"""Run a bounded public-fixture production session and persist verified evidence."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

PLAN = ("photocraft", "vectorcraft", "inventory")


def load(path):
    return json.loads(path.read_text())


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    temp.replace(path)


def edit(engine, studio, work, runtime, timeout):
    work.mkdir(parents=True)
    (work / "inputs").mkdir()
    spec = load(studio / "jobs/artcraft" / f"{engine}.json")
    spec.get("quality_goal", {}).pop("vision_review", None)
    write(work / "job.json", spec)
    subprocess.run(["docker", "pull", runtime], check=True, timeout=timeout)
    subprocess.run([
        "docker", "run", "--rm", "--init", "--network", "none", "--read-only", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges", "--user", f"{os.getuid()}:{os.getgid()}",
        "--tmpfs", "/tmp:rw,nosuid,nodev,size=64m", "-e", "HOME=/tmp",
        "-v", f"{studio}:/work:ro", "-v", f"{work}:/job",
        runtime, "sh", "-ec",
        'binary=$(find "/opt/artcraft/$1" -type f -path "*/bin/$1-cli" -print); '
        'test -x "$binary"; exec python -m studio.artcraft run "$binary" /job/job.json /job/inputs /job/output',
        "sh", engine,
    ], check=True, timeout=timeout)
    report = load(work / "output/verification.json")
    if report["native_roundtrip"] is not True or report["engine"] != engine:
        raise ValueError("Production report failed verification")
    files = report["outputs"]
    for name, info in files.items():
        if Path(name).name != name or digest(work / "output" / name) != info["sha256"]:
            raise ValueError("Output failed SHA256 verification")
    return {"engine": engine, "files": files, "runtime": runtime}


def advance(state, goal, control, stage_budget, actions_url):
    """Compute the next queue operation without executing user- or model-supplied commands."""
    if not control["enabled"] or state.get("stopped"):
        return "stopped"
    if state["goal"] != goal:
        raise ValueError("The session goal changed")
    if len(state["completed"]) == len(PLAN):
        return "finished"
    if len(state["completed"]) != stage_budget:
        raise ValueError("Resume cursor does not match the saved state")
    state["current"] = PLAN[stage_budget]
    state["actions_url"] = actions_url
    return state["current"]


def run(session_path, studio, work, cursor):
    goal = load(Path("jobs/smoke.json"))
    if goal["profile"] != "public-fixture":
        raise ValueError("The public queue accepts only the included test profile")
    cfg = load(Path("config/control.json"))
    state = load(session_path) if session_path.exists() else {"goal": goal, "completed": [], "failures": {}}
    action = advance(state, goal, cfg, cursor, os.environ.get("RUN_URL"))
    if action in {"stopped", "finished"}:
        return
    if action == "inventory":
        files = {f"{row['engine']}/{name}": info["sha256"]
                 for row in state["completed"] for name, info in row["files"].items()}
        groups = {}
        for name, sha in files.items():
            groups.setdefault(sha, []).append(name)
        result = {"engine": "inventory", "files": files,
                  "duplicate_content": [items for items in groups.values() if len(items) > 1]}
        write(work / "inventory.json", result)
    else:
        runtime = load(Path("config/adapters.json"))["runtimes"][action]
        result = edit(action, studio, work / action, runtime, timeout=180)
    result.update(source_run=state["actions_url"], completed_at=int(time.time()))
    state["completed"].append(result)
    state["current"] = None
    write(session_path, state)
    print(f"Completed {action}; checkpoint {len(state['completed'])}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state", type=Path)
    parser.add_argument("studio", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("cursor", type=int, choices=range(len(PLAN)))
    args = parser.parse_args()
    run(args.state, args.studio.resolve(), args.work.resolve(), args.cursor)
