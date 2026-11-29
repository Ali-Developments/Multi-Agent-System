"""Controlled-project runner. Never executes downloaded code on the host."""
import asyncio
import io
import re
import shutil
import tarfile
import tempfile
import time
from pathlib import Path, PurePosixPath
from uuid import uuid4
import httpx
from defusedxml import ElementTree
from core.policies import execution_status
from services.github_service import GitHub, SHA


def extract_snapshot(data: bytes, destination: Path):
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        members = archive.getmembers()
        if len(members) > 20000 or sum(m.size for m in members) > 100_000_000:
            raise ValueError("Repository exceeds extraction limits")
        for member in members:
            path = PurePosixPath(member.name)
            if path.is_absolute() or ".." in path.parts or "\\" in member.name or ":" in member.name:
                raise ValueError("Unsafe archive path")
            if not (member.isfile() or member.isdir()):
                raise ValueError("Links and special files are forbidden")
            relative = Path(*path.parts[1:])
            target = destination / relative
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            elif relative.parts:
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.extractfile(member) as source, target.open("wb") as output:
                    shutil.copyfileobj(source, output)


def parse_report(path, exit_code):
    root = ElementTree.parse(path).getroot()
    cases = list(root.iter("testcase"))
    counts = {"tests": len(cases), "failures": sum(c.find("failure") is not None for c in cases),
              "errors": sum(c.find("error") is not None for c in cases),
              "skipped": sum(c.find("skipped") is not None for c in cases)}
    status = execution_status(exit_code, counts["tests"] - counts["skipped"], counts["failures"], counts["errors"])
    return status, counts


class Runner:
    def __init__(self, image, allowed_repositories, timeout=180):
        self.image = image
        self.allowed = set(filter(None, allowed_repositories.split(",")))
        self.timeout = timeout

    async def run(self, repository, sha, suite, evaluation_dir=None):
        started = time.monotonic()
        result = {"head_sha": sha, "image": self.image, "suite": suite,
                  "status": "infrastructure_error", "counts": {}, "exit_code": None}
        GitHub.validate_repository(repository)
        if repository not in self.allowed or not SHA.fullmatch(sha):
            raise PermissionError("Repository is not a controlled training repository")
        if not re.fullmatch(r"(?:[a-zA-Z0-9_./-]+@)?sha256:[a-f0-9]{64}", self.image):
            raise ValueError("QA_IMAGE must be a locally provisioned immutable image digest")
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", suite):
            raise ValueError("Invalid approved suite")
        docker = shutil.which("docker")
        if not docker:
            known = Path("C:/Program Files/Docker/Docker/resources/bin/docker.exe")
            docker = str(known) if known.exists() else None
        if not docker:
            return {**result, "error": "docker_not_installed"}
        name = "workplace-" + uuid4().hex
        output_dir = (Path(tempfile.gettempdir()) / "workplace-private-results" / name
                      if evaluation_dir else Path("artifacts") / name)
        output_dir.mkdir(parents=True)
        try:
            with tempfile.TemporaryDirectory(prefix="workplace-") as tmp:
                source = Path(tmp) / "source"
                source.mkdir()
                async with httpx.AsyncClient(timeout=60) as client:
                    async with client.stream("GET", f"https://codeload.github.com/{repository}/tar.gz/{sha}") as resp:
                        resp.raise_for_status()
                        data = bytearray()
                        async for chunk in resp.aiter_bytes():
                            data.extend(chunk)
                            if len(data) > 30_000_000:
                                raise ValueError("Snapshot download too large")
                extract_snapshot(bytes(data), source)
                cmd = [docker, "run", "--rm", "--pull=never", "--name", name,
                       "--network=none", "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
                       "--pids-limit=128", "--memory=512m", "--cpus=1", "--user=65534:65534",
                       "--tmpfs=/tmp:rw,noexec,nosuid,size=128m", "--log-driver=none",
                       "--mount", f"type=bind,src={source.resolve()},dst=/submission,readonly",
                       "--mount", f"type=bind,src={output_dir.resolve()},dst=/results",
                       ]
                if evaluation_dir:
                    approved = Path(evaluation_dir).resolve(strict=True)
                    cmd.extend(["--mount", f"type=bind,src={approved},dst=/evaluation,readonly"])
                cmd.extend([self.image, suite])
                with (output_dir / "runner.log").open("wb") as log:
                    process = await asyncio.create_subprocess_exec(*cmd, stdout=log, stderr=log)
                    try:
                        code = await asyncio.wait_for(process.wait(), self.timeout)
                    except (TimeoutError, asyncio.CancelledError):
                        process.kill()
                        await process.wait()
                        raise
                result["exit_code"] = code
                report = output_dir / "junit.xml"
                if report.exists() and report.stat().st_size < 5_000_000:
                    result["status"], result["counts"] = parse_report(report, code)
                else:
                    result["error"] = "missing_or_oversized_test_report"
        except (OSError, ValueError, httpx.HTTPError, TimeoutError):
            result["error"] = "runner_infrastructure_error"
        finally:
            cleanup = await asyncio.create_subprocess_exec(docker, "rm", "-f", name,
                                                           stdout=asyncio.subprocess.DEVNULL,
                                                           stderr=asyncio.subprocess.DEVNULL)
            await cleanup.wait()
        result["duration_seconds"] = round(time.monotonic() - started, 3)
        result["artifact_ref"] = str(output_dir)
        return result
