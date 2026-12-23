"""Entrance devices, member credentials and device sync (ATT-1 to ATT-14, MEM-8, AUTH-6).

Revision ID: 0007
"""

from alembic import op

revision = "0007"
down_revision = "0006"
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
        -- AUTH-6: an entrance device signs in with its own token, which can only check
        -- members in. Only the token's hash is kept. ATT-14: the owner can cancel it.
        CREATE TABLE devices (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          name text NOT NULL,
          token_hash text NOT NULL UNIQUE,
          status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'cancelled')),
          app_version text,
          last_sync_at timestamptz,
          -- Server time minus device time at the last sync (B8 "wrong clock").
          clock_offset_ms bigint,
          pending_scans int,
          created_by uuid,
          created_at timestamptz NOT NULL DEFAULT now(),
          cancelled_at timestamptz,
          cancelled_by_name text
        );
        """
        + gym_rls("devices")
        + """
        -- The device has no gym until its token is read, so this one lookup crosses gyms.
        CREATE FUNCTION device_for_token(p_token_hash text)
          RETURNS TABLE (id uuid, gym_id uuid, name text, status text, gym_status text, timezone text)
          LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
          $$ SELECT d.id, d.gym_id, d.name, d.status, g.status, g.timezone
               FROM devices d JOIN gyms g ON g.id = d.gym_id WHERE d.token_hash = p_token_hash $$;

        -- A member's QR public key (the private key never leaves their phone) or a
        -- printed card, kept only as a hash (B8). One active of each kind per member;
        -- replacing one cancels the old one at once (MEM-8).
        CREATE TABLE member_credentials (
          id uuid PRIMARY KEY,
          gym_id uuid NOT NULL REFERENCES gyms(id),
          member_id uuid NOT NULL REFERENCES members(id),
          kind text NOT NULL CHECK (kind IN ('qr_key', 'card')),
          public_key text,
          card_hash text,
          created_by_name text,
          created_at timestamptz NOT NULL DEFAULT now(),
          cancelled_at timestamptz,
          CHECK ((kind = 'qr_key') = (public_key IS NOT NULL)),
          CHECK ((kind = 'card') = (card_hash IS NOT NULL))
        );
        CREATE UNIQUE INDEX member_credentials_one_active ON member_credentials (member_id, kind)
          WHERE cancelled_at IS NULL;
        CREATE UNIQUE INDEX member_credentials_card ON member_credentials (gym_id, card_hash)
          WHERE card_hash IS NOT NULL;
        """
        + gym_rls("member_credentials")
        + """
        -- A device scan the server could not count is kept and flagged for the owner,
        -- never deleted (B8 "Handling conflicts"). An unknown code has no member.
        ALTER TABLE scans ALTER COLUMN member_id DROP NOT NULL;
        ALTER TABLE scans ADD COLUMN credential_id uuid;
        ALTER TABLE scans ADD COLUMN flag text CHECK (flag IN
          ('unknown_code', 'invalid_code', 'code_expired', 'credential_cancelled', 'member_removed', 'clock_wrong'));
        CREATE INDEX scans_flagged ON scans (gym_id, created_at) WHERE flag IS NOT NULL;

        -- ATT-10: devices download only members changed since their last update. Any
        -- change a device shows (name, photo, status, end date, freeze, credentials)
        -- moves this time. clock_timestamp(), not now(), keeps it close to commit time.
        ALTER TABLE members ADD COLUMN sync_changed_at timestamptz NOT NULL DEFAULT now();
        CREATE INDEX members_sync ON members (gym_id, sync_changed_at);

        CREATE FUNCTION members_sync_touch() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          IF (NEW.name, NEW.photo_key, NEW.is_removed, NEW.status_cached)
             IS DISTINCT FROM (OLD.name, OLD.photo_key, OLD.is_removed, OLD.status_cached) THEN
            NEW.sync_changed_at := clock_timestamp();
          END IF;
          RETURN NEW;
        END $$;
        CREATE TRIGGER members_sync_touch BEFORE UPDATE ON members
          FOR EACH ROW EXECUTE FUNCTION members_sync_touch();

        CREATE FUNCTION member_child_sync_touch() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          UPDATE members SET sync_changed_at = clock_timestamp() WHERE id = NEW.member_id;
          RETURN NULL;
        END $$;
        CREATE TRIGGER memberships_sync_touch AFTER INSERT OR UPDATE ON memberships
          FOR EACH ROW EXECUTE FUNCTION member_child_sync_touch();
        CREATE TRIGGER freezes_sync_touch AFTER INSERT OR UPDATE ON freezes
          FOR EACH ROW EXECUTE FUNCTION member_child_sync_touch();
        CREATE TRIGGER member_credentials_sync_touch AFTER INSERT OR UPDATE ON member_credentials
          FOR EACH ROW EXECUTE FUNCTION member_child_sync_touch();
        """
    )


def downgrade() -> None:
    # Fails while flagged scans without a member exist: scans are never deleted (rule 3).
    op.execute(
        """
        DROP TRIGGER member_credentials_sync_touch ON member_credentials;
        DROP TRIGGER freezes_sync_touch ON freezes;
        DROP TRIGGER memberships_sync_touch ON memberships;
        DROP FUNCTION member_child_sync_touch();
        DROP TRIGGER members_sync_touch ON members;
        DROP FUNCTION members_sync_touch();
        DROP INDEX members_sync;
        ALTER TABLE members DROP COLUMN sync_changed_at;
        DROP INDEX scans_flagged;
        ALTER TABLE scans DROP COLUMN flag;
        ALTER TABLE scans DROP COLUMN credential_id;
        ALTER TABLE scans ALTER COLUMN member_id SET NOT NULL;
        DROP TABLE member_credentials;
        DROP FUNCTION device_for_token(text);
        DROP TABLE devices;
        """
    )
