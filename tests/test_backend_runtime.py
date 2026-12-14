"""Validate Docker routing and runtime isolation without starting containers."""
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]


class BackendRuntimeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.compose = json.loads(subprocess.check_output(
            ["docker", "compose", "--profile", "unselected", "config", "--format", "json"], cwd=ROOT, text=True
        ))
        cls.services = cls.compose["services"]
        cls.nginx = (ROOT / "docker/nginx/default.conf").read_text()

    def test_http_hosts_keep_distinct_roots(self):
        for host, directory in (
            ("batchnav-api", "batch-nav/sync-bk"),
            ("backend-api", "BatchNav__Back__v2-NoExcuses"),
        ):
            self.assertRegex(self.nginx, rf"server_name {host} \*\.{host};")
            self.assertIn(f"root /var/www/nginx/{directory}/public;", self.nginx)

    def test_workers_are_not_defined_or_started_by_compose(self):
        self.assertEqual(set(self.services), {"php-nginx", "php-apache", "nginx", "apache"})
        self.assertEqual(set(self.services["nginx"]["depends_on"]), {"php-nginx"})
        self.assertNotIn("laravel-reverb.sh", (ROOT / "docker-compose.yml").read_text())
        self.assertEqual({p["target"] for p in self.services["nginx"]["ports"]}, {80, 8081, 8082})

    def test_websockets_and_publishers_route_to_separate_servers(self):
        for port in (8081, 8082):
            self.assertIn(f"set $reverb_upstream php-nginx:{port};", self.nginx)
            self.assertIn(f"listen {port};", self.nginx)
        self.assertEqual(self.nginx.count("location ~ ^/(app|apps)(/|$)"), 2)
        self.assertIn("listen 8080;", self.nginx)
        self.assertNotIn("proxy_pass http://php-nginx:8080;", self.nginx)
        proxy = (ROOT / "docker/nginx/reverb-proxy.conf").read_text()
        self.assertIn("proxy_set_header Upgrade $http_upgrade;", proxy)
        self.assertIn("proxy_set_header Connection $connection_upgrade;", proxy)
        self.assertIn("resolver 127.0.0.11", proxy)
        self.assertTrue(any(v["target"] == "/etc/nginx/reverb-proxy.conf" for v in self.services["nginx"]["volumes"]))
        self.assertFalse(any(p["target"] == 8081 for p in self.services["php-nginx"]["ports"]))

    def test_nginx_targets_start_infra_first(self):
        makefile = (ROOT / "Makefile").read_text()
        self.assertIn("NGINX_SERVICES = php-nginx nginx", makefile)
        self.assertIn("nginx-up: infra-up", makefile)
        self.assertIn("--build $(NGINX_SERVICES)", makefile)


if __name__ == "__main__":
    unittest.main()
