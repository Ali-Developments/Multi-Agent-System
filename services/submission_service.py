"""Direct text and PDF submission service with PyMuPDF extraction and legacy PR adapter."""
import hashlib
import re
from pathlib import Path
from uuid import UUID, uuid4
import fitz
from sqlalchemy import select, func
from database.connection import transaction
from database.models import Task, Requirement, Submission, Event, Project, now
from services.agent_services import owned_session
from services.github_service import GitHub
from core.config import settings

SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def ensure_submission_storage_dir(storage_dir: str | Path | None = None) -> Path:
    """Resolve and create the configured submission storage root safely."""
    raw = settings().submission_storage_dir if storage_dir is None else str(storage_dir)
    cleaned = raw.strip()
    if not cleaned:
        raise ValueError("SUBMISSION_STORAGE_DIR must not be empty")
    root = Path(cleaned).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def _sanitize_filename(filename: str | None) -> str:
    if not filename:
        return "submission.pdf"
    base = Path(filename).name
    cleaned = SAFE_FILENAME_RE.sub("_", base).strip("._")
    if not cleaned.lower().endswith(".pdf"):
        cleaned = (cleaned or "submission") + ".pdf"
    return cleaned[:120]


def extract_pdf_content(pdf_bytes: bytes) -> tuple[str, str, dict]:
    """Validate and extract text and page-level metadata from a PDF using PyMuPDF."""
    if not pdf_bytes or not pdf_bytes.lstrip().startswith(b"%PDF-"):
        raise ValueError("Invalid PDF header: file is not a valid PDF document")
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    except Exception as exc:
        raise ValueError("Corrupted or unreadable PDF document") from exc

    try:
        if doc.needs_pass or doc.is_encrypted:
            raise ValueError("Encrypted or password-protected PDF documents are not supported")
        page_count = doc.page_count
        if page_count <= 0:
            raise ValueError("PDF document has no pages")
        if page_count > 100:
            raise ValueError("PDF document exceeds maximum page limit (100 pages)")

        pages_meta = []
        extracted_pages = []
        total_chars = 0
        total_images = 0

        for idx in range(page_count):
            page = doc.load_page(idx)
            page_num = idx + 1
            raw_text = page.get_text("text") or ""
            normalized_page_text = raw_text.replace("\x00", "").strip()
            char_count = len(normalized_page_text)
            word_count = len(normalized_page_text.split())
            image_list = page.get_images(full=True)
            image_count = len(image_list)
            total_chars += char_count
            total_images += image_count
            page_status = (
                "extracted"
                if char_count >= 20
                else ("image_only_unverified" if image_count > 0 and char_count == 0 else "low_text")
            )
            pages_meta.append(
                {
                    "page_number": page_num,
                    "char_count": char_count,
                    "word_count": word_count,
                    "image_count": image_count,
                    "has_extractable_text": char_count > 0,
                    "status": page_status,
                }
            )
            if normalized_page_text:
                extracted_pages.append(f"--- [Page {page_num}] ---\n{normalized_page_text}")
            elif image_count > 0:
                extracted_pages.append(
                    f"--- [Page {page_num}] ---\n[UNVERIFIED_IMAGE_CONTENT: Page {page_num} contains {image_count} image(s) and no extractable text]"
                )
            else:
                extracted_pages.append(f"--- [Page {page_num}] ---\n[EMPTY_PAGE]")

        full_text = "\n\n".join(extracted_pages)
        unverified_diagrams = sum(1 for p in pages_meta if p["image_count"] > 0)

        if total_chars < 20:
            extraction_status = "insufficient_extraction"
        elif any(p["status"] == "image_only_unverified" for p in pages_meta):
            extraction_status = "partial_extraction"
        else:
            extraction_status = "extracted"

        metadata = {
            "page_count": page_count,
            "total_characters": total_chars,
            "total_images": total_images,
            "has_unverified_visuals": unverified_diagrams > 0,
            "pages": pages_meta,
            "parser": "PyMuPDF",
        }
        return full_text, extraction_status, metadata
    finally:
        doc.close()


def _resolve_owned_task_context(db, user, task_id: UUID):
    task = db.scalar(select(Task).where(Task.id == task_id).with_for_update())
    if not task:
        raise PermissionError("Task not found")
    session = owned_session(db, task.session_id, user.id)
    if (task.status or "").lower() == "completed":
        raise ValueError("This task is already completed")
    req = db.get(Requirement, task.requirement_id)
    if not req:
        raise ValueError("Task requirement not found")
    project = db.get(Project, session.project_id)
    max_attempt = db.scalar(select(func.max(Submission.attempt_number)).where(Submission.task_id == task.id)) or 0
    return task, session, req, project, max_attempt + 1


