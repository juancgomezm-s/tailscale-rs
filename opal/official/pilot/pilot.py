"""A one-shot enrollment. Never emit the guest console or the approval URL to CI."""
import base64
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

ROOT = Path("/dev/shm/opal-pilot")
LOGIN = re.compile(r"https://login\.tailscale\.com/a/[a-zA-Z0-9_-]{6,128}")


def public(key):
    return key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def cipher(shared, label):
    return AESGCM(HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=label).derive(shared))


def seal(key, label, message):
    tmp = X25519PrivateKey.generate()
    nonce = os.urandom(12)
    shared = tmp.exchange(X25519PublicKey.from_public_bytes(key))
    return public(tmp) + nonce + cipher(shared, label).encrypt(nonce, message, label)


def unseal(secret, label, blob):
    shared = secret.exchange(X25519PublicKey.from_public_bytes(blob[:32]))
    return cipher(shared, label).decrypt(blob[32:44], blob[44:], label)


def store(path, blob):
    tmp = path.with_suffix(".new")
    tmp.write_bytes(blob)
    tmp.replace(path)


def recipient():
    item = os.environ.get("OPAL_RECIPIENT", "")
    if not item:
        msg = subprocess.check_output(["git", "log", "-1", "--format=%B"]).decode()
        item, = re.findall(r"^Opal-Recipient: ([a-zA-Z0-9_-]{43}=)$", msg, re.M)
    dst = base64.urlsafe_b64decode(item)
    if len(dst) != 32:
        raise ValueError("recipient")
    return dst


def monitor(lines, root, dst, session):
    diag = ["DNS_OK", "HTTPS_KEY_OK", "NOISE_OK"]
    data = dict(ram=0, swap=-1, peak=0, idle=0, samples=0, address=None, stable=False)
    pending = False
    stage = "boot"
    reported = False
    state = "incomplete"
    for raw in lines:
        line = raw.decode("ascii", "ignore").strip()
        if diag and line == diag[0]:
            stage = diag.pop(0)
        elif re.fullmatch(r"RAM [0-9]+", line):
            data["ram"] = int(line.split()[1])
        elif line == "SWAP 0":
            data["swap"] = 0
        elif line.startswith("REQUEST "):
            if diag or pending or not LOGIN.fullmatch(line[8:]) or data["swap"] or not 96000 <= data["ram"] <= 131072:
                raise ValueError("unexpected authorization flow")
            store(root / "request.enc", seal(dst, session + b"/request", line[8:].encode()))
            pending = True
            stage = "pending"
        elif line.startswith("ASSIGNED "):
            address = ipaddress.IPv4Address(line[9:])
            if not pending or data["address"] or address not in ipaddress.ip_network("100.64.0.0/10"):
                raise ValueError("address")
            data["address"] = str(address)
            stage = "assigned"
        elif re.fullmatch(r"MEM (?:[0-9]+ ){3}[0-9]+", line):
            phase, rss, peak, swap = map(int, line.split()[1:])
            if swap or not 0 < rss <= peak <= 25600:
                raise ValueError("budget")
            data["peak"] = max(data["peak"], peak)
            if phase > 10:
                data["idle"] = max(data["idle"], rss)
                data["samples"] += 1
        elif re.fullmatch("ROUTE_FLAGS [01] [01]", line) and data["address"]:
            data["private_route"] = line.split()[1] == "1"
            data["exit_route"] = line.split()[2] == "1"
        elif re.fullmatch("PEER (matched|missing|pending|invalid|ambiguous)", line) and data["address"]:
            data["peer"] = line.split()[1]
        elif data.get("peer") == "matched" and re.fullmatch("ECHO (yes|no)", line):
            data["echo"] = line.endswith("yes")
        elif data.get("peer") == "matched" and re.fullmatch("RDP (open|refused|unreachable|unavailable|changed)", line):
            data["rdp"] = line.split()[1]
        elif line == "STABLE":
            data["stable"] = True
        elif line.startswith("PILOT_RC="):
            reported = line == "PILOT_RC=0"
            state = {
                "PILOT_RC=0": "completed",
                "PILOT_RC=4": "process_exited",
                "PILOT_RC=5": "invalid_transition",
                "PILOT_RC=6": "map_unstable",
                "PILOT_RC=7": "tun_unavailable",
                "PILOT_RC=8": "forwarding_enabled",
                "PILOT_RC=9": "approval_timeout",
            }.get(line, "guest_failed")
            break
        else:
            continue
        if line == stage and stage in ("DNS_OK", "HTTPS_KEY_OK", "NOISE_OK"):
            store(root / "stage", stage.encode())
    ok = bool(reported and data["stable"] and data["address"] and data["samples"] >= 30
              and 0 < data["idle"] <= 8192 and data["swap"] == 0)
    if reported and not ok:
        state = "verification_failed"
    data["state"] = state
    data["pass"] = ok
    # Enrollment and service connectivity are independent outcomes.
    if "peer" in data:
        data["rdp_verified"] = bool(ok and data["peer"] == "matched" and data.get("rdp") == "open")
    # An allowlist keeps all device and network information out of the logs.
    summary = {"state": state, **{k: data[k] for k in ("idle", "peak", "samples", "swap")}}
    store(root / "summary", json.dumps(summary).encode())
    store(root / "result.enc", seal(dst, session + b"/result", json.dumps(data).encode()))
    return ok


def run():
    dst = recipient()
    session = (os.environ["GITHUB_SHA"] + "/" + os.environ["GITHUB_RUN_ID"]).encode()
    cmd = ["timeout", "-k", "8", "1790", "qemu-system-mipsel", "-M", "malta", "-cpu", "24Kf",
           "-m", "128", "-kernel", str(ROOT / "kernel"), "-initrd", str(ROOT / "initrd"),
           "-append", "console=ttyS0,115200 rdinit=/init panic=1 quiet", "-nodefaults",
           "-display", "none", "-no-reboot", "-serial", "stdio", "-monitor", "none",
           "-netdev", "user,id=wan,ipv6=off", "-device", "e1000,netdev=wan,romfile="]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          stdin=subprocess.DEVNULL, env={"PATH": "/usr/bin:/bin"}) as proc:
        try:
            return monitor(proc.stdout, ROOT, dst, session)
        finally:
            proc.terminate()
            proc.wait(timeout=12)


def wait_for(name, seconds):
    for _ in range(seconds):
        if (ROOT / name).exists():
            return True
        if (ROOT / "done").exists():
            break
        time.sleep(1)
    return False


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1] == "run":
        result = False
        try:
            result = run()
        finally:
            store(ROOT / "done", b"ok" if result else b"failed")
    elif sys.argv[1] == "start":
        recipient()
        subprocess.Popen([sys.executable, "-B", __file__, "run"], start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if not wait_for("request.enc", 215):
            stage = (ROOT / "stage").read_text() if (ROOT / "stage").exists() else "boot"
            if stage in ("boot", "DNS_OK", "HTTPS_KEY_OK", "NOISE_OK"):
                print("Last completed stage", stage)
            sys.exit(1)
        print("Validated official control and sealed an interactive approval request.")
    elif sys.argv[1] == "wait":
        done = wait_for("done", 1800)
        if (ROOT / "summary").exists():
            print("MIPS KiB", (ROOT / "summary").read_text())
        if not done or (ROOT / "done").read_bytes() != b"ok":
            sys.exit(1)
        print("Verified MIPS registration, self address, stability and memory bounds.")
    else:
        sys.exit(2)
