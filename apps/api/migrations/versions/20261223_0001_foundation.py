"""Foundation: scope helpers for row-level security and the append-only guard.

Revision ID: 0001
"""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # B4: policies read the scope set by the API for each transaction. An unset or
    # empty value becomes NULL, and `gym_id = NULL` matches no row.
    op.execute("""
        CREATE FUNCTION app_gym_id() RETURNS uuid LANGUAGE sql STABLE AS
        $$ SELECT nullif(current_setting('app.gym_id', true), '')::uuid $$;
        CREATE FUNCTION app_user_id() RETURNS uuid LANGUAGE sql STABLE AS
        $$ SELECT nullif(current_setting('app.user_id', true), '')::uuid $$;
        CREATE FUNCTION app_scope() RETURNS text LANGUAGE sql STABLE AS
        $$ SELECT coalesce(current_setting('app.scope', true), '') $$;

        -- CLAUDE.md rule 3: payments, scans and audit entries are never edited or
        -- deleted. Privileges are revoked too; this trigger also stops the owner role.
        CREATE FUNCTION forbid_change() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          RAISE EXCEPTION '% rows can be added but never changed or deleted', TG_TABLE_NAME
            USING ERRCODE = 'insufficient_privilege';
        END $$;

        -- B3: work saved in the same transaction as the change that caused it, then
        -- done by the worker. A crash between the two never loses a receipt.
        CREATE TABLE outbox (
          id uuid PRIMARY KEY,
          gym_id uuid,
          kind text NOT NULL,
          payload jsonb NOT NULL DEFAULT '{}',
          dedupe_key text UNIQUE,
          available_at timestamptz NOT NULL DEFAULT now(),
          attempts int NOT NULL DEFAULT 0,
          last_error text,
          done_at timestamptz,
          failed_at timestamptz,
          created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX outbox_waiting ON outbox (available_at) WHERE done_at IS NULL AND failed_at IS NULL;
        ALTER TABLE outbox ENABLE ROW LEVEL SECURITY;
        ALTER TABLE outbox FORCE ROW LEVEL SECURITY;
        -- The worker reads every gym's jobs, then does each one inside that gym's scope.
        CREATE POLICY outbox_scope ON outbox
          USING (gym_id = app_gym_id() OR app_scope() = 'worker')
          WITH CHECK (gym_id = app_gym_id() OR gym_id IS NULL OR app_scope() = 'worker');
    """)


def downgrade() -> None:
    op.execute("""
        DROP TABLE outbox;
        DROP FUNCTION forbid_change();
        DROP FUNCTION app_scope();
        DROP FUNCTION app_user_id();
        DROP FUNCTION app_gym_id();
    """)
