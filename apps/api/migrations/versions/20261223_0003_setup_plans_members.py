"""Gym opening history, plans with versions, members, membership periods and freezes.

Revision ID: 0003
"""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def gym_rls(table: str) -> str:
    return f"""
        ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
        ALTER TABLE {table} FORCE ROW LEVEL SECURITY;
        CREATE POLICY {table}_scope ON {table} USING (gym_id = app_gym_id()) WITH CHECK (gym_id = app_gym_id());
    """


def upgrade() -> None:
    op.execute(
        """
        -- B9: closing-day changes apply from their date, so past productivity stays as it was.
        CREATE TABLE gym_opening_rules (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          effective_from date NOT NULL,
          closed_weekdays smallint[] NOT NULL,
          opens_at time NOT NULL,
          closes_at time NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (gym_id, effective_from)
        );
        """
        + gym_rls("gym_opening_rules")
        + """
        CREATE TABLE plans (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          name text NOT NULL,
          is_offered boolean NOT NULL DEFAULT true,
          created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX plans_gym ON plans (gym_id);
        """
        + gym_rls("plans")
        + """
        -- MEM-4, MEM-14: every edit is a new version; old ones are never changed.
        CREATE TABLE plan_versions (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          plan_id uuid NOT NULL REFERENCES plans(id),
          length_months int NOT NULL CHECK (length_months BETWEEN 1 AND 36),
          price_paise bigint CHECK (price_paise IS NULL OR price_paise > 0),
          joining_fee_paise bigint NOT NULL DEFAULT 0 CHECK (joining_fee_paise >= 0),
          created_by uuid,
          created_by_name text NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX plan_versions_plan ON plan_versions (gym_id, plan_id, created_at DESC);
        CREATE TRIGGER plan_versions_append_only BEFORE UPDATE OR DELETE ON plan_versions
          FOR EACH ROW EXECUTE FUNCTION forbid_change();
        """
        + gym_rls("plan_versions")
        + """
        CREATE TABLE members (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          user_id uuid REFERENCES users(id),
          name text NOT NULL,
          mobile text NOT NULL,
          photo_key text,
          date_of_birth date,
          emergency_name text,
          emergency_mobile text,
          email text,
          address text,
          gender text,
          joined_on date NOT NULL,
          profile_completed_at timestamptz,
          status_cached text NOT NULL DEFAULT 'pending_payment',
          last_visit_on date,
          left_at timestamptz,
          is_removed boolean NOT NULL DEFAULT false,
          removed_at timestamptz,
          removed_reason text,
          promo_opt_out boolean NOT NULL DEFAULT false,
          created_by uuid,
          created_at timestamptz NOT NULL DEFAULT now(),
          version int NOT NULL DEFAULT 1,
          UNIQUE (gym_id, mobile)
        );
        CREATE INDEX members_gym_name ON members (gym_id, lower(name), id);
        CREATE INDEX members_gym_status ON members (gym_id, status_cached);
        CREATE INDEX members_user ON members (user_id);
        """
        + gym_rls("members")
        + """
        -- One row per paid period. Only one is current per member (B4).
        CREATE TABLE memberships (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          member_id uuid NOT NULL REFERENCES members(id),
          plan_id uuid NOT NULL REFERENCES plans(id),
          plan_version_id uuid NOT NULL REFERENCES plan_versions(id),
          price_paise bigint NOT NULL CHECK (price_paise >= 0),
          starts_on date NOT NULL,
          ends_on date NOT NULL,
          is_current boolean NOT NULL DEFAULT true,
          is_activated boolean NOT NULL DEFAULT false,
          activated_at timestamptz,
          balance_paise bigint NOT NULL DEFAULT 0 CHECK (balance_paise >= 0),
          balance_due_on date,
          source text NOT NULL DEFAULT 'new' CHECK (source IN ('new', 'renewal', 'import', 'join_request')),
          start_reason text,
          created_at timestamptz NOT NULL DEFAULT now(),
          CHECK (ends_on >= starts_on)
        );
        CREATE UNIQUE INDEX memberships_one_current ON memberships (member_id) WHERE is_current;
        CREATE INDEX memberships_gym_member ON memberships (gym_id, member_id, starts_on DESC);
        """
        + gym_rls("memberships")
        + """
        -- MEM-7: a freeze moves the end date by its number of days.
        CREATE TABLE freezes (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          membership_id uuid NOT NULL REFERENCES memberships(id),
          member_id uuid NOT NULL REFERENCES members(id),
          starts_on date NOT NULL,
          ends_on date NOT NULL,
          days int NOT NULL CHECK (days > 0),
          reason text,
          created_by uuid,
          created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX freezes_member ON freezes (gym_id, member_id);
        """
        + gym_rls("freezes")
    )


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE freezes;
        DROP TABLE memberships;
        DROP TABLE members;
        DROP TABLE plan_versions;
        DROP TABLE plans;
        DROP TABLE gym_opening_rules;
        """
    )
