"""Accounts and gyms: users, one-time codes, sessions, consents, gyms, roles,
invitations, audit log and rate limits.

Revision ID: 0002
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def rls(table: str, using: str, check: str | None = None) -> str:
    """Enable and force row-level security with one policy (B4)."""
    return f"""
        ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
        ALTER TABLE {table} FORCE ROW LEVEL SECURITY;
        CREATE POLICY {table}_scope ON {table} USING ({using}) WITH CHECK ({check or using});
    """


def upgrade() -> None:
    op.execute(
        """
        -- USR-1: one person, one account, identified by mobile number.
        CREATE TABLE users (
          id uuid PRIMARY KEY,
          mobile text NOT NULL UNIQUE,
          name text NOT NULL,
          email text,
          date_of_birth date,
          password_hash text,
          photo_key text,
          is_platform_admin boolean NOT NULL DEFAULT false,
          is_exercise_reviewer boolean NOT NULL DEFAULT false,
          promo_opt_out boolean NOT NULL DEFAULT false,
          deleted_at timestamptz,
          created_at timestamptz NOT NULL DEFAULT now(),
          version int NOT NULL DEFAULT 1
        );
        """
        + rls("users", "id = app_user_id()")
        + """
        -- No personal data: the mobile number is stored only as a keyed hash.
        CREATE TABLE otp_codes (
          id uuid PRIMARY KEY,
          mobile_hash text NOT NULL,
          purpose text NOT NULL,
          code_hash text NOT NULL,
          attempts int NOT NULL DEFAULT 0,
          expires_at timestamptz NOT NULL,
          consumed_at timestamptz,
          created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX otp_codes_lookup ON otp_codes (mobile_hash, purpose, created_at DESC);

        CREATE TABLE rate_limit_hits (
          bucket text NOT NULL,
          key_hash text NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX rate_limit_hits_lookup ON rate_limit_hits (bucket, key_hash, created_at DESC);

        CREATE TABLE sessions (
          id uuid PRIMARY KEY,
          user_id uuid NOT NULL REFERENCES users(id),
          refresh_hash text NOT NULL,
          previous_refresh_hash text,
          expires_at timestamptz NOT NULL,
          revoked_at timestamptz,
          created_at timestamptz NOT NULL DEFAULT now(),
          last_used_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX sessions_user ON sessions (user_id);
        """
        + rls("sessions", "user_id = app_user_id()")
        + """
        -- AUTH-2: a device that passed the one-time code once is trusted for staff logins.
        CREATE TABLE trusted_devices (
          user_id uuid NOT NULL REFERENCES users(id),
          device_hash text NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now(),
          PRIMARY KEY (user_id, device_hash)
        );
        """
        + rls("trusted_devices", "user_id = app_user_id()")
        + """
        -- B11: consent per purpose, with the notice version and time.
        CREATE TABLE consents (
          id uuid PRIMARY KEY,
          user_id uuid NOT NULL REFERENCES users(id),
          purpose text NOT NULL,
          notice_version text NOT NULL,
          given_at timestamptz NOT NULL,
          withdrawn_at timestamptz,
          given_by_parent_name text
        );
        CREATE UNIQUE INDEX consents_one_open ON consents (user_id, purpose) WHERE withdrawn_at IS NULL;
        """
        + rls("consents", "user_id = app_user_id()")
        + """
        CREATE TABLE gyms (
          id uuid PRIMARY KEY,
          code text NOT NULL UNIQUE,
          name text NOT NULL,
          city text NOT NULL,
          state text NOT NULL,
          status text NOT NULL DEFAULT 'setup' CHECK (status IN ('setup', 'active', 'suspended')),
          timezone text NOT NULL DEFAULT 'Asia/Kolkata',
          address text,
          contact_number text,
          receipt_name text,
          receipt_prefix text,
          gst_number text,
          upi_id text,
          latitude double precision,
          longitude double precision,
          checkin_radius_m int NOT NULL DEFAULT 100 CHECK (checkin_radius_m BETWEEN 50 AND 300),
          is_location_checkin_on boolean NOT NULL DEFAULT true,
          opens_at time NOT NULL DEFAULT '06:00',
          closes_at time NOT NULL DEFAULT '22:00',
          closed_weekdays smallint[] NOT NULL DEFAULT '{6}',
          reminder_days smallint[] NOT NULL DEFAULT '{7,3,0}',
          inactive_after_days int NOT NULL DEFAULT 30 CHECK (inactive_after_days > 0),
          regular_percent int NOT NULL DEFAULT 60,
          irregular_percent int NOT NULL DEFAULT 30,
          join_code text UNIQUE,
          is_join_code_on boolean NOT NULL DEFAULT true,
          setup_completed_at timestamptz,
          suspended_at timestamptz,
          created_at timestamptz NOT NULL DEFAULT now(),
          version int NOT NULL DEFAULT 1
        );

        CREATE TABLE gym_roles (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          user_id uuid NOT NULL REFERENCES users(id),
          role text NOT NULL CHECK (role IN ('owner', 'front_desk', 'trainer', 'member')),
          -- The gym's copy of the name and number, so staff lists never read users.
          display_name text NOT NULL,
          mobile text NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now(),
          revoked_at timestamptz
        );
        CREATE UNIQUE INDEX gym_roles_one_open ON gym_roles (gym_id, user_id, role) WHERE revoked_at IS NULL;
        CREATE INDEX gym_roles_user ON gym_roles (user_id);
        """
        # A person sees their own roles in every gym, so they can switch gyms.
        + rls("gym_roles", "gym_id = app_gym_id() OR user_id = app_user_id()", "gym_id = app_gym_id()")
        # The gym's own row, or the name of a gym the person belongs to.
        + rls(
            "gyms",
            "id = app_gym_id() OR id IN (SELECT gym_id FROM gym_roles"
            " WHERE user_id = app_user_id() AND revoked_at IS NULL)",
            "id = app_gym_id()",
        )
        + """
        -- GYM-4: works once and expires; the token is stored only as a hash.
        CREATE TABLE invitations (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          mobile text NOT NULL,
          name text NOT NULL,
          role text NOT NULL CHECK (role IN ('owner', 'front_desk', 'trainer', 'member')),
          token_hash text NOT NULL UNIQUE,
          subject_id uuid,
          expires_at timestamptz NOT NULL,
          used_at timestamptz,
          revoked_at timestamptz,
          created_by uuid,
          created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX invitations_gym ON invitations (gym_id, mobile);
        """
        + rls("invitations", "gym_id = app_gym_id()")
        + """
        -- NFR-8: who changed what, with old and new values. Added, never edited.
        CREATE TABLE audit_entries (
          id uuid PRIMARY KEY,
          gym_id uuid,
          actor_user_id uuid,
          action text NOT NULL,
          entity text NOT NULL,
          entity_id text,
          before jsonb,
          after jsonb,
          reason text,
          created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX audit_entries_gym ON audit_entries (gym_id, created_at DESC);
        CREATE TRIGGER audit_entries_append_only BEFORE UPDATE OR DELETE ON audit_entries
          FOR EACH ROW EXECUTE FUNCTION forbid_change();
        REVOKE UPDATE, DELETE ON audit_entries FROM gymee_app;
        """
        + rls(
            "audit_entries",
            "gym_id = app_gym_id() OR (gym_id IS NULL AND app_scope() = 'platform')",
        )
        + """
        -- B4: the few lookups that cross gyms are small named functions. They run as
        -- the owner role and return only what the caller needs.
        CREATE FUNCTION user_id_for_mobile(p_mobile text) RETURNS uuid
          LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
          $$ SELECT id FROM users WHERE mobile = p_mobile AND deleted_at IS NULL $$;

        CREATE FUNCTION gym_id_for_code(p_code text) RETURNS uuid
          LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
          $$ SELECT id FROM gyms WHERE code = p_code $$;

        CREATE FUNCTION invitation_gym_id(p_token_hash text) RETURNS uuid
          LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
          $$ SELECT gym_id FROM invitations WHERE token_hash = p_token_hash $$;

        -- For the platform administrator's list and the worker's daily jobs: ids and
        -- names only, never members or money.
        CREATE FUNCTION platform_gyms()
          RETURNS TABLE (id uuid, code text, name text, city text, state text, status text, created_at timestamptz)
          LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
          $$ SELECT id, code, name, city, state, status, created_at FROM gyms ORDER BY created_at $$;

        -- A user who holds a staff role anywhere must sign in with a password (AUTH-2).
        CREATE FUNCTION user_has_staff_role(p_user_id uuid) RETURNS boolean
          LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
          $$ SELECT EXISTS (SELECT 1 FROM gym_roles WHERE user_id = p_user_id
                 AND role IN ('owner', 'front_desk') AND revoked_at IS NULL) $$;

        -- AUTH-5: the owner ends every session of someone who holds or held a role in
        -- the owner's own gym, and nobody else's.
        CREATE FUNCTION revoke_user_sessions(p_user_id uuid, p_gym_id uuid) RETURNS int
          LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
        DECLARE revoked int;
        BEGIN
          IF p_gym_id IS DISTINCT FROM app_gym_id() OR NOT EXISTS (
               SELECT 1 FROM gym_roles WHERE user_id = p_user_id AND gym_id = p_gym_id) THEN
            RAISE EXCEPTION 'that person has no role in this gym' USING ERRCODE = 'insufficient_privilege';
          END IF;
          UPDATE sessions SET revoked_at = now() WHERE user_id = p_user_id AND revoked_at IS NULL;
          GET DIAGNOSTICS revoked = ROW_COUNT;
          RETURN revoked;
        END $$;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP FUNCTION revoke_user_sessions(uuid, uuid);
        DROP FUNCTION user_has_staff_role(uuid);
        DROP FUNCTION platform_gyms();
        DROP FUNCTION invitation_gym_id(text);
        DROP FUNCTION gym_id_for_code(text);
        DROP FUNCTION user_id_for_mobile(text);
        DROP TABLE audit_entries;
        DROP TABLE invitations;
        DROP TABLE gyms CASCADE;
        DROP TABLE gym_roles;
        DROP TABLE consents;
        DROP TABLE trusted_devices;
        DROP TABLE sessions;
        DROP TABLE rate_limit_hits;
        DROP TABLE otp_codes;
        DROP TABLE users;
        """
    )
