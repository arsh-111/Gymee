"""UUIDv7 IDs (B4): time-ordered, so new rows land at the end of indexes."""

import os
import time
import uuid


def new_id() -> uuid.UUID:
    # shortcut: hand-rolled RFC 9562 v7 because Python 3.12 has no uuid.uuid7;
    # switch to uuid.uuid7 on Python 3.14+.
    millis = time.time_ns() // 1_000_000
    rand = int.from_bytes(os.urandom(10), "big")
    value = (millis & ((1 << 48) - 1)) << 80
    value |= 0x7 << 76
    value |= ((rand >> 62) & 0xFFF) << 64
    value |= 0b10 << 62
    value |= rand & ((1 << 62) - 1)
    return uuid.UUID(int=value)
