"""Exercise library, reviewed templates, schedules, workout logs and body measurements
(EXL-1 to EXL-13, USR-10 to USR-13, APP-4, APP-7).

Revision ID: 0009
"""

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        -- EXL-1 to EXL-13: the platform's exercise library. It belongs to no gym. Everything
        -- about an exercise (text, muscles, joint-angle movement, equipment) is data in
        -- `content`, checked by a schema, so a correction needs no release (EXL-9).
        CREATE TABLE exercises (
          id uuid PRIMARY KEY,
          slug text NOT NULL UNIQUE CHECK (slug ~ '^[a-z0-9-]+$'),
          content jsonb NOT NULL,
          -- EXL-9: a correction to an approved exercise waits here. People keep seeing the
          -- approved version until a trainer approves the change.
          draft jsonb,
          status text NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting', 'approved')),
          approved_by uuid REFERENCES users(id),
          approved_at timestamptz,
          updated_at timestamptz NOT NULL DEFAULT now(),
          version int NOT NULL DEFAULT 1,
          CHECK ((status = 'approved') = (approved_by IS NOT NULL AND approved_at IS NOT NULL))
        );
        -- Rule 7: exercises stay hidden until a trainer approves them. Only the platform
        -- (administrator, loader) and reviewers read or change waiting ones.
        ALTER TABLE exercises ENABLE ROW LEVEL SECURITY;
        ALTER TABLE exercises FORCE ROW LEVEL SECURITY;
        CREATE POLICY exercises_read ON exercises FOR SELECT
          USING (status = 'approved' OR app_scope() IN ('platform', 'reviewer'));
        CREATE POLICY exercises_insert ON exercises FOR INSERT
          WITH CHECK (app_scope() IN ('platform', 'reviewer'));
        CREATE POLICY exercises_update ON exercises FOR UPDATE
          USING (app_scope() IN ('platform', 'reviewer'))
          WITH CHECK (app_scope() IN ('platform', 'reviewer'));

        -- USR-10, APP-7: weekly templates, reviewed like exercises. Each day lists movement
        -- patterns that the schedule rules fill from the library.
        CREATE TABLE schedule_templates (
          id uuid PRIMARY KEY,
          slug text NOT NULL UNIQUE CHECK (slug ~ '^[a-z0-9-]+$'),
          content jsonb NOT NULL,
          status text NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting', 'approved')),
          approved_by uuid REFERENCES users(id),
          approved_at timestamptz,
          updated_at timestamptz NOT NULL DEFAULT now(),
          CHECK ((status = 'approved') = (approved_by IS NOT NULL AND approved_at IS NOT NULL))
        );
        ALTER TABLE schedule_templates ENABLE ROW LEVEL SECURITY;
        ALTER TABLE schedule_templates FORCE ROW LEVEL SECURITY;
        CREATE POLICY schedule_templates_read ON schedule_templates FOR SELECT
          USING (status = 'approved' OR app_scope() IN ('platform', 'reviewer'));
        CREATE POLICY schedule_templates_insert ON schedule_templates FOR INSERT
          WITH CHECK (app_scope() IN ('platform', 'reviewer'));
        CREATE POLICY schedule_templates_update ON schedule_templates FOR UPDATE
          USING (app_scope() IN ('platform', 'reviewer'))
          WITH CHECK (app_scope() IN ('platform', 'reviewer'));

        -- USR-10, USR-11: the person's weekly schedule. Personal (B4): one per person.
        CREATE TABLE schedules (
          user_id uuid PRIMARY KEY REFERENCES users(id),
          name text NOT NULL,
          source text NOT NULL CHECK (source IN ('suggested', 'template', 'own')),
          -- [{name, items: [{exercise (slug), sets, reps or seconds, rest_s}]}], in training order
          days jsonb NOT NULL,
          updated_at timestamptz NOT NULL DEFAULT now(),
          version int NOT NULL DEFAULT 1
        );
        ALTER TABLE schedules ENABLE ROW LEVEL SECURITY;
        ALTER TABLE schedules FORCE ROW LEVEL SECURITY;
        CREATE POLICY schedules_scope ON schedules
          USING (user_id = app_user_id()) WITH CHECK (user_id = app_user_id());

        -- USR-12: workout logs. The id is made on the phone, so a log uploaded twice after
        -- being offline is still one workout (rule 4). Weights are whole grams.
        CREATE TABLE workouts (
          id uuid PRIMARY KEY,
          user_id uuid NOT NULL REFERENCES users(id),
          performed_on date NOT NULL,
          day_name text,
          -- [{exercise (slug), reps, seconds, weight_g}], in the order they were done
          sets jsonb NOT NULL,
          finished_at timestamptz,
          updated_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX workouts_user_day ON workouts (user_id, performed_on DESC);
        ALTER TABLE workouts ENABLE ROW LEVEL SECURITY;
        ALTER TABLE workouts FORCE ROW LEVEL SECURITY;
        CREATE POLICY workouts_scope ON workouts
          USING (user_id = app_user_id()) WITH CHECK (user_id = app_user_id());

        -- APP-4: weight and measurements, one entry per day. Whole grams and millimetres.
        CREATE TABLE body_measurements (
          user_id uuid NOT NULL REFERENCES users(id),
          measured_on date NOT NULL,
          weight_g int CHECK (weight_g BETWEEN 20000 AND 400000),
          waist_mm int CHECK (waist_mm BETWEEN 300 AND 2500),
          chest_mm int CHECK (chest_mm BETWEEN 300 AND 2500),
          arm_mm int CHECK (arm_mm BETWEEN 100 AND 1000),
          hips_mm int CHECK (hips_mm BETWEEN 300 AND 2500),
          thigh_mm int CHECK (thigh_mm BETWEEN 200 AND 1500),
          updated_at timestamptz NOT NULL DEFAULT now(),
          PRIMARY KEY (user_id, measured_on)
        );
        ALTER TABLE body_measurements ENABLE ROW LEVEL SECURITY;
        ALTER TABLE body_measurements FORCE ROW LEVEL SECURITY;
        CREATE POLICY body_measurements_scope ON body_measurements
          USING (user_id = app_user_id()) WITH CHECK (user_id = app_user_id());

        -- EXL-8: a reviewer's approval is audited like the platform's own changes. Gym
        -- entries are unchanged; library entries carry no gym.
        DROP POLICY audit_entries_scope ON audit_entries;
        CREATE POLICY audit_entries_scope ON audit_entries
          USING (gym_id = app_gym_id() OR (gym_id IS NULL AND app_scope() IN ('platform', 'reviewer')))
          WITH CHECK (gym_id = app_gym_id() OR (gym_id IS NULL AND app_scope() IN ('platform', 'reviewer')));
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP POLICY audit_entries_scope ON audit_entries;
        CREATE POLICY audit_entries_scope ON audit_entries
          USING (gym_id = app_gym_id() OR (gym_id IS NULL AND app_scope() = 'platform'))
          WITH CHECK (gym_id = app_gym_id() OR (gym_id IS NULL AND app_scope() = 'platform'));
        DROP TABLE body_measurements;
        DROP TABLE workouts;
        DROP TABLE schedules;
        DROP TABLE schedule_templates;
        DROP TABLE exercises;
        """
    )
