"""Sandbox entrypoint: copy PREDICTED.json to /output/PREDICTED.json.

The grader runs this offline with no secrets, twice, and expects
byte-identical output. The live bot is bot.py; nothing here trades.
"""

import json
import os
import shutil
import sys


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    source = os.path.join(here, "PREDICTED.json")
    if not os.path.exists(source):
        source = "/bot/PREDICTED.json"
    with open(source, "rb") as handle:
        payload = handle.read()
    if len(payload) > 16384:
        print("PREDICTED.json exceeds 16384 bytes")
        return 1
    parsed = json.loads(payload.decode("utf-8"))
    if not parsed.get("handle") or not parsed.get("receipt", {}).get("signature"):
        print("PREDICTED.json is missing handle or signed receipt")
        return 1
    output_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(output_dir, exist_ok=True)
    destination = os.path.join(output_dir, "PREDICTED.json")
    shutil.copyfile(source, destination)
    print("copied PREDICTED.json (%d bytes)" % os.path.getsize(destination))
    return 0


if __name__ == "__main__":
    sys.exit(main())
