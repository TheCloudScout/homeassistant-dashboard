#!/usr/bin/env python3
"""Export the live Home Assistant config behind the Huis dashboard into home-assistant/.

Read-only: it reads the dashboard, helpers, UI helper settings and the YAML files, and changes
nothing in Home Assistant. Options flows are opened only to read the current values and are
cancelled straight away. secrets.yaml, the auth store and the databases are never read.
Every file passes through tools/scrub.py, and the export is only written when nothing
private is left.

    pip install websocket-client pyyaml
    HA_URL=http://<HA_HOST>:8123 python3 tools/export_ha.py

The token: on a Mac, log in once with tools/ha.py and the export takes a short-lived token from the
Keychain. Anywhere else, pass a long-lived token as HA_TOKEN or --token.

The YAML files are read through the File editor add-on, so that add-on must be installed.
"""
import argparse
import json
import os
import shutil
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scrub  # noqa: E402

DASHBOARD = "huis-camera"
HELPER_LIST_DOMAINS = ["input_boolean", "input_select", "input_number", "input_text",
                       "input_datetime", "counter", "timer", "schedule"]
ENTRY_DOMAINS = ["template", "group", "derivative", "utility_meter", "scrape", "sql"]
CONFIG_FILES = ["configuration.yaml", "automations.yaml", "scripts.yaml", "scenes.yaml", "customize.yaml"]
CONFIG_DIRS = ["templates", "rest_commands"]
NEVER = {"secrets.yaml"}
ROOT = Path(__file__).resolve().parents[1]


