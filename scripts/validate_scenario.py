"""Operator validation of private reference snapshots; never publish solutions."""
import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from uuid import UUID, uuid4
from sqlalchemy import select
from database.connection import transaction
from database.models import Scenario, Project, PrivateArtifact
from sandbox.runner import parse_report


def run_snapshot(docker, image, source, evaluation, suite):
    output = Path(tempfile.gettempdir()) / "workplace-private-results" / ("validation-" + uuid4().hex)
    output.mkdir(parents=True)
    name = "workplace-validation-" + uuid4().hex
    command = [docker, "run", "--rm", "--pull=never", "--name", name, "--network=none",
               "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges", "--pids-limit=128",
               "--memory=512m", "--cpus=1", "--user=65534:65534", "--tmpfs=/tmp:rw,noexec,nosuid,size=128m",
               "--mount", f"type=bind,src={source.resolve()},dst=/submission,readonly",
               "--mount", f"type=bind,src={evaluation.resolve()},dst=/evaluation,readonly",
               "--mount", f"type=bind,src={output.resolve()},dst=/results", image, suite]
    try:
        with (output / "runner.log").open("wb") as log:
            code = subprocess.run(command, stdout=log, stderr=log, timeout=180).returncode
        status, counts = parse_report(output / "junit.xml", code)
        return {"status": status, "counts": counts, "exit_code": code, "artifact_ref": str(output)}
    finally:
        subprocess.run([docker, "rm", "-f", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def validate(scenario_id, private_dir, reference_dir):
    root = Path.cwd().resolve()
    private = Path(private_dir).resolve(strict=True)
    reference = Path(reference_dir).resolve(strict=True)
    if private.is_relative_to(root) or reference.is_relative_to(root):
        raise ValueError("Private tests and reference solutions must live outside the learner repository")
    image_record = json.loads(Path("artifacts/qa-image.json").read_text())
    with transaction() as db:
        scenario = db.get(Scenario, UUID(scenario_id))
        project = db.get(Project, scenario.project_id)
    if project.base_sha != image_record["source_sha"]:
        raise ValueError("Test image snapshot mismatch")
    docker = shutil.which("docker") or "C:/Program Files/Docker/Docker/resources/bin/docker.exe"
    suite = scenario.public_context["suite"]
    baseline = run_snapshot(docker, image_record["image"], Path("artifacts/qa-build/snapshot"), private, suite)
    expected = run_snapshot(docker, image_record["image"], reference, private, suite)
    if baseline["status"] != "failed" or expected["status"] != "passed":
        raise ValueError(f"FAIL_TO_PASS validation failed: {baseline['status']} -> {expected['status']}")
    validation = {"suite": suite, "base_sha": project.base_sha, "image": image_record["image"],
                  "fail_to_pass": baseline, "reference_pass": expected, "public_regression_tests": 233}
    with transaction() as db:
        scenario = db.get(Scenario, UUID(scenario_id))
        scenario.status = "available"
        scenario.validation = validation
        existing = db.scalar(select(PrivateArtifact).where(PrivateArtifact.scenario_id == scenario.id,
                                                           PrivateArtifact.kind == "evaluation_suite"))
        digest = hashlib.sha256((private / "test_evaluation.py").read_bytes()).hexdigest()
        if existing:
            existing.storage_ref, existing.sha256 = str(private), digest
        else:
            db.add(PrivateArtifact(scenario_id=scenario.id, kind="evaluation_suite", storage_ref=str(private), sha256=digest))
    Path(f"artifacts/scenario-{scenario_id}.json").write_text(json.dumps(validation, indent=2))
    print(json.dumps({"scenario_id": scenario_id, **validation}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("scenario_id")
    parser.add_argument("private_tests")
    parser.add_argument("reference_snapshot")
    args = parser.parse_args()
    validate(args.scenario_id, args.private_tests, args.reference_snapshot)
