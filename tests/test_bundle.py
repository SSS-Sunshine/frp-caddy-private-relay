import importlib.util
from pathlib import Path
import re
import unittest
import tomllib
import tempfile
import json
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]

def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / filename)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result

class BundleTests(unittest.TestCase):
    def text(self, rel):
        return (ROOT / rel).read_text(encoding="utf-8")
    def test_port_consistency(self):
        client = tomllib.loads(self.text("templates/frpc.toml.tmpl"))
        server = tomllib.loads(self.text("templates/frps.toml.tmpl"))
        ports = [p["remotePort"] for p in client["proxies"]]
        self.assertEqual(len(ports), len(set(ports)))
        self.assertEqual(set(ports), {p["single"] for p in server["allowPorts"]})
        self.assertEqual(server["proxyBindAddr"], "127.0.0.1")
        self.assertTrue(server["transport"]["tls"]["force"])
        self.assertEqual(client["auth"]["tokenSource"]["type"], "file")
        ssh = next(p for p in client["proxies"] if p["localPort"] == 22022)
        self.assertNotIn("healthCheck", ssh)
    def test_runtime_fix(self):
        self.assertIn("RuntimeDirectory=sshd", self.text("systemd/edge/sshd-edge-tunnel.service"))
        for f in ("systemd/edge/sshd-edge-tunnel.service", "systemd/edge/ssh.service.d/90-preserve-runtime-for-tunnel.conf"):
            self.assertIn("RuntimeDirectoryPreserve=yes", self.text(f))
    def test_public_socket_pairs(self):
        for name, port, landing in (("ssh", 12222, 18022), ("rustdesk", 21118, 18118)):
            base = f"systemd/relay/edge-{name}-tunnel"
            self.assertIn(f"ListenStream=[::]:{port}", self.text(base + ".socket"))
            self.assertIn(f"127.0.0.1:{landing}", self.text(base + ".service"))
    def test_render_rejects_unsafe_input(self):
        render = module("render", "render.py")
        with self.assertRaises(ValueError):
            render.load_config(ROOT / "config.example.json")
    def test_render_valid_config_and_no_overwrite(self):
        render = module("render_valid", "render.py")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "templates").mkdir()
            for src in (ROOT / "templates").glob("*.tmpl"):
                (root / "templates" / src.name).write_text(src.read_text(), encoding="utf-8")
            config = {
                "RELAY_DOMAIN": "relay.invalid", "EDGE_USER": "tunnel",
                "FRPS_DASHBOARD_PASSWORD": "test-only-" + "X" * 32,
                "WEB_PASSWORD_HASH": "$2b$12$" + "A" * 53,
            }
            config_path = root / "config.json"
            config_path.write_text(json.dumps(config), encoding="utf-8")
            with patch.object(render, "ROOT", root):
                validated = render.load_config(config_path)
                render.render(validated, root / "dist")
                self.assertEqual(tomllib.loads((root / "dist/frpc.toml").read_text())["serverAddr"], "relay.invalid")
                self.assertNotIn("{{", (root / "dist/Caddyfile").read_text())
                with self.assertRaises(FileExistsError):
                    render.render(validated, root / "dist")
    def test_scanner_flags_sensitive_fixtures(self):
        guard = module("guard", "scan-export.py")
        # Generated fixtures stay in ignored dist/, never in the Git index.
        self.assertTrue(guard.FORBIDDEN_NAMES.search("pki/server.key"))
        self.assertTrue(guard.FORBIDDEN_NAMES.search(".env"))
        self.assertFalse(guard.FORBIDDEN_NAMES.search("templates/alidns.env.example"))
        self.assertGreaterEqual(len(guard.PATTERNS), 5)
    def test_templates_have_only_known_variables(self):
        render = module("render2", "render.py")
        for f in (ROOT / "templates").glob("*.tmpl"):
            self.assertTrue(set(re.findall(r"{{([A-Z_]+)}}", f.read_text())) <= render.KEYS)

if __name__ == "__main__":
    unittest.main()
