"""Trainer fees, diet plans and RFID cards (Release 2: TRN-2, TRN-4 to TRN-6, TRN-8,
APP-6, ATT-7, DSH-4).

Revision ID: 0013
"""

from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        -- TRN-2: what the gym pays the trainer. Fixed is whole paise a month; share is a
        -- whole percent of the training fees collected. TRN-4, TRN-5: the trainer's usual
        -- fee and period, and their own UPI ID for the payment QR code.
        ALTER TABLE trainers
          ADD COLUMN fixed_monthly_paise int CHECK (fixed_monthly_paise > 0),
          ADD COLUMN share_percent smallint CHECK (share_percent BETWEEN 1 AND 100),
          ADD COLUMN fee_paise int CHECK (fee_paise > 0),
          ADD COLUMN fee_months smallint CHECK (fee_months BETWEEN 1 AND 12),
          ADD COLUMN upi_id text;

        -- TRN-4, TRN-8: each trainee's own fee, period and first due date.
        ALTER TABLE engagements
          ADD COLUMN fee_paise int CHECK (fee_paise > 0),
          ADD COLUMN fee_months smallint CHECK (fee_months BETWEEN 1 AND 12),
          ADD COLUMN fee_starts_on date,
          DROP CONSTRAINT engagements_shares_check,
          ADD CONSTRAINT engagements_shares_check
            CHECK (shares <@ ARRAY['training', 'measurements', 'health', 'diet']);

        -- TRN-5: a training fee the trainer received. Kept apart from gym payments (Part
        -- A "Gym fee and trainer fee"), never edited or deleted (rule 3); a mistake is
        -- voided in trainer_payment_voids. The receipt number counts per trainer.
        CREATE TABLE trainer_payments (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          trainer_id uuid NOT NULL REFERENCES trainers(id),
          engagement_id uuid NOT NULL REFERENCES engagements(id),
          member_id uuid NOT NULL REFERENCES members(id),
          amount_paise int NOT NULL CHECK (amount_paise > 0),
          method text NOT NULL CHECK (method IN ('cash', 'upi')),
          reference text,
          paid_on date NOT NULL,
          period_starts_on date NOT NULL,
          period_ends_on date NOT NULL CHECK (period_ends_on >= period_starts_on),
          receipt_no int NOT NULL,
          idempotency_key text NOT NULL UNIQUE,
          recorded_by uuid NOT NULL REFERENCES users(id),
          created_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (trainer_id, receipt_no)
        );
        CREATE INDEX trainer_payments_engagement ON trainer_payments (gym_id, engagement_id, period_ends_on);
        CREATE INDEX trainer_payments_paid ON trainer_payments (gym_id, paid_on);
        ALTER TABLE trainer_payments ENABLE ROW LEVEL SECURITY;
        ALTER TABLE trainer_payments FORCE ROW LEVEL SECURITY;
        CREATE POLICY trainer_payments_scope ON trainer_payments
          USING (gym_id = app_gym_id()) WITH CHECK (gym_id = app_gym_id());
        CREATE TRIGGER trainer_payments_append_only BEFORE UPDATE OR DELETE ON trainer_payments
          FOR EACH ROW EXECUTE FUNCTION forbid_change();
        REVOKE UPDATE, DELETE ON trainer_payments FROM gymee_app;

        CREATE TABLE trainer_payment_voids (
          payment_id uuid PRIMARY KEY REFERENCES trainer_payments(id),
          gym_id uuid NOT NULL REFERENCES gyms(id),
          reason text NOT NULL,
          voided_by uuid NOT NULL REFERENCES users(id),
          voided_at timestamptz NOT NULL DEFAULT now()
        );
        ALTER TABLE trainer_payment_voids ENABLE ROW LEVEL SECURITY;
        ALTER TABLE trainer_payment_voids FORCE ROW LEVEL SECURITY;
        CREATE POLICY trainer_payment_voids_scope ON trainer_payment_voids
          USING (gym_id = app_gym_id()) WITH CHECK (gym_id = app_gym_id());
        CREATE TRIGGER trainer_payment_voids_append_only BEFORE UPDATE OR DELETE ON trainer_payment_voids
          FOR EACH ROW EXECUTE FUNCTION forbid_change();
        REVOKE UPDATE, DELETE ON trainer_payment_voids FROM gymee_app;

        -- APP-6: the person's food preference, allergies and foods avoided (Part A
        -- "Member"). Theirs; an accepted trainer reads them only when shared ('diet').
        CREATE TABLE diet_preferences (
          user_id uuid PRIMARY KEY REFERENCES users(id),
          food_preference text NOT NULL CHECK (food_preference IN ('vegetarian', 'eggetarian', 'non_vegetarian', 'vegan')),
          allergies text NOT NULL DEFAULT '',
          foods_avoided text NOT NULL DEFAULT '',
          updated_at timestamptz NOT NULL DEFAULT now()
        );
        ALTER TABLE diet_preferences ENABLE ROW LEVEL SECURITY;
        ALTER TABLE diet_preferences FORCE ROW LEVEL SECURITY;
        CREATE POLICY diet_preferences_own ON diet_preferences
          USING (user_id = app_user_id()) WITH CHECK (user_id = app_user_id());
        CREATE POLICY diet_preferences_trainer ON diet_preferences FOR SELECT USING (trainer_can_read(user_id, 'diet'));

        -- APP-6: a diet plan from the trainer; each save is a new version, the newest
        -- shows. Like assignments, part of the person's history after the trainer goes.
        -- meals: [{meal, foods, note}]
        CREATE TABLE diet_plans (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          engagement_id uuid NOT NULL REFERENCES engagements(id),
          user_id uuid NOT NULL REFERENCES users(id),
          trainer_name text NOT NULL,
          meals jsonb NOT NULL,
          note text,
          created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX diet_plans_user ON diet_plans (user_id, created_at DESC);
        CREATE INDEX diet_plans_engagement ON diet_plans (engagement_id, created_at DESC);
        ALTER TABLE diet_plans ENABLE ROW LEVEL SECURITY;
        ALTER TABLE diet_plans FORCE ROW LEVEL SECURITY;
        CREATE POLICY diet_plans_own ON diet_plans USING (user_id = app_user_id()) WITH CHECK (user_id = app_user_id());
        CREATE POLICY diet_plans_trainer ON diet_plans
          USING (trainer_has_engagement(engagement_id)) WITH CHECK (trainer_has_engagement(engagement_id));

        -- ATT-7: an RFID card is a credential like a printed card; only its hash is kept.
        -- A printed card's random code is never reused; an RFID card can be unlinked and
        -- given out again, so it is unique only while active.
        ALTER TABLE member_credentials DROP CONSTRAINT member_credentials_kind_check,
          ADD CONSTRAINT member_credentials_kind_check CHECK (kind IN ('qr_key', 'card', 'rfid')),
          DROP CONSTRAINT member_credentials_check1,
          ADD CONSTRAINT member_credentials_check1 CHECK ((kind IN ('card', 'rfid')) = (card_hash IS NOT NULL));
        DROP INDEX member_credentials_card;
        CREATE UNIQUE INDEX member_credentials_card ON member_credentials (gym_id, card_hash)
          WHERE card_hash IS NOT NULL AND (kind = 'card' OR cancelled_at IS NULL);
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DELETE FROM member_credentials WHERE kind = 'rfid';
        DROP INDEX member_credentials_card;
        CREATE UNIQUE INDEX member_credentials_card ON member_credentials (gym_id, card_hash)
          WHERE card_hash IS NOT NULL;
        ALTER TABLE member_credentials DROP CONSTRAINT member_credentials_kind_check,
          ADD CONSTRAINT member_credentials_kind_check CHECK (kind IN ('qr_key', 'card')),
          DROP CONSTRAINT member_credentials_check1,
          ADD CONSTRAINT member_credentials_check1 CHECK ((kind = 'card') = (card_hash IS NOT NULL));
        DROP TABLE diet_plans;
        DROP TABLE diet_preferences;
        DROP TABLE trainer_payment_voids;
        DROP TABLE trainer_payments;
        UPDATE engagements SET shares = array_remove(shares, 'diet');
        ALTER TABLE engagements DROP CONSTRAINT engagements_shares_check,
          ADD CONSTRAINT engagements_shares_check CHECK (shares <@ ARRAY['training', 'measurements', 'health']),
          DROP COLUMN fee_starts_on, DROP COLUMN fee_months, DROP COLUMN fee_paise;
        ALTER TABLE trainers DROP COLUMN upi_id, DROP COLUMN fee_months, DROP COLUMN fee_paise,
          DROP COLUMN share_percent, DROP COLUMN fixed_monthly_paise;
        """
    )
