"""Google sign-in (AUTH-7): the Google account linked to a person's account.

Revision ID: 0014
"""

from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        -- Google's lasting id for the account (the ID token's sub), never its email.
        -- One Google account signs in to at most one person.
        ALTER TABLE users ADD COLUMN google_subject text UNIQUE;

        -- B4: like user_id_for_mobile, a sign-in lookup made before anyone is signed in.
        CREATE FUNCTION user_id_for_google_subject(p_subject text) RETURNS uuid
          LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
          $$ SELECT id FROM users WHERE google_subject = p_subject AND deleted_at IS NULL $$;
        REVOKE ALL ON FUNCTION user_id_for_google_subject(text) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION user_id_for_google_subject(text) TO gymee_app;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP FUNCTION user_id_for_google_subject(text);
        ALTER TABLE users DROP COLUMN google_subject;
        """
    )
