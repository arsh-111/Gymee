"""Outgoing gym messages with delivery status, and call-list notes (MSG-1 to MSG-5, MSG-7).

Revision ID: 0005
"""

from alembic import op

revision = "0005"
down_revision = "0004"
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
        -- One row per message. The wording is not stored: it can hold sign-in links.
        CREATE TABLE messages (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          member_id uuid REFERENCES members(id),
          to_mobile text NOT NULL,
          channel text NOT NULL DEFAULT 'whatsapp',
          template text NOT NULL,
          purpose text NOT NULL CHECK (purpose IN ('payment', 'account', 'promotional')),
          -- Data model: one per reminder per due date.
          dedupe_key text,
          status text NOT NULL DEFAULT 'queued'
            CHECK (status IN ('queued', 'sent', 'delivered', 'read', 'failed')),
          attempts smallint NOT NULL DEFAULT 0,
          error text,
          provider_message_id text,
          cost_paise bigint NOT NULL DEFAULT 0,
          sent_at timestamptz,
          delivered_at timestamptz,
          read_at timestamptz,
          failed_at timestamptz,
          created_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (gym_id, dedupe_key)
        );
        CREATE INDEX messages_gym_created ON messages (gym_id, created_at DESC, id DESC);
        CREATE INDEX messages_member ON messages (gym_id, member_id, created_at DESC);
        CREATE UNIQUE INDEX messages_provider_id ON messages (provider_message_id)
          WHERE provider_message_id IS NOT NULL;
        """
        + gym_rls("messages")
        + """
        -- Delivery reports arrive from WhatsApp with no gym attached. This named function
        -- is the only way they change a message, and only forward: a late "sent" never
        -- overwrites "delivered" (B4: cross-gym work goes through named functions).
        CREATE FUNCTION record_message_status(p_provider_id text, p_status text, p_error text, p_at timestamptz)
          RETURNS void LANGUAGE sql SECURITY DEFINER SET search_path = public AS
        $$
          UPDATE messages SET
            status = p_status,
            error = COALESCE(p_error, error),
            sent_at = CASE WHEN p_status = 'sent' THEN COALESCE(sent_at, p_at) ELSE sent_at END,
            delivered_at = CASE WHEN p_status IN ('delivered', 'read') THEN COALESCE(delivered_at, p_at)
                                ELSE delivered_at END,
            read_at = CASE WHEN p_status = 'read' THEN p_at ELSE read_at END,
            failed_at = CASE WHEN p_status = 'failed' THEN p_at ELSE failed_at END
          WHERE provider_message_id = p_provider_id
            AND CASE
              -- A failure can follow a send, never a delivery.
              WHEN p_status = 'failed' THEN status IN ('queued', 'sent')
              ELSE status <> 'failed'
                AND array_position(ARRAY['queued', 'sent', 'delivered', 'read'], status)
                    < array_position(ARRAY['queued', 'sent', 'delivered', 'read'], p_status)
            END;
        $$;
        REVOKE ALL ON FUNCTION record_message_status(text, text, text, timestamptz) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION record_message_status(text, text, text, timestamptz) TO gymee_app;

        -- MSG-2: staff note each call to a member on the call list.
        CREATE TABLE call_notes (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          member_id uuid NOT NULL REFERENCES members(id),
          outcome text NOT NULL CHECK (outcome IN ('will_pay', 'no_answer', 'not_coming_back', 'other')),
          note text,
          called_by uuid,
          called_by_name text NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX call_notes_member ON call_notes (gym_id, member_id, created_at DESC);
        """
        + gym_rls("call_notes")
    )


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE call_notes;
        DROP FUNCTION record_message_status(text, text, text, timestamptz);
        DROP TABLE messages;
        """
    )
