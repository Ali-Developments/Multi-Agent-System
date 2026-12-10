"""Read-only, bounded GitHub importer. Does not run repository code."""
import argparse
import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from core.config import settings
from services.github_service import GitHub


async def import_project(repository, persist=False):
    gh = GitHub(settings().github_token)
    meta = await gh.metadata(repository)
    license_id = (meta.get("license") or {}).get("spdx_id")
    if license_id in (None, "NOASSERTION", "NONE"):
        raise ValueError("Repository license requires manual review")
    commit = await gh.get(f"/repos/{repository}/commits/{meta['default_branch']}")
    sha = commit["sha"]
    tree = await gh.tree(repository, sha)
    paths = [f["path"] for f in tree if f["type"] == "blob"]
    languages = await gh.get(f"/repos/{repository}/languages")
    docs = [p for p in paths if p.lower() in ("readme.md", "readme.rst", "license", "license.txt", "license.md",
                                             "pyproject.toml", "requirements.txt", "setup.cfg", "tox.ini")]
    snapshots = {}
    for path in docs[:8]:
        snapshots[path] = await gh.file(repository, sha, path)
    manifest = {"project_id": str(uuid5(NAMESPACE_URL, meta["html_url"] + "/" + sha)),
                "name": meta["name"], "repository": meta["full_name"], "source_url": meta["html_url"],
                "base_commit_sha": sha, "license": license_id, "description": meta["description"],
                "languages": list(languages), "frameworks": [], "difficulty": "requires_review",
                "setup_commands": [], "test_commands": [], "documentation_paths": docs,
                "source_issue_urls": [], "test_paths": [p for p in paths if "test" in p.lower()][:100],
                "baseline_validation_status": "pending", "imported_at": datetime.now(UTC).isoformat(),
                "provenance": "GitHub REST API; pinned README, license and configuration inspected; no code executed"}
    directory = Path("data/manifests")
    directory.mkdir(parents=True, exist_ok=True)
    (directory / (repository.replace("/", "--") + ".json")).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    snapshot_dir = Path("artifacts/imports") / manifest["project_id"]
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    (snapshot_dir / "tree.json").write_text(json.dumps(tree, indent=2), encoding="utf-8")
    (snapshot_dir / "documents.json").write_text(json.dumps(snapshots, indent=2), encoding="utf-8")
    if persist:
        from scripts.seed_database import seed_projects
        seed_projects(overwrite=True)
    print(json.dumps({k: manifest[k] for k in ("repository", "base_commit_sha", "license", "baseline_validation_status")}))
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("repositories", nargs="+")
    parser.add_argument("--persist", action="store_true")
    args = parser.parse_args()
    for repository in args.repositories:
        asyncio.run(import_project(repository, args.persist))
