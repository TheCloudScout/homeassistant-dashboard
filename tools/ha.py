"""Tiny Home Assistant helper: login, REST and websocket calls.

Usage: ha.py [login | status | tokens | prune [--yes] | logout]
The server address comes from env HA_URL (http://host:8123); without it, the default below is used.
login takes the password from env HA_PW and the one-time code from env HA_OTP, else asks. Neither is stored.
Token cache: the macOS login Keychain, service ha-claude (access + refresh token, no password).
"""
import base64
import getpass
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = os.environ.get("HA_URL", "http://<HA_HOST>:8123").rstrip("/")
CLIENT_ID = BASE + "/"
KC_SERVICE = "ha-claude"
KC_ACCOUNT = "claude"
KC_NOT_FOUND = 44  # exit code of `security` when the item doesn't exist
SECURITY = "/usr/bin/security"
TOKEN_KEYS = {"access_token", "refresh_token", "expires_at"}
NO_HOST = "set HA_URL to your Home Assistant address, for example HA_URL=http://homeassistant.local:8123"


class KeychainContentError(RuntimeError):
    """The Keychain answered, but the stored item is not a usable token set."""


def _host_is_placeholder():
    # The published copy of this file carries a placeholder instead of a real address.
    return "<" in BASE


def _security(args, stdin=None):
    try:
        return subprocess.run([SECURITY, *args], input=stdin, capture_output=True, text=True, timeout=15)
    except subprocess.TimeoutExpired:
        raise RuntimeError("the Keychain did not answer within 15 s") from None


def _kc_read():
    res = _security(["find-generic-password", "-a", KC_ACCOUNT, "-s", KC_SERVICE, "-w"])
    if res.returncode == KC_NOT_FOUND:
        return None
    if res.returncode:
        raise RuntimeError(f"read failed (security exit code {res.returncode})")
    try:
        tok = json.loads(base64.b64decode(res.stdout))
    except ValueError:
        raise KeychainContentError(f"item {KC_SERVICE} does not hold a readable token") from None
    if not isinstance(tok, dict) or not TOKEN_KEYS <= tok.keys():
        raise KeychainContentError(f"item {KC_SERVICE} does not hold a complete token")
    return tok


def _kc_write(tok):
    # The command goes to `security -i` on stdin, so the value never shows up in the process list.
    value = base64.b64encode(json.dumps(tok).encode()).decode()
    res = _security(["-i"], f"add-generic-password -a {KC_ACCOUNT} -s {KC_SERVICE} -U -w {value}\n")
    if res.returncode:
        raise RuntimeError(f"write failed (security exit code {res.returncode})")


def _kc_delete():
    res = _security(["delete-generic-password", "-a", KC_ACCOUNT, "-s", KC_SERVICE])
    if res.returncode not in (0, KC_NOT_FOUND):
        raise RuntimeError(f"delete failed (security exit code {res.returncode})")