def _enqueue_submission_event(db, session, task, sub: Submission):
    task.latest_submission_id = sub.id
    task.status = "submitted" if sub.attempt_number == 1 else "resubmitted"
    db.add(
        Event(
            event_key=f"submission:{sub.id}",
            session_id=session.id,
            kind="submission",
            correlation_id=uuid4(),
            payload={
                "event_type": "TASK_SUBMITTED",
                "submission_id": str(sub.id),
                "task_id": str(task.id),
                "session_id": str(session.id),
                "attempt_number": sub.attempt_number,
                "requirements_version": sub.requirements_version,
                "submission_type": sub.submission_type,
            },
        )
    )


def create_text_submission(user, task_id: UUID, text_content: str) -> Submission:
    cfg = settings()
    if not isinstance(text_content, str):
        raise ValueError("Text submission content must be a string")
    cleaned = text_content.replace("\x00", "").strip()
    if not cleaned:
        raise ValueError("Text submission cannot be empty")
    if len(cleaned) > cfg.max_text_submission_length:
        raise ValueError(f"Text submission exceeds maximum length of {cfg.max_text_submission_length} characters")

    digest = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:40]
    with transaction() as db:
        task, session, req, project, attempt_number = _resolve_owned_task_context(db, user, task_id)
        sub = Submission(
            user_id=user.id,
            session_id=session.id,
            task_id=task.id,
            submission_type="TEXT",
            text_content=cleaned,
            file_path=None,
            extracted_content=cleaned,
            extraction_status="extracted",
            extraction_metadata={
                "source": "direct_text",
                "total_characters": len(cleaned),
                "line_count": len(cleaned.splitlines()),
                "sha256_prefix": digest,
            },
            requirements_version=req.version,
            requirement_version=req.version,
            attempt_number=attempt_number,
            status="submitted",
            submitted_at=now(),
            repository=session.working_repository or (project.repository if project else None),
            repository_id=session.repository_id,
            base_sha=project.base_sha if project else None,
            head_sha=digest,
        )
        db.add(sub)
        db.flush()
        _enqueue_submission_event(db, session, task, sub)
        return sub


def create_pdf_submission(
    user,
    task_id: UUID,
    pdf_bytes: bytes,
    filename: str | None = "submission.pdf",
    content_type: str | None = "application/pdf",
) -> Submission:
    cfg = settings()
    if content_type and content_type.lower() not in (
        "application/pdf",
        "application/x-pdf",
        "application/octet-stream",
    ):
        raise ValueError("Uploaded file must have a PDF content type")
    if not pdf_bytes:
        raise ValueError("Uploaded PDF file is empty")
    if len(pdf_bytes) > cfg.max_pdf_size_bytes:
        raise ValueError(f"Uploaded PDF exceeds maximum size limit of {cfg.max_pdf_size_bytes} bytes")

    safe_name = _sanitize_filename(filename)
    if not safe_name.lower().endswith(".pdf"):
        raise ValueError("Uploaded file must have a .pdf extension")

    extracted_text, extraction_status, metadata = extract_pdf_content(pdf_bytes)
    sha256_hex = hashlib.sha256(pdf_bytes).hexdigest()
    metadata["filename"] = safe_name
    metadata["file_size_bytes"] = len(pdf_bytes)
    metadata["sha256"] = sha256_hex

    submission_id = uuid4()
    storage_root = ensure_submission_storage_dir(cfg.submission_storage_dir)
    with transaction() as db:
        task, session, req, project, attempt_number = _resolve_owned_task_context(db, user, task_id)
        target_dir = storage_root / str(session.id) / str(task.id)
        target_dir.mkdir(parents=True, exist_ok=True)
        stored_path = target_dir / f"attempt_{attempt_number}_{submission_id}_{safe_name}"
        if not stored_path.resolve().is_relative_to(storage_root):
            raise ValueError("Unsafe storage path resolution")
        stored_path.write_bytes(pdf_bytes)
        rel_path = str(stored_path.relative_to(Path.cwd().resolve())) if stored_path.is_relative_to(Path.cwd().resolve()) else str(stored_path)

        sub = Submission(
            id=submission_id,
            user_id=user.id,
            session_id=session.id,
            task_id=task.id,
            submission_type="PDF",
            text_content=None,
            file_path=rel_path,
            extracted_content=extracted_text,
            extraction_status=extraction_status,
            extraction_metadata=metadata,
            requirements_version=req.version,
            requirement_version=req.version,
            attempt_number=attempt_number,
            status="submitted",
            submitted_at=now(),
            repository=session.working_repository or (project.repository if project else None),
            repository_id=session.repository_id,
            base_sha=project.base_sha if project else None,
            head_sha=sha256_hex[:40],
        )
        db.add(sub)
        db.flush()
        _enqueue_submission_event(db, session, task, sub)
        return sub


