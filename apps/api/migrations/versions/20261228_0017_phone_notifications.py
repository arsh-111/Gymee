"""Notifications on the phone app (MSG-8, proposed): where to reach each signed-in phone.

Revision ID: 0017
"""

from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        -- On the session, so that signing out, or being signed out, stops them at once.
        ALTER TABLE sessions ADD COLUMN push_token text;
        CREATE UNIQUE INDEX sessions_push_token ON sessions (push_token);

        -- One phone notifies one person, whoever signed in on it last, so this must reach
        -- another person's session. With no session given, the token is only forgotten.
        CREATE FUNCTION set_push_token(p_session_id uuid, p_token text) RETURNS void
          LANGUAGE sql SECURITY DEFINER SET search_path = public AS
          $$
            UPDATE sessions SET push_token = NULL
             WHERE push_token = p_token AND id IS DISTINCT FROM p_session_id;
            UPDATE sessions SET push_token = p_token
             WHERE id = p_session_id AND user_id = app_user_id();
          $$;
        REVOKE ALL ON FUNCTION set_push_token(uuid, text) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION set_push_token(uuid, text) TO gymee_app;

        -- B4: the worker sends a gym's messages acting for that gym, which cannot read
        -- anyone's sessions. This gives it the phones of its own members and nothing else.
        CREATE FUNCTION push_tokens_for_member(p_member_id uuid, p_at timestamptz) RETURNS SETOF text
          LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
          $$
            SELECT s.push_token FROM members m JOIN sessions s ON s.user_id = m.user_id
             WHERE m.id = p_member_id AND m.gym_id = app_gym_id()
               AND s.push_token IS NOT NULL AND s.revoked_at IS NULL AND s.expires_at > p_at
          $$;
        REVOKE ALL ON FUNCTION push_tokens_for_member(uuid, timestamptz) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION push_tokens_for_member(uuid, timestamptz) TO gymee_app;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP FUNCTION push_tokens_for_member(uuid, timestamptz);
        DROP FUNCTION set_push_token(uuid, text);
        ALTER TABLE sessions DROP COLUMN push_token;
        """
    )