def _post_form(path, data):
    req = urllib.request.Request(BASE + path, data=urllib.parse.urlencode(data).encode(), method="POST")
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def _post_json(path, data):
    req = urllib.request.Request(BASE + path, data=json.dumps(data).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def _revoke(refresh_token):
    # HA answers 200 with an empty body, so there is nothing to parse.
    req = urllib.request.Request(BASE + "/auth/revoke", data=urllib.parse.urlencode({"token": refresh_token}).encode(),  # scrub:allow
                                 method="POST")
    with urllib.request.urlopen(req, timeout=20) as r:
        r.read()


def _ask(value, env, prompt):
    if value:
        return value
    if not sys.stdin.isatty():
        raise SystemExit(f"login needs {env}: there is no terminal to ask at")
    return getpass.getpass(prompt)


def _login_failed(res):
    """One line for a login flow reply that doesn't lead anywhere."""
    kind = res.get("type")
    if kind == "form":
        step_id = res.get("step_id")
        if res.get("errors") and step_id in ("init", "select_mfa_module", "mfa"):
            return SystemExit("login failed: " + json.dumps(res["errors"]))
        return SystemExit(f"login failed: unexpected step '{step_id or 'unknown'}'")
    reason = res.get("reason")
    return SystemExit(f"login failed: {kind or 'unknown reply'}" + (f" ({reason})" if reason else ""))


def _authorize(username, password, code):
    """Run the login flow (password, and a one-time code when HA asks) and return a new token set."""
    password = _ask(password, "HA_PW", f"Home Assistant password for {username}: ")
    flow = _post_json("/auth/login_flow", {"client_id": CLIENT_ID, "handler": ["homeassistant", None],
                                           "redirect_uri": CLIENT_ID + "?auth_callback=1"})
    if flow.get("type") != "form" or flow.get("step_id") != "init":
        raise _login_failed(flow)
    step = "/auth/login_flow/" + flow["flow_id"]
    res = _post_json(step, {"client_id": CLIENT_ID, "username": username, "password": password})  # scrub:allow
    if res.get("step_id") == "select_mfa_module":
        res = _post_json(step, {"client_id": CLIENT_ID, "multi_factor_auth_module": "totp"})
    if res.get("step_id") == "mfa":
        code = "".join(_ask(code, "HA_OTP", "One-time code: ").split())  # apps show it as "123 456"
        res = _post_json(step, {"client_id": CLIENT_ID, "code": code})
    if res.get("type") != "create_entry":
        raise _login_failed(res)
    tok = _post_form("/auth/token", {"grant_type": "authorization_code", "code": res["result"],
                                     "client_id": CLIENT_ID})
    tok["expires_at"] = time.time() + tok["expires_in"] - 60
    tok["client_id"] = CLIENT_ID  # HA only refreshes a token for the address it was made with
    return tok


class _Unverified(Exception):
    """The new set was written, but the Keychain can't be read to confirm it."""


def _holds(stored, tok):
    return stored is not None and stored.get("refresh_token") == tok["refresh_token"]


def _is_stored(tok):
    try:
        stored = _kc_read()
    except KeychainContentError:
        return False
    except RuntimeError as e:
        raise _Unverified(str(e)) from None
    return _holds(stored, tok)


def _may_be_stored(tok):
    """True unless the Keychain can be read and does not hold this set."""
    try:
        return _holds(_kc_read(), tok)
    except BaseException:
        return True


def _unverified(e):
    return SystemExit(f"Keychain trouble: {e}; the new token was written but could not be read back, "
                      "nothing revoked: check with ha.py status, then ha.py prune")


def _store_new(tok, had_previous):
    """Store the set from a login and check that it stayed: a refresh elsewhere can write the old set back."""
    try:
        _kc_write(tok)
        if not _is_stored(tok):
            _kc_write(tok)
            if not _is_stored(tok):
                raise RuntimeError("the new token did not stay stored")
    except _Unverified as e:
        # It is most likely stored, so revoking it could lock every session out: revoke nothing.
        raise _unverified(e)
    except BaseException as e:
        # A write can land and still fail: never revoke a token the Keychain may be holding.
        if _may_be_stored(tok):
            if isinstance(e, RuntimeError):
                raise _unverified(e)
            raise
        # Nobody will ever use the new token, so don't leave it behind.
        try:
            _revoke(tok["refresh_token"])
            outcome = "the new token was revoked"
        except OSError:
            outcome = "the new token could not be revoked (run ha.py prune to clean up)"
        if not isinstance(e, RuntimeError):
            raise
        if had_previous:
            outcome += " and the previous login is still in place"
        raise SystemExit(f"Keychain trouble: {e}; {outcome}")


def _restore_if_overwritten(tok):
    """After the old token is revoked: a late refresh may have written the old set over the new one.
    Returns a warning line when that couldn't be checked or repaired."""
    try:
        stored = _kc_read()
        if stored is not None and stored.get("refresh_token") != tok["refresh_token"]:
            _kc_write(tok)
    except RuntimeError as e:
        return f"Keychain trouble after login ({e}): run ha.py status, and ha.py login again if that fails"
    return None


def login(username="claude"):
    # Take the secrets out of the environment first, so no child process inherits them.
    password = os.environ.pop("HA_PW", None)
    code = os.environ.pop("HA_OTP", None)
    if _host_is_placeholder():
        raise SystemExit(NO_HOST)
    unreadable = False
    try:
        old = _kc_read()
    except KeychainContentError:
        # An unreadable or wrong-shaped item doesn't block a login: the new set replaces it.
        old, unreadable = None, True
    except RuntimeError as e:
        raise SystemExit(f"Keychain trouble: {e}")
    old_refresh = old.get("refresh_token") if isinstance(old, dict) else None
    try:
        tok = _authorize(username, password, code)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"login failed: HTTP {e.code}")
    except OSError as e:
        raise SystemExit(f"can't reach Home Assistant at {BASE}: {e}")
    _store_new(tok, old_refresh is not None)
    message = "logged in, token stored in the Keychain"
    warning = None
    if old_refresh and old_refresh != tok["refresh_token"]:
        try:
            _revoke(old_refresh)
            message += ", previous token revoked"
        except OSError:
            message += ", but the previous token could not be revoked: run ha.py prune to clean up"
        warning = _restore_if_overwritten(tok)  # before any output: a closed pipe must not skip it
    print(message)
    if warning:
        print(warning)
    if unreadable:
        print("the previous token could not be read and was not revoked: ha.py prune cleans up")
    return tok["access_token"]


