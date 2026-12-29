import json
from pathlib import Path
import tempfile
import unittest

import energy


class EnergyReadings(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.sys = Path(self.tmp.name)
        self.samples = self.sys / "samples.jsonl"
        self.put("rtc/rtc1/since_epoch", 17261130)
        self.put("power_supply/qcom-battmgr-bat/energy_now", 69300000)
        self.put("power_supply/qcom-battmgr-bat/status", "Discharging")
        self.put("power_supply/qcom-battmgr-bat/capacity", 99)
        self.put("power_supply/qcom-battmgr-usb/online", 0)

    def put(self, name, value):
        path = self.sys / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{value}\n")

    def test_energy_uses_micro_watt_hours_not_rounded_percent(self):
        energy.capture("stop", self.samples, self.sys)
        self.put("power_supply/qcom-battmgr-bat/energy_now", 69200000)
        self.put("rtc/rtc1/since_epoch", 17262930)
        energy.capture("boot", self.samples, self.sys)
        rows = list(map(json.loads, self.samples.read_text().splitlines()))
        self.assertEqual([r["stage"] for r in rows], ["stop", "boot"])
        self.assertEqual([r["capacity"] for r in rows], [99, 99])
        self.assertEqual([r["energy_now"] for r in rows], [69300000, 69200000])
        self.assertEqual(rows[1]["rtc"] - rows[0]["rtc"], 1800)
        self.assertEqual(rows[0]["status"], "Discharging")
        self.assertEqual(rows[0]["online"]["qcom-battmgr-usb"], 0)
        self.assertEqual(self.samples.stat().st_mode & 0o077, 0)

    def test_online_input_not_hidden_by_disagreeing_supply(self):
        self.put("power_supply/ucsi-source-psy-pmic_glink.ucsi.01/online", 1)
        row = energy.capture("stop", self.samples, self.sys)
        self.assertEqual(row["online"]["ucsi-source-psy-pmic_glink.ucsi.01"], 1)

    def test_missing_energy_must_not_be_zero(self):
        self.put("power_supply/qcom-battmgr-bat/energy_now", "N/A")
        row = energy.capture("stop", self.samples, self.sys)
        self.assertIsNone(row["energy_now"])
        self.assertIsNone(row["power_now"])

    def test_boot_retries_until_gauge_is_ready(self):
        self.put("power_supply/qcom-battmgr-bat/energy_now", 0)
        def ready(_):
            self.put("power_supply/qcom-battmgr-bat/energy_now", 67700000)
        row = energy.capture("boot", self.samples, self.sys, pause=ready)
        self.assertEqual(row["energy_now"], 67700000)
        self.assertEqual(len(self.samples.read_text().splitlines()), 1)
