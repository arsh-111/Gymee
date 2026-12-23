"""Money is whole paise in integers. Never a float (CLAUDE.md rule 3)."""


def format_rupees(paise: int) -> str:
    """₹2,500 or ₹2,500.50, with Indian digit grouping."""
    sign = "-" if paise < 0 else ""
    rupees, rem = divmod(abs(paise), 100)
    digits = str(rupees)
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups: list[str] = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        digits = ",".join([*groups, tail])
    return f"{sign}₹{digits}" + (f".{rem:02d}" if rem else "")


def rupees_to_paise(rupees: int) -> int:
    return rupees * 100
