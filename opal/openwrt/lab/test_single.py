"""Check the single-peer policy generator with synthetic inputs, without touching host rules."""
from pathlib import Path
import subprocess
import tempfile
import unittest

FILES = Path(__file__).resolve().parents[1] / "files"
POLICY = (FILES / "policy").read_text().split("action=${1:-}", 1)[0]


def generate(*profile):
    with tempfile.TemporaryDirectory() as d:
        for cmd in ["iptables-restore", "ip6tables-restore"]:
            binary = Path(d) / cmd
            binary.write_text("#!/bin/sh\ncat\n")
            binary.chmod(0o700)
        shell = POLICY + """
PATH="$1:$PATH"
shift
ip() {
    if [ "$*" = '-4 route show table main' ]; then
        echo '192.168.8.0/24 dev br-lan'
    else
        echo "$*"
    fi
}
hooks() { :; }
validate "$@"
routes
firewall
"""
        return subprocess.run(["sh", "-c", shell, "test", d, *profile],
                              capture_output=True, text=True)


class SinglePeer(unittest.TestCase):
    def test_private(self):
        r = generate("-", "-", "100.64.0.9")
        self.assertEqual(r.returncode, 0, r.stderr)
        rules = r.stdout.splitlines()
        accepted = [s for s in rules if "-o opal0 -j ACCEPT" in s]
        self.assertEqual(accepted, ["-A OPAL_FWD -i br-lan -d 100.64.0.9/32 -o opal0 -j ACCEPT"])
        self.assertNotIn("-j DNAT", r.stdout)
        for dev in ("br-lan", "br-guest"):
            self.assertIn(f"-A OPAL_FWD -i {dev} -d 100.64.0.0/10 -j DROP", rules)
        for table in (5214, 5215):
            self.assertIn(f"-4 route replace unreachable 100.64.0.0/10 table {table} metric 32760", rules)
            self.assertNotIn(f"-4 route replace unreachable default table {table}", r.stdout)
        self.assertIn("-A OPAL_NAT -o opal0 -j MASQUERADE", rules)

    def test_invalid(self):
        for p in [(), ("192.168.0.1",), ("100.128.0.1",), ("100.63.0.3",),
                  ("100.65.1.1/24",), ("100.65.1.1", "100.65.1.2"),
                  ("100.65.1.1", "192.168.8.0/24"), ("100.65.1.1", "0.0.0.0/0")]:
            self.assertNotEqual(generate("-", "-", *p).returncode, 0, p)
        self.assertNotEqual(generate("100.64.0.1", "1.1.1.1", "100.64.0.2").returncode, 0)

    def test_existing_modes(self):
        for via, dns in [("-", "-"), ("100.64.0.1", "1.1.1.1")]:
            r = generate(via, dns, "100.64.0.2", "192.168.51.0/24")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("-i br-lan -d 192.168.51.0/24 -o opal0 -j ACCEPT", r.stdout)
            self.assertEqual("-j DNAT" in r.stdout, via != "-")


if __name__ == "__main__":
    unittest.main()
