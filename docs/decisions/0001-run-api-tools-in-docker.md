# 1. Run the API's checks in a container

The development machine blocks unsigned native Python modules (psycopg's libpq and
mypy's compiled core) through Windows Application Control. Running ruff, mypy, pytest
and Alembic inside the `api-dev` container makes `make check` behave the same on every
machine and in CI. Node tools run on the host.