def _store(tok):
    try:
        _kc_write(tok)
    except RuntimeError as e:
        raise SystemExit(f"Keychain trouble: {e}")


def _load():
    try:
        tok = _kc_read()
    except RuntimeError as e:
        raise SystemExit(f"Keychain trouble: {e}")
    if tok is None:
        raise SystemExit("not logged in: run ha.py login")
    if not isinstance(tok, dict) or not TOKEN_KEYS <= tok.keys():
        raise SystemExit(f"Keychain trouble: item {KC_SERVICE} does not hold a complete token")
    return tok


def tokens():
    if _host_is_placeholder():
        raise SystemExit(NO_HOST)
    # Read the Keychain on every call: another session may have logged in again in the meantime.
    tok = _load()
    if time.time() > tok["expires_at"]:
        try:
            # Another session may have logged in through another address (host name or IP): use the token's own.
            new = _post_form("/auth/token", {"grant_type": "refresh_token", "refresh_token": tok["refresh_token"],  # scrub:allow
                                             "client_id": tok.get("client_id", CLIENT_ID)})
        except urllib.error.HTTPError as e:
            # A server error or an unreachable HA (any other OSError) passes through, so callers can retry.
            if e.code >= 500:
                raise
            if e.code == 400:
                # Another session's login revokes our token: then the newer one is already stored.
                stored = _load()
                if stored["refresh_token"] != tok["refresh_token"]:
                    return stored
                raise SystemExit(f"refresh token refused (HTTP {e.code}): run ha.py login")
            hint = ": this user may only be allowed to sign in from the local network" if e.code == 403 else ""
            raise SystemExit(f"token refresh failed: HTTP {e.code}{hint}")
        tok["access_token"] = new["access_token"]
        tok["expires_at"] = time.time() + new["expires_in"] - 60
        # A login (or logout) may have happened while we were refreshing: don't write the old set back over it.
        stored = _load()
        if stored["refresh_token"] != tok["refresh_token"]:
            return stored
        _store(tok)
    return tok


def token():
    return tokens()["access_token"]


def rest(method, path, data=None, accept="application/json"):
    req = urllib.request.Request(BASE + path, method=method,
                                 data=None if data is None else json.dumps(data).encode(),
                                 headers={"Authorization": "Bearer " + token(),
                                          "Content-Type": "application/json", "Accept": accept})
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read().decode()
        return json.loads(body) if accept == "application/json" and body else body


