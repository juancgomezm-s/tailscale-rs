"""Synthetic fixtures for the log parser only. No external connections."""
import unittest
from verify import verify

SAMPLE = """RAM_KiB=114404
SWAP_KiB=0
DNS_OK
HTTPS_KEY_OK
NOISE_OK
WAIT4_KiB=8192
SAMPLED_HWM_KiB=7356
PROCESS_SWAP_KiB=0
DIAGNOSTIC_RC=0
GUEST_RC=0
"""


class Verification(unittest.TestCase):
    def test_boundary(self):
        verify(SAMPLE)

    def test_fail_closed(self):
        for old, new in (
            ("DNS_OK", "DNS_FAILED"),
            ("HTTPS_KEY_OK", ""),
            ("NOISE_OK", "CONTROL_HANDSHAKE_FAILED"),
            ("NOISE_OK", "NOISE_OK\nNOISE_OK"),
            ("8192", "8193"),
            ("7356", "9216"),
            ("114404", "150000"),
            ("PROCESS_SWAP_KiB=0", "PROCESS_SWAP_KiB=4"),
            ("SWAP_KiB=0\nDNS", "SWAP_KiB=4\nDNS"),
            ("DIAGNOSTIC_RC=0", "DIAGNOSTIC_RC=1"),
            ("GUEST_RC=0", ""),
            ("DNS_OK\nHTTPS_KEY_OK", "HTTPS_KEY_OK\nDNS_OK"),
        ):
            with self.subTest(fixture=old), self.assertRaises(ValueError):
                verify(SAMPLE.replace(old, new))


if __name__ == "__main__":
    unittest.main()
