from typing import Any
from uuid import UUID

from app.core.db import scoped_session
from app.core.jobs import job, periodic
from app.core.logging import get_logger
from app.modules.billing import online, service
from app.modules.gyms import service as gyms

log = get_logger(__name__)


@job("billing.send_receipt")
def send_receipt(gym_id: UUID | None, payload: dict[str, Any]) -> None:
    service.send_receipt_job(gym_id, payload)


@job("billing.process_gateway_event")
def process_gateway_event(gym_id: UUID | None, payload: dict[str, Any]) -> None:
    online.process_gateway_event_job(gym_id, payload)


@job("billing.send_payment_link")
def send_payment_link(gym_id: UUID | None, payload: dict[str, Any]) -> None:
    online.send_payment_link_job(gym_id, payload)


@job("billing.cancel_mandate")
def cancel_mandate(gym_id: UUID | None, payload: dict[str, Any]) -> None:
    online.cancel_mandate_job(gym_id, payload)


@periodic("billing.request_autopay_debits", every_seconds=3600)
def request_autopay_debits() -> None:
    """Hourly: ask for each AutoPay debit falling due (PAY-7). Each is asked once, so
    repeating is safe. One gym or member failing does not stop the rest."""
    with scoped_session() as session:
        # GYM-6: no new debits for a paused or removed gym; payments already made are still
        # reconciled by compare_with_gateway.
        serving = set(gyms.gym_ids_in_service(session))
    for gym_id in [g for g in online.gateway_gym_ids() if g in serving]:
        try:
            with scoped_session(gym_id=gym_id) as session:
                due = online.debits_due(session, gym_id)
        except Exception:
            log.exception("AutoPay debits failed for gym %s", gym_id)
            continue
        for mandate_id, due_on in due:
            try:
                online.request_debit(gym_id, mandate_id, due_on)
            except Exception:
                log.exception("AutoPay debit failed for mandate %s", mandate_id)


@periodic("billing.compare_with_gateway", every_seconds=86400)
def compare_with_gateway() -> None:
    """Daily: our records against the gateway's (NFR-5)."""
    for gym_id in online.gateway_gym_ids():
        try:
            online.compare_with_gateway(gym_id)
        except Exception:
            log.exception("gateway comparison failed for gym %s", gym_id)
