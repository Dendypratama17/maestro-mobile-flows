"""
Minimal adb + uiautomator driver used as a fallback when Maestro or Appium cannot
reach a screen (system dialogs, flaky accessibility trees, devices without a driver).

Only needs `adb` on PATH. Pick the device with ANDROID_SERIAL.
"""
from __future__ import annotations

import os
import re
import shlex
import subprocess
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

_BOUNDS = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")


@dataclass(frozen=True)
class Node:
    text: str
    resource_id: str
    content_desc: str
    clazz: str
    checked: bool
    enabled: bool
    bounds: tuple[int, int, int, int]

    @property
    def center(self) -> tuple[int, int]:
        x1, y1, x2, y2 = self.bounds
        return (x1 + x2) // 2, (y1 + y2) // 2

    def label(self) -> str:
        return self.text or self.content_desc or self.resource_id


class Device:
    def __init__(self, serial: str | None = None, adb: str = "adb"):
        self.serial = serial or os.environ.get("ANDROID_SERIAL")
        self.adb = adb

    # ---------- low level ----------
    def _cmd(self, *args: str) -> list[str]:
        base = [self.adb] + (["-s", self.serial] if self.serial else [])
        return base + list(args)

    def shell(self, command: str, timeout: int = 30) -> str:
        out = subprocess.run(self._cmd("shell", command), capture_output=True, text=True, timeout=timeout)
        if out.returncode != 0:
            raise RuntimeError(f"adb shell failed ({out.returncode}): {command}\n{out.stderr}")
        return out.stdout

    def wait_for_boot(self, timeout: int = 180) -> None:
        subprocess.run(self._cmd("wait-for-device"), check=True, timeout=timeout)
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.shell("getprop sys.boot_completed").strip() == "1":
                return
            time.sleep(2)
        raise TimeoutError("device did not finish booting")

    # ---------- UI tree ----------
    def dump(self, attempts: int = 8) -> list[Node]:
        """Return every node on screen.

        uiautomator refuses to dump while the screen keeps changing ("could not get idle
        state", e.g. an uptime counter on the About page), so retry with back-off and
        alternate with --compressed, which skips decorative views.
        """
        last_err = ""
        for i in range(attempts):
            args = ["exec-out", "uiautomator", "dump"] + (["--compressed"] if i % 2 else []) + ["/dev/tty"]
            raw = subprocess.run(self._cmd(*args), capture_output=True, text=True, timeout=30).stdout
            start, end = raw.find("<?xml"), raw.rfind("</hierarchy>")
            if start != -1 and end != -1:
                root = ET.fromstring(raw[start:end + len("</hierarchy>")])
                return [self._node(n) for n in root.iter("node")]
            last_err = raw.strip()[-200:]
            time.sleep(min(0.5 * (i + 1), 3))
        raise RuntimeError(f"uiautomator dump failed after {attempts} attempts: {last_err}")

    @staticmethod
    def _node(n: ET.Element) -> Node:
        m = _BOUNDS.match(n.get("bounds", ""))
        bounds = tuple(int(v) for v in m.groups()) if m else (0, 0, 0, 0)
        return Node(
            text=n.get("text", ""),
            resource_id=n.get("resource-id", ""),
            content_desc=n.get("content-desc", ""),
            clazz=n.get("class", ""),
            checked=n.get("checked") == "true",
            enabled=n.get("enabled") == "true",
            bounds=bounds,  # type: ignore[arg-type]
        )

    def find(self, pattern: str, nodes: list[Node] | None = None) -> Node | None:
        """Match a regex against text, content-desc or resource-id (full match, case-insensitive)."""
        rx = re.compile(pattern, re.IGNORECASE)
        for node in nodes if nodes is not None else self.dump():
            if any(rx.fullmatch(v) for v in (node.text, node.content_desc, node.resource_id) if v):
                return node
        return None

    def wait_for(self, pattern: str, timeout: float = 15) -> Node:
        deadline = time.time() + timeout
        while time.time() < deadline:
            node = self.find(pattern)
            if node:
                return node
            time.sleep(0.7)
        raise TimeoutError(f"'{pattern}' not visible after {timeout}s")

    # ---------- actions ----------
    def tap(self, pattern: str, timeout: float = 15) -> Node:
        node = self.wait_for(pattern, timeout)
        x, y = node.center
        self.shell(f"input tap {x} {y}")
        return node

    def type_text(self, text: str) -> None:
        # `input text` goes through the device shell: spaces must be %s and
        # shell metacharacters quoted, otherwise characters are silently lost.
        self.shell("input text " + shlex.quote(text.replace(" ", "%s")))

    def key(self, keycode: str) -> None:
        self.shell(f"input keyevent {keycode}")

    def swipe_up(self) -> None:
        w, h = self.screen_size()
        self.shell(f"input swipe {w // 2} {int(h * 0.75)} {w // 2} {int(h * 0.3)} 300")

    def scroll_to(self, pattern: str, max_swipes: int = 8) -> Node:
        for _ in range(max_swipes + 1):
            node = self.find(pattern)
            if node:
                return node
            self.swipe_up()
            time.sleep(0.6)
        raise TimeoutError(f"'{pattern}' not found after {max_swipes} swipes")

    def screen_size(self) -> tuple[int, int]:
        m = re.search(r"(\d+)x(\d+)", self.shell("wm size"))
        if not m:
            raise RuntimeError("cannot read screen size")
        return int(m.group(1)), int(m.group(2))

    def start(self, component: str) -> None:
        self.shell(f"am start -W -n {component}")

    def force_stop(self, package: str) -> None:
        self.shell(f"am force-stop {package}")

    def screenshot(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        png = subprocess.run(self._cmd("exec-out", "screencap", "-p"), capture_output=True, timeout=30).stdout
        path.write_bytes(png)
        return path
