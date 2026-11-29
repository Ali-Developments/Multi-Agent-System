import io
import tarfile
import fitz
import pytest
from sandbox.runner import extract_snapshot, parse_report
from services.github_service import GitHub
from services.submission_service import extract_pdf_content
from core.config import Settings
from fastapi.testclient import TestClient
from main import app


def archive(name, link=False):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        member = tarfile.TarInfo(name)
        if link:
            member.type = tarfile.SYMTYPE
            member.linkname = "/etc/passwd"
            tar.addfile(member)
        else:
            member.size = 1
            tar.addfile(member, io.BytesIO(b"x"))
    return buffer.getvalue()


@pytest.mark.parametrize("path", ["root/../../escape", "/absolute", "root/C:/file", "root/a\\b"])
def test_archive_traversal_rejected(tmp_path, path):
    with pytest.raises(ValueError):
        extract_snapshot(archive(path), tmp_path)


def test_archive_links_rejected(tmp_path):
    with pytest.raises(ValueError):
        extract_snapshot(archive("root/link", link=True), tmp_path)


def test_snapshot_extracts_regular_file(tmp_path):
    extract_snapshot(archive("root/src/module.py"), tmp_path)
    assert (tmp_path / "src/module.py").read_bytes() == b"x"


def test_junit_all_skipped_is_not_a_pass(tmp_path):
    path = tmp_path / "junit.xml"
    path.write_text("<testsuites><testsuite><testcase><skipped/></testcase></testsuite></testsuites>")
    assert parse_report(path, 0)[0] == "infrastructure_error"


def test_api_liveness_and_authentication():
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    assert client.get("/projects").status_code == 401
    assert client.post("/webhooks/github", content=b"{}").status_code == 401
    paths = client.get("/openapi.json").json()["paths"]
    assert "/agents/{role}/stream" in paths
    assert "/tasks/{task_id}/submissions/text" in paths
    assert "/tasks/{task_id}/submissions/pdf" in paths
    assert "/submissions/{submission_id}" in paths
    assert "/tasks/{task_id}/submissions" in paths


def test_corrupted_and_non_pdf_rejection():
    with pytest.raises(ValueError, match="Invalid PDF header"):
        extract_pdf_content(b"not a pdf file")
    with pytest.raises(ValueError, match="Corrupted or unreadable PDF"):
        extract_pdf_content(b"%PDF-1.7\ncorrupted binary stream without xref")


def test_valid_and_empty_pdf_extraction():
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), "def setdefault(field, value):\n    pass\n# Detailed technical explanation of the solution.")
    valid_bytes = doc.tobytes()
    doc.close()

    text, status, meta = extract_pdf_content(valid_bytes)
    assert status == "extracted"
    assert meta["page_count"] == 1
    assert "def setdefault" in text

    blank_doc = fitz.open()
    blank_doc.new_page()
    blank_bytes = blank_doc.tobytes()
    blank_doc.close()

    _, blank_status, blank_meta = extract_pdf_content(blank_bytes)
    assert blank_status == "insufficient_extraction"
    assert blank_meta["total_characters"] == 0


def test_no_sqlite_runtime():
    with pytest.raises(ValueError):
        Settings(database_url="sqlite:///:memory:")


@pytest.mark.parametrize("repository", ["https://evil.test/a", "../repo", "a/b/c"])
def test_repository_validation(repository):
    with pytest.raises(ValueError):
        GitHub.validate_repository(repository)