def get_submission(user, submission_id: UUID) -> Submission:
    with transaction() as db:
        sub = db.get(Submission, submission_id)
        if not sub:
            raise PermissionError("Submission not found")
        task = db.get(Task, sub.task_id)
        if not task:
            raise PermissionError("Task not found")
        owned_session(db, task.session_id, user.id)
        return sub


def get_submission_content(user, submission_id: UUID) -> dict:
    sub = get_submission(user, submission_id)
    normalized = sub.extracted_content if sub.extracted_content is not None else (sub.text_content or "")
    return {
        "submission_id": str(sub.id),
        "task_id": str(sub.task_id),
        "session_id": str(sub.session_id) if sub.session_id else None,
        "user_id": str(sub.user_id) if sub.user_id else None,
        "submission_type": sub.submission_type,
        "attempt_number": sub.attempt_number,
        "requirements_version": sub.requirements_version,
        "extraction_status": sub.extraction_status,
        "extraction_metadata": sub.extraction_metadata or {},
        "content": normalized,
        "status": sub.status,
        "submitted_at": sub.submitted_at.isoformat() if sub.submitted_at else None,
        "reviewed_at": sub.reviewed_at.isoformat() if sub.reviewed_at else None,
    }


def list_task_submissions(user, task_id: UUID) -> list[Submission]:
    with transaction() as db:
        task = db.get(Task, task_id)
        if not task:
            raise PermissionError("Task not found")
        owned_session(db, task.session_id, user.id)
        rows = db.scalars(
            select(Submission)
            .where(Submission.task_id == task_id)
            .order_by(Submission.attempt_number.asc(), Submission.created_at.asc())
        ).all()
        return list(rows)


def update_submission_status(submission_id: UUID, status: str, *, reviewed: bool = False) -> Submission:
    with transaction() as db:
        sub = db.scalar(select(Submission).where(Submission.id == submission_id).with_for_update())
        if not sub:
            raise PermissionError("Submission not found")
        sub.status = status
        if reviewed:
            sub.reviewed_at = now()
        return sub


def create_revision(
    user,
    task_id: UUID,
    *,
    text_content: str | None = None,
    pdf_bytes: bytes | None = None,
    filename: str | None = None,
    content_type: str | None = "application/pdf",
) -> Submission:
    if text_content is not None and pdf_bytes is not None:
        raise ValueError("Provide either text_content or pdf_bytes, not both")
    if text_content is not None:
        return create_text_submission(user, task_id, text_content)
    if pdf_bytes is not None:
        return create_pdf_submission(user, task_id, pdf_bytes, filename=filename, content_type=content_type)
    raise ValueError("Revision requires either text_content or pdf_bytes")


async def process_submission(submission_id: UUID, registry=None) -> dict:
    from core.registry import default_registry
    from core.orchestrator import submission_graph
    from services.event_service import execute_event

    reg = registry or default_registry()
    return await execute_event(
        f"submission:{submission_id}",
        lambda: submission_graph(reg).ainvoke({"submission_id": str(submission_id)}),
    )


async def submit(user, task_id: UUID, pr_number: int) -> Submission:
    """Optional legacy PR submission adapter preserved for backward compatibility."""
    with transaction() as db:
        task = db.get(Task, task_id)
        if not task:
            raise PermissionError("Task not found")
        session = owned_session(db, task.session_id, user.id)
    if not session.working_repository or not user.github_login:
        raise PermissionError("Session is not configured for GitHub pull request submissions")
    pr = await GitHub(settings().github_token).pull_request(session.working_repository, pr_number)
    if (
        pr["base"]["repo"]["id"] != session.repository_id
        or pr["user"]["login"].lower() != user.github_login.lower()
        or pr["state"] != "open"
    ):
        raise PermissionError(
            "PR must be open, authored by the enrolled GitHub user, and target the assigned repository"
        )
    with transaction() as db:
        task, session, req, _, attempt_number = _resolve_owned_task_context(db, user, task_id)
        sub = db.scalar(
            select(Submission).where(
                Submission.task_id == task_id,
                Submission.head_sha == pr["head"]["sha"],
                Submission.requirement_version == req.version,
            )
        )
        if sub:
            return sub
        sub = Submission(
            user_id=user.id,
            session_id=session.id,
            task_id=task_id,
            submission_type="GITHUB_PR",
            repository_id=session.repository_id,
            repository=session.working_repository,
            pr_number=pr_number,
            url=pr["html_url"],
            base_sha=pr["base"]["sha"],
            head_sha=pr["head"]["sha"],
            requirement_version=req.version,
            requirements_version=req.version,
            attempt_number=attempt_number,
            extraction_status="extracted",
            extraction_metadata={"source": "github_pr", "pr_number": pr_number, "url": pr["html_url"]},
            status="submitted",
            submitted_at=now(),
        )
        db.add(sub)
        db.flush()
        _enqueue_submission_event(db, session, task, sub)
        return sub
