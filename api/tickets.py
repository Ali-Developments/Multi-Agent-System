"""Tickets (available scenarios) and per-ticket setup: the learner's own private repository."""

from datetime import datetime, timedelta, timezone
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from api.auth import authenticated_user
from api.github_auth import github_app
from database.connection import transaction
from database.models import LearnerRepository, Project, Scenario, Session, Task
from services.github_app import GitHubApp, GitHubAppError, repository_name

router = APIRouter(prefix="/tickets", tags=["tickets"])
SETUP_STALE_AFTER = timedelta(minutes=2)


def _status(repo: LearnerRepository | None, task_status: str | None) -> str:
    if task_status and task_status.lower() in ("completed", "approved"):
        return "completed"
    if task_status:
        return "in_progress"
    if repo is None:
        return "not_started"
    return {"ready": "ready", "failed": "setup_failed"}.get(repo.status, "setting_up")


def _ticket(
    scenario: Scenario, project: Project, repo: LearnerRepository | None, task_status: str | None
) -> dict:
    ctx = scenario.public_context
    return {
        "id": scenario.id,
        # Jira-style issue key ("TINY-1"), fixed in the scenario file so it never shifts.
        "key": ctx.get("ticket_key"),
        "title": scenario.title,
        "project": {
            "id": project.id,
            "name": project.manifest.get("name", project.repository),
            "repository": project.repository,
        },
        "difficulty": ctx.get("difficulty"),
        "category": ctx.get("task_category"),
        "estimated_minutes": ctx.get("estimated_minutes"),
        "skills": ctx.get("expected_skills", []),
        "business_context": ctx.get("business_context"),
        "status": _status(repo, task_status),
    }


def _learner_task_status(db, user_id: UUID, scenario_id: UUID) -> str | None:
    return db.scalar(
        select(Task.status)
        .join(Session, Session.id == Task.session_id)
        .where(Session.user_id == user_id, Session.scenario_id == scenario_id)
        .order_by(Task.created_at.desc())
        .limit(1)
    )


def _available(db, ticket_id: UUID) -> tuple[Scenario, Project]:
    scenario = db.get(Scenario, ticket_id)
    if not scenario or scenario.status != "available":
        raise HTTPException(404, "Ticket not found")
    return scenario, db.get(Project, scenario.project_id)


def _repo_view(repo: LearnerRepository | None) -> dict | None:
    if repo is None:
        return None
    ready = repo.status == "ready" and repo.full_name
    return {
        "status": repo.status,
        "full_name": repo.full_name,
        "html_url": f"https://github.com/{repo.full_name}" if ready else None,
        "clone_url": f"https://github.com/{repo.full_name}.git" if ready else None,
        "codespaces_url": f"https://codespaces.new/{repo.full_name}?quickstart=1" if ready else None,
        "invitation_url": f"https://github.com/{repo.full_name}/invitations" if ready else None,
        "error": repo.error,
    }


@router.get("")
def list_tickets(user=Depends(authenticated_user)):
    with transaction() as db:
        repos = {
            r.scenario_id: r
            for r in db.scalars(select(LearnerRepository).where(LearnerRepository.user_id == user.id))
        }
        items = []
        for scenario in db.scalars(select(Scenario).where(Scenario.status == "available")):
            project = db.get(Project, scenario.project_id)
            items.append(
                (
                    scenario.public_context.get("difficulty_rank", 1),
                    scenario.title,
                    _ticket(
                        scenario,
                        project,
                        repos.get(scenario.id),
                        _learner_task_status(db, user.id, scenario.id),
                    ),
                )
            )
        return [item for _, _, item in sorted(items, key=lambda row: (row[0], row[1]))]


