"""Check a serial log from opal/load/init and summarize the MIPS RSS in KiB."""

import re
import sys
from collections import defaultdict
from pathlib import Path


def check(log):
    def require(value, message):
        if not value:
            raise ValueError(message)

    rounds = [1, 5, 10, 20, 20, 20, 1]
    require(re.search(r"^SwapTotal:\s+0 kB$", log, re.M), "swap enabled or unknown")
    lines = log.splitlines()
    for marker in ("ONLINE peer 100.64.0.1", "ONLINE client 100.64.0.2",
                   "WARM", "DONE", "SUCCESS", "LINK_DOWN", "LINK_UP"):
        require(lines.count(marker) == 1, "missing or repeated " + marker)
    down, up = lines.index("LINK_DOWN"), lines.index("LINK_UP")
    require(down < up, "invalid link order")
    require(any(line.startswith("MEM r6_1 ") for line in lines[down:up]),
            "last wave did not overlap the interruption")
    require(any(line.startswith("MEM rest6 ") for line in lines[up:]),
            "missing recovery after link restoration")
    opens = [int(x) for x in re.findall(r"^OPEN (\d+)$", log, re.M)]
    require(opens == rounds, "unexpected concurrency")
    passes = re.findall(r"^PASS (\d+) (\d+) tcp=(\d+) udp=(\d+) retries=(\d+)$", log, re.M)
    require(len(passes) == len(rounds), "missing rounds")
    retries = 0
    for index, (n, row) in enumerate(zip(rounds, passes)):
        require(list(map(int, row[:4])) == [index, n, n*8192, n*3072], "invalid byte counts")
        retries += int(row[4])

    groups = defaultdict(list)
    for line in lines:
        if not line.startswith("MEM "):
            continue
        _, phase, stamp, rss, image, other, total = line.split()
        rss, image, other, total = map(int, (rss, image, other, total))
        require(0 < rss == image + other <= total, "invalid RSS")
        groups[phase].append((rss, image, other, total, float(stamp)))
    for phase in ["idle", "rest6"] + [f"r{i}_{n}" for i,n in enumerate(rounds)]:
        require(groups.get(phase), "missing memory samples for " + phase)
    print("phase,samples,peak_kib,image_kib,other_kib,qemu_inclusive_kib,last_kib")
    for phase, samples in groups.items():
        peak = max(samples)
        print(phase, len(samples), *peak[:4], samples[-1][0], sep=",")
        limit = 8 if phase == "idle" else (20 if phase.startswith("r") else 25)
        require(peak[0] <= limit*1024, f"{phase} exceeds {limit} MiB")
    print(f"verified_bytes_both_directions={sum(rounds)*2*(8192+3072)} udp_retries={retries}",
          file=sys.stderr)


if __name__ == "__main__":
    check(Path(sys.argv[1]).read_text())
