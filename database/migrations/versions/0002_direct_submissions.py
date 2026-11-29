"""Add direct PDF and text submission fields and make PR fields optional."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"

TASK_STATUS_CHECK = (
    "status IN ('assigned','in_progress','submitted','under_review','reviewing',"
    "'changes_requested','revision','resubmitted','approved','completed','blocked',"
    "'ASSIGNED','IN_PROGRESS','SUBMITTED','UNDER_REVIEW','CHANGES_REQUESTED',"
    "'RESUBMITTED','APPROVED','COMPLETED','BLOCKED')"
)


def upgrade():
    op.alter_column("users", "github_login", existing_type=sa.String(100), nullable=True)
    op.alter_column("sessions", "working_repository", existing_type=sa.String(200), nullable=True)
    op.alter_column("sessions", "repository_id", existing_type=sa.Integer(), nullable=True)

    op.drop_constraint("tasks_status_check", "tasks", type_="check")
    op.create_check_constraint("ck_tasks_status", "tasks", TASK_STATUS_CHECK)

    op.add_column("submissions", sa.Column("user_id", sa.Uuid(), nullable=True))
    op.add_column("submissions", sa.Column("session_id", sa.Uuid(), nullable=True))
    op.add_column("submissions", sa.Column("submission_type", sa.String(20), nullable=False, server_default="TEXT"))
    op.add_column("submissions", sa.Column("text_content", sa.Text(), nullable=True))
    op.add_column("submissions", sa.Column("file_path", sa.Text(), nullable=True))
    op.add_column("submissions", sa.Column("extracted_content", sa.Text(), nullable=True))
    op.add_column("submissions", sa.Column("extraction_status", sa.String(40), nullable=False, server_default="extracted"))
    op.add_column(
        "submissions",
        sa.Column("extraction_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
    )
    op.add_column("submissions", sa.Column("requirements_version", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("submissions", sa.Column("attempt_number", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("submissions", sa.Column("status", sa.String(30), nullable=False, server_default="submitted"))
    op.add_column(
        "submissions",
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.add_column("submissions", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))

    op.create_foreign_key("fk_submissions_user_id", "submissions", "users", ["user_id"], ["id"])
    op.create_foreign_key("fk_submissions_session_id", "submissions", "sessions", ["session_id"], ["id"])
    op.create_index("ix_submissions_user_id", "submissions", ["user_id"])
    op.create_index("ix_submissions_session_id", "submissions", ["session_id"])

    op.alter_column("submissions", "repository_id", existing_type=sa.Integer(), nullable=True)
    op.alter_column("submissions", "repository", existing_type=sa.String(200), nullable=True)
    op.alter_column("submissions", "pr_number", existing_type=sa.Integer(), nullable=True)
    op.alter_column("submissions", "url", existing_type=sa.Text(), nullable=True)
    op.alter_column("submissions", "base_sha", existing_type=sa.String(40), nullable=True)
    op.alter_column("submissions", "head_sha", existing_type=sa.String(40), nullable=True)
    op.alter_column("submissions", "requirement_version", existing_type=sa.Integer(), nullable=False, server_default="1")

    op.drop_constraint("submissions_task_id_head_sha_requirement_version_key", "submissions", type_="unique")
    op.create_unique_constraint("uq_submissions_task_attempt", "submissions", ["task_id", "attempt_number"])

    op.alter_column("test_runs", "head_sha", existing_type=sa.String(40), nullable=True)
    op.alter_column("reviews", "head_sha", existing_type=sa.String(40), nullable=True)


def downgrade():
    op.alter_column("reviews", "head_sha", existing_type=sa.String(40), nullable=False)
    op.alter_column("test_runs", "head_sha", existing_type=sa.String(40), nullable=False)

    op.drop_constraint("uq_submissions_task_attempt", "submissions", type_="unique")
    op.create_unique_constraint(
        "submissions_task_id_head_sha_requirement_version_key",
        "submissions",
        ["task_id", "head_sha", "requirement_version"],
    )

    op.drop_index("ix_submissions_session_id", table_name="submissions")
    op.drop_index("ix_submissions_user_id", table_name="submissions")
    op.drop_constraint("fk_submissions_session_id", "submissions", type_="foreignkey")
    op.drop_constraint("fk_submissions_user_id", "submissions", type_="foreignkey")

    for col in (
        "reviewed_at",
        "submitted_at",
        "status",
        "attempt_number",
        "requirements_version",
        "extraction_metadata",
        "extraction_status",
        "extracted_content",
        "file_path",
        "text_content",
        "submission_type",
        "session_id",
        "user_id",
    ):
        op.drop_column("submissions", col)

    op.drop_constraint("ck_tasks_status", "tasks", type_="check")
    op.create_check_constraint(
        "tasks_status_check", "tasks", "status IN ('assigned','reviewing','revision','completed','blocked')"
    )
    op.alter_column("sessions", "repository_id", existing_type=sa.Integer(), nullable=False)
    op.alter_column("sessions", "working_repository", existing_type=sa.String(200), nullable=False)
    op.alter_column("users", "github_login", existing_type=sa.String(100), nullable=False)

