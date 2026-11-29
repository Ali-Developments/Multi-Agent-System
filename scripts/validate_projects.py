"""Execute a pinned baseline using an operator-provisioned controlled QA image."""
import argparse
import asyncio
import json
from pathlib import Path
from core.config import settings
from sandbox.runner import Runner


async def main(manifest_path, suite):
    path = Path(manifest_path)
    manifest = json.loads(path.read_text(encoding="utf-8"))
    cfg = settings()
    result = await Runner(cfg.qa_image, cfg.qa_allowed_repositories).run(
        manifest["repository"], manifest["base_commit_sha"], suite)
    manifest["baseline_validation_status"] = result["status"]
    manifest["baseline_result"] = result
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest")
    parser.add_argument("suite")
    args = parser.parse_args()
    asyncio.run(main(args.manifest, args.suite))
