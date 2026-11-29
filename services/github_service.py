import base64
import re
from urllib.parse import quote
import httpx

REPOSITORY = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
SHA = re.compile(r"^[0-9a-f]{40}$")


class GitHub:
    def __init__(self, token=""):
        self.headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if token:
            self.headers["Authorization"] = f"Bearer {token}"

    async def get(self, path, *, params=None):
        async with httpx.AsyncClient(timeout=30, follow_redirects=False) as client:
            response = await client.get("https://api.github.com" + path, headers=self.headers, params=params)
            response.raise_for_status()
            return response.json()

    @staticmethod
    def validate_repository(repository):
        if not REPOSITORY.fullmatch(repository) or ".." in repository:
            raise ValueError("Expected owner/repository")

    async def metadata(self, repository):
        self.validate_repository(repository)
        return await self.get(f"/repos/{repository}")

    async def tree(self, repository, sha):
        self.validate_repository(repository)
        if not SHA.fullmatch(sha):
            raise ValueError("Exact commit required")
        result = await self.get(f"/repos/{repository}/git/trees/{sha}", params={"recursive": "1"})
        if result.get("truncated"):
            raise ValueError("Repository tree exceeds supported size")
        return result["tree"]

    async def file(self, repository, sha, path):
        self.validate_repository(repository)
        if not SHA.fullmatch(sha) or path.startswith(("/", "\\")) or ".." in path.split("/"):
            raise ValueError("Invalid pinned file reference")
        obj = await self.get(f"/repos/{repository}/contents/{quote(path, safe='/')}", params={"ref": sha})
        if not isinstance(obj, dict) or obj.get("type") != "file" or obj.get("size", 0) > 100000:
            raise ValueError("Only small regular source files can be read")
        return base64.b64decode(obj["content"]).decode("utf-8")

    async def pull_request(self, repository, number):
        self.validate_repository(repository)
        if number < 1:
            raise ValueError("Invalid PR number")
        return await self.get(f"/repos/{repository}/pulls/{number}")

    async def diff(self, repository, base_sha, head_sha):
        if not SHA.fullmatch(base_sha) or not SHA.fullmatch(head_sha):
            raise ValueError("Pinned diff required")
        self.validate_repository(repository)
        data = await self.get(f"/repos/{repository}/compare/{base_sha}...{head_sha}")
        files = data.get("files", [])
        if len(files) >= 300 or any("patch" not in f for f in files):
            raise ValueError("Incomplete diff: manual review required")
        return [{"path": f["filename"], "patch": f["patch"]} for f in files]
