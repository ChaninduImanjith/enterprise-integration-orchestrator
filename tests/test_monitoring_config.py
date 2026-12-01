import json
import unittest
from pathlib import Path

import yaml


class TestMonitoringConfigs(unittest.TestCase):
    def test_prometheus_config_is_valid_yaml(self):
        prom_path = Path("monitoring/prometheus.yml")
        self.assertTrue(prom_path.exists())
        data = yaml.safe_load(prom_path.read_text(encoding="utf-8"))
        self.assertEqual(data["scrape_configs"][0]["metrics_path"], "/metrics")

    def test_grafana_dashboard_is_valid_json(self):
        dash_path = Path("monitoring/grafana-dashboard.json")
        self.assertTrue(dash_path.exists())
        data = json.loads(dash_path.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(data["panels"]), 4)