class WS:
    def __init__(self):
        try:
            import websocket
        except ImportError:
            raise SystemExit("needs the websocket-client package: run this command with a Python that has it "
                             "(python3 -m venv DIR && DIR/bin/pip install websocket-client)")
        self.ws = websocket.create_connection(BASE.replace("http", "ws") + "/api/websocket", timeout=60)
        self.ws.recv()
        self.ws.send(json.dumps({"type": "auth", "access_token": token()}))  # scrub:allow
        msg = json.loads(self.ws.recv())
        if msg["type"] != "auth_ok":
            raise SystemExit("ws auth failed: the stored token was refused. Run ha.py login.")
        self.i = 0

    def call(self, type_, **kw):
        self.i += 1
        self.ws.send(json.dumps({"id": self.i, "type": type_, **kw}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == self.i and msg["type"] == "result":
                if not msg["success"]:
                    raise RuntimeError(f"{type_}: {msg['error']}")
                return msg["result"]

    def close(self):
        self.ws.close()


def _logout():
    tok = _load()
    try:
        _revoke(tok["refresh_token"])
    except OSError as e:
        raise SystemExit(f"can't revoke at Home Assistant ({BASE}), still logged in: {e}")
    try:
        _kc_delete()
    except RuntimeError as e:
        raise SystemExit(f"Keychain trouble: {e}")
    print("logged out, token revoked and removed from the Keychain")


def _status(ws):
    me = ws.call("auth/current_user")
    listed = ws.call("auth/refresh_tokens")
    created = next((t["created_at"][:10] for t in listed if t["is_current"]), "unknown")
    mfa = ", ".join(m["name"] for m in me["mfa_modules"] if m["enabled"]) or "none"
    print(f"user: {me['name']} (admin: {'yes' if me['is_admin'] else 'no'}, "
          f"owner: {'yes' if me['is_owner'] else 'no'})")
    print(f"second factor: {mfa}")
    print(f"token stored in: macOS login Keychain (service {KC_SERVICE}, account {KC_ACCOUNT})")
    minutes = max(0, int((tokens()["expires_at"] - time.time()) / 60))
    print(f"this token: created {created}, access token expires in {minutes} min")
    print(f"tokens of 'claude': {sum(t['type'] == 'normal' for t in listed)} sign-in, "
          f"{sum(t['type'] == 'long_lived_access_token' for t in listed)} long-lived")


def _list_tokens(ws):
    for t in ws.call("auth/refresh_tokens"):
        print(f"{'*' if t['is_current'] else ' '} {t['id']}  {t['type']}  {t['client_name'] or t['client_id'] or '-'}  "
              f"created {t['created_at']}  last used {t['last_used_at'] or 'never'} from {t['last_used_ip'] or '-'}")
    print("* = the token used here")


def _prune(ws, yes):
    listed = ws.call("auth/refresh_tokens")
    if sum(bool(t["is_current"]) for t in listed) != 1:
        print("can't tell which token is in use: nothing revoked", file=sys.stderr)
        return 1
    others = [t for t in listed if t["type"] == "normal" and not t["is_current"]]
    kept = sum(t["type"] != "normal" for t in listed)
    if kept:
        print(f"left {kept} long-lived token(s) alone")
    if not others:
        print("nothing to revoke")
        return 0
    if not yes:
        question = (f"Revoke {len(others)} other tokens of 'claude'? Other Macs and browsers signed in as 'claude' "
                    "get signed out. [y/N] ")
        try:
            answer = input(question)
        except EOFError:
            answer = ""
        if answer.strip().lower() not in ("y", "yes"):
            print("nothing revoked")
            return 0
    failed = 0
    for t in others:
        try:
            ws.call("auth/delete_refresh_token", refresh_token_id=t["id"])
        except RuntimeError:
            failed += 1
    print(f"revoked {len(others) - failed}")
    if failed:
        print(f"{failed} could not be revoked")
    return 1 if failed else 0


def _run(command, options):
    if command == "login":
        login()
    elif command == "logout":
        _logout()
    else:
        tokens()  # not logged in: stop here, before connecting
        ws = WS()
        try:
            if command == "status":
                _status(ws)
            elif command == "tokens":
                _list_tokens(ws)
            else:
                return _prune(ws, bool(options))
        finally:
            ws.close()
    return 0


def main(argv):
    command, options = (argv[0], argv[1:]) if argv else ("login", [])
    known = command in ("login", "status", "tokens", "prune", "logout")
    if not known or (options and not (command == "prune" and options == ["--yes"])):
        print("usage: ha.py [login | status | tokens | prune [--yes] | logout]", file=sys.stderr)
        return 2
    if _host_is_placeholder():
        print(NO_HOST, file=sys.stderr)
        return 2
    try:
        code = _run(command, options)
        sys.stdout.flush()  # a closed pipe shows up here, not at interpreter exit
    except BrokenPipeError:
        # Output piped into `head` or similar. As in the Python docs on SIGPIPE: point stdout at devnull.
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
        return 0
    except OSError as e:
        print(f"can't reach Home Assistant at {BASE}: {e}", file=sys.stderr)
        return 1
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
