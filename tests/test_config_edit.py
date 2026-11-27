"""Offline regression tests for the non-networking configuration transformer."""

from __future__ import annotations

import unittest

from provisioning.config_edit import (
    UnsupportedConfiguration,
    disable_legacy_resolved_dns,
    remove_legacy_netplan_dns,
)

NETPLAN = """network:
  version: 2
  ethernets:
    eth0:
      dhcp4: true
      dhcp6: false
      optional: true
      nameservers:
        addresses: [4.2.2.1, 4.2.2.2, 208.67.220.220]
"""
RESOLVED = """[Resolve]
DNS=4.2.2.1 4.2.2.2 208.67.220.220
DNSSEC=yes
"""


class ConfigEditTests(unittest.TestCase):
    def test_known_static_dns_removed(self) -> None:
        result = remove_legacy_netplan_dns(NETPLAN)
        self.assertNotIn("nameservers:", result)
        self.assertIn("dhcp4: true", result)

    def test_netplan_repeat_is_idempotent(self) -> None:
        first = remove_legacy_netplan_dns(NETPLAN)
        self.assertEqual(remove_legacy_netplan_dns(first), first)

    def test_unknown_dns_fails_closed(self) -> None:
        with self.assertRaises(UnsupportedConfiguration):
            remove_legacy_netplan_dns(
                NETPLAN.replace("4.2.2.1", "10.0.0.1")
            )

    def test_unexpected_nameserver_structure_fails(self) -> None:
        with self.assertRaises(UnsupportedConfiguration):
            remove_legacy_netplan_dns(
                NETPLAN.replace(
                    "[4.2.2.1, 4.2.2.2, 208.67.220.220]",
                    "\n          - 4.2.2.1",
                )
            )

    def test_other_interface_rejected(self) -> None:
        with self.assertRaises(UnsupportedConfiguration):
            remove_legacy_netplan_dns(
                NETPLAN + "    eth1:\n      dhcp4: true\n"
            )

    def test_global_resolver_dns_removed(self) -> None:
        result = disable_legacy_resolved_dns(RESOLVED)
        self.assertNotIn("\nDNS=4.2.2.1", result)
        self.assertIn("DNSSEC=yes", result)
        self.assertEqual(disable_legacy_resolved_dns(result), result)

    def test_missing_resolve_section_fails(self) -> None:
        with self.assertRaises(UnsupportedConfiguration):
            disable_legacy_resolved_dns("DNS=1.1.1.1\n")


if __name__ == "__main__":
    unittest.main()
