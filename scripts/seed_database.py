import argparse
import json
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

from database.connection import transaction
from database.models import Company, Project, Scenario

DEFAULT_COMPANY_ID = uuid5(NAMESPACE_URL, "https://ai-summit-2026.local/companies/nile-software-systems")
DEFAULT_COMPANY_NAME = "Nile Software Systems (Virtual Workplace)"
DEFAULT_COMPANY_POLICIES = {
    "engineering_standards": [
        "Follow existing module and function conventions in the target repository.",
        "Preserve backward compatibility and avoid mutating unrelated fields.",
        "Include clear unit tests and edge-case analysis with every task submission.",
    ],
    "submission_policy": "Submit solutions directly via Text or PDF for automated QA and Senior Engineer review.",
    "review_gate": "Both QA and Senior Engineer approval are required on the latest submission attempt and current requirement version.",
}


def resolve_initial_scenario_status(data: dict, project: Project, validation_data: dict) -> str:
    """Determine initial scenario status from tracked manifests/specs without requiring local artifacts."""
    if validation_data:
        return "available"
    explicit_status = data.get("status")
    if isinstance(explicit_status, str) and explicit_status in ("draft", "available"):
        return explicit_status
    if (project.manifest or {}).get("baseline_validation_status") == "passed":
        return "available"
    return "draft"


def seed_company(*, overwrite: bool = False):
    with transaction() as db:
        company = db.get(Company, DEFAULT_COMPANY_ID)
        if company is None:
            company = Company(
                id=DEFAULT_COMPANY_ID,
                name=DEFAULT_COMPANY_NAME,
                policies=DEFAULT_COMPANY_POLICIES,
            )
            db.add(company)
        elif overwrite:
            company.name = DEFAULT_COMPANY_NAME
            company.policies = DEFAULT_COMPANY_POLICIES
        return company.id


def seed_projects(
    company_id: UUID | None = DEFAULT_COMPANY_ID,
    manifests_dir: Path | str = Path("data/manifests"),
    *,
    overwrite: bool = False,
):
    with transaction() as db:
        for path in sorted(Path(manifests_dir).glob("*.json")):
            manifest = json.loads(path.read_text(encoding="utf-8"))
            project_id = UUID(manifest["project_id"])
            existing = db.get(Project, project_id)
            if existing is None:
                db.add(
                    Project(
                        id=project_id,
                        company_id=company_id,
                        repository=manifest["repository"],
                        base_sha=manifest["base_commit_sha"],
                        manifest=manifest,
                    )
                )
            else:
                if overwrite:
                    existing.manifest = manifest
                if company_id and (overwrite or existing.company_id is None):
                    existing.company_id = company_id


def seed_scenarios(
    scenarios_dir: Path | str = Path("data/scenarios"),
    artifacts_dir: Path | str = Path("artifacts"),
    *,
    overwrite: bool = False,
):
    with transaction() as db:
        for path in sorted(Path(scenarios_dir).glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            scenario_id = UUID(data["scenario_id"])
            project = db.get(Project, UUID(data["project_id"]))
            if not project or project.base_sha != data["base_commit_sha"]:
                raise ValueError("Scenario snapshot does not match imported project")
            validation_artifact = Path(artifacts_dir) / f"scenario-{scenario_id}.json"
            validation_data = (
                json.loads(validation_artifact.read_text(encoding="utf-8"))
                if validation_artifact.exists()
                else {}
            )
            initial_status = resolve_initial_scenario_status(data, project, validation_data)
            existing = db.get(Scenario, scenario_id)
            if existing:
                if overwrite:
                    existing.title = data["task_title"]
                    existing.version = data["scenario_version"]
                    existing.status = initial_status
                    existing.public_context = data
                    if "template_repository" in data:
                        existing.template_repository = data.get("template_repository")
                    if validation_data:
                        existing.validation = validation_data
                else:
                    if existing.template_repository is None and data.get("template_repository"):
                        existing.template_repository = data.get("template_repository")
                    if validation_data and not existing.validation:
                        existing.validation = validation_data
                continue
            db.add(
                Scenario(
                    id=scenario_id,
                    project_id=project.id,
                    title=data["task_title"],
                    version=data["scenario_version"],
                    status=initial_status,
                    public_context=data,
                    template_repository=data.get("template_repository"),
                    validation=validation_data,
                )
            )


def seed_all(*, overwrite: bool = False):
    cid = seed_company(overwrite=overwrite)
    seed_projects(cid, overwrite=overwrite)
    seed_scenarios(overwrite=overwrite)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed company, project manifests, and scenarios.")
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing seeded rows with canonical JSON values.",
    )
    args = parser.parse_args()
    seed_all(overwrite=args.overwrite)
    print("Seeded company, imported project manifests, and scenarios into PostgreSQL")
