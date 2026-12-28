#!/usr/bin/env python3
"""Brand the pinned ByeByeDPI × TG source as VERZU DPI."""

from pathlib import Path
import sys

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else "upstream")


def replace_once(path: str, old: str, new: str) -> None:
    target = ROOT / path
    if not target.is_file():
        raise SystemExit(f"Missing file: {target}")
    source = target.read_text(encoding="utf-8")
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"Expected one patch point in {path}, got {count}: {old!r}")
    target.write_text(source.replace(old, new, 1), encoding="utf-8")


# New package ID avoids a debug-signature conflict with the earlier test APK.
replace_once(
    "app/build.gradle.kts",
    'applicationId = "io.github.ewenloy.byedpixtg"',
    'applicationId = "com.verzu.dpi"',
)
replace_once(
    "app/build.gradle.kts",
    'versionCode = 30',
    'versionCode = 1',
)
replace_once(
    "app/build.gradle.kts",
    'versionName = "2.0.10"',
    'versionName = "1.0.0"',
)
replace_once(
    "app/build.gradle.kts",
    'val abis = setOf("armeabi-v7a", "arm64-v8a", "x86", "x86_64")',
    'val abis = setOf("armeabi-v7a", "arm64-v8a")',
)
replace_once(
    "app/src/main/res/values/strings.xml",
    '<string name="app_name">ByeByeDPI x tg</string>',
    '<string name="app_name">VERZU DPI</string>',
)

# Make the first-run help explicit: the local MTProto proxy must be imported
# into Telegram once; merely starting Android's VPN is not enough.
replace_once(
    "app/src/main/res/values/strings.xml",
    '<string name="tg_ws_toggle_btn">TG WS Прокси</string>',
    '<string name="tg_ws_toggle_btn">Запуск Telegram-прокси</string>',
)
print("VERZU branding applied; native TG-WS / MTProto module retained.")
