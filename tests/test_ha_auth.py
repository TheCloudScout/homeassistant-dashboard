"""Offline tests for ha.py. HTTP is faked; the one real Keychain test uses service ha-claude-selftest."""
import base64
import contextlib
import importlib
import io
import json
import os
import subprocess
import sys
import time
import types
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

# ha.py sits next to this file (my private build folder) or in ../tools (the repo).
_HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(d) for d in (_HERE, _HERE.parent / "tools") if (d / "ha.py").is_file()]
import ha  # noqa: E402

SELFTEST_SERVICE = "ha-claude-selftest"
TEST_BASE = "http://ha.test:8123"


class HaTestCase(unittest.TestCase):
    """Pins the server address, so no test depends on this copy's default (the published copy has a placeholder)."""

    def setUp(self):
        for name, value in (("BASE", TEST_BASE), ("CLIENT_ID", TEST_BASE + "/")):
            patcher = mock.patch.object(ha, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)


def make_token(access="A1", refresh="R1", expires_in_s=1000):
    return {"access_token": access, "refresh_token": refresh, "expires_in": 1800, "token_type": "Bearer",  # scrub:allow
            "expires_at": time.time() + expires_in_s}


class FakeKeychain:
    def __init__(self):
        self.item = None
        self.error = None
        self.writes = 0
        self.deletes = 0

    def read(self):
        if self.error:
            raise self.error
        return None if self.item is None else dict(self.item)

    def write(self, tok):
        # A write replaces an unreadable item, so it can be read again afterwards.
        if isinstance(self.error, ha.KeychainContentError):
            self.error = None
        self.writes += 1
        self.item = dict(tok)

    def delete(self):
        self.deletes += 1
        self.item = None


class Recorder:
    """Stands in for _post_form / _post_json: remembers each call, then answers or raises."""

    def __init__(self):
        self.calls = []
        self.answer = None
        self.error = None

    def __call__(self, path, data):
        self.calls.append((path, data))
        if self.error:
            raise self.error
        return self.answer


class FakeLogin(Recorder):
    """The HA login flow: answers each step from a script, then hands out a new token set."""

    def __init__(self):
        super().__init__()
        self.steps = []

    def __call__(self, path, data):
        super().__call__(path, data)
        if path == "/auth/login_flow":
            return {"type": "form", "flow_id": "F1", "step_id": "init"}
        if path == "/auth/token":
            return {"access_token": "A2", "refresh_token": "R2", "expires_in": 1800, "token_type": "Bearer"}  # scrub:allow
        return self.steps.pop(0)


MFA_FORM = {"type": "form", "step_id": "mfa"}
DONE = {"type": "create_entry", "result": "CODE"}


class FakeWS:
    """Stands in for ha.WS: lists three tokens of 'claude' and remembers each call."""

    def __init__(self):
        self.calls = []
        self.closed = False
        self.listed = [self.entry(i, current=i == "id-now") for i in ("id-old", "id-now", "id-other")]

    @staticmethod
    def entry(id_, type_="normal", current=False):
        return {"id": id_, "type": type_, "client_id": ha.CLIENT_ID, "client_name": None,
                "created_at": "2026-12-01T10:00:00+00:00", "last_used_at": None, "last_used_ip": None,
                "is_current": current, "expire_at": None}

    def __call__(self):
        return self

    def call(self, type_, **kw):
        self.calls.append((type_, kw))
        if type_ == "auth/current_user":
            return {"name": "claude", "is_admin": True, "is_owner": False,
                    "mfa_modules": [{"id": "totp", "name": "Authenticator app", "enabled": True}]}
        if type_ == "auth/refresh_tokens":
            return self.listed
        return None

    def close(self):
        self.closed = True

    def deleted(self):
        return [kw["refresh_token_id"] for type_, kw in self.calls if type_ == "auth/delete_refresh_token"]


class FakeReply:
    """What urlopen gives back for /auth/revoke: 200, empty body."""
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, *args):
        return b""


