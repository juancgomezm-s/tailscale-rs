"""Validate the serial log of a completed offline gateway run."""
import re
import sys
from pathlib import Path


def check(log):
    def require(ok, what):
        if not ok:
            raise ValueError(what)

    require(re.search(r'^SwapTotal:\s+0 kB$', log, re.M), "swap")
    for marker in ("SUCCESS", "Node opal-router registered", "Node opal-exit registered",
                   "BLOCKED lan", "BLOCKED wifi", "EXIT_DOWN lan", "EXIT_DOWN wifi"):
        require(log.splitlines().count(marker) == 1, marker)
    for proto in ("tcp", "udp"):
        for ip, frames, expected in [("203.0.113.2", 32, 10), ("192.0.2.1", 1, 2)]:
            prefix = f"PASS {proto} source={ip} frames={frames} retries="
            attempts = re.findall("^" + re.escape(prefix) + r"(\d+)$", log, re.M)
            require(len(attempts) == expected, prefix)
            print(prefix + str(sum(map(int, attempts))), "sessions", expected)
    require("PASS udp source=203.0.113.2 frames=1 retries=" in log, "reconnect")
    require(log.count('iifname "direct"') == 2, "missing WAN observations")
    for line in log.splitlines():
        if 'iifname "direct"' in line:
            require("counter packets 0 bytes 0" in line, "WAN leak")
    for needle, minimum in [('dport 53', 2), ('nfproto ipv6', 2), ('oifname != "opal0"', 6)]:
        counts = [int(n) for n in re.findall(re.escape(needle)+r' counter packets (\d+)',log)]
        require(counts and max(counts) >= minimum, needle)
    require(len(re.findall(r'counter packets [1-9]\d* bytes \d+ masquerade',log)) == 2, "NAT")
    samples = re.findall(r'^MEM (\w+) [\d.]+ (\d+) (\d+) \d+ \d+$', log, re.M)
    for phase, limit in [('startup',25),('idle',8),('warm',25),('load',20),('rest',25)]:
        values = [int(rss) for name,rss,image in samples if name == phase and int(image)>0]
        require(values and max(values) <= limit*1024, phase)
        print(phase, len(values), "samples, max KiB", max(values))


if __name__ == '__main__':
    check(Path(sys.argv[1]).read_text())
