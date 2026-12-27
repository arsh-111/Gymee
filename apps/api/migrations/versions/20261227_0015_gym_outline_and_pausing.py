"""A gym's outline for location check-in (ATT-19), and pausing or removing a gym
(GYM-6): a pause can end on a set day; a removed gym stays removed.

Revision ID: 0015
"""

from alembic import op

revision = "0015"
down_revision = "0013"
branch_labels = None
depends_on = None

PLATFORM_GYMS_BEFORE = """
        CREATE FUNCTION platform_gyms()
          RETURNS TABLE (id uuid, code text, name text, city text, state text, status text, created_at timestamptz)
          LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
          $$ SELECT id, code, name, city, state, status, created_at FROM gyms ORDER BY created_at $$;
"""


def upgrade() -> None:
    op.execute(
        """
        -- ATT-19: the corners of the gym, in order around it, as [[latitude, longitude], ...].
        -- The gym's own position, never a member's. Without it, the single position and
        -- check-in distance apply as before.
        ALTER TABLE gyms
          ADD COLUMN location_outline jsonb,
          -- GYM-6: a pause ends by itself on this day (the gym's own date); empty means
          -- until the platform administrator lifts it.
          ADD COLUMN suspended_until date,
          ADD COLUMN closed_at timestamptz,
          DROP CONSTRAINT gyms_status_check,
          ADD CONSTRAINT gyms_status_check CHECK (status IN ('setup', 'active', 'suspended', 'closed'));

        DROP FUNCTION platform_gyms();
        -- The platform list and the worker's jobs: ids, names and state only, never members or money.
        CREATE FUNCTION platform_gyms()
          RETURNS TABLE (id uuid, code text, name text, city text, state text, status text,
                         created_at timestamptz, suspended_until date, timezone text)
          LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
          $$ SELECT id, code, name, city, state, status, created_at, suspended_until, timezone
               FROM gyms ORDER BY created_at $$;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP FUNCTION platform_gyms();
        """
        + PLATFORM_GYMS_BEFORE
        + """
        UPDATE gyms SET status = 'suspended' WHERE status = 'closed';
        ALTER TABLE gyms
          DROP CONSTRAINT gyms_status_check,
          ADD CONSTRAINT gyms_status_check CHECK (status IN ('setup', 'active', 'suspended')),
          DROP COLUMN closed_at,
          DROP COLUMN suspended_until,
          DROP COLUMN location_outline;
        """
    )
