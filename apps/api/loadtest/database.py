"""Make an empty `gymee_load` database, owned and granted like the others.

The grants repeat infra/postgres/init-roles.sh, which runs only when the database
volume is first created. Development only: it needs the local postgres superuser.
"""

import os

import psycopg

NAME = "gymee_load"
GRANTS = (
    "REVOKE ALL ON SCHEMA public FROM PUBLIC",
    "ALTER SCHEMA public OWNER TO gymee_owner",
    "GRANT USAGE ON SCHEMA public TO gymee_app",
    "ALTER DEFAULT PRIVILEGES FOR ROLE gymee_owner IN SCHEMA public"
    " GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO gymee_app",
    "ALTER DEFAULT PRIVILEGES FOR ROLE gymee_owner IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO gymee_app",
    "ALTER DEFAULT PRIVILEGES FOR ROLE gymee_owner IN SCHEMA public GRANT EXECUTE ON FUNCTIONS TO gymee_app",
)


def main() -> None:
    admin_url = os.environ["LOADTEST_ADMIN_URL"]
    with psycopg.connect(admin_url, autocommit=True) as connection:
        connection.execute(f"DROP DATABASE IF EXISTS {NAME} WITH (FORCE)")
        connection.execute(f"CREATE DATABASE {NAME} OWNER gymee_owner")
    with psycopg.connect(admin_url.rsplit("/", 1)[0] + f"/{NAME}", autocommit=True) as connection:
        for statement in GRANTS:
            connection.execute(statement)  # type: ignore[arg-type]  # fixed text, no input
    print(f"created empty database {NAME}")


if __name__ == "__main__":
    main()
