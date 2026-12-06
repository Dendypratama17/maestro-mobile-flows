# Mobile Automation: Maestro Flows + adb Fallback

[![Mobile](https://github.com/Dendypratama17/maestro-mobile-flows/actions/workflows/mobile.yml/badge.svg)](https://github.com/Dendypratama17/maestro-mobile-flows/actions/workflows/mobile.yml)
![Maestro](https://img.shields.io/badge/Maestro-111827)
![Android](https://img.shields.io/badge/Android-3DDC84?logo=android&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)

Android UI automation the way I run it on real devices:

1. **Maestro flows** (`flows/`): readable YAML, the first choice for E2E journeys.
2. **adb + uiautomator fallback** (`adb_fallback/`): a small Python driver for screens Maestro or Appium can't reach reliably (system dialogs, flaky accessibility trees, devices without a driver), with pytest tests on top.

The app under test is Android's built-in **Settings**, so the suite runs on any emulator with no APK to download.

## Flows and tests

| ID | Scenario | Maestro | adb / pytest |
| --- | --- | --- | --- |
| AND-SET-001 | Settings home loads with search bar and category list | ✅ | ✅ |
| AND-SET-002 | Search finds "Dark theme" and opens it | ✅ | – |
| AND-SET-003 | Dark theme switch turns on, then is restored | ✅ | ✅ also checks that `cmd uimode night` really changed |
| AND-SET-004 | About shows Android version and build number | ✅ | ✅ checks the device-info screen gets focus (About never idles for uiautomator) |

## Things that make it reliable

- **Locale-independent**: the pytest suite finds elements by resource-id, opens screens by intent (`android.settings.DARK_THEME_SETTINGS`) and compares the UI with system properties instead of English labels. It was verified on an emulator set to **Indonesian**. Maestro flows take their labels from `env`, so one flow serves every locale:
  ```bash
  maestro test -e ABOUT_LABEL="Tentang.*" -e VERSION_LABEL="Versi Android" flows/
  ```
- **The UI is checked against the system**: tapping a switch is not proof. The dark-theme test asserts that the OS night mode actually flipped.
- **Leaves the device as it found it**: state-changing tests restore what they changed in a `finally` block, and the session fixture restores animation scales.
- **Retries where Android is flaky**: `uiautomator dump` is retried with back-off and `--compressed`, and waits poll instead of sleeping. Screens that never go idle (About, with its uptime counter) are checked through window focus instead.
- **Safe text input**: `adb shell input text` goes through the device shell, so spaces and shell metacharacters are escaped. Otherwise characters silently disappear, a classic cause of failed logins.
- **Evidence**: a screenshot per test (`evidence/`) and JUnit XML from Maestro.

## Results

Latest local run on a Pixel 7a emulator (Android 16, Indonesian locale): **pytest 6/6 passed** (3 device tests + 3 driver unit tests).

The Maestro flows were not run in that session because Maestro was not installed. The **Mobile** workflow's manual emulator job (API 34) installs Maestro and runs both suites. Push and PR runs execute the driver unit tests.

## Run it

```bash
# adb fallback suite (needs adb and a booted emulator or device)
pip install -r requirements.txt
ANDROID_SERIAL=emulator-5554 pytest tests -v

# Maestro
curl -fsSL "https://get.maestro.mobile.dev" | bash
maestro test flows/
```

## Structure

```
├── flows/
│   ├── config.yaml          workspace config
│   ├── subflows/            reusable steps (open Settings)
│   └── settings/            AND-SET-00x flows
├── adb_fallback/device.py   adb + uiautomator driver (dump, find, tap, scroll, type, screenshot)
└── tests/                   pytest: device tests + parser unit tests
```

## Author

**Dendy Pratama**, Senior QA Engineer. [Portfolio](https://dendypratama17.github.io) · [LinkedIn](https://www.linkedin.com/in/dendypratama)
