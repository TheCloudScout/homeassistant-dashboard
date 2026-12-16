#!/usr/bin/env python3
"""Start the Home Assistant app on a Shelly Wall Display again, without walking to the wall.

After its own app restarts, the display shows the Shelly screen and leaves a third-party app
closed. The display's RPC API has a Ui.Tap call (seen on firmware 2.8.6), so this taps the apps
icon in the bottom bar and then the Home Assistant tile. With --restart it restarts the display's
app first. That is what a new camera-card.js needs: the panel keeps the old card in memory.

    PANEL_HOST=<WALL_PANEL_IP> python3 tools/panel_start_ha.py --restart

The tap positions are screen pixels on a Wall Display XL in portrait (800 x 1280), with Home
Assistant as the first tile on the apps screen. For another model or layout, take a photo of the
apps screen, work out the two positions and pass --apps X,Y and --tile X,Y. Try --dry-run first.

Three checks keep a tap from landing on the wrong thing:
- With little free memory the app seems to run already, and a tap would hit the dashboard. The
  script stops then (--launcher-mb sets the limit, --force skips the check).
- The relay is read before and after every tap. If it changed, the script stops and says so.
- Afterwards the free memory must drop: about 108 MB with only the Shelly screen, about 30 MB with
  Home Assistant open on my display.

Standard library only, and no Home Assistant token: it talks to the display alone. The display's
RPC API must be reachable without a password.
"""
import argparse
import json
import os
import sys
import time
import urllib.parse
import urllib.request

MB = 1048576


def xy(text: str):
    """'383,1244' as a pair of whole numbers."""
    try:
        x, y = (int(part) for part in text.split(","))
    except ValueError:
        raise argparse.ArgumentTypeError("give a position as X,Y in screen pixels, e.g. 383,1244")
    if x < 0 or y < 0:
        raise argparse.ArgumentTypeError("a position can't be negative")
    return x, y


class Panel:
    def __init__(self, host: str, timeout: float = 8):
        self.base, self.timeout = f"http://{host}/rpc/", timeout

    def rpc(self, method: str, **params):
        url = self.base + method + ("?" + urllib.parse.urlencode(params) if params else "")
        with urllib.request.urlopen(url, timeout=self.timeout) as response:
            return json.loads(response.read() or b"{}")

    def status(self):
        return self.rpc("Sys.GetStatus")

    def free_mb(self) -> float:
        return round(self.status()["ram_free"] / MB, 1)

    def relay(self):
        """The relay's state, or None when it can't be read (no relay, or no answer just now)."""
        try:
            return self.rpc("Switch.GetStatus", id=0).get("output")
        except Exception:
            return None


def restart(panel: Panel, wait: float = 120) -> None:
    """Restart the display's app and wait until the Shelly screen is up again."""
    print("restart:", panel.rpc("Sys.RestartApplication"))
    start = time.time()
    while time.time() - start < wait:
        time.sleep(5)
        try:
            status = panel.status()
        except Exception:
            continue    # the RPC server is away for a moment
        # A fresh app that has been up for a few seconds: its screen is there.
        if time.time() - start > 15 and 8 <= status["app_uptime"] < time.time() - start + 5:
            print(f"Shelly screen is up: app_uptime {status['app_uptime']} s, free memory {round(status['ram_free'] / MB, 1)} MB")
            return
    raise SystemExit("The display did not come back within %d s." % wait)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--host", default=os.environ.get("PANEL_HOST"), help="the display's address (or set PANEL_HOST)")
    parser.add_argument("--restart", action="store_true", help="restart the display's app first (after a card update)")
    parser.add_argument("--apps", type=xy, default=(383, 1244), metavar="X,Y", help="the apps icon in the bottom bar (default 383,1244)")
    parser.add_argument("--tile", type=xy, default=(82, 105), metavar="X,Y", help="the Home Assistant tile on the apps screen (default 82,105)")
    parser.add_argument("--screen-on", action="store_true", help="switch the screen on first (Ui.Screen.Set)")
    parser.add_argument("--launcher-mb", type=float, default=90, help="less free memory than this means the app already runs (default 90)")
    parser.add_argument("--force", action="store_true", help="tap even when the app seems to run already")
    parser.add_argument("--dry-run", action="store_true", help="show the display's state and the taps, send nothing")
    args = parser.parse_args(argv)
    if not args.host:
        parser.error("give the display's address with --host or PANEL_HOST")
    panel = Panel(args.host)

    if args.restart and not args.dry_run:
        restart(panel)
    relay, free = panel.relay(), panel.free_mb()
    print(f"before: free memory {free} MB, relay {relay}")
    taps = [("apps icon", args.apps, 2.0), ("apps icon again", args.apps, 2.0), ("Home Assistant tile", args.tile, 0)]
    if args.dry_run:
        for name, (x, y), _ in taps:
            print(f"would tap {name} at {x},{y}")
        return 0
    if free < args.launcher_mb and not args.force:
        print(f"Free memory is under {args.launcher_mb:g} MB: the app seems to run already. No taps sent (--force to tap anyway).")
        return 1
    if args.screen_on:
        print("screen on:", panel.rpc("Ui.Screen.Set", on="true"))
        time.sleep(2)

    # The apps icon twice: the first tap may only wake the screen, and a second one on the apps screen does nothing.
    for name, (x, y), pause in taps:
        print(f"tap {name} at {x},{y}:", panel.rpc("Ui.Tap", x=x, y=y))
        time.sleep(pause)
        now = panel.relay()
        if relay is not None and now is not None and now != relay:
            print(f"THE RELAY CHANGED after the tap on the {name} (now {now}). Stopped: check the tap positions.")
            return 2

    # The app is there when the free memory has dropped and stays down.
    seen, start, uptime = [], time.time(), 0
    while time.time() - start < 75:
        time.sleep(5)
        try:
            status = panel.status()
        except OSError:
            print(f"  +{time.time() - start:3.0f} s no answer from the display", flush=True)
            continue
        if status["app_uptime"] < uptime:
            print("The display's app restarted while I was checking (did something else restart it?). Run me again.")
            return 4
        uptime = status["app_uptime"]
        seen.append(round(status["ram_free"] / MB, 1))
        print(f"  +{time.time() - start:3.0f} s free memory {seen[-1]} MB", flush=True)
        if len(seen) >= 3 and max(seen[-3:]) < free - 30:
            print(f"Home Assistant started: free memory {free} --> {seen[-1]} MB, relay {panel.relay()}")
            return 0
    last = f"{free} --> {seen[-1]} MB" if seen else "the display stopped answering"
    print(f"The free memory did not drop ({last}): the app did not start. Check the tap positions.")
    return 3


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as error:    # no route, refused, timed out
        sys.exit(f"The display does not answer: {error}")
