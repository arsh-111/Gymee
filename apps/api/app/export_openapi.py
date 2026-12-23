"""Write the API description for the generated client, or check it is current (B5)."""

import json
import sys
from pathlib import Path

from app.main import create_app


def render() -> str:
    return json.dumps(create_app().openapi(), indent=2, sort_keys=True) + "\n"


def main(argv: list[str]) -> int:
    check = "--check" in argv
    target = Path(next(a for a in argv if not a.startswith("--")))
    current = render()
    if check:
        if not target.exists() or target.read_text(encoding="utf-8") != current:
            print("The API client is out of date. Run `make client` and commit the result.")
            return 1
        return 0
    target.write_text(current, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
