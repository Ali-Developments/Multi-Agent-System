"""GitHub identity, per-ticket learner repositories and scenario template repos."""

from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"


def upgrade():
    op.add_column("users", sa.Column("github_id", sa.BigInteger(), nullable=True))
    op.create_unique_constraint("uq_users_github_id", "users", ["github_id"])
    op.add_column("scenarios", sa.Column("template_repository", sa.String(200), nullable=True))
    op.create_table(
        "learner_repositories",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("scenario_id", sa.Uuid(), sa.ForeignKey("scenarios.id"), nullable=False),
        sa.Column("full_name", sa.String(200), nullable=True),
        sa.Column("github_repository_id", sa.BigInteger(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("error", sa.String(200), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "scenario_id", name="uq_learner_repo_user_scenario"),
        sa.CheckConstraint("status IN ('creating','ready','failed')", name="ck_learner_repo_status"),
    )
    op.create_index("ix_learner_repositories_user_id", "learner_repositories", ["user_id"])


def downgrade():
    op.drop_index("ix_learner_repositories_user_id", table_name="learner_repositories")
    op.drop_table("learner_repositories")
    op.drop_column("scenarios", "template_repository")
    op.drop_constraint("uq_users_github_id", "users", type_="unique")
    op.drop_column("users", "github_id")
