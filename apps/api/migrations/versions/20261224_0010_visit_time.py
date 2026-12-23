"""Time spent in the gym: when a visit ended and how that was known (owner's request of
24 December 2026, proposed ATT-21 and ATT-22).

Revision ID: 0010
"""

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        -- A visit ends with a later scan at the entrance, the member's own "Check out", or
        -- the front desk. Without one the visit has no known length; it is never guessed.
        ALTER TABLE visits
          ADD COLUMN ended_at timestamptz,
          ADD COLUMN end_method text CHECK (end_method IN ('scan', 'member', 'staff')),
          ADD COLUMN ended_by_name text,
          ADD CONSTRAINT visits_end_after_start CHECK (ended_at IS NULL OR ended_at >= started_at),
          ADD CONSTRAINT visits_end_has_method CHECK ((ended_at IS NULL) = (end_method IS NULL));
        """
    )


def downgrade() -> None:
    op.execute(
        """
        ALTER TABLE visits
          DROP CONSTRAINT visits_end_has_method,
          DROP CONSTRAINT visits_end_after_start,
          DROP COLUMN ended_by_name,
          DROP COLUMN end_method,
          DROP COLUMN ended_at;
        """
    )
