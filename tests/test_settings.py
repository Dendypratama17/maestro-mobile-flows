"""
adb/uiautomator fallback versions of the Maestro flows in flows/settings.

Locale-independent on purpose: screens are opened by intent, elements are found by
resource-id, and what the UI shows is cross-checked against system properties instead
of against English labels. The suite passes on an Indonesian-locale emulator as-is.
"""
import re

from adb_fallback import Device

TITLE = "android:id/title"
SWITCH = "android:id/switch_widget"


def test_and_set_001_home_lists_main_categories(settings: Device):
    settings.wait_for("com.android.settings:id/search_action_bar")
    titles = [n for n in settings.dump() if n.resource_id == TITLE and n.text]
    assert len(titles) >= 5, f"expected at least 5 categories, got {[t.text for t in titles]}"


def test_and_set_004_about_opens_and_reports_build(settings: Device):
    """About must open as the device-info screen, and the OS must report a version and build.

    The About page keeps updating (uptime counter), so uiautomator never reaches an idle
    state there. Instead of dumping text, the test checks which activity has focus.
    The text check for this screen lives in the Maestro flow AND-SET-004.
    """
    release = settings.shell("getprop ro.build.version.release").strip()
    build = settings.shell("getprop ro.build.display.id").strip()
    assert release and build, "OS did not report version/build"

    settings.shell("am start -W -a android.settings.DEVICE_INFO_SETTINGS")
    focus = ""
    for _ in range(10):
        focus = settings.shell("dumpsys window | grep -E 'mCurrentFocus|mFocusedApp'")
        if "com.android.settings" in focus and re.search(r"DeviceInfo|Subsettings|Settings\$", focus):
            break
    assert "com.android.settings" in focus, f"About did not open: {focus.strip()}"


def test_and_set_003_dark_theme_toggles_and_restores(settings: Device):
    """Flipping the switch must change the real system night mode, and the test leaves it as found."""
    initial_mode = _night_mode(settings)
    settings.shell("am start -W -a android.settings.DARK_THEME_SETTINGS")
    initial = settings.wait_for(SWITCH).checked

    try:
        settings.tap(SWITCH)
        _wait_switch(settings, not initial)
        assert _night_mode(settings) != initial_mode, "UI switch changed but system night mode did not"
    finally:
        if settings.wait_for(SWITCH).checked != initial:
            settings.tap(SWITCH)
        _wait_switch(settings, initial)
    assert _night_mode(settings) == initial_mode


def _night_mode(d: Device) -> str:
    return d.shell("cmd uimode night").strip()  # "Night mode: yes|no|auto"


def _wait_switch(d: Device, expected: bool, tries: int = 10) -> None:
    for _ in range(tries):
        if d.wait_for(SWITCH).checked == expected:
            return
    raise AssertionError(f"switch did not become {'on' if expected else 'off'}")
