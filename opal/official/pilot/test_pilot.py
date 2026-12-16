"""Check console filtering and session binding with synthetic data only."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptography.exceptions import InvalidTag
from pilot import X25519PrivateKey, monitor, public, unseal
from local import target

URL = "https://login.tailscale.com/a/fixture123"
START = ["RAM 121000", "SWAP 0", "DNS_OK", "HTTPS_KEY_OK", "NOISE_OK", "REQUEST " + URL]
END = ["ASSIGNED 100.64.0.23"] + [f"MEM {i} 6700 6800 0" for i in range(1, 51)] + ["STABLE", "PILOT_RC=0"]


class TestPilot(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.key = X25519PrivateKey.generate()

    def check(self, lines):
        return monitor([v.encode() + b"\r\n" for v in lines], self.root, public(self.key), b"run")

    def test_encrypted(self):
        self.assertTrue(self.check(START + END))
        req = (self.root / "request.enc").read_bytes()
        res = (self.root / "result.enc").read_bytes()
        self.assertNotIn(URL.encode(), req)
        self.assertNotIn(b"100.64.0.", res)
        self.assertEqual(unseal(self.key, b"run/request", req).decode(), URL)
        self.assertTrue(json.loads(unseal(self.key, b"run/result", res))["pass"])
        with self.assertRaises(InvalidTag):
            unseal(self.key, b"other/request", req)
        with self.assertRaises(InvalidTag):
            unseal(X25519PrivateKey.generate(), b"run/request", req)

    def test_untrusted_request(self):
        for v in (START[:-1] + ["REQUEST https://example.org/a/fixture123"],
                  START[1:], START[:1] + START[2:], START[:4] + START[5:]):
            with self.assertRaises(ValueError):
                self.check(v)
            self.assertFalse((self.root / "request.enc").exists())

    def test_must_complete(self):
        self.assertFalse(self.check(START))
        self.assertFalse(self.check(START + END[:-1]))
        self.assertFalse(self.check(START + END[1:]))
        self.assertFalse(self.check(START + END[:3] + END[-2:]))

    def test_timeout(self):
        self.assertFalse(self.check(START + ["PILOT_RC=9"]))
        self.assertEqual(json.loads((self.root / "summary").read_bytes())["state"], "approval_timeout")

    def test_private_metadata(self):
        self.assertTrue(self.check(START + END[:-2] + ["ROUTE_FLAGS 1 0"] + END[-2:]))
        metrics = json.loads((self.root / "summary").read_bytes())
        self.assertEqual(set(metrics), {"state", "idle", "peak", "samples", "swap"})
        self.assertEqual(metrics["state"], "completed")
        self.assertEqual(metrics["samples"], 40)
        report = json.loads(unseal(self.key, b"run/result", (self.root / "result.enc").read_bytes()))
        self.assertTrue(report["private_route"])
        self.assertFalse(report["exit_route"])

    def test_device_check_is_private(self):
        for status in ("missing", "pending", "ambiguous", "invalid", "matched"):
            events = ["PEER " + status, "ECHO yes", "RDP open"]
            self.assertTrue(self.check(START + END[:-2] + events + END[-2:]))
            report = json.loads(unseal(self.key, b"run/result", (self.root / "result.enc").read_bytes()))
            self.assertEqual(report["peer"], status)
            self.assertEqual(report.get("rdp") == "open", status == "matched")
            self.assertEqual(report["rdp_verified"], status == "matched")
            self.assertNotIn("rdp", (self.root / "summary").read_text())

    def test_registration_alone_does_not_confirm_rdp(self):
        for state in ("refused", "changed", "unreachable", "unavailable"):
            self.assertTrue(self.check(START + END[:-2] + ["PEER matched", "ECHO yes", "RDP " + state] + END[-2:]))
            report = json.loads(unseal(self.key, b"run/result", (self.root / "result.enc").read_bytes()))
            self.assertFalse(report["rdp_verified"])
            self.assertTrue(report["pass"])

    def test_device_binding(self):
        key = public(self.key)
        expected = target(key, "Laptop", "100.64.1.9")
        self.assertEqual(expected, target(key, "laptop", "100.64.1.9"))
        self.assertNotEqual(expected, target(key, "laptop", "100.64.1.8"))
        self.assertNotEqual(expected, target(key, "laptop2", "100.64.1.9"))
        with self.assertRaises(ValueError):
            target(key, "laptop", "192.168.1.9")
        with self.assertRaises(ValueError):
            target(key, "bad.example", "100.64.1.9")

    def test_budget(self):
        for v in ("MEM 12 6740 26000 0", "MEM 12 6740 6900 1"):
            with self.assertRaises(ValueError):
                self.check(START + [v] + END)
        self.assertFalse(self.check(START + ["MEM 12 8400 8400 0"] + END))


if __name__ == "__main__":
    unittest.main()
