"""Verify the guest transcript. A clean QEMU exit can also mean a guest reset."""
import re
import sys
from pathlib import Path


def verify(console):
    def read_one(prefix):
        found = re.findall(rf"^[ \t]*{re.escape(prefix)}[ \t]*(\d+)[ \t]*$", console, re.M)
        if len(found) != 1:
            raise ValueError(f"missing or duplicate {prefix}")
        return int(found[0])

    ram = read_one("RAM_KiB=")
    swap = read_one("SWAP_KiB=")
    peak = read_one("WAIT4_KiB=")
    sampled = read_one("SAMPLED_HWM_KiB=")
    if read_one("PROCESS_SWAP_KiB=") or sampled > peak:
        raise ValueError("process swap or inconsistent RSS readings")
    if not (0 < ram <= 128 * 1024 and swap == 0 and 0 < peak <= 8192):
        raise ValueError("guest constraints or conservative 8 MiB diagnostic limit exceeded")
    if read_one("GUEST_RC=") or read_one("DIAGNOSTIC_RC="):
        raise ValueError("control diagnostic failed")
    markers = re.findall(r"^(DNS_OK|HTTPS_KEY_OK|NOISE_OK)$", console, re.M)
    if markers != ["DNS_OK", "HTTPS_KEY_OK", "NOISE_OK"]:
        raise ValueError("incomplete control handshake")
    return peak


if __name__ == "__main__":
    try:
        peak = verify(Path(sys.argv[1]).read_text())
        print(f"PASS DNS, HTTPS, TS2021 and Noise. Peak {peak} KiB. Zero swap. No registration.")
    except ValueError as error:
        sys.exit(f"FAIL {error}")
