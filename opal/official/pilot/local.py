"""Local helper only. Keep the recipient's secret away from the runner."""
import base64
import os
from pathlib import Path
import re
import sys

from pilot import LOGIN, X25519PrivateKey, public, unseal


def main(args):
    if os.environ.get("GITHUB_ACTIONS"):
        raise SystemExit("Use a private terminal outside Actions")
    os.umask(0o077)
    if len(args) == 2 and args[0] == "new":
        key = X25519PrivateKey.generate()
        from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat
        with Path(args[1]).open("xb") as f:
            f.write(key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()))
        print(base64.urlsafe_b64encode(public(key)).decode())
        return
    if len(args) != 5 or args[0] not in ("request", "result"):
        raise SystemExit("new SECRET_PATH | request/result SECRET_PATH SHA RUN_ID INPUT.enc")
    event, secret, sha, run, path = args
    if not re.fullmatch("[0-9a-f]{40}", sha) or not run.isdecimal():
        raise SystemExit("Invalid reference")
    key = X25519PrivateKey.from_private_bytes(Path(secret).read_bytes())
    data = unseal(key, f"{sha}/{run}/{event}".encode(), Path(path).read_bytes()).decode()
    if event == "request" and not LOGIN.fullmatch(data):
        raise SystemExit("Unexpected destination")
    print(data)


if __name__ == "__main__":
    main(sys.argv[1:])
