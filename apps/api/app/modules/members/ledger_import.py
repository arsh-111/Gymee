"""MEM-2: import existing ledger entries from a spreadsheet, showing errors before saving.

Columns (header names, any order, case ignored): name, mobile, plan_months, starts_on,
ends_on (optional), balance_rupees (optional). Dates are DD/MM/YYYY or YYYY-MM-DD.
Ledger entries are periods already paid at the counter, so they are saved as activated.
Numbers already in the gym are skipped, so importing the same file twice adds nothing.
Imported members get no message: the owner sends invitations when ready.
"""

import csv
import io
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from itertools import islice
from typing import Any
from uuid import UUID

from openpyxl import load_workbook
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.errors import AppError
from app.core.ids import new_id
from app.core.mobile import normalise_mobile
from app.modules.audit import service as audit
from app.modules.gyms import service as gyms
from app.modules.members import service as members
from app.modules.members.models import Member
from app.modules.plans import service as plans

MAX_ROWS = 2000
MAX_FILE_BYTES = 2 * 1024 * 1024
# A small spreadsheet can unpack into millions of rows (openpyxl even makes up empty rows
# for gaps), so reading stops here. Ten times MAX_ROWS leaves room for blank rows between.
MAX_SCANNED_ROWS = MAX_ROWS * 10
MAX_COLUMNS = 40  # the ledger has about ten
REQUIRED = ("name", "mobile", "plan_months", "starts_on")
OPTIONAL = ("ends_on", "balance_rupees")


@dataclass
class ImportRow:
    line: int
    name: str = ""
    mobile: str = ""
    plan_id: UUID | None = None
    starts_on: date | None = None
    ends_on: date | None = None
    balance_paise: int = 0
    errors: list[str] = field(default_factory=list)
    is_existing: bool = False


def _read_table(filename: str, content: bytes) -> list[dict[str, str]]:
    if len(content) > MAX_FILE_BYTES:
        raise AppError("file_too_large", "Choose a file under 2 MB.", 422, "file")
    if filename.lower().endswith(".xlsx"):
        try:
            sheet = load_workbook(io.BytesIO(content), read_only=True, data_only=True).worksheets[0]
        except Exception as exc:  # openpyxl raises many types for a damaged file
            raise AppError("unreadable_file", "That spreadsheet could not be read.", 422, "file") from exc
        scanned = list(islice(sheet.iter_rows(values_only=True, max_col=MAX_COLUMNS), MAX_SCANNED_ROWS + 1))
        if len(scanned) > MAX_SCANNED_ROWS:
            raise AppError("too_many_rows", f"Import at most {MAX_ROWS} rows at a time.", 422, "file")
        rows = [
            ["" if v is None else (v.date().isoformat() if isinstance(v, datetime) else str(v)) for v in row]
            for row in scanned
        ]
    else:
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise AppError("unreadable_file", "Save the file as CSV (UTF-8) or XLSX.", 422, "file") from exc
        rows = list(csv.reader(io.StringIO(text)))
    rows = [r for r in rows if any(cell.strip() for cell in r)]
    if not rows:
        raise AppError("empty_file", "The file has no rows.", 422, "file")
    header = [h.strip().lower().replace(" ", "_") for h in rows[0]]
    missing = [c for c in REQUIRED if c not in header]
    if missing:
        raise AppError(
            "missing_columns", f"Add these columns: {', '.join(missing)}.", 422, "file", details={"missing": missing}
        )
    if len(rows) - 1 > MAX_ROWS:
        raise AppError("too_many_rows", f"Import at most {MAX_ROWS} rows at a time.", 422, "file")
    return [dict(zip(header, (c.strip() for c in r), strict=False)) for r in rows[1:]]


def _parse_date(value: str) -> date | None:
    for pattern in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(value, pattern).date()
        except ValueError:
            continue
    return None


