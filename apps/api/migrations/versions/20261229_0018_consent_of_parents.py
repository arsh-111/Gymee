"""A parent agrees on their own phone for someone under 18, no member gets offers until
they say yes (Part A "Privacy", MSG-7), and the worker may delete sign-ins that have ended.

Revision ID: 0018
"""

from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE consents ADD COLUMN given_by_parent_mobile text;

        ALTER TABLE members ALTER COLUMN promo_opt_out SET DEFAULT true;
        -- Members were signed up for offers without being asked. Row-level security also binds
        -- the table owner, who runs this, so it steps aside for this one change.
        ALTER TABLE members NO FORCE ROW LEVEL SECURITY;
        ALTER TABLE consents NO FORCE ROW LEVEL SECURITY;
        UPDATE members SET promo_opt_out = true
         WHERE NOT promo_opt_out AND NOT EXISTS (
           SELECT 1 FROM consents c
            WHERE c.user_id = members.user_id AND c.purpose = 'promotional_messages' AND c.withdrawn_at IS NULL
         );
        ALTER TABLE consents FORCE ROW LEVEL SECURITY;
        ALTER TABLE members FORCE ROW LEVEL SECURITY;

        -- Only what is over, and only to read and delete it: the check lets it write nothing.
        CREATE POLICY sessions_ended ON sessions
          USING (app_scope() = 'worker' AND expires_at < now()) WITH CHECK (false);
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP POLICY sessions_ended ON sessions;
        -- Nobody goes back to getting offers: the people upgrade() stopped them for never agreed.
        ALTER TABLE members ALTER COLUMN promo_opt_out SET DEFAULT false;
        ALTER TABLE consents DROP COLUMN given_by_parent_mobile;
        """
    )
