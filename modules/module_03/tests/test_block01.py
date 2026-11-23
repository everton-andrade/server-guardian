"""Offline, dependency-free acceptance tests."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from modules.module_03.adapters.inventory import parse_inventory
from modules.module_03.detectors.sysctl import read_value
from modules.module_03.evidence.serialize import sha256
from modules.module_03.planners.plan import create_plan
from modules.module_03.policies.catalog import CONTROLS


def inventory(supported: bool = True) -> dict[str, object]:
    return {"schema_version": "0.1", "supported_target": supported,
            "observations": {
                key: {"status": "collected", "value": value}
                for key, value in (("distribution", "ubuntu"), ("version", "22.04"),
                                   ("kernel", "5.15"), ("architecture", "x86_64"))}}


class Block01Tests(unittest.TestCase):
    def test_inventory_validation(self) -> None:
        self.assertEqual(parse_inventory(inventory())["distribution"], "ubuntu")
        with self.assertRaises(ValueError):
            parse_inventory({"schema_version": "0.1", "observations": {}})

    def test_proc_read_and_symlink_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "kernel").mkdir()
            (root / "kernel" / "kptr_restrict").write_text("2\n")
            self.assertEqual(read_value("kernel.kptr_restrict", root)["value"], "2")
            (root / "kernel" / "dmesg_restrict").symlink_to("kptr_restrict")
            self.assertEqual(read_value("kernel.dmesg_restrict", root)["status"], "error")
            with self.assertRaises(ValueError):
                read_value("../etc/passwd", root)

    def test_fail_closed_applicability(self) -> None:
        observed = {item.key: {"status": "collected", "value": "0"} for item in CONTROLS}
        plan = create_plan(parse_inventory(inventory(False)), observed)
        self.assertFalse(plan["execution_authorized"])
        self.assertFalse(plan["changes_performed"])
        self.assertTrue(all(item["verdict"] == "review_required" for item in plan["controls"]))

    def test_conservative_high_risk(self) -> None:
        observed = {item.key: {"status": "collected", "value": "0"} for item in CONTROLS}
        plan = create_plan(parse_inventory(inventory()), observed)
        by_id = {item["control_id"]: item for item in plan["controls"]}
        self.assertEqual(by_id["SG-03-IPV4-FWD"]["verdict"], "review_required")
        self.assertEqual(by_id["SG-03-KPTR"]["verdict"], "deviation")
        self.assertEqual(len(sha256(plan)), 64)
        self.assertEqual(json.loads(json.dumps(plan))["module_id"], "03")


if __name__ == "__main__":
    unittest.main()
