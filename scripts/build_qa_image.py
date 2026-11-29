"""Download pinned public tests, then build a dedicated controlled TinyDB image."""
import asyncio
import json
import shutil
import subprocess
from pathlib import Path
import httpx
from sandbox.runner import extract_snapshot


async def main():
    manifest = json.loads(Path("data/manifests/msiemens--tinydb.json").read_text())
    root = Path("artifacts/qa-build")
    source = root / "snapshot"
    source.mkdir(parents=True, exist_ok=True)
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.get(f"https://codeload.github.com/msiemens/tinydb/tar.gz/{manifest['base_commit_sha']}")
        response.raise_for_status()
    extract_snapshot(response.content, source)
    shutil.copytree(source / "tests", root / "tests", dirs_exist_ok=True)
    shutil.copyfile("sandbox/Dockerfile", root / "Dockerfile")
    shutil.copyfile("sandbox/run_suite.py", root / "run_suite.py")
    docker = shutil.which("docker") or "C:/Program Files/Docker/Docker/resources/bin/docker.exe"
    subprocess.run([docker, "build", "--tag", "workplace-tinydb-qa:baseline-v1", str(root)], check=True)
    digest = subprocess.check_output([docker, "image", "inspect", "workplace-tinydb-qa:baseline-v1",
                                      "--format", "{{.Id}}"], text=True).strip()
    Path("artifacts/qa-image.json").write_text(json.dumps({"image": digest,
        "source_sha": manifest["base_commit_sha"], "suite": "tinydb-baseline-v1"}, indent=2))
    print("QA_IMAGE=" + digest)


if __name__ == "__main__":
    asyncio.run(main())
