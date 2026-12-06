import shutil
import subprocess
from pathlib import Path

import pytest

from adb_fallback import Device

SETTINGS = "com.android.settings"
HOME_ID = "com.android.settings:id/settings_homepage_container"
EVIDENCE = Path(__file__).resolve().parent.parent / "evidence"


def _has_device() -> bool:
    if not shutil.which("adb"):
        return False
    out = subprocess.run(["adb", "devices"], capture_output=True, text=True).stdout
    return any(line.endswith("\tdevice") for line in out.splitlines()[1:])


@pytest.fixture(scope="session")
def device():
    if not _has_device():
        pytest.skip("no Android device or emulator connected")
    d = Device()
    d.wait_for_boot()
    scales = ("window_animation_scale", "transition_animation_scale", "animator_duration_scale")
    before = {k: d.shell(f"settings get global {k}").strip() for k in scales}
    for k in scales:
        d.shell(f"settings put global {k} 0")  # animations off = faster, less flaky
    yield d
    for k, v in before.items():  # leave the device as we found it
        d.shell(f"settings put global {k} {v if v not in ('', 'null') else 1}")


@pytest.fixture
def settings(device: Device, request) -> Device:
    """Fresh Settings app per test; screenshot is kept as evidence afterwards."""
    device.key("KEYCODE_WAKEUP")
    device.shell("wm dismiss-keyguard")
    device.force_stop(SETTINGS)
    device.shell("am start -W -a android.settings.SETTINGS")
    device.wait_for(HOME_ID)
    yield device
    device.screenshot(EVIDENCE / f"{request.node.name}.png")
    device.force_stop(SETTINGS)
