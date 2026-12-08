import json
from pathlib import Path
from uuid import UUID, uuid5, NAMESPACE_URL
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


def seed_company():
    with transaction() as db:
        company = db.get(Company, DEFAULT_COMPANY_ID)
        if company is None:
            company = Company(
                id=DEFAULT_COMPANY_ID,
                name=DEFAULT_COMPANY_NAME,
                policies=DEFAULT_COMPANY_POLICIES,
            )
            db.add(company)
        else:
            company.name = DEFAULT_COMPANY_NAME
            company.policies = DEFAULT_COMPANY_POLICIES
        return company.id


def seed_projects(company_id: UUID | None = DEFAULT_COMPANY_ID):
    with transaction() as db:
        for path in Path("data/manifests").glob("*.json"):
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
                existing.manifest = manifest
                if company_id and existing.company_id is None:
                    existing.company_id = company_id


def seed_scenarios():
    with transaction() as db:
        for path in Path("data/scenarios").glob("*.json"):
            data = json.loads(path.read_text(encoding="utf-8"))
            scenario_id = UUID(data["scenario_id"])
            project = db.get(Project, UUID(data["project_id"]))
            if not project or project.base_sha != data["base_commit_sha"]:
                raise ValueError("Scenario snapshot does not match imported project")
            validation_artifact = Path(f"artifacts/scenario-{scenario_id}.json")
            validation_data = (
                json.loads(validation_artifact.read_text(encoding="utf-8"))
                if validation_artifact.exists()
                else {}
            )
            # Text and PDF submissions are reviewed without a private test suite, so every curated
            # scenario can be offered. The legacy PR path still checks for the suite itself.
            existing = db.get(Scenario, scenario_id)
            if existing:
                existing.public_context = data
                existing.template_repository = data.get("template_repository")
                if validation_data and not existing.validation:
                    existing.validation = validation_data
                if existing.status == "draft":
                    existing.status = "available"
                continue
            db.add(
                Scenario(
                    id=scenario_id,
                    project_id=project.id,
                    title=data["task_title"],
                    version=data["scenario_version"],
                    status="available",
                    public_context=data,
                    template_repository=data.get("template_repository"),
                    validation=validation_data,
                )
            )


if __name__ == "__main__":
    cid = seed_company()
    seed_projects(cid)
    seed_scenarios()
    print("Seeded company, imported project manifests, and scenarios into PostgreSQL")