class HA:
    def __init__(self, url: str, token: str):  # scrub:allow
        import websocket  # websocket-client
        self.url, self.token, self.i = url.rstrip("/"), token, 0
        self.ws = websocket.create_connection(self.url.replace("http", "ws", 1) + "/api/websocket", timeout=30)
        self.ws.recv()
        self.ws.send(json.dumps({"type": "auth", "access_token": token}))  # scrub:allow
        if json.loads(self.ws.recv()).get("type") != "auth_ok":
            raise RuntimeError("authentication failed, check HA_TOKEN")
        self._ingress = None

    def call(self, type_, **kw):
        self.i += 1
        self.ws.send(json.dumps({"id": self.i, "type": type_, **kw}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == self.i and msg.get("type") == "result":
                if not msg["success"]:
                    raise RuntimeError(f"{type_}: {msg['error']}")
                return msg["result"]

    def rest(self, method, path, data=None):
        req = urllib.request.Request(self.url + path, method=method,
                                     data=None if data is None else json.dumps(data).encode(),
                                     headers={"Authorization": "Bearer " + self.token,
                                              "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read().decode()
            return json.loads(body) if body else None

    def _file_editor(self, path):
        if self._ingress is None:
            info = self.call("supervisor/api", endpoint="/addons/core_configurator/info", method="get")
            session = self.call("supervisor/api", endpoint="/ingress/session", method="post")["session"]
            self._ingress = (info["ingress_url"], "ingress_session=" + session)
        base, cookie = self._ingress
        req = urllib.request.Request(self.url + base + path, headers={"Cookie": cookie})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode()

    def config_file(self, rel: str) -> str:
        if Path(rel).name in NEVER:
            raise ValueError(f"refusing to read {rel}")
        return self._file_editor("api/file?filename=" + urllib.parse.quote("/homeassistant/" + rel))

    def config_dir(self, rel: str):
        listing = json.loads(self._file_editor("api/listdir?path=" + urllib.parse.quote("/homeassistant/" + rel)))
        return sorted(x["name"] for x in listing.get("content", []) if x["type"] == "file")

    def entry_options(self, entry_id: str) -> dict:
        flow = self.rest("POST", "/api/config/config_entries/options/flow", {"handler": entry_id})
        try:
            if flow.get("type") != "form":
                return {"_flow": flow.get("type"), "_menu": flow.get("menu_options")}
            return form_values(flow.get("data_schema", []))
        finally:
            self.rest("DELETE", f"/api/config/config_entries/options/flow/{flow['flow_id']}")


# Never exported, even when the scrubber wouldn't recognise the value.
REDACT_FIELDS = {"username", "password", "headers", "api_key", "token"}


def form_values(schema) -> dict:
    """Current values of an options-flow form, including fields inside collapsible sections ('expandable').
    Credentials (password selectors and REDACT_FIELDS) come out as <REDACTED>."""
    out = {}
    for field in schema:
        name = field["name"]
        if field.get("type") == "expandable":
            out[name] = form_values(field.get("schema", []))
            continue
        value = (field.get("description") or {}).get("suggested_value", field.get("default"))
        password = ((field.get("selector") or {}).get("text") or {}).get("type") == "password"
        out[name] = "<REDACTED>" if value is not None and (password or name in REDACT_FIELDS) else value
    return out


def to_yaml(data, header: str = "") -> str:
    import yaml

    class Dumper(yaml.SafeDumper):
        pass

    def text(dumper, s):
        style = "|" if "\n" in s and not any(line != line.rstrip() for line in s.splitlines()) else None
        return dumper.represent_scalar("tag:yaml.org,2002:str", s, style=style)

    Dumper.add_representer(str, text)
    body = yaml.dump(data, Dumper=Dumper, allow_unicode=True, sort_keys=False, width=4096)
    return (header + "\n" if header else "") + body


def collect(ha: HA) -> dict:
    """Return {relative path: text} for everything the export writes."""
    files = {}
    dash = ha.call("lovelace/config", url_path=DASHBOARD)
    files["dashboard/huis.yaml"] = to_yaml(dash, f"# Dashboard 'Huis' (url_path: {DASHBOARD}). Paste into the raw configuration editor.")
    res = [{"type": r["type"], "url": r["url"]} for r in ha.call("lovelace/resources")]
    files["dashboard/resources.yaml"] = to_yaml(res, "# Dashboard resources (Settings > Dashboards > Resources).")

    for domain in HELPER_LIST_DOMAINS:
        items = ha.call(f"{domain}/list")
        if items:
            data = {i["id"]: {k: v for k, v in i.items() if k != "id"} for i in sorted(items, key=lambda i: i["id"])}
            files[f"config/helpers/{domain}.yaml"] = to_yaml({domain: data}, "# UI helpers, in configuration.yaml format.")

    registry = ha.call("config/entity_registry/list")
    entries = [e for e in ha.call("config_entries/get") if e["domain"] in ENTRY_DOMAINS]
    for domain in ENTRY_DOMAINS:
        mine = sorted((e for e in entries if e["domain"] == domain), key=lambda e: e["title"])
        if not mine:
            continue
        out = []
        for e in mine:
            ids = sorted(r["entity_id"] for r in registry if r.get("config_entry_id") == e["entry_id"])
            out.append({"title": e["title"], "entities": ids, "options": ha.entry_options(e["entry_id"])})
        files[f"config/helpers/ui-{domain}.yaml"] = to_yaml(out, f"# {domain} helpers made in the UI (Settings > Devices & services > Helpers).")

    for rel in CONFIG_FILES:
        files[f"config/{rel}"] = ha.config_file(rel)
    for d in CONFIG_DIRS:
        for name in ha.config_dir(d):
            files[f"config/{d}/{name}"] = ha.config_file(f"{d}/{name}")
    return files


def export(url: str, token: str, out: Path, literals: dict) -> int:  # scrub:allow
    tmp = out.parent / f".export-{os.getpid()}"
    try:
        ha = HA(url, token)
        files = collect(ha)
        host = urllib.parse.urlparse(url).hostname
        if host:
            literals = {host: "<HA_HOST>", **literals}
        leaks = []
        for rel, text in files.items():
            clean = scrub.scrub_text(text, literals)
            leaks += [f"{rel}: {x}" for x in scrub.find_leaks(clean, literals)]
            (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
            (tmp / rel).write_text(clean, encoding="utf-8")
        if leaks:
            print("export not written, private values left:\n  " + "\n  ".join(leaks), file=sys.stderr)
            return 1
        for sub in ("dashboard", "config"):
            if (out / sub).exists():
                shutil.rmtree(out / sub)
            out.mkdir(parents=True, exist_ok=True)
            shutil.move(str(tmp / sub), str(out / sub))
        print(f"export: {len(files)} files written to {out}")
        return 0
    except Exception as exc:  # report and leave the existing export alone
        print(f"export failed: {exc}", file=sys.stderr)
        return 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def helper_token(url: str) -> str:
    """A short-lived access token from tools/ha.py (macOS Keychain), for when no token is given."""
    os.environ["HA_URL"] = url  # the helper reads its server address from here when it is imported
    import ha
    return ha.token()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default=os.environ.get("HA_URL"))
    ap.add_argument("--token", default=os.environ.get("HA_TOKEN"))
    ap.add_argument("--out", type=Path, default=ROOT / "home-assistant")
    ap.add_argument("--scrub", type=Path, default=scrub.LOCAL, help="literal replacements (git-ignored)")
    ap.add_argument("--no-literals", action="store_true", help="use the built-in scrub rules only")
    a = ap.parse_args(argv)
    if not a.url:
        ap.error("set HA_URL, or pass --url")
    try:
        token = a.token or helper_token(a.url)
    except OSError as e:
        ap.error(f"no token: set HA_TOKEN or pass --token (the Keychain helper tools/ha.py could not give one: {e})")
    literals = scrub.literals_or_exit(a.scrub, a.no_literals, "export")
    if literals is None:
        return 2
    return export(a.url, token, a.out, literals)


if __name__ == "__main__":
    sys.exit(main())
