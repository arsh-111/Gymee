"""The shared clock. Rules take time from here so tests can control it."""

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo


class Clock:
    def __init__(self) -> None:
        self._frozen: datetime | None = None

    def now(self) -> datetime:
        return self._frozen if self._frozen is not None else datetime.now(UTC)

    def today_in(self, timezone: str) -> date:
        return self.local_date(self.now(), timezone)

    @staticmethod
    def local_date(moment: datetime, timezone: str) -> date:
        """The calendar date of a moment in a gym's time zone."""
        return moment.astimezone(ZoneInfo(timezone)).date()

    def freeze(self, moment: datetime) -> None:
        """Tests and the development seed only: pin the time. Must be timezone-aware."""
        assert moment.tzinfo is not None
        self._frozen = moment

    def unfreeze(self) -> None:
        self._frozen = None


clock = Clock()
