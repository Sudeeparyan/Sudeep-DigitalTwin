"""A stand-in for the Claude or Antigravity CLI in tests: records what it was given, then replays a recorded stream.

Environment (set by the test): FAKE_CLI_RECORD (JSON file to write), FAKE_CLI_OUTPUT (file to print),
FAKE_CLI_EXIT (exit code, default 0), FAKE_CLI_SLEEP (seconds to wait first, for the timeout test).
"""
import json
import os
import sys
import time

record = {
    "argv": sys.argv[1:],
    "stdin": sys.stdin.read(),
    "cwd": os.getcwd(),
    "env_names": sorted(os.environ),
}
with open(os.environ["FAKE_CLI_RECORD"], "w", encoding="utf-8") as f:
    json.dump(record, f)
time.sleep(float(os.environ.get("FAKE_CLI_SLEEP") or 0))
output = os.environ.get("FAKE_CLI_OUTPUT")
if output:
    with open(output, encoding="utf-8") as f:
        sys.stdout.write(f.read())
sys.exit(int(os.environ.get("FAKE_CLI_EXIT") or 0))