async def _setup_state(ticket_id: UUID, user, app: GitHubApp) -> dict:
    with transaction() as db:
        scenario, project = _available(db, ticket_id)
        repo = db.scalar(
            select(LearnerRepository).where(
                LearnerRepository.user_id == user.id, LearnerRepository.scenario_id == ticket_id
            )
        )
        ticket = _ticket(scenario, project, repo, _learner_task_status(db, user.id, ticket_id))
        template_ready = bool(scenario.template_repository)
        view = _repo_view(repo)
    if not template_ready:
        creation = "no_template"
    elif not app.repositories_configured:
        creation = "not_configured"
    else:
        creation = "available"
    collaborator = None
    if view and view["status"] == "ready" and user.github_login:
        collaborator = await app.collaborator_state(view["full_name"], user.github_login)
    return {
        "ticket": ticket,
        "github": {"linked": bool(user.github_id), "login": user.github_login if user.github_id else None},
        "repository_creation": creation,
        "repository": view,
        "collaborator": collaborator,
    }


@router.get("/{ticket_id}")
def get_ticket(ticket_id: UUID, user=Depends(authenticated_user)):
    with transaction() as db:
        scenario, project = _available(db, ticket_id)
        repo = db.scalar(
            select(LearnerRepository).where(
                LearnerRepository.user_id == user.id, LearnerRepository.scenario_id == ticket_id
            )
        )
        return _ticket(scenario, project, repo, _learner_task_status(db, user.id, ticket_id))


@router.get("/{ticket_id}/setup")
async def get_setup(ticket_id: UUID, user=Depends(authenticated_user), app: GitHubApp = Depends(github_app)):
    return await _setup_state(ticket_id, user, app)


@router.post("/{ticket_id}/setup")
async def start_setup(
    ticket_id: UUID, user=Depends(authenticated_user), app: GitHubApp = Depends(github_app)
):
    if not user.github_id:
        raise HTTPException(409, "Sign in with GitHub to set up this ticket.")
    with transaction() as db:
        scenario, project = _available(db, ticket_id)
        if not scenario.template_repository:
            raise HTTPException(409, "This ticket has no repository template yet.")
        template = scenario.template_repository
        suite = scenario.public_context.get("suite") or scenario.title
        title = scenario.title
    if not app.repositories_configured:
        raise HTTPException(503, "Repository creation is not set up on this server.")

    try:
        with transaction() as db:
            repo = db.scalar(
                select(LearnerRepository).where(
                    LearnerRepository.user_id == user.id, LearnerRepository.scenario_id == ticket_id
                )
            )
            ready = bool(repo and repo.status == "ready")
            if not ready:
                if (
                    repo
                    and repo.status == "creating"
                    and datetime.now(timezone.utc) - repo.updated_at < SETUP_STALE_AFTER
                ):
                    raise HTTPException(409, "Setup is already running. Check again in a moment.")
                if repo:
                    repo.status, repo.error = "creating", None
                    repo.updated_at = datetime.now(timezone.utc)
                else:
                    db.add(LearnerRepository(user_id=user.id, scenario_id=ticket_id, status="creating"))
    except IntegrityError:
        raise HTTPException(409, "Setup is already running. Check again in a moment.")

    if not ready:
        try:
            created = await app.create_from_template(
                template, repository_name(user.github_login, suite), f"DevSim AI ticket: {title}"
            )
            await app.invite_collaborator(created["full_name"], user.github_login)
        except GitHubAppError as exc:
            with transaction() as db:
                row = db.scalar(
                    select(LearnerRepository).where(
                        LearnerRepository.user_id == user.id, LearnerRepository.scenario_id == ticket_id
                    )
                )
                row.status, row.error = "failed", str(exc)[:200]
            raise HTTPException(502, str(exc))
        with transaction() as db:
            row = db.scalar(
                select(LearnerRepository).where(
                    LearnerRepository.user_id == user.id, LearnerRepository.scenario_id == ticket_id
                )
            )
            row.status, row.error = "ready", None
            row.full_name, row.github_repository_id = created["full_name"], created["id"]
    return await _setup_state(ticket_id, user, app)
