"""Initial schema."""

from alembic import op

revision = "001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    from app.database.base import Base
    from app.models import entities  # noqa: F401

    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    from app.database.base import Base
    from app.models import entities  # noqa: F401

    Base.metadata.drop_all(bind=op.get_bind())
