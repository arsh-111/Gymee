"""Gym fee payments, voids and refunds, numbered receipts (PAY-1 to PAY-5, PAY-8).

Revision ID: 0004
"""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def gym_rls(table: str) -> str:
    return f"""
        ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
        ALTER TABLE {table} FORCE ROW LEVEL SECURITY;
        CREATE POLICY {table}_scope ON {table} USING (gym_id = app_gym_id()) WITH CHECK (gym_id = app_gym_id());
    """


def append_only(table: str) -> str:
    # Rule 3: money records are never edited or deleted, even by a bug in the app.
    return f"""
        CREATE TRIGGER {table}_append_only BEFORE UPDATE OR DELETE ON {table}
          FOR EACH ROW EXECUTE FUNCTION forbid_change();
        REVOKE UPDATE, DELETE ON {table} FROM gymee_app;
    """


def upgrade() -> None:
    op.execute(
        """
        -- A renewal whose only payment was voided is cancelled; the earlier period is current again.
        ALTER TABLE memberships ADD COLUMN cancelled_at timestamptz;

        CREATE TABLE payments (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          member_id uuid NOT NULL REFERENCES members(id),
          membership_id uuid REFERENCES memberships(id),
          amount_paise bigint NOT NULL CHECK (amount_paise > 0),
          method text NOT NULL CHECK (method IN ('cash', 'upi', 'card', 'bank_transfer', 'online')),
          paid_on date NOT NULL,
          reference text,
          idempotency_key text NOT NULL,
          is_flagged boolean NOT NULL DEFAULT false,
          flag_reason text,
          recorded_by uuid,
          recorded_by_name text NOT NULL,
          note text,
          created_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (gym_id, idempotency_key)
        );
        -- Data model: a payment reference is unique.
        CREATE UNIQUE INDEX payments_reference ON payments (gym_id, reference) WHERE reference IS NOT NULL;
        CREATE INDEX payments_gym_paid_on ON payments (gym_id, paid_on DESC, created_at DESC);
        CREATE INDEX payments_member ON payments (gym_id, member_id, created_at DESC);
        CREATE INDEX payments_membership ON payments (membership_id);
        """
        + gym_rls("payments")
        + append_only("payments")
        + """
        -- PAY-8: voids and refunds are new rows; the payment itself never changes.
        CREATE TABLE payment_adjustments (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          payment_id uuid NOT NULL REFERENCES payments(id),
          kind text NOT NULL CHECK (kind IN ('void', 'refund')),
          amount_paise bigint NOT NULL CHECK (amount_paise > 0),
          method text,
          reason text NOT NULL,
          recorded_by uuid,
          recorded_by_name text NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now()
        );
        -- A payment can be voided once.
        CREATE UNIQUE INDEX payment_adjustments_one_void ON payment_adjustments (payment_id) WHERE kind = 'void';
        CREATE INDEX payment_adjustments_payment ON payment_adjustments (gym_id, payment_id);
        """
        + gym_rls("payment_adjustments")
        + append_only("payment_adjustments")
        + """
        -- Data model: receipt numbers run in order for each gym. The row is locked while
        -- a number is taken, so two payments at once never get the same number.
        CREATE TABLE receipt_counters (
          gym_id uuid PRIMARY KEY REFERENCES gyms(id),
          last_number int NOT NULL DEFAULT 0
        );
        """
        + gym_rls("receipt_counters")
        + """
        CREATE TABLE invoices (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          payment_id uuid NOT NULL UNIQUE REFERENCES payments(id),
          number int NOT NULL,
          number_text text NOT NULL,
          is_tax_invoice boolean NOT NULL,
          seller jsonb NOT NULL,
          buyer jsonb NOT NULL,
          lines jsonb NOT NULL,
          total_paise bigint NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (gym_id, number)
        );
        """
        + gym_rls("invoices")
        + append_only("invoices")
        + """
        -- The PDF is made by the worker after the payment commits (B3), so its file is
        -- recorded separately and the invoice row stays untouched.
        CREATE TABLE invoice_files (
          invoice_id uuid PRIMARY KEY REFERENCES invoices(id),
          gym_id uuid NOT NULL REFERENCES gyms(id),
          storage_key text NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now()
        );
        """
        + gym_rls("invoice_files")
    )


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE invoice_files;
        DROP TABLE invoices;
        DROP TABLE receipt_counters;
        DROP TABLE payment_adjustments;
        DROP TABLE payments;
        ALTER TABLE memberships DROP COLUMN cancelled_at;
        """
    )
