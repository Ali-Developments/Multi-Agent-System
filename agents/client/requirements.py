"""Deterministic view of the authorized business context.

The persisted ``Requirement`` rows store ``content = {"requirements": [...],
"acceptance_criteria": [...]}`` per session version. Individual items have no IDs, so
this module assigns *positional labels* (``R1``, ``AC1``) for the latest approved version
only. Labels are a presentation aid for the LLM and the developer; the only identifiers
ever emitted in ``ClientOutput.requirement_ids`` are real ``Requirement`` row UUIDs that
came from ``services.context()``.
"""

from dataclasses import dataclass, field

# Business-facing scenario fields. Mentoring / evaluation metadata (skills, rubric, suite
# name, test references) is deliberately not shown to the client persona.
BUSINESS_FIELDS = (
    "task_title",
    "business_context",
    "task_category",
    "client_requirements",
    "acceptance_criteria",
    "estimated_minutes",
)


@dataclass(frozen=True)
class CatalogItem:
    ref: str
    kind: str  # "requirement" | "acceptance_criterion"
    text: str
    requirement_id: str
    version: int


@dataclass
class RequirementCatalog:
    items: dict[str, CatalogItem] = field(default_factory=dict)
    latest_id: str | None = None
    latest_version: int | None = None
    superseded_ids: list[str] = field(default_factory=list)

    @property
    def refs(self) -> list[str]:
        return list(self.items)

    @property
    def requirement_refs(self) -> list[str]:
        return [r for r, i in self.items.items() if i.kind == "requirement"]

    def resolve(self, refs) -> list[CatalogItem]:
        seen, out = set(), []
        for ref in refs or []:
            key = str(ref).strip().upper()
            if key in self.items and key not in seen:
                seen.add(key)
                out.append(self.items[key])
        return out

    def requirement_ids_for(self, refs) -> list[str]:
        ids = []
        for item in self.resolve(refs):
            if item.requirement_id not in ids:
                ids.append(item.requirement_id)
        return ids

    def for_prompt(self) -> list[dict]:
        return [
            {"ref": i.ref, "type": i.kind, "text": i.text, "requirement_version": i.version}
            for i in self.items.values()
        ]


def _as_list(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return [str(v) for v in value if str(v).strip()]


def build_catalog(context: dict) -> RequirementCatalog:
    rows = sorted(context.get("requirements") or [], key=lambda r: r.get("version", 0))
    catalog = RequirementCatalog()
    if not rows:
        return catalog
    latest = rows[-1]
    catalog.latest_id = str(latest["id"])
    catalog.latest_version = latest.get("version")
    catalog.superseded_ids = [str(r["id"]) for r in rows[:-1]]
    content = latest.get("content") or {}
    for n, text in enumerate(_as_list(content.get("requirements")), start=1):
        catalog.items[f"R{n}"] = CatalogItem(
            f"R{n}", "requirement", text, catalog.latest_id, latest["version"]
        )
    for n, text in enumerate(_as_list(content.get("acceptance_criteria")), start=1):
        catalog.items[f"AC{n}"] = CatalogItem(
            f"AC{n}", "acceptance_criterion", text, catalog.latest_id, latest["version"]
        )
    return catalog


def business_view(context: dict) -> dict:
    scenario = context.get("scenario") or {}
    company = context.get("company") or {}
    tasks = context.get("tasks") or []
    return {
        "company": {"name": company.get("name")} if company else None,
        "project_repository": (context.get("project") or {}).get("repository"),
        "scenario": {k: scenario[k] for k in BUSINESS_FIELDS if k in scenario},
        "current_tasks": [{"title": t.get("title"), "status": t.get("status")} for t in tasks],
    }
