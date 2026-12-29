import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import probe


class PoweroffProbe(unittest.TestCase):
    def test_switch_bit_not_other_switches(self):
        with tempfile.TemporaryDirectory() as tmp:
            device = Path(tmp) / "event"
            device.touch()
            for bits, state in [(0, "open"), (1, "closed"), (2, "open"), (3, "closed")]:
                with patch("fcntl.ioctl", return_value=bytes([bits])):
                    self.assertEqual(probe.lid(device), state)

    def test_detect_only_one_lid_switch_on_gpio_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertIsNone(probe.lid_device(root))
            switch = root / "input5" / "capabilities"
            switch.mkdir(parents=True)
            (root / "input5" / "event7").mkdir()
            (switch / "sw").write_text("2\n")
            self.assertIsNone(probe.lid_device(root))
            (switch / "sw").write_text("1\n")
            self.assertEqual(probe.lid_device(root), Path("/dev/input/event7"))
            (root / "input5" / "event8").mkdir()
            self.assertIsNone(probe.lid_device(root))

    def test_lost_sensor_is_unknown(self):
        self.assertEqual(probe.lid("/dev/null"), "unknown")

    def test_sample_does_not_overwrite_and_final_is_distinct(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "test.jsonl"
            probe.record(log, "watch")
            probe.record(log, "final")
            a, b = map(json.loads, log.read_text().splitlines())
            self.assertEqual((a["stage"], b["stage"]), ("watch", "final"))
            self.assertEqual(a["boot"], Path("/proc/sys/kernel/random/boot_id").read_text().strip())
            self.assertIn("success", a)
            self.assertIn("fail", a)
            self.assertGreaterEqual(b["uptime"], a["uptime"])
            self.assertEqual(log.stat().st_mode & 0o077, 0)

    def test_only_network_waits_and_lid_transitions_are_logged(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "test.jsonl"
            with patch("probe.lid", side_effect=["open", "closed", "closed"]):
                probe.watch(log, intervals=(0, 0))
            data = [json.loads(line) for line in log.read_text().splitlines()]
            self.assertEqual([row["lid"] for row in data], ["open", "closed"])
            for row in data:
                self.assertLessEqual(set(row["network"]), {"NetworkManager", "wpa_supplicant"})


if __name__ == "__main__":
    unittest.main()
