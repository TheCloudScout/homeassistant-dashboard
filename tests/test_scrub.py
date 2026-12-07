import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import scrub  # noqa: E402


class ScrubTests(unittest.TestCase):
    def test_private_ips(self):
        out = scrub.scrub_text("url: http://192.168.1.50:8123 dns 8.8.8.8 lan 10.0.4.2 vpn 172.20.1.1", {})  # scrub:allow
        self.assertEqual(out, "url: http://<PRIVATE_IP>:8123 dns 8.8.8.8 lan <PRIVATE_IP> vpn <PRIVATE_IP>")

    def test_literal_wins_over_regex(self):
        lit = {"192.168.1.50": "<HA_HOST>", "Jane": "<PARTNER>"}  # scrub:allow
        self.assertEqual(scrub.scrub_text("http://192.168.1.50:8123 by Jane", lit), "http://<HA_HOST>:8123 by <PARTNER>")  # scrub:allow

    def test_longest_literal_first(self):
        lit = {"jane": "partner", "mobile_app_jane_s_iphone": "mobile_app_phone_2"}
        self.assertEqual(scrub.scrub_text("notify.mobile_app_jane_s_iphone", lit), "notify.mobile_app_phone_2")

    def test_buienradar_coords(self):
        url = "https://gpsgadget.buienradar.nl/data/raintext?lat=52.00&lon=4.00"  # scrub:allow
        self.assertEqual(scrub.scrub_text(url, {}), "https://gpsgadget.buienradar.nl/data/raintext?lat=<LAT>&lon=<LON>")

    def test_yaml_lat_lon(self):
        self.assertEqual(scrub.scrub_text("latitude: 52.0000\nlongitude: 4.0000", {}), "latitude: <LAT>\nlongitude: <LON>")  # scrub:allow
        self.assertEqual(scrub.scrub_text('{"latitude": 52.00, "longitude": 4.00}', {}), '{"latitude": <LAT>, "longitude": <LON>}')  # scrub:allow

    def test_email_and_jwt(self):
        jwt = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJhYmMxMjMifQ.c2lnbmF0dXJlX3ZhbHVlX2hlcmU"  # scrub:allow
        self.assertEqual(scrub.scrub_text(f"mail me@example.org token {jwt}", {}), "mail <EMAIL> token <TOKEN>")  # scrub:allow

    def test_credentials_in_url(self):
        self.assertEqual(scrub.scrub_text("db_url: mysql://ha:s3cret@db/ha", {}), "db_url: mysql://<CREDENTIALS>@db/ha")  # scrub:allow

    def test_spotify_playlist_and_user_ids(self):
        text = "media_content_id: spotify:playlist:AbCdEfGh1234567890xyz and spotify:user:someone, show spotify:show:PublicShow123"  # scrub:allow
        self.assertEqual(scrub.scrub_text(text, {}), "media_content_id: spotify:playlist:<SPOTIFY_ID> and "
                         "spotify:user:<SPOTIFY_ID>, show spotify:show:PublicShow123")  # scrub:allow

    def test_load_literals_ignores_comment_keys(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.json"
            p.write_text('{"_comment": "how to use", "Jane": "Partner"}')
            self.assertEqual(scrub.load_literals(p), {"Jane": "Partner"})

    def test_check_skips_allow_marked_lines(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.py").write_text("ip = '192.168.1.9'  # scrub" + ":allow\nhost = '192.168.1.8'\n")  # scrub:allow
            self.assertEqual(scrub.check_tree(Path(d), {}), ["a.py:2: 192.168.1.8"])  # scrub:allow

    def test_secret_values_by_key(self):
        text = "password: hunter22\napi_key: 'sk-abc123def'\n  client_secret: \"xyz7890\"\nweb: {webhook_id: abcdef123}\nkeep: !secret wifi_password\n"  # scrub:allow
        self.assertEqual(scrub.scrub_text(text, {}), "password: <SECRET>\napi_key: '<SECRET>'\n  client_secret: \"<SECRET>\"\nweb: {webhook_id: <SECRET>}\nkeep: !secret wifi_password\n")

    def test_secret_key_rule_leaves_templates_alone(self):
        text = "{% set token = states('sensor.x') %}\npassword: !secret pw\ntoken: null\n"
        self.assertEqual(scrub.scrub_text(text, {}), text)

    def test_tokens_in_query_and_bearer(self):
        text = "url: /api/camera_proxy/camera.x?token=0a1b2c3d4e5f6a7b8c9d and Authorization: Bearer abcdefgh12345678"  # scrub:allow
        self.assertEqual(scrub.scrub_text(text, {}), "url: /api/camera_proxy/camera.x?token=<SECRET> and Authorization: Bearer <TOKEN>")

    def test_prefixed_and_integer_coordinates(self):
        text = "center_latitude: 52.01\nlat: 52\n\"lon\": 4.01\nhome_longitude=4"  # scrub:allow
        self.assertEqual(scrub.scrub_text(text, {}), "center_latitude: <LAT>\nlat: <LAT>\n\"lon\": <LON>\nhome_longitude=<LON>")

    def test_remote_hosts_ipv6_and_mac(self):
        text = "https://abcdef123.ui.nabu.casa/ and myhome.duckdns.org ula fd12:3456:789a::1 gua 2a02:a45f:1c2b:0:1::5 mac aa:bb:cc:dd:ee:ff"  # scrub:allow
        self.assertEqual(scrub.scrub_text(text, {}), "https://<REMOTE_HOST>/ and <REMOTE_HOST> ula <PRIVATE_IP> gua <PRIVATE_IP> mac <MAC>")

    def test_check_cli_fails_without_literals_file(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.yaml").write_text("name: ok\n")
            r = subprocess.run([sys.executable, str(ROOT / "tools/scrub.py"), "--check", d, "--literals", str(Path(d) / "missing.json")],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 2)
            self.assertIn("missing.json", r.stderr)
            r = subprocess.run([sys.executable, str(ROOT / "tools/scrub.py"), "--check", d, "--no-literals"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0)

    def test_export_refuses_without_literals_file(self):
        with tempfile.TemporaryDirectory() as d:
            r = subprocess.run([sys.executable, str(ROOT / "tools/export_ha.py"), "--url", "http://127.0.0.1:9", "--token", "x",
                                "--out", str(Path(d) / "out"), "--scrub", str(Path(d) / "missing.json")], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 2)
            self.assertIn("missing.json", r.stderr)

    def test_find_leaks_reports_survivors(self):
        leaks = scrub.find_leaks("host 192.168.1.2, owner JANE, lat=52.00", {"Jane": "<PARTNER>"})  # scrub:allow
        self.assertIn("192.168.1.2", leaks)  # scrub:allow
        self.assertIn("JANE", leaks)
        self.assertIn("lat=52.00", leaks)  # scrub:allow
        self.assertEqual(scrub.find_leaks(scrub.scrub_text("host 192.168.1.2 lat=52.00", {}), {}), [])  # scrub:allow

    def test_check_cli_skips_local_literals_file(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "tools").mkdir()
            (Path(d) / "tools/scrub.local.json").write_text('{"Jane": "<PARTNER>"}')
            (Path(d) / "a.yaml").write_text("name: Jane\n")
            r = subprocess.run([sys.executable, str(ROOT / "tools/scrub.py"), "--check", d,
                                "--literals", str(Path(d) / "tools/scrub.local.json")], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("a.yaml", r.stdout)
            self.assertNotIn("scrub.local.json", r.stdout)

    def test_export_failure_leaves_out_untouched(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "home-assistant"
            (out / "config").mkdir(parents=True)
            (out / "config/automations.yaml").write_text("keep me\n")
            r = subprocess.run([sys.executable, str(ROOT / "tools/export_ha.py"), "--url", "http://127.0.0.1:9",
                                "--token", "x", "--out", str(out), "--no-literals"], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 1, r.stderr)
            self.assertEqual((out / "config/automations.yaml").read_text(), "keep me\n")
            self.assertEqual(sorted(p.name for p in Path(d).iterdir()), ["home-assistant"])


if __name__ == "__main__":
    unittest.main()