def _check_row(line: int, raw: dict[str, str], plan_by_months: dict[int, UUID]) -> ImportRow:
    row = ImportRow(line=line, name=raw.get("name", ""))
    if not row.name:
        row.errors.append("Name is missing.")
    try:
        row.mobile = normalise_mobile(raw.get("mobile", ""))
    except AppError:
        row.errors.append("Mobile number is not a 10-digit Indian number.")
    months = raw.get("plan_months", "")
    if not months.isdigit() or int(months) not in plan_by_months:
        row.errors.append(f"No plan of {months or '?'} months. Plans: {sorted(plan_by_months)}.")
    else:
        row.plan_id = plan_by_months[int(months)]
    row.starts_on = _parse_date(raw.get("starts_on", ""))
    if row.starts_on is None:
        row.errors.append("Start date is not a date (use DD/MM/YYYY).")
    if raw.get("ends_on"):
        row.ends_on = _parse_date(raw["ends_on"])
        if row.ends_on is None:
            row.errors.append("End date is not a date (use DD/MM/YYYY).")
        elif row.starts_on and row.ends_on < row.starts_on:
            row.errors.append("End date is before the start date.")
    if raw.get("balance_rupees"):
        try:
            paise = Decimal(raw["balance_rupees"].replace(",", "")) * 100
            if paise < 0 or paise != paise.to_integral_value():
                raise InvalidOperation
            row.balance_paise = int(paise)
        except InvalidOperation:
            row.errors.append("Balance must be a rupee amount like 500 or 500.50.")
    return row


def check_rows(session: Session, gym_id: UUID, filename: str, content: bytes) -> list[ImportRow]:
    """Check every row without saving anything."""
    plan_by_months = {
        p.length_months: p.id for p in plans.list_plans(session, gym_id, include_unpriced=True) if p.is_offered
    }
    rows = [_check_row(i + 2, raw, plan_by_months) for i, raw in enumerate(_read_table(filename, content))]
    seen: dict[str, int] = {}
    for row in rows:
        if not row.mobile:
            continue
        if row.mobile in seen:
            row.errors.append(f"Same mobile number as row {seen[row.mobile]}.")
        seen.setdefault(row.mobile, row.line)
        row.is_existing = members.find_member_by_mobile(session, gym_id, row.mobile) is not None
    return rows


def summarise(rows: list[ImportRow]) -> dict[str, Any]:
    return {
        "total": len(rows),
        "ready": sum(1 for r in rows if not r.errors and not r.is_existing),
        "existing": sum(1 for r in rows if r.is_existing and not r.errors),
        "errors": [{"line": r.line, "name": r.name, "messages": r.errors} for r in rows if r.errors],
    }


def import_rows(session: Session, *, gym_id: UUID, actor_id: UUID, filename: str, content: bytes) -> dict[str, Any]:
    """Save every new row in one transaction, or nothing when any row has an error."""
    gyms.require_members_allowed(session, gym_id)
    rows = check_rows(session, gym_id, filename, content)
    summary = summarise(rows)
    if summary["errors"]:
        raise AppError(
            "import_has_errors", "Fix the rows with errors, then import again.", 422, "file", details=summary
        )
    now = clock.now()
    for row in rows:
        if row.is_existing:
            continue
        assert row.plan_id and row.starts_on  # guaranteed by a row with no errors
        member = Member(
            id=new_id(),
            gym_id=gym_id,
            name=row.name,
            mobile=row.mobile,
            joined_on=row.starts_on,
            created_by=actor_id,
            created_at=now,
        )
        session.add(member)
        session.flush()
        period = members.create_period(
            session,
            gym_id=gym_id,
            member_id=member.id,
            plan_id=row.plan_id,
            starts_on=row.starts_on,
            ends_on=row.ends_on,
            source="import",
            allow_unpriced=True,
        )
        period.is_activated, period.activated_at, period.balance_paise = True, now, row.balance_paise
        members.refresh_status(session, gym_id, member.id)
    audit.record(
        session,
        gym_id=gym_id,
        actor_user_id=actor_id,
        action="members.imported",
        entity="gym",
        entity_id=gym_id,
        after={"added": summary["ready"], "skipped": summary["existing"]},
    )
    return {"added": summary["ready"], "skipped": summary["existing"]}
