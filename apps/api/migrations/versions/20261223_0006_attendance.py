"""Scans and visits (ATT-3, ATT-4, ATT-6, ATT-9, ATT-15 to ATT-18, ATT-20).

Revision ID: 0006
"""

from alembic import op

revision = "0006"
down_revision = "0005"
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
        -- A visit: scans within 4 hours of its start are one visit (ATT-3). Undo by the
        -- member and removal by the owner cancel it but keep the row (ATT-6, ATT-18).
        CREATE TABLE visits (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          member_id uuid NOT NULL REFERENCES members(id),
          started_at timestamptz NOT NULL,
          visit_on date NOT NULL,
          method text NOT NULL CHECK (method IN ('location', 'qr', 'rfid', 'manual')),
          -- ATT-9: the member's status when they came, e.g. expired.
          member_status text NOT NULL,
          recorded_by uuid,
          recorded_by_name text,
          original_started_at timestamptz,
          corrected_at timestamptz,
          correction_reason text,
          corrected_by_name text,
          cancelled_at timestamptz,
          cancel_kind text CHECK (cancel_kind IN ('undone', 'removed')),
          cancel_reason text,
          cancelled_by_name text,
          created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX visits_member ON visits (gym_id, member_id, started_at);
        CREATE INDEX visits_day ON visits (gym_id, visit_on);
        """
        + gym_rls("visits")
        + """
        -- Every check-in event, never edited (rule 3). Holds no coordinates (ATT-20).
        CREATE TABLE scans (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          member_id uuid NOT NULL REFERENCES members(id),
          method text NOT NULL CHECK (method IN ('location', 'qr', 'rfid', 'manual')),
          scanned_at timestamptz NOT NULL,
          -- Idempotency-Key or the device's scan ID: the same scan twice is one record (ATT-11).
          client_key text NOT NULL,
          device_id uuid,
          recorded_by uuid,
          recorded_by_name text,
          visit_id uuid REFERENCES visits(id),
          created_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (gym_id, client_key)
        );
        CREATE INDEX scans_member ON scans (gym_id, member_id, scanned_at);
        CREATE TRIGGER scans_append_only BEFORE UPDATE OR DELETE ON scans
          FOR EACH ROW EXECUTE FUNCTION forbid_change();
        REVOKE UPDATE, DELETE ON scans FROM gymee_app;
        """
        + gym_rls("scans")
    )


def downgrade() -> None:
    op.execute("DROP TABLE scans; DROP TABLE visits;")
