"""Unit tests for the uiautomator XML parsing. They run without a device, so CI always covers them."""
import xml.etree.ElementTree as ET

from adb_fallback import Device

XML = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<hierarchy rotation="0">
  <node text="Settings" resource-id="" class="android.widget.TextView" content-desc="" checked="false" enabled="true" bounds="[0,100][400,160]">
    <node text="" resource-id="android:id/switch_widget" class="android.widget.Switch" content-desc="Use Dark theme" checked="true" enabled="true" bounds="[900,300][1040,380]" />
  </node>
</hierarchy>"""


def nodes():
    return [Device._node(n) for n in ET.fromstring(XML.split("?>", 1)[1]).iter("node")]


def test_bounds_and_center():
    first = nodes()[0]
    assert first.bounds == (0, 100, 400, 160)
    assert first.center == (200, 130)


def test_find_matches_text_desc_and_id_case_insensitive():
    d = Device(serial="none")
    ns = nodes()
    assert d.find("settings", ns).text == "Settings"
    assert d.find("Use Dark theme", ns).checked is True
    assert d.find(r"android:id/switch_\w+", ns).clazz.endswith("Switch")
    assert d.find("Nope", ns) is None


def test_label_prefers_text_then_desc():
    a, b = nodes()
    assert a.label() == "Settings"
    assert b.label() == "Use Dark theme"
