"""Check the two VM consoles and a separate cold start of the regular package."""
from pathlib import Path
import re
import sys


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check(router, peer, cold):
    for tag in ("GL 4.8.5", "arch mips_siflower 10", "PRODUCTION_OK", "DNS_WAIT", "DNS_RECOVERED", "DIAGNOSTIC_OK", "AUTH_PENDING",
                "REGISTERED", "WARM", "DNS_OK", "RELOAD_OK", "BLOCKED lan", "BLOCKED guest",
                "RESPAWN_OK", "BOOT_OK", "NEGATIVE_OK", "PRIVATE_OK full", "PRIVATE_OK home", "LOAD_OK home",
                "LOAD_OK full", "SELECTIVE_OK", "REVOKED_OK", "RESTORED_OK", "DISABLED_OK", "ROLLBACK_OK", "RESULT=0"):
        require(router.splitlines().count(tag) == 1, tag)
    for guard in ("disable GL network acceleration", "invalid exit or DNS", "routing priority in use"):
        require(guard in router, guard)
    require(router.count("/usr/libexec/opal-rs/gateway: OK") == 2, "integrity")
    require(router.count("TUN 100.64.0.2 FULL") == 3, "full identity reuse")
    require(router.count("TUN 100.64.0.2 HOME") == 1, "home identity reuse")
    require("WITHDRAWN" in peer and "RESTORED" in peer, "route approval cycle")
    require("1.106.6" in peer and "PEER_READY" in peer, "official peer")
    for net in ("192.168.51.0/24", "172.21.4.0/24", "100.64.0.0/10"):
        require(f'iifname "eth0" ip daddr {net} counter packets 0 bytes 0' in peer, "private leak")
    require(re.search(r'iifname "eth0" ip daddr 198.18.0.11 counter packets [1-9]', peer), "split WAN")
    for mode in ("full", "home"):
        block = router.split(f"PRIVATE_OK {mode}", 1)[1].split(f"LOAD_OK {mode}", 1)[0]
        for proto in ("tcp", "udp"):
            for source in ("192.168.51.2", "172.21.4.2"):
                prefix = f"PASS {proto} source={source} frames=32 retries="
                require(block.count(prefix) == 5, f"{mode} {proto} {source}")
    split = router.split("LOAD_OK home", 1)[1].split("SELECTIVE_OK", 1)[0]
    for proto in ("tcp", "udp"):
        for source in ("192.168.8.2", "192.168.8.3", "192.168.9.2"):
            require(f"PASS {proto} source={source} frames=1 " in split, "split client WAN")
    print("PASS 40 private sessions, two trusted clients, two subnets, guest isolation and revocation")
    require(peer.count("Node opal-router registered") == 1, "registration")
    require('iifname "eth0" ip daddr 198.18.0.10 counter packets 0 bytes 0' in peer, "WAN leak")
    require("OBSERVED" in peer and re.search(r"counter packets [1-9]\d* bytes \d+ masquerade", peer), "NAT")
    for proto in ("tcp", "udp"):
        retries = re.findall(fr"^PASS {proto} source=203\.0\.113\.2 frames=32 retries=(\d+)$", router, re.M)
        require(len(retries) == 10, proto)
        print(proto, "10 sessions, application retries", sum(map(int, retries)))
        require(re.search(fr'iifname "external" {proto} dport 53 counter packets [1-9]\d* bytes', peer), "DNS on exit")
        for ns in ("lan", "guest"):
            require(f"DNS_RESPAWN {ns} {proto}" in router, "DNS after restart")
            require(f"DNS_BLOCKED {ns} {proto}" in router, "DNS fail-closed")
        require(f'iifname "eth0" {proto} dport 53 counter packets 0 bytes 0' in peer, "DNS leak")
        for dst in ("192.168.8.1", "192.168.9.1", "192.0.2.53"):
            for answer in ("NXDOMAIN", "198.18.0.10"):
                require(router.count(f"DNS {proto} dst={dst} {answer}") >=
                        (2 if dst == "192.0.2.53" else 1), "DNS answer")
    require(peer.count("from 203.0.113.2") >= 22, "DNS via exit")
    require(len(re.findall(r"^DNS (tcp|udp) dst=", router, re.M)) == 22, "DNS count")
    all_retries = re.findall(r"^PASS (?:tcp|udp) source=\S+ frames=32 retries=(\d+)$", router, re.M)
    require(len(all_retries) == 60, "load completion")
    print("60 load sessions, application retries", sum(map(int, all_retries)))
    print("PASS DNS startup, UDP/TCP, NXDOMAIN, NAT and fail-closed")
    require("PASS tcp source=192.168.8.2 frames=1 " in router, "WAN restoration")
    require(re.search(r"^SwapTotal:\s+0 kB$", router, re.M), "swap")
    samples = re.findall(r"^MEM (\w+) (\d+) (\d+) (\d+)$", router, re.M)
    for stage, limit in (("idle", 8), ("load", 20), ("full_idle", 8), ("full_load", 20),
                         ("home_idle", 8), ("home_load", 20)):
        rss = [int(r) for s, r, _, _ in samples if s == stage]
        require(rss and min(rss) > 0 and max(rss) <= limit * 1024, stage)
        print(stage, "maximum RSS KiB", max(rss))
    require(all(int(s) == 0 for _, _, _, s in samples), "VmSwap")
    for phase in ("wait", "auth", "respawn", "boot"):
        require(any(phase == s for s, _, _, _ in samples), phase)
    require(max(int(hwm) for _, _, hwm, _ in samples) <= 25 * 1024, "overall peak")
    peak = re.search(r"^VmHWM:\s+(\d+) kB$", router, re.M)
    require(peak and int(peak[1]) <= 25 * 1024, "high-water mark")
    print("process peak KiB", max([int(peak[1])] + [int(h) for _, _, h, _ in samples]))
    for tag in ("BOOT_OFFLINE_OK", "OFFLINE_ROLLBACK_OK", "COLD_RESULT=0"):
        require(tag in cold.splitlines(), tag)
    require(re.search(r"^VmSwap:\s+0 kB$", cold, re.M), "cold swap")
    require(int(re.search(r"^VmHWM:\s+(\d+) kB$", cold, re.M)[1]) <= 25*1024, "cold peak")
    print("PASS lifecycle, isolation and rollback")


if __name__ == "__main__":
    check(*(Path(sys.argv[1] + ext).read_text() for ext in (".m", ".x", ".cold")))
