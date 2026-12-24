"""Trainers: profiles, engagements with sharing choices, assignments, tasks and templates
(TRN-1, TRN-3, TRN-7, TRN-9 to TRN-13, APP-5, USR-14).

Revision ID: 0011
"""

from alembic import op

revision = "0011"
down_revision = "0010"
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
        -- TRN-1, TRN-9: the owner adds a trainer; the trainer completes the rest after
        -- accepting the invitation. The pay arrangement starts as none (TRN-2, Release 2).
        CREATE TABLE trainers (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          user_id uuid REFERENCES users(id),
          name text NOT NULL,
          mobile text NOT NULL,
          speciality text NOT NULL,
          joined_on date NOT NULL,
          pay_arrangement text NOT NULL DEFAULT 'none' CHECK (pay_arrangement IN ('none', 'fixed', 'share', 'both')),
          introduction text,
          photo_key text,
          experience_years smallint CHECK (experience_years BETWEEN 0 AND 60),
          languages text[] NOT NULL DEFAULT '{}',
          available_hours text,
          gender text CHECK (gender IN ('female', 'male', 'other')),
          emergency_name text,
          emergency_mobile text,
          -- [{name, issuer, expires_on}]; files come later.
          certificates jsonb NOT NULL DEFAULT '[]',
          profile_completed_at timestamptz,
          left_at timestamptz,
          created_by uuid,
          created_at timestamptz NOT NULL DEFAULT now(),
          version int NOT NULL DEFAULT 1
        );
        CREATE UNIQUE INDEX trainers_mobile ON trainers (gym_id, mobile) WHERE left_at IS NULL;
        CREATE UNIQUE INDEX trainers_user ON trainers (gym_id, user_id) WHERE left_at IS NULL;
        """
        + gym_rls("trainers")
        + """
        -- TRN-3, USR-14: a trainer asks, the member accepts and chooses what to share. A
        -- member has at most one trainer at a time, and one open request per trainer.
        CREATE TABLE engagements (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          trainer_id uuid NOT NULL REFERENCES trainers(id),
          member_id uuid NOT NULL REFERENCES members(id),
          user_id uuid NOT NULL REFERENCES users(id),
          status text NOT NULL CHECK (status IN ('proposed', 'active', 'declined', 'ended')),
          shares text[] NOT NULL DEFAULT '{}' CHECK (shares <@ ARRAY['training', 'measurements', 'health']),
          proposed_at timestamptz NOT NULL,
          accepted_at timestamptz,
          ended_at timestamptz,
          end_reason text CHECK (end_reason IN ('member', 'trainer', 'trainer_left', 'member_left', 'moved')),
          version int NOT NULL DEFAULT 1
        );
        CREATE UNIQUE INDEX engagements_one_open ON engagements (gym_id, trainer_id, member_id)
          WHERE status IN ('proposed', 'active');
        CREATE UNIQUE INDEX engagements_one_trainer ON engagements (gym_id, member_id) WHERE status = 'active';
        CREATE INDEX engagements_user ON engagements (user_id, status);
        """
        + gym_rls("engagements")
        + """
        -- B4: a trainer reads a person's shared training data only through an accepted,
        -- active engagement in the gym they act in. Runs as the owner role, so it checks
        -- the caller's own gym and user itself.
        CREATE FUNCTION trainer_can_read(p_user_id uuid, p_share text) RETURNS boolean
          LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
          $$ SELECT EXISTS (
               SELECT 1 FROM engagements e JOIN trainers t ON t.id = e.trainer_id
               WHERE e.user_id = p_user_id AND e.status = 'active' AND p_share = ANY (e.shares)
                 AND e.gym_id = app_gym_id() AND t.user_id = app_user_id() AND t.left_at IS NULL) $$;

        -- The trainer of an active engagement, acting in its gym.
        CREATE FUNCTION trainer_has_engagement(p_engagement_id uuid) RETURNS boolean
          LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
          $$ SELECT EXISTS (
               SELECT 1 FROM engagements e JOIN trainers t ON t.id = e.trainer_id
               WHERE e.id = p_engagement_id AND e.status = 'active'
                 AND e.gym_id = app_gym_id() AND t.user_id = app_user_id() AND t.left_at IS NULL) $$;

        REVOKE ALL ON FUNCTION trainer_can_read(uuid, text), trainer_has_engagement(uuid) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION trainer_can_read(uuid, text), trainer_has_engagement(uuid) TO gymee_app;

        -- Read-only additions to the person's own policies (phase 8 and 9 tables).
        CREATE POLICY schedules_trainer ON schedules FOR SELECT USING (trainer_can_read(user_id, 'training'));
        CREATE POLICY workouts_trainer ON workouts FOR SELECT USING (trainer_can_read(user_id, 'training'));
        CREATE POLICY body_measurements_trainer ON body_measurements FOR SELECT
          USING (trainer_can_read(user_id, 'measurements'));
        CREATE POLICY fitness_profiles_trainer ON fitness_profiles FOR SELECT USING (trainer_can_read(user_id, 'health'));

        -- TRN-10 to TRN-12, APP-5: one exercise or task from a trainer. Part of the
        -- person's history, kept when the engagement ends; the trainer sees it only while
        -- the engagement is active. Weights are whole grams.
        CREATE TABLE assignments (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          engagement_id uuid NOT NULL REFERENCES engagements(id),
          user_id uuid NOT NULL REFERENCES users(id),
          trainer_name text NOT NULL,
          kind text NOT NULL CHECK (kind IN ('exercise', 'task')),
          exercise text,
          sets smallint CHECK (sets BETWEEN 1 AND 20),
          reps smallint CHECK (reps BETWEEN 1 AND 100),
          seconds smallint CHECK (seconds BETWEEN 5 AND 3600),
          weight_g int CHECK (weight_g BETWEEN 0 AND 500000),
          title text,
          note text,
          due_on date NOT NULL,
          done_at timestamptz,
          comment text,
          batch_id uuid NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now(),
          CHECK ((kind = 'exercise') = (exercise IS NOT NULL)),
          CHECK ((kind = 'task') = (title IS NOT NULL))
        );
        CREATE INDEX assignments_user ON assignments (user_id, due_on);
        CREATE INDEX assignments_engagement ON assignments (gym_id, engagement_id, due_on);
        ALTER TABLE assignments ENABLE ROW LEVEL SECURITY;
        ALTER TABLE assignments FORCE ROW LEVEL SECURITY;
        CREATE POLICY assignments_own ON assignments
          USING (user_id = app_user_id()) WITH CHECK (user_id = app_user_id());
        CREATE POLICY assignments_trainer ON assignments
          USING (trainer_has_engagement(engagement_id)) WITH CHECK (trainer_has_engagement(engagement_id));

        -- TRN-13: a trainer's set of exercises, assigned to several trainees at once.
        -- [{exercise, sets, reps or seconds, weight_g, weekday, note}]
        CREATE TABLE assignment_templates (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          trainer_id uuid NOT NULL REFERENCES trainers(id),
          name text NOT NULL,
          items jsonb NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX assignment_templates_trainer ON assignment_templates (gym_id, trainer_id);
        """
        + gym_rls("assignment_templates")
    )


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE assignment_templates;
        DROP TABLE assignments;
        DROP POLICY fitness_profiles_trainer ON fitness_profiles;
        DROP POLICY body_measurements_trainer ON body_measurements;
        DROP POLICY workouts_trainer ON workouts;
        DROP POLICY schedules_trainer ON schedules;
        DROP FUNCTION trainer_has_engagement(uuid);
        DROP FUNCTION trainer_can_read(uuid, text);
        DROP TABLE engagements;
        DROP TABLE trainers;
        """
    )
