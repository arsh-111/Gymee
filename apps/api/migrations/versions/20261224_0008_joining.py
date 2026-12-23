"""Joining a gym by code, declining an invitation, and the five questions
(USR-3 to USR-8, USR-10, USR-15).

Revision ID: 0008
"""

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        -- USR-3, USR-4: a person asks to join a gym with its code. The gym sees only what
        -- the person chose to share here, never the account itself.
        CREATE TABLE join_requests (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          user_id uuid NOT NULL REFERENCES users(id),
          route text NOT NULL CHECK (route IN ('code', 'link')),
          name text NOT NULL,
          mobile text NOT NULL,
          date_of_birth date,
          status text NOT NULL DEFAULT 'open'
            CHECK (status IN ('open', 'approved', 'declined', 'cancelled', 'expired')),
          expires_at timestamptz NOT NULL,
          member_id uuid,
          decided_by uuid,
          decided_at timestamptz,
          created_at timestamptz NOT NULL DEFAULT now()
        );
        -- B4: one open request per person and gym.
        CREATE UNIQUE INDEX join_requests_one_open ON join_requests (gym_id, user_id) WHERE status = 'open';
        CREATE INDEX join_requests_gym ON join_requests (gym_id, status, created_at);
        CREATE INDEX join_requests_user ON join_requests (user_id, created_at DESC);
        ALTER TABLE join_requests ENABLE ROW LEVEL SECURITY;
        ALTER TABLE join_requests FORCE ROW LEVEL SECURITY;
        -- The gym's staff see the gym's requests; the person sees their own, in any gym.
        CREATE POLICY join_requests_scope ON join_requests
          USING (gym_id = app_gym_id() OR user_id = app_user_id())
          WITH CHECK (gym_id = app_gym_id() OR user_id = app_user_id());

        -- B4: finding a gym by its join code crosses gyms, so it is a named function.
        -- A switched-off code, or a gym not open for members, finds nothing (USR-5).
        CREATE FUNCTION gym_for_join_code(p_code text)
          RETURNS TABLE (id uuid, name text, city text, state text)
          LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
          $$ SELECT id, name, city, state FROM gyms
              WHERE join_code = p_code AND is_join_code_on AND status = 'active' $$;

        -- The person's own requests with each gym's name, which they cannot read from
        -- gyms until they belong to it.
        CREATE FUNCTION own_join_requests()
          RETURNS TABLE (id uuid, gym_id uuid, gym_name text, gym_city text, status text,
                         expires_at timestamptz, created_at timestamptz, decided_at timestamptz)
          LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
          $$ SELECT r.id, r.gym_id, g.name, g.city, r.status, r.expires_at, r.created_at, r.decided_at
               FROM join_requests r JOIN gyms g ON g.id = r.gym_id
              WHERE r.user_id = app_user_id()
              ORDER BY r.created_at DESC LIMIT 20 $$;

        -- Edge case "staff type the wrong mobile number": the stranger declines.
        ALTER TABLE invitations ADD COLUMN declined_at timestamptz;

        -- USR-10: the five questions. A personal table (B4): only the person reads it, so
        -- staff can never see the health answers (B11). Trainers join in phase 10.
        CREATE TABLE fitness_profiles (
          user_id uuid PRIMARY KEY REFERENCES users(id),
          goal text NOT NULL CHECK (goal IN ('lose_weight', 'build_muscle', 'general_fitness', 'strength')),
          experience text NOT NULL CHECK (experience IN ('new', 'under_a_year', 'over_a_year')),
          days_per_week smallint NOT NULL CHECK (days_per_week BETWEEN 1 AND 7),
          equipment text NOT NULL CHECK (equipment IN ('full_gym', 'dumbbells', 'none')),
          -- Health answers, kept only with health_data consent; otherwise 'prefer_not_to_say'.
          conditions text[] NOT NULL,
          updated_at timestamptz NOT NULL DEFAULT now(),
          version int NOT NULL DEFAULT 1
        );
        ALTER TABLE fitness_profiles ENABLE ROW LEVEL SECURITY;
        ALTER TABLE fitness_profiles FORCE ROW LEVEL SECURITY;
        CREATE POLICY fitness_profiles_scope ON fitness_profiles
          USING (user_id = app_user_id()) WITH CHECK (user_id = app_user_id());
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE fitness_profiles;
        ALTER TABLE invitations DROP COLUMN declined_at;
        DROP FUNCTION own_join_requests();
        DROP FUNCTION gym_for_join_code(text);
        DROP TABLE join_requests;
        """
    )
