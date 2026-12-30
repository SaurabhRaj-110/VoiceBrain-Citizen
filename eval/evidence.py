"""Generate review packets or score completed packets. Never infer a human verdict."""

import argparse
import json
from pathlib import Path

from backend.claims import claims, review
from backend.config import Settings
from backend.pack import Pack

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--score", type=Path)
    args = parser.parse_args()
    p = Pack(args.folder, Settings().ocr_languages)
    if args.score:
        rows = json.loads(args.score.read_text("utf-8-sig"))
        print(json.dumps(review(p, rows), indent=2))
    else:
        print(
            json.dumps([{"claim": x, "annotation": None} for x in claims(p)], indent=2)
        )
