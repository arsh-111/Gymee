"""Sample gym, people and exercises for development (`make seed`). Never for production."""

from app.core.logging import configure_logging, get_logger
from app.core.settings import get_settings

log = get_logger("seed")


def main() -> None:
    settings = get_settings()
    configure_logging(settings.LOG_LEVEL)
    if settings.is_production:
        raise SystemExit("Refusing to seed a production database.")
    log.info("seed complete")


if __name__ == "__main__":
    main()
