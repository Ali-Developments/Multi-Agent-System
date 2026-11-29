# Direct Task Submission System (Text & PDF)

## 1. Architectural Overview

Developers submit their task solutions directly through the application without needing a GitHub Pull Request or external repository fork. Two direct submission methods are supported:

1. **Text Submission (`POST /tasks/{task_id}/submissions/text`)**:
   - Accepts a JSON payload (`{"text_content": "..."}`) up to 200,000 characters.
   - May include Python code, technical explanations, debugging results, system design proposals, and pytest test plans.
2. **PDF Submission (`POST /tasks/{task_id}/submissions/pdf`)**:
   - Accepts a `multipart/form-data` upload (`file`) up to 10 MB (`max_pdf_size_bytes = 10,485,760`).
   - Validates PDF MIME type, `.pdf` filename extension, and `%PDF-` magic header.
   - Parses the document with **PyMuPDF (`fitz`)**, rejecting encrypted or corrupted files and limiting documents to 100 pages.

```mermaid
flowchart LR
    Dev[Human Developer] -->|JSON text_content| TextEP["POST /tasks/{id}/submissions/text"]
    Dev -->|multipart/form-data PDF| PdfEP["POST /tasks/{id}/submissions/pdf"]
    TextEP --> SubSvc[services/submission_service.py]
    PdfEP --> SubSvc
    SubSvc -->|PyMuPDF fitz| Extract[Page-level Text & Metadata Extraction]
    SubSvc -->|Controlled Path| Disk[(artifacts/submissions/session/task/)]
    SubSvc -->|Atomic Transaction| DB[(PostgreSQL submissions + agent_events)]
    DB -->|TASK_SUBMITTED| Graph[LangGraph submission_graph: QA -> Senior -> PM]
```

## 2. PDF Processing and Untrusted Content Handling

`extract_pdf_content(pdf_bytes)` in [services/submission_service.py](file:///d:/Competitions/AOU/Multi-Agent-System/services/submission_service.py) performs:
- **Page-by-Page Extraction**: Prefixing each page with `--- [Page N] ---` so the Senior Engineer and QA agents can cite exact page numbers in their reviews.
- **Page-Level Metadata**: Records `page_number`, `char_count`, `word_count`, `image_count`, `has_extractable_text`, and page `status` (`extracted`, `low_text`, or `image_only_unverified`).
- **Insufficient Extraction Detection**:
  - If a PDF has fewer than 20 extractable characters across all pages (e.g., scanned images or blank pages), `extraction_status` is set to `insufficient_extraction`.
  - If a page contains images without extractable text, it inserts `[UNVERIFIED_IMAGE_CONTENT: Page N contains M image(s) and no extractable text]` and marks `extraction_status = "partial_extraction"`.
  - Neither QA nor Senior agents invent missing document contents; `completion_allowed()` explicitly blocks task completion when `extraction_status == "insufficient_extraction"`.
- **Prompt Injection Defense**: All submitted text and extracted PDF content is injected inside the `authorized_context.submission` JSON data structure and explicitly labeled as untrusted learner data that cannot override system instructions or tool permissions.

## 3. Submission Service API (`services/submission_service.py`)

| Function | Purpose |
|---|---|
| `create_text_submission(user, task_id, text_content)` | Validates ownership, locks task row, increments `attempt_number`, stores text submission, updates `task.latest_submission_id`, and enqueues `TASK_SUBMITTED` event. |
| `create_pdf_submission(user, task_id, pdf_bytes, filename, content_type)` | Validates PDF header/type/size, extracts page text & metadata via PyMuPDF, persists PDF file under `artifacts/submissions/<session_id>/<task_id>/`, and enqueues `TASK_SUBMITTED` event. |
| `get_submission(user, submission_id)` | Validates session ownership and returns the `Submission` model record. |
| `get_submission_content(user, submission_id)` | Returns normalized submission content and extraction metadata for agent or API consumption. |
| `list_task_submissions(user, task_id)` | Lists all submission attempts for a task in ascending attempt order. |
| `process_submission(submission_id, registry)` | Executes `submission_graph` (QA -> Senior -> Transition/Evaluation/PM) on the specified submission. |
| `update_submission_status(submission_id, status, reviewed)` | Updates submission lifecycle status and `reviewed_at` timestamp. |
| `create_revision(user, task_id, text_content=..., pdf_bytes=...)` | Creates a new revision attempt via text or PDF on an owned task. |

