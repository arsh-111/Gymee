"""Message wording. Each name matches a template approved in WhatsApp Business.

Payment reminders must stay purely about the payment, or Meta may bill them as
promotional (Part A, "WhatsApp and SMS").
"""

TEMPLATES: dict[str, str] = {
    "login_code": "{code} is your sign-in code for {app_name}. It expires in 5 minutes. Do not share it.",
    "parent_consent": "{child_name} is under 18 and wants to use {app_name}, an app for gym members. A parent or guardian must agree first. Read what it means and answer within 72 hours: {link}. Keep this message: the same link takes your consent back. If you do not know {child_name}, ignore it: no account is made.",
    "parent_agreed": "Hi {name}, your parent or guardian has agreed. You can now use {app_name}: {link}",
    "staff_invitation": "Hi {name}, you have been invited to {gym_name} on {app_name}. Open {link} to set up your login. The link works once and expires in 72 hours.",
    "member_invitation": "Hi {name}, {gym_name} has added you as a member. Open {link} to accept and finish your details.",
    "member_signup_link": "Hi {name}, {gym_name} has added you as a member. Create your free account at {link} to see your visits and fees.",
    "profile_link": "Hi {name}, please finish your details for {gym_name}: {link}",
    "receipt": "Hi {name}, we received {amount} at {gym_name}. Receipt {number}: {link}",
    "reminder_before": "Hi {name}, your membership at {gym_name} ends on {due_date}. Renewal is {amount}. Pay here: {link}. Already paid? Please tell the front desk.",
    "reminder_due": "Hi {name}, your membership at {gym_name} ends today. Renewal is {amount}. Pay here: {link}. Already paid? Please tell the front desk.",
    "reminder_overdue": "Hi {name}, your membership at {gym_name} ended on {due_date}. Renewal is {amount}. Pay here: {link}. Already paid? Please tell the front desk.",
    "join_approved": "Hi {name}, {gym_name} approved your request. Your plan: {plan}.",
    "trainer_request": "Hi {name}, {trainer_name} at {gym_name} would like to be your trainer. Open the app to accept or decline.",
    "trainer_changed": "Hi {name}, your trainer at {gym_name} is now {trainer_name}.",
    "assignment_added": "Hi {name}, {trainer_name} added {count} items to your plan.",
    "payment_link": "Hi {name}, pay {amount} for {gym_name} here: {link}",
    "autopay_failed": "Hi {name}, your AutoPay for {gym_name} did not go through. Pay {amount} here: {link}",
    "trainer_fee_receipt": "Hi {name}, {trainer_name} received {amount} for training. Receipt {number}.",
    "trainer_fee_reminder": "Hi {name}, your training fee of {amount} with {trainer_name} is due on {due_date}.",
    "diet_plan_added": "Hi {name}, {trainer_name} shared a diet plan with you at {gym_name}. Open the app to see it.",
}

PAYMENT_TEMPLATES = frozenset(
    {
        "reminder_before",
        "reminder_due",
        "reminder_overdue",
        "receipt",
        "payment_link",
        "autopay_failed",
        "trainer_fee_receipt",
        "trainer_fee_reminder",
    }
)

# MSG-8 (proposed): what also pops up on a member's phone for a message, and the screen a tap
# opens. Shorter than the message, and without its link or any code: a locked phone shows it.
# Codes and invitations are not here, so they never pop up.
POP_UPS: dict[str, tuple[str, str]] = {
    "receipt": ("We received {amount}. Receipt {number}.", "/fees"),
    "reminder_before": ("Your membership ends on {due_date}. Renewal is {amount}.", "/fees"),
    "reminder_due": ("Your membership ends today. Renewal is {amount}.", "/fees"),
    "reminder_overdue": ("Your membership ended on {due_date}. Renewal is {amount}.", "/fees"),
    "payment_link": ("{amount} is due. Tap to pay.", "/fees"),
    "autopay_failed": ("Your AutoPay did not go through. {amount} is due.", "/fees"),
    "join_approved": ("Your request is approved. Your plan: {plan}.", "/home"),
    "trainer_request": ("{trainer_name} would like to be your trainer. Tap to answer.", "/home"),
    "assignment_added": ("{trainer_name} added {count} items to your plan.", "/plan"),
    "diet_plan_added": ("{trainer_name} shared a diet plan with you.", "/plan"),
    "trainer_fee_receipt": ("{trainer_name} received {amount} for training. Receipt {number}.", "/fees"),
    "trainer_fee_reminder": ("Your training fee of {amount} with {trainer_name} is due on {due_date}.", "/fees"),
}


def render(template: str, params: dict[str, str]) -> str:
    return TEMPLATES[template].format_map(params)