class TokenTests(HaTestCase):
    def setUp(self):
        super().setUp()
        self.kc = FakeKeychain()
        self.http = Recorder()
        for name, fake in (("_kc_read", self.kc.read), ("_kc_write", self.kc.write), ("_kc_delete", self.kc.delete),
                           ("_post_form", self.http), ("_post_json", self.http)):
            patcher = mock.patch.object(ha, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def exit_message(self):
        with self.assertRaises(SystemExit) as caught:
            ha.token()
        message = str(caught.exception.code)
        self.assertNotIn("\n", message)
        return message

    def test_token_reads_keychain(self):
        self.kc.item = make_token()
        self.assertEqual(ha.token(), "A1")
        self.assertEqual(self.http.calls, [])

    def test_refresh_when_expired(self):
        self.kc.item = make_token(expires_in_s=-10)
        self.http.answer = {"access_token": "A2", "expires_in": 1800, "token_type": "Bearer"}  # scrub:allow
        before = time.time()
        self.assertEqual(ha.token(), "A2")
        self.assertEqual(self.http.calls, [("/auth/token", {"grant_type": "refresh_token", "refresh_token": "R1",
                                                            "client_id": ha.CLIENT_ID})])
        self.assertEqual(self.kc.item["access_token"], "A2")
        self.assertEqual(self.kc.item["refresh_token"], "R1")
        self.assertAlmostEqual(self.kc.item["expires_at"], before + 1800 - 60, delta=5)

    def test_refresh_uses_the_address_the_token_was_made_with(self):
        # HA only refreshes a token for the client_id it was made with. Another session may have logged in
        # through another address (homeassistant.local instead of the IP), so CLIENT_ID can be the wrong one.
        self.kc.item = {**make_token(expires_in_s=-10), "client_id": "http://other.test:8123/"}  # scrub:allow
        self.http.answer = {"access_token": "A2", "expires_in": 1800, "token_type": "Bearer"}  # scrub:allow
        self.assertEqual(ha.token(), "A2")
        self.assertEqual(self.http.calls[0][1]["client_id"], "http://other.test:8123/")
        self.assertEqual(self.kc.item["client_id"], "http://other.test:8123/")

    def test_placeholder_host_asks_for_ha_url(self):
        # The public copy of the helper ships with a placeholder host: it must ask for HA_URL, not try to connect.
        self.kc.item = make_token(expires_in_s=-1)
        self.http.answer = {"access_token": "A2", "expires_in": 1800}
        with mock.patch.object(ha, "BASE", "http://<HA_HOST>:8123"):
            message = self.exit_message()
        self.assertIn("HA_URL", message)
        self.assertEqual(self.http.calls, [])
        self.assertEqual(self.kc.item["access_token"], "A1")

    def test_not_logged_in(self):
        self.assertIn("ha.py login", self.exit_message())

    def test_other_session_follows_login(self):
        self.kc.item = make_token()
        self.assertEqual(ha.token(), "A1")
        self.kc.item = make_token("A9", "R9")
        self.assertEqual(ha.token(), "A9")

    def test_keychain_error_is_not_logout(self):
        self.kc.error = RuntimeError("locked")
        message = self.exit_message()
        self.assertIn("Keychain", message)
        self.assertNotIn("ha.py login", message)
        self.assertEqual((self.kc.writes, self.kc.deletes), (0, 0))

    def test_refresh_invalid_grant(self):
        self.kc.item = make_token(expires_in_s=-10)
        self.http.error = urllib.error.HTTPError(ha.BASE + "/auth/token", 400, "Bad Request", {}, io.BytesIO())
        self.addCleanup(self.http.error.close)
        self.assertIn("ha.py login", self.exit_message())
        self.assertEqual(self.kc.item["refresh_token"], "R1")
        self.assertEqual((self.kc.writes, self.kc.deletes), (0, 0))

    def test_ha_unreachable(self):
        self.kc.item = make_token(expires_in_s=-10)
        stored = dict(self.kc.item)
        self.http.error = urllib.error.URLError("no route to host")
        with self.assertRaises(urllib.error.URLError):
            ha.token()
        self.assertEqual(self.kc.item, stored)
        self.assertEqual((self.kc.writes, self.kc.deletes), (0, 0))

    def refused_with(self, code):
        error = urllib.error.HTTPError(ha.BASE + "/auth/token", code, "nope", {}, io.BytesIO())
        self.addCleanup(error.close)
        self.http.error = error
        self.kc.item = make_token(expires_in_s=-10)

    def test_refresh_server_error_propagates(self):
        self.refused_with(503)
        stored = dict(self.kc.item)
        with self.assertRaises(urllib.error.HTTPError) as caught:
            ha.token()
        self.assertEqual(caught.exception.code, 503)
        self.assertEqual(self.kc.item, stored)
        self.assertEqual((self.kc.writes, self.kc.deletes), (0, 0))

    def test_refresh_forbidden(self):
        for code in (401, 403):
            self.refused_with(code)
            message = self.exit_message()
            self.assertIn(str(code), message)
            self.assertNotIn("ha.py login", message)
            self.assertEqual("local network" in message, code == 403)
        self.assertEqual((self.kc.writes, self.kc.deletes), (0, 0))

    # F5 and F6d: the real WS class, with a fake websocket module
    def test_ws_auth_refused_points_to_login(self):
        self.kc.item = make_token()
        conn = mock.Mock()
        conn.recv.side_effect = [json.dumps({"type": "auth_required"}), json.dumps({"type": "auth_invalid"})]
        module = types.SimpleNamespace(create_connection=lambda *args, **kwargs: conn)
        with mock.patch.dict(sys.modules, {"websocket": module}), self.assertRaises(SystemExit) as caught:
            ha.WS()
        self.assertEqual(str(caught.exception.code),
                         "ws auth failed: the stored token was refused. Run ha.py login.")

    def test_ws_missing_package_says_how_to_get_it(self):
        with mock.patch.dict(sys.modules, {"websocket": None}), self.assertRaises(SystemExit) as caught:
            ha.WS()
        self.assertEqual(str(caught.exception.code),
                         "needs the websocket-client package: run this command with a Python that has it "
                         "(python3 -m venv DIR && DIR/bin/pip install websocket-client)")


    def test_wrong_shaped_item_is_keychain_trouble(self):
        for item in ({}, {"access_token": "A1"}):
            self.kc.item = item
            message = self.exit_message()
            self.assertIn("Keychain", message)
        self.assertEqual((self.kc.writes, self.kc.deletes), (0, 0))

    def refresh_while(self, meanwhile):
        def refresh(path, data):
            meanwhile()
            return {"access_token": "A2", "expires_in": 1800, "token_type": "Bearer"}  # scrub:allow
        return mock.patch.object(ha, "_post_form", refresh)

    def test_refresh_does_not_overwrite_newer_login(self):
        self.kc.item = make_token(expires_in_s=-10)
        with self.refresh_while(lambda: setattr(self.kc, "item", make_token("A9", "R9"))):
            self.assertEqual(ha.token(), "A9")
        self.assertEqual(self.kc.item["refresh_token"], "R9")
        self.assertEqual(self.kc.writes, 0)

    def test_refresh_does_not_undo_logout(self):
        self.kc.item = make_token(expires_in_s=-10)
        with self.refresh_while(lambda: setattr(self.kc, "item", None)):
            self.assertIn("not logged in", self.exit_message())
        self.assertIsNone(self.kc.item)
        self.assertEqual(self.kc.writes, 0)


    def test_refresh_refused_after_other_login_uses_new_token(self):
        self.kc.item = make_token(expires_in_s=-10)
        error = urllib.error.HTTPError(ha.BASE + "/auth/token", 400, "Bad Request", {}, io.BytesIO())
        self.addCleanup(error.close)

        def refused(path, data):
            self.kc.item = make_token("A9", "R9")
            raise error

        with mock.patch.object(ha, "_post_form", refused):
            self.assertEqual(ha.token(), "A9")
        self.assertEqual(self.kc.item["refresh_token"], "R9")
        self.assertEqual((self.kc.writes, self.kc.deletes), (0, 0))


class CommandTests(HaTestCase):
    """login, logout, status, tokens and prune: HTTP, websocket, Keychain and terminal are all faked."""

    def setUp(self):
        super().setUp()
        self.kc = FakeKeychain()
        self.http = FakeLogin()
        self.ws = FakeWS()
        self.revoke = mock.Mock()
        self.tty = mock.Mock()
        self.tty.isatty.return_value = False
        self.out, self.err = io.StringIO(), io.StringIO()
        for patcher in (mock.patch.object(ha, "_kc_read", self.kc.read),
                        mock.patch.object(ha, "_kc_write", self.kc.write),
                        mock.patch.object(ha, "_kc_delete", self.kc.delete),
                        mock.patch.object(ha, "_post_form", self.http),
                        mock.patch.object(ha, "_post_json", self.http),
                        mock.patch.object(ha, "_revoke", self.revoke),
                        mock.patch.object(ha, "WS", self.ws),
                        mock.patch("urllib.request.urlopen", side_effect=AssertionError("network used")),
                        mock.patch("sys.stdin", self.tty),
                        mock.patch.dict(os.environ, {}, clear=True),
                        contextlib.redirect_stdout(self.out),
                        contextlib.redirect_stderr(self.err)):
            patcher.__enter__()
            self.addCleanup(patcher.__exit__, None, None, None)

    def env(self, **values):
        os.environ.update(values)

    def failed_login(self, stored):
        with self.assertRaises(SystemExit) as caught:
            ha.login()
        message = str(caught.exception.code)
        self.assertNotIn("\n", message)
        for secret in ("hunter2", "123456", "A1", "R1", "A2", "R2"):
            self.assertNotIn(secret, message)
        self.assertEqual(self.kc.item, stored)
        return message

    def step_bodies(self):
        return [data for path, data in self.http.calls if path == "/auth/login_flow/F1"]

    def test_login_mfa(self):
        self.kc.item = make_token()
        self.env(HA_PW="hunter2", HA_OTP="123456")
        self.http.steps = [MFA_FORM, DONE]
        self.assertEqual(ha.login(), "A2")
        self.assertEqual(self.step_bodies(), [
            {"client_id": ha.CLIENT_ID, "username": "claude", "password": "hunter2"},  # scrub:allow
            {"client_id": ha.CLIENT_ID, "code": "123456"}])
        self.assertEqual(self.http.calls[-1], ("/auth/token", {"grant_type": "authorization_code", "code": "CODE",
                                                               "client_id": ha.CLIENT_ID}))
        self.assertEqual((self.kc.item["access_token"], self.kc.item["refresh_token"]), ("A2", "R2"))
        self.assertEqual(self.kc.item["client_id"], ha.CLIENT_ID)
        self.revoke.assert_called_once_with("R1")
        self.assertEqual(self.out.getvalue(), "logged in, token stored in the Keychain, previous token revoked\n")
        self.assertEqual(self.err.getvalue(), "")

    def test_login_select_mfa_module(self):
        self.env(HA_PW="hunter2", HA_OTP="123456")
        self.http.steps = [{"type": "form", "step_id": "select_mfa_module"}, MFA_FORM, DONE]
        ha.login()
        self.assertEqual(self.step_bodies()[1], {"client_id": ha.CLIENT_ID, "multi_factor_auth_module": "totp"})
        self.assertEqual(self.step_bodies()[2], {"client_id": ha.CLIENT_ID, "code": "123456"})

    def test_login_no_mfa(self):
        self.kc.item = make_token()
        self.env(HA_PW="hunter2")
        self.http.steps = [DONE]
        self.assertEqual(ha.login(), "A2")
        self.assertEqual(len(self.step_bodies()), 1)
        self.revoke.assert_called_once_with("R1")

    def test_login_first_time(self):
        self.env(HA_PW="hunter2")
        self.http.steps = [DONE]
        ha.login()
        self.assertEqual(self.kc.item["refresh_token"], "R2")
        self.revoke.assert_not_called()
        self.assertEqual(self.out.getvalue(), "logged in, token stored in the Keychain\n")

    def test_login_wrong_password(self):
        self.kc.item = stored = make_token()
        self.env(HA_PW="hunter2")
        self.http.steps = [{"type": "form", "step_id": "init", "errors": {"base": "invalid_auth"}}]
        self.assertIn("invalid_auth", self.failed_login(stored))
        self.revoke.assert_not_called()

    def test_login_wrong_code(self):
        self.kc.item = stored = make_token()
        self.env(HA_PW="hunter2", HA_OTP="123456")
        self.http.steps = [MFA_FORM, {"type": "form", "step_id": "mfa", "errors": {"base": "invalid_code"}}]
        self.assertIn("invalid_code", self.failed_login(stored))
        self.revoke.assert_not_called()

    def test_login_keychain_write_fails(self):
        self.kc.item = stored = make_token()
        self.env(HA_PW="hunter2")
        self.http.steps = [DONE]
        with mock.patch.object(ha, "_kc_write", side_effect=RuntimeError("write failed")):
            message = self.failed_login(stored)
        self.assertIn("Keychain", message)
        self.assertIn("the new token was revoked and the previous login is still in place", message)
        self.revoke.assert_called_once_with("R2")

    def test_login_keychain_write_fails_and_revoke_fails(self):
        self.kc.item = stored = make_token()
        self.env(HA_PW="hunter2")
        self.http.steps = [DONE]
        self.revoke.side_effect = urllib.error.URLError("no route to host")
        with mock.patch.object(ha, "_kc_write", side_effect=RuntimeError("write failed")):
            message = self.failed_login(stored)
        self.assertNotIn("was revoked", message)
        self.assertIn("ha.py prune", message)

    def test_login_placeholder_host_asks_for_ha_url(self):
        self.kc.item = stored = make_token()
        self.env(HA_PW="hunter2", HA_OTP="123456")
        self.http.steps = [DONE]
        with mock.patch.object(ha, "BASE", "http://<HA_HOST>:8123"):
            self.assertIn("HA_URL", self.failed_login(stored))
        self.assertEqual(self.http.calls, [])
        self.revoke.assert_not_called()

    def test_command_placeholder_host_asks_for_ha_url(self):
        self.kc.item = make_token()
        with mock.patch.object(ha, "BASE", "http://<HA_HOST>:8123"):
            self.assertEqual(ha.main(["logout"]), 2)
        self.assertIn("HA_URL", self.err.getvalue())
        self.revoke.assert_not_called()
        self.assertEqual(self.kc.deletes, 0)

    def test_login_no_tty(self):
        self.assertIn("HA_PW", self.failed_login(None))
        self.assertEqual(self.http.calls, [])

    def test_login_no_code_no_tty(self):
        self.kc.item = stored = make_token()
        self.env(HA_PW="hunter2")
        self.http.steps = [MFA_FORM]
        self.assertIn("HA_OTP", self.failed_login(stored))
        self.assertEqual(self.kc.writes, 0)
        self.revoke.assert_not_called()

    def test_login_ha_unreachable(self):
        self.kc.item = stored = make_token()
        self.env(HA_PW="hunter2")
        self.http.error = urllib.error.URLError("no route to host")
        self.assertIn("can't reach", self.failed_login(stored))
        self.assertEqual(self.kc.writes, 0)
        self.revoke.assert_not_called()

    def test_login_revoke_fails_after_store(self):
        self.kc.item = make_token()
        self.env(HA_PW="hunter2")
        self.http.steps = [DONE]
        self.revoke.side_effect = urllib.error.URLError("no route to host")
        self.assertEqual(ha.login(), "A2")
        self.assertEqual(self.kc.item["refresh_token"], "R2")
        self.assertNotIn("previous token revoked", self.out.getvalue())
        self.assertIn("could not be revoked", self.out.getvalue())
        self.assertTrue(self.out.getvalue().endswith("run ha.py prune to clean up\n"))

    def test_prune_keeps_current(self):
        self.kc.item = make_token()
        self.assertEqual(ha.main(["prune", "--yes"]), 0)
        self.assertEqual(self.ws.deleted(), ["id-old", "id-other"])
        self.assertTrue(self.ws.closed)

    def test_prune_asks_first(self):
        self.kc.item = make_token()
        with mock.patch("builtins.input", return_value="n") as ask:
            self.assertEqual(ha.main(["prune"]), 0)
        ask.assert_called_once_with("Revoke 2 other tokens of 'claude'? Other Macs and browsers signed in as "
                                    "'claude' get signed out. [y/N] ")
        self.assertEqual(self.ws.deleted(), [])

    def test_prune_leaves_long_lived_tokens(self):
        self.kc.item = make_token()
        self.ws.listed.append(self.ws.entry("id-long", "long_lived_access_token"))
        self.assertEqual(ha.main(["prune", "--yes"]), 0)
        self.assertEqual(self.ws.deleted(), ["id-old", "id-other"])
        self.assertIn("left 1 long-lived token(s) alone\n", self.out.getvalue())

    def test_prune_nothing_to_do(self):
        self.kc.item = make_token()
        self.ws.listed = [self.ws.entry("id-now", current=True),
                          self.ws.entry("id-long", "long_lived_access_token")]
        with mock.patch("builtins.input") as ask:
            self.assertEqual(ha.main(["prune"]), 0)
        ask.assert_not_called()
        self.assertEqual(self.ws.deleted(), [])
        self.assertIn("nothing to revoke\n", self.out.getvalue())

    def test_login_with_unreadable_old_item(self):
        self.kc.error = ha.KeychainContentError("item does not hold a readable token")
        self.env(HA_PW="hunter2")
        self.http.steps = [DONE]
        self.assertEqual(ha.login(), "A2")
        self.assertEqual(self.kc.item["refresh_token"], "R2")
        self.revoke.assert_not_called()
        self.assertEqual(self.out.getvalue(),
                         "logged in, token stored in the Keychain\n"
                         "the previous token could not be read and was not revoked: ha.py prune cleans up\n")

    def test_status_ha_unreachable_is_one_line(self):
        self.kc.item = make_token()
        with mock.patch.object(ha, "WS", side_effect=ConnectionRefusedError(61, "Connection refused")):
            self.assertEqual(ha.main(["status"]), 1)
        self.assertEqual(self.err.getvalue().count("\n"), 1)
        self.assertIn("can't reach Home Assistant", self.err.getvalue())

    def test_logout(self):
        self.kc.item = make_token()
        order = []
        self.revoke.side_effect = lambda t: order.append((t, self.kc.deletes))
        self.assertEqual(ha.main(["logout"]), 0)
        self.assertEqual(order, [("R1", 0)])
        self.assertIsNone(self.kc.item)

    def test_logout_ha_unreachable_keeps_item(self):
        self.kc.item = stored = make_token()
        self.revoke.side_effect = urllib.error.URLError("no route to host")
        with self.assertRaises(SystemExit) as caught:
            ha.main(["logout"])
        self.assertNotIn("\n", str(caught.exception.code))
        self.assertEqual(self.kc.item, stored)
        self.assertEqual(self.kc.deletes, 0)

    def test_status_prints_no_secrets(self):
        self.kc.item = make_token()
        self.assertEqual(ha.main(["status"]), 0)
        self.assertEqual(ha.main(["tokens"]), 0)
        printed = self.out.getvalue() + self.err.getvalue()
        for expected in ("claude", "id-now"):
            self.assertIn(expected, printed)
        for secret in ("A1", "R1"):
            self.assertNotIn(secret, printed)

    def test_no_arguments_means_login(self):
        self.env(HA_PW="hunter2")
        self.http.steps = [DONE]
        self.assertEqual(ha.main([]), 0)
        self.assertEqual(self.kc.item["refresh_token"], "R2")

    def test_unknown_command(self):
        for argv in (["frobnicate"], ["logout", "--yes"]):
            self.assertEqual(ha.main(argv), 2)
        self.assertEqual(self.err.getvalue().count("\n"), 2)
        self.assertIn("usage", self.err.getvalue())
        self.assertEqual((self.http.calls, self.ws.calls), ([], []))

    def test_command_unreachable_during_refresh_is_one_line(self):
        self.kc.item = make_token(expires_in_s=-10)
        self.http.error = urllib.error.URLError("no route to host")
        self.assertEqual(ha.main(["status"]), 1)
        self.assertEqual(self.err.getvalue().count("\n"), 1)
        self.assertIn("can't reach Home Assistant", self.err.getvalue())

    def test_status_content(self):
        self.kc.item = make_token()
        current = self.ws.entry("id-now", current=True)
        current["created_at"] = "2026-12-23T10:00:00+00:00"
        self.ws.listed = [self.ws.entry("id-old"), current, self.ws.entry("id-long", "long_lived_access_token")]
        self.assertEqual(ha.main(["status"]), 0)
        printed = self.out.getvalue()
        for expected in ("service ha-claude", "created 2026-12-23", "2 sign-in, 1 long-lived"):
            self.assertIn(expected, printed)
        for secret in ("A1", "R1"):
            self.assertNotIn(secret, printed)
        lines = printed.splitlines()
        self.assertEqual(lines[:3], ["user: claude (admin: yes, owner: no)", "second factor: Authenticator app",
                                     "token stored in: macOS login Keychain (service ha-claude, account claude)"])
        self.assertRegex(lines[3], r"^this token: created 2026-12-23, access token expires in \d+ min$")
        self.assertEqual(lines[4:], ["tokens of 'claude': 2 sign-in, 1 long-lived"])

    def test_status_without_current_token(self):
        self.kc.item = make_token()
        self.ws.listed = [self.ws.entry("id-old")]
        self.assertEqual(ha.main(["status"]), 0)
        self.assertIn("this token: created unknown, ", self.out.getvalue())

    def successful_login(self):
        self.kc.item = make_token()
        self.env(HA_PW="hunter2")
        self.http.steps = [DONE]

    def test_login_restores_token_overwritten_by_racing_refresh(self):
        self.successful_login()
        self.revoke.side_effect = lambda t: setattr(self.kc, "item", make_token())
        ha.login()
        self.assertEqual((self.kc.item["access_token"], self.kc.item["refresh_token"]), ("A2", "R2"))
        self.revoke.assert_called_once_with("R1")

    def overwrite_after_write(self, times):
        """The old set lands on top of the first `times` writes."""
        def write(tok):
            self.kc.write(tok)
            if self.kc.writes <= times:
                self.kc.item = make_token()
        return mock.patch.object(ha, "_kc_write", write)

    def test_login_stores_again_when_overwritten_before_revoke(self):
        self.successful_login()
        held = []
        self.revoke.side_effect = lambda t: held.append(self.kc.item["refresh_token"])
        with self.overwrite_after_write(1):
            ha.login()
        self.assertEqual(held, ["R2"])
        self.revoke.assert_called_once_with("R1")

    def test_login_overwritten_twice_is_a_failed_store(self):
        self.successful_login()
        with self.overwrite_after_write(2), self.assertRaises(SystemExit) as caught:
            ha.login()
        self.assertIn("previous login is still in place", str(caught.exception.code))
        self.assertEqual(self.kc.item["refresh_token"], "R1")
        self.revoke.assert_called_once_with("R2")

    def test_login_unreadable_after_write_revokes_nothing(self):
        self.successful_login()

        def write(tok):
            self.kc.write(tok)
            self.kc.error = RuntimeError("locked")

        with mock.patch.object(ha, "_kc_write", write), self.assertRaises(SystemExit) as caught:
            ha.login()
        message = str(caught.exception.code)
        self.assertNotIn("\n", message)
        self.assertIn("nothing revoked", message)
        self.assertEqual(self.kc.item["refresh_token"], "R2")
        self.revoke.assert_not_called()

    def test_login_write_lands_then_raises_keeps_new_token(self):
        self.successful_login()

        def write(tok):
            self.kc.write(tok)
            raise RuntimeError("the Keychain did not answer within 15 s")

        with mock.patch.object(ha, "_kc_write", write), self.assertRaises(SystemExit) as caught:
            ha.login()
        message = str(caught.exception.code)
        self.assertNotIn("\n", message)
        self.assertIn("nothing revoked", message)
        for secret in ("A1", "R1", "A2", "R2"):
            self.assertNotIn(secret, message)
        self.revoke.assert_not_called()
        self.assertEqual((self.kc.item["access_token"], self.kc.item["refresh_token"]), ("A2", "R2"))

    def test_login_interrupt_during_readback_keeps_new_token(self):
        self.successful_login()
        interrupts = [KeyboardInterrupt()]

        def read():
            if self.kc.writes and interrupts:
                raise interrupts.pop()
            return self.kc.read()

        with mock.patch.object(ha, "_kc_read", read), self.assertRaises(KeyboardInterrupt):
            ha.login()
        self.revoke.assert_not_called()
        self.assertEqual(self.kc.item["refresh_token"], "R2")

    def test_login_failed_store_with_unreadable_keychain_revokes_nothing(self):
        self.successful_login()

        def write(tok):
            self.kc.error = RuntimeError("locked")
            raise RuntimeError("write failed")

        with mock.patch.object(ha, "_kc_write", write), self.assertRaises(SystemExit) as caught:
            ha.login()
        self.assertIn("nothing revoked", str(caught.exception.code))
        self.revoke.assert_not_called()

    def test_login_removes_secrets_from_environment(self):
        self.env(HA_PW="hunter2", HA_OTP="123456")
        self.http.steps = [MFA_FORM, DONE]
        seen = []

        def look(real):
            def call(*args):
                seen.append({"HA_PW", "HA_OTP"} & set(os.environ))
                return real(*args)
            return call

        with mock.patch.object(ha, "_kc_read", look(self.kc.read)), \
                mock.patch.object(ha, "_kc_write", look(self.kc.write)):
            ha.login()
        self.assertGreaterEqual(len(seen), 2)
        self.assertEqual(seen, [set()] * len(seen))
        self.assertFalse({"HA_PW", "HA_OTP"} & set(os.environ))
        self.assertEqual(self.step_bodies()[0]["password"], "hunter2")

    def test_broken_pipe_is_quiet(self):
        class Broken(io.StringIO):
            def write(self, text):
                raise BrokenPipeError(32, "Broken pipe")

            def fileno(self):
                return 99

        self.kc.item = make_token()
        with contextlib.redirect_stdout(Broken()), mock.patch("os.dup2") as dup2:
            self.assertEqual(ha.main(["tokens"]), 0)
        self.assertEqual(dup2.call_args[0][1], 99)
        self.assertEqual(self.err.getvalue(), "")
        self.assertTrue(self.ws.closed)

    def assert_login_fails(self, steps, expected):
        self.kc.item = stored = make_token()
        self.env(HA_PW="hunter2")
        self.http.steps = steps
        message = self.failed_login(stored)
        self.assertEqual(message, expected)
        self.assertEqual(self.kc.writes, 0)
        self.revoke.assert_not_called()

    def test_login_abort_result(self):
        self.assert_login_fails([{"type": "abort", "reason": "too_many_retry"}],
                                "login failed: abort (too_many_retry)")
        self.assert_login_fails([{"type": "abort", "reason": None}], "login failed: abort")
        with mock.patch.object(ha, "_post_json", return_value={"type": "abort", "reason": "no_auth"}):
            self.assert_login_fails([], "login failed: abort (no_auth)")

    def test_login_unexpected_step(self):
        self.assert_login_fails([{"type": "form", "step_id": "new_password"}],
                                "login failed: unexpected step 'new_password'")
        self.assert_login_fails([{"type": "form", "step_id": "init", "errors": {}}],
                                "login failed: unexpected step 'init'")

    def test_login_http_error_in_flow(self):
        self.kc.item = stored = make_token()
        for failing in ("/auth/login_flow", "/auth/login_flow/F1", "/auth/token"):
            self.env(HA_PW="hunter2")
            self.http.steps = [DONE]

            def post(path, data):
                if path == failing:
                    error = urllib.error.HTTPError(ha.BASE + path, 502, "Bad Gateway", {}, io.BytesIO())
                    self.addCleanup(error.close)
                    raise error
                return self.http(path, data)

            with mock.patch.object(ha, "_post_json", post), mock.patch.object(ha, "_post_form", post):
                self.assertEqual(self.failed_login(stored), "login failed: HTTP 502")
        self.assertEqual(self.kc.writes, 0)
        self.revoke.assert_not_called()

    def test_login_keychain_unavailable_stops_before_prompt(self):
        self.kc.error = RuntimeError("read failed (security exit code 36)")
        self.tty.isatty.return_value = True
        with mock.patch("getpass.getpass") as ask:
            message = self.failed_login(None)
        self.assertEqual(message, "Keychain trouble: read failed (security exit code 36)")
        ask.assert_not_called()
        self.assertEqual(self.http.calls, [])
        self.assertEqual(self.kc.writes, 0)

    def test_prune_refuses_without_exactly_one_current(self):
        self.kc.item = make_token()
        for flags in ((False, False), (True, True)):
            self.ws.listed = [self.ws.entry(f"id-{i}", current=flag) for i, flag in enumerate(flags)]
            self.ws.listed.append(self.ws.entry("id-more"))
            self.err.seek(0)
            self.err.truncate()
            self.assertEqual(ha.main(["prune", "--yes"]), 1)
            self.assertEqual(self.err.getvalue(), "can't tell which token is in use: nothing revoked\n")
            self.assertEqual(self.ws.deleted(), [])

    def test_prune_yes_answers(self):
        self.kc.item = make_token()
        for answer, deletes in (("y", True), ("Y", True), ("yes", True), (" YES ", True), ("ja", False)):
            self.ws.calls.clear()
            with mock.patch("builtins.input", return_value=answer):
                self.assertEqual(ha.main(["prune"]), 0)
            self.assertEqual(self.ws.deleted(), ["id-old", "id-other"] if deletes else [], answer)

    def test_prune_continues_after_failed_delete(self):
        self.kc.item = make_token()
        real = self.ws.call

        def call(type_, **kw):
            result = real(type_, **kw)
            if kw.get("refresh_token_id") == "id-old":
                raise RuntimeError("auth/delete_refresh_token: nope")
            return result

        with mock.patch.object(self.ws, "call", call):
            self.assertEqual(ha.main(["prune", "--yes"]), 1)
        self.assertEqual(self.ws.deleted(), ["id-old", "id-other"])
        self.assertEqual(self.out.getvalue(), "revoked 1\n1 could not be revoked\n")

    def test_login_code_with_spaces(self):
        self.env(HA_PW="hunter2", HA_OTP=" 123 456\t")
        self.http.steps = [MFA_FORM, DONE]
        ha.login()
        self.assertEqual(self.step_bodies()[1], {"client_id": ha.CLIENT_ID, "code": "123456"})


class HostSettingTests(unittest.TestCase):
    def test_ha_url_sets_the_address(self):
        self.addCleanup(importlib.reload, ha)  # back to the address from the real environment
        with mock.patch.dict(os.environ, {"HA_URL": "http://ha.example:8123/"}, clear=True):
            importlib.reload(ha)
        self.assertEqual((ha.BASE, ha.CLIENT_ID), ("http://ha.example:8123", "http://ha.example:8123/"))


class RevokeTests(HaTestCase):
    def test_revoke_tolerates_empty_reply(self):
        with mock.patch("urllib.request.urlopen", return_value=FakeReply()) as urlopen:
            self.assertIsNone(ha._revoke("R1"))
        req = urlopen.call_args[0][0]
        self.assertEqual((req.full_url, req.get_method(), req.data), (ha.BASE + "/auth/revoke", "POST", b"token=R1"))


class KeychainTests(HaTestCase):
    def setUp(self):
        super().setUp()
        patcher = mock.patch.object(ha, "KC_SERVICE", SELFTEST_SERVICE)
        patcher.start()
        self.addCleanup(patcher.stop)

    @unittest.skipUnless(sys.platform == "darwin", "needs the macOS Keychain")
    def test_keychain_roundtrip_real(self):
        # Fail safe: the real item holds a live token, so never write or delete unless we're on the self-test service.
        self.assertEqual(ha.KC_SERVICE, "ha-claude-selftest")

        def cleanup():
            self.assertEqual(ha.KC_SERVICE, "ha-claude-selftest")
            ha._kc_delete()

        self.addCleanup(cleanup)
        tok = make_token("A1" * 200, "R1" * 64)
        ha._kc_write(make_token())
        ha._kc_write(tok)  # a second write updates the existing item
        self.assertEqual(ha._kc_read(), tok)
        ha._kc_delete()
        self.assertIsNone(ha._kc_read())
        ha._kc_delete()  # already gone: no error

    def read_with(self, returncode, stdout=""):
        done = subprocess.CompletedProcess([], returncode, stdout, "")
        with mock.patch("subprocess.run", return_value=done):
            return ha._kc_read()

    def test_read_missing_item_is_none(self):
        self.assertIsNone(self.read_with(44))

    def test_read_other_exit_code_raises(self):
        with self.assertRaises(RuntimeError):
            self.read_with(36)

    def test_read_garbage_raises(self):
        for value in ("not base64!\n", base64.b64encode(b"not json").decode()):
            with self.assertRaises(RuntimeError):
                self.read_with(0, value)

    def test_security_called_by_absolute_path(self):
        value = base64.b64encode(json.dumps(make_token()).encode()).decode()
        done = subprocess.CompletedProcess([], 0, value, "")
        with mock.patch("subprocess.run", return_value=done) as run:
            ha._kc_read()
            ha._kc_write(make_token())
            ha._kc_delete()
        self.assertEqual(run.call_count, 3)
        for (args,), kwargs in run.call_args_list:
            self.assertEqual(args[0], "/usr/bin/security")
            self.assertEqual(kwargs["timeout"], 15)

    def test_keychain_timeout_is_keychain_trouble(self):
        with mock.patch("subprocess.run", side_effect=subprocess.TimeoutExpired("security", 15)):
            for call in (ha._kc_read, lambda: ha._kc_write(make_token()), ha._kc_delete):
                with self.assertRaises(RuntimeError) as caught:
                    call()
                self.assertEqual(str(caught.exception), "the Keychain did not answer within 15 s")
            with self.assertRaises(SystemExit) as stopped:
                ha.token()
        self.assertEqual(str(stopped.exception.code),
                         "Keychain trouble: the Keychain did not answer within 15 s")

    def test_read_wrong_shape_is_content_error(self):
        for item in ({}, {"access_token": "A1"}, ["x"], None):
            with self.assertRaises(ha.KeychainContentError):
                self.read_with(0, base64.b64encode(json.dumps(item).encode()).decode())
        with self.assertRaises(RuntimeError) as caught:
            self.read_with(36)
        self.assertNotIsInstance(caught.exception, ha.KeychainContentError)

    def test_write_keeps_value_out_of_argv(self):
        tok = make_token()
        done = subprocess.CompletedProcess([], 0, "", "")
        with mock.patch("subprocess.run", return_value=done) as run:
            ha._kc_write(tok)
        value = base64.b64encode(json.dumps(tok).encode()).decode()
        (args,), kwargs = run.call_args
        self.assertIn(value, kwargs["input"])
        for arg in args:
            self.assertNotIn(value, arg)


if __name__ == "__main__":
    unittest.main()
