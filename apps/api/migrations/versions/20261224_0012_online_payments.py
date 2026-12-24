"""Automatic collection: payment links, UPI AutoPay mandates and their debits, and the
wording kept briefly for an SMS when WhatsApp fails (PAY-6, PAY-7, MSG-6, NFR-5).

Gateway webhooks need no table: each is saved as a queued job, keyed by the gateway's
event id, before it is processed (B11).

Revision ID: 0012
"""

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def gateway_rls(table: str) -> str:
    # Gateway events name a link, an order or a token, not a gym: the worker finds the
    # row first, then does the work in that row's gym.
    return f"""
        ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
        ALTER TABLE {table} FORCE ROW LEVEL SECURITY;
        CREATE POLICY {table}_scope ON {table}
          USING (gym_id = app_gym_id() OR app_scope() = 'worker')
          WITH CHECK (gym_id = app_gym_id() OR app_scope() = 'worker');
    """


def upgrade() -> None:
    op.execute(
        """
        -- PAY-6: a link to pay what is owed. The status changes only on the gateway's
        -- signed confirmation, never from the member's screen (Part A, UPI AutoPay).
        CREATE TABLE payment_links (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          member_id uuid NOT NULL REFERENCES members(id),
          amount_paise bigint NOT NULL CHECK (amount_paise > 0),
          provider_link_id text NOT NULL,
          url text NOT NULL,
          status text NOT NULL DEFAULT 'created' CHECK (status IN ('created', 'paid', 'expired', 'cancelled')),
          expires_at timestamptz NOT NULL,
          -- Null when the system made it, after a failed AutoPay debit.
          created_by uuid,
          payment_id uuid REFERENCES payments(id),
          created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE UNIQUE INDEX payment_links_provider ON payment_links (provider_link_id);
        CREATE INDEX payment_links_member ON payment_links (gym_id, member_id, created_at DESC);
        CREATE INDEX payment_links_open ON payment_links (gym_id) WHERE status = 'created';

        -- PAY-7: UPI AutoPay. The approved amount is the fee at approval: a new fee is
        -- never debited until the member approves it (Part A, plans).
        CREATE TABLE mandates (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          member_id uuid NOT NULL REFERENCES members(id),
          amount_paise bigint NOT NULL CHECK (amount_paise > 0),
          status text NOT NULL DEFAULT 'pending'
            CHECK (status IN ('pending', 'active', 'paused', 'cancelled', 'rejected', 'expired')),
          approval_url text NOT NULL,
          provider_request_id text NOT NULL,
          -- The approval payment's order and the token it creates, to match gateway events.
          provider_order_id text,
          provider_customer_id text,
          provider_token_id text,
          approval_expires_at timestamptz NOT NULL,
          activated_at timestamptz,
          ended_at timestamptz,
          end_reason text,
          created_by uuid NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now()
        );
        -- Data model: AutoPay runs only while active, and a member has one at a time.
        CREATE UNIQUE INDEX mandates_one_open ON mandates (member_id) WHERE status IN ('pending', 'active', 'paused');
        CREATE UNIQUE INDEX mandates_token ON mandates (provider_token_id) WHERE provider_token_id IS NOT NULL;
        CREATE INDEX mandates_order ON mandates (provider_order_id) WHERE provider_order_id IS NOT NULL;
        CREATE INDEX mandates_active ON mandates (gym_id) WHERE status = 'active';

        -- One debit per mandate per due date (rule 4). A debit is asked of the gateway
        -- once: if the answer is lost, the member pays by link instead of twice.
        CREATE TABLE mandate_debits (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          mandate_id uuid NOT NULL REFERENCES mandates(id),
          member_id uuid NOT NULL REFERENCES members(id),
          due_on date NOT NULL,
          amount_paise bigint NOT NULL CHECK (amount_paise > 0),
          status text NOT NULL DEFAULT 'requesting' CHECK (status IN ('requesting', 'requested', 'paid', 'failed')),
          provider_order_id text,
          failure_reason text,
          payment_id uuid REFERENCES payments(id),
          created_at timestamptz NOT NULL DEFAULT now(),
          settled_at timestamptz,
          UNIQUE (mandate_id, due_on)
        );
        CREATE INDEX mandate_debits_order ON mandate_debits (provider_order_id) WHERE provider_order_id IS NOT NULL;
        CREATE INDEX mandate_debits_unsettled ON mandate_debits (gym_id) WHERE status IN ('requesting', 'requested');

        -- MSG-6: the message details, encrypted, kept only until the message is delivered
        -- or SMS_FALLBACK_HOURS pass, so a failed WhatsApp message can go by SMS.
        ALTER TABLE messages ADD COLUMN fallback_params text;
        CREATE INDEX messages_sms_fallback ON messages (gym_id) WHERE fallback_params IS NOT NULL;
        """
        + gateway_rls("payment_links")
        + gateway_rls("mandates")
        + gateway_rls("mandate_debits")
    )


def downgrade() -> None:
    op.execute(
        """
        DROP INDEX messages_sms_fallback;
        ALTER TABLE messages DROP COLUMN fallback_params;
        DROP TABLE mandate_debits;
        DROP TABLE mandates;
        DROP TABLE payment_links;
        """
    )
