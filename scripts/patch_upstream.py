#!/usr/bin/env python3
"""Patch the pinned upstream ByeByeDPI source for VERZU YouTube + Telegram support."""

from pathlib import Path
import re
import sys


ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else "upstream")


def replace_once(path: str, old: str, new: str) -> None:
    file_path = ROOT / path
    if not file_path.is_file():
        raise SystemExit(f"Missing upstream file: {file_path}")
    source = file_path.read_text(encoding="utf-8")
    count = source.count(old)
    if count != 1:
        raise SystemExit(
            f"Expected exactly one patch point in {path}, found {count}. "
            "The pinned upstream source may have changed."
        )
    file_path.write_text(source.replace(old, new, 1), encoding="utf-8")


# Install as a separate application; keep the upstream Kotlin namespace intact.
replace_once(
    "app/build.gradle.kts",
    'applicationId = "io.github.romanvht.byedpi"',
    'applicationId = "com.verzu.youtube"',
)

# Brand and label.
strings_path = ROOT / "app/src/main/res/values/strings.xml"
strings = strings_path.read_text(encoding="utf-8")
for old, new in (
    ('<string name="app_name">ByeByeDPI</string>', '<string name="app_name">VERZU DPI</string>'),
    ('<string name="notification_title">ByeByeDPI</string>', '<string name="notification_title">VERZU DPI</string>'),
    ('<string name="version">ByeByeDPI</string>', '<string name="version">VERZU DPI</string>'),
    ('<string name="title_test">Подбор стратегий</string>', '<string name="title_test">Автоподбор YouTube + Telegram</string>'),
    ('<string name="main_btn_test">Подбор</string>', '<string name="main_btn_test">Подбор DPI</string>'),
):
    if strings.count(old) != 1:
        raise SystemExit(f"Expected one string resource: {old}")
    strings = strings.replace(old, new, 1)
strings_path.write_text(strings, encoding="utf-8")

# Route only YouTube and, when selected, Telegram through the VPN.
replace_once(
    "app/src/main/java/io/github/romanvht/byedpi/services/NativeEngine.kt",
    '                appListType = preferences.getStringNotNull("applist_type", "disable"),\n'
    '                apps = preferences.getSelectedApps(),',
    '                appListType = "whitelist",\n'
    '                apps = buildList {\n'
    '                    add("com.google.android.youtube")\n'
    '                    add("com.android.youtube.premium")\n'
    '                    if (preferences.getBoolean("verzu_telegram_enabled", true)) {\n'
    '                        add("org.telegram.messenger")\n'
    '                        add("org.telegram.messenger.beta")\n'
    '                        add("org.thunderdog.challegram")\n'
    '                    }\n'
    '                },',
)

# Fail closed: never let an empty app allowlist turn into a full-device VPN.
replace_once(
    "app/src/main/java/io/github/romanvht/byedpi/services/ByeDpiVpnService.kt",
    '            "whitelist" -> {\n'
    '                for (packageName in configuration.apps) {\n'
    '                    try {\n'
    '                        builder.addAllowedApplication(packageName)\n'
    '                    } catch (e: Exception) {\n'
    '                        Log.e(TAG, "Не удалось добавить приложение $packageName в белый список", e)\n'
    '                    }\n'
    '                }\n'
    '            }',
    '            "whitelist" -> {\n'
    '                var allowedCount = 0\n'
    '                for (packageName in configuration.apps) {\n'
    '                    try {\n'
    '                        builder.addAllowedApplication(packageName)\n'
    '                        allowedCount++\n'
    '                    } catch (e: Exception) {\n'
    '                        Log.w(TAG, "YouTube package $packageName is not installed", e)\n'
    '                    }\n'
    '                }\n'
    '                if (allowedCount == 0) {\n'
    '                    throw IllegalStateException(\n'
    '                        "No supported YouTube or Telegram package is installed; refusing to route all apps through the VPN"\n'
    '                    )\n'
    '                }\n'
    '            }',
)

# Test candidate strategies against YouTube and Telegram host lists.
replace_once(
    "app/src/main/java/io/github/romanvht/byedpi/services/TestService.kt",
    '        DomainListUtils.syncLists(this)\n'
    '        return TestSettings(DomainListUtils.getActiveDomains(this).toList(), commands, host, port,',
    '        val youtubeSites = assets.open("proxytest_youtube.sites").bufferedReader().use { reader ->\n'
    '            reader.readLines().map { it.trim() }.filter { it.isNotEmpty() && !it.startsWith("#") }\n'
    '        }\n'
    '        val telegramSites = if (prefs.getBoolean("verzu_telegram_enabled", true)) {\n'
    '            val coreTelegramHosts = setOf("telegram.org", "api.telegram.org", "web.telegram.org", "webk.telegram.org", "telegram.me", "telegram.dog", "telesco.pe", "cdn.telegram.org")\n'
    '            val listedHosts = assets.open("proxytest_telegram.sites").bufferedReader().use { reader ->\n'
    '                reader.readLines().map { it.trim() }.filter { it in coreTelegramHosts }\n'
    '            }\n'
    '            listedHosts + "t.me"\n'
    '        } else emptyList()\n'
    '        val verzuSites = (youtubeSites + telegramSites).distinct()\n'
    '        return TestSettings(verzuSites, commands, host, port,',
)

# After the scan, save the highest-ranked successful YouTube strategy automatically.
replace_once(
    "app/src/main/java/io/github/romanvht/byedpi/services/TestService.kt",
    '                    val results = savedResults ?: if (prepared && !appendResults) snapshot(strategies) else null\n'
    '                    mutableState.value = if (results != null) TestState(',
    '                    val results = savedResults ?: if (prepared && !appendResults) snapshot(strategies) else null\n'
    '                    if (!appendResults && results != null) {\n'
    '                        val best = results\n'
    '                            .filter { it.isCompleted && it.successPercentage > 0 }\n'
    '                            .sortedWith(StrategyResult.ORDER)\n'
    '                            .firstOrNull()\n'
    '                        if (best != null) {\n'
    '                            getPreferences().edit(commit = true) {\n'
    '                                putString("byedpi_cmd_args", best.command)\n'
    '                                putBoolean("verzu_auto_test_done", true)\n'
    '                            }\n'
    '                        }\n'
    '                    }\n'
    '                    mutableState.value = if (results != null) TestState(',
)

# Run the YouTube scan before the first connection and whenever Wi-Fi/mobile transport changes.
main_activity = "app/src/main/java/io/github/romanvht/byedpi/activities/MainActivity.kt"
main_file = ROOT / main_activity
main_source = main_file.read_text(encoding="utf-8")
if "import android.net.ConnectivityManager" not in main_source:
    main_source = main_source.replace(
        "import android.net.VpnService\n",
        "import android.net.VpnService\nimport android.net.ConnectivityManager\nimport android.net.NetworkCapabilities\n",
        1,
    )

pattern = re.compile(r"    private fun start\(\) \{.*?    private fun stop\(\) \{", re.S)
replacement = """    private fun start() {
        if (TestService.isRunning) {
            Toast.makeText(this, R.string.test_unavailable, Toast.LENGTH_SHORT).show()
            return
        }

        val preferences = getPreferences()
        if (preferences.getString("verzu_profile_version", null) != "telegram-v1") {
            preferences.edit(commit = true) {
                putString("verzu_profile_version", "telegram-v1")
                putBoolean("verzu_auto_test_done", false)
            }
        }
        val networkKey = currentNetworkKey()
        if (preferences.getString("verzu_network_key", null) != networkKey) {
            preferences.edit(commit = true) {
                putString("verzu_network_key", networkKey)
                putBoolean("verzu_auto_test_done", false)
            }
        }

        if (!preferences.getBoolean("verzu_auto_test_done", false)) {
            val targets = if (preferences.getBoolean("verzu_telegram_enabled", true)) "YouTube + Telegram" else "YouTube"
            Toast.makeText(this, "Подбираем лучшую стратегию для $targets…", Toast.LENGTH_LONG).show()
            TestService.start(this)
            lifecycleScope.launch {
                TestService.awaitStopped()
                if (preferences.getBoolean("verzu_auto_test_done", false)) {
                    Toast.makeText(this@MainActivity, "Лучшая стратегия для выбранных приложений сохранена", Toast.LENGTH_SHORT).show()
                    startConnection()
                } else {
                    Toast.makeText(this@MainActivity, "Рабочая стратегия не найдена. Повторите подбор.", Toast.LENGTH_LONG).show()
                }
            }
            return
        }

        startConnection()
    }

    private fun currentNetworkKey(): String {
        val manager = getSystemService(CONNECTIVITY_SERVICE) as ConnectivityManager
        val capabilities = manager.getNetworkCapabilities(manager.activeNetwork)
        return when {
            capabilities?.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) == true -> "wifi"
            capabilities?.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) == true -> "cellular"
            capabilities?.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET) == true -> "ethernet"
            else -> "other"
        }
    }

    private fun startConnection() {
        when (getPreferences().mode()) {
            Mode.VPN -> {
                val intentPrepare = VpnService.prepare(this)
                if (intentPrepare != null) {
                    vpnRegister.launch(intentPrepare)
                } else {
                    ServiceManager.start(this, Mode.VPN)
                }
            }

            Mode.Proxy -> ServiceManager.start(this, Mode.Proxy)
        }
    }

    private fun stop() {"""

match = pattern.search(main_source)
if not match or len(pattern.findall(main_source)) != 1:
    raise SystemExit("Could not uniquely locate MainActivity.start() for the auto-test patch.")
main_source = pattern.sub(replacement, main_source, count=1)
main_file.write_text(main_source, encoding="utf-8")

# Always use Android's per-app VPN allowlist; never allow a whole-device proxy mode.
replace_once(
    main_activity,
    """    private fun startConnection() {
        when (getPreferences().mode()) {
            Mode.VPN -> {
                val intentPrepare = VpnService.prepare(this)
                if (intentPrepare != null) {
                    vpnRegister.launch(intentPrepare)
                } else {
                    ServiceManager.start(this, Mode.VPN)
                }
            }

            Mode.Proxy -> ServiceManager.start(this, Mode.Proxy)
        }
    }""",
    """    private fun startConnection() {
        val intentPrepare = VpnService.prepare(this)
        if (intentPrepare != null) {
            vpnRegister.launch(intentPrepare)
        } else {
            ServiceManager.start(this, Mode.VPN)
        }
    }""",
)



# Expose Telegram as an optional VPN-routed app. It defaults on for fresh installs.
replace_once(
    "app/src/main/res/xml/main_settings.xml",
    '    <androidx.preference.PreferenceCategory\n        android:title="@string/automation">',
    '    <androidx.preference.PreferenceCategory\n'
    '        android:title="@string/verzu_apps_category">\n'
    '\n'
    '        <SwitchPreference\n'
    '            android:key="verzu_telegram_enabled"\n'
    '            android:icon="@drawable/ic_telegram"\n'
    '            android:title="@string/verzu_telegram_title"\n'
    '            android:summary="@string/verzu_telegram_summary"\n'
    '            android:defaultValue="true" />\n'
    '\n'
    '    </androidx.preference.PreferenceCategory>\n'
    '\n'
    '    <androidx.preference.PreferenceCategory\n'
    '        android:title="@string/automation">',
)

# Add labels for the Telegram toggle.
telegram_strings = strings_path.read_text(encoding="utf-8")
if "verzu_telegram_title" in telegram_strings:
    raise SystemExit("Telegram strings already exist; refusing duplicate resource names.")
telegram_strings = telegram_strings.replace(
    "</resources>",
    '    <string name="verzu_apps_category">Приложения в обходе DPI</string>\n'
    '    <string name="verzu_telegram_title">Поддержка Telegram</string>\n'
    '    <string name="verzu_telegram_summary">Направлять Telegram через локальный обход DPI вместе с YouTube</string>\n'
    "</resources>",
)
strings_path.write_text(telegram_strings, encoding="utf-8")

# A changed Telegram selection invalidates the combined strategy result.
replace_once(
    "app/src/main/java/io/github/romanvht/byedpi/fragments/MainSettingsFragment.kt",
    '    private val preferenceListener =\n'
    '        SharedPreferences.OnSharedPreferenceChangeListener { _, _ ->\n'
    '            updatePreferences()\n'
    '        }',
    '    private val preferenceListener =\n'
    '        SharedPreferences.OnSharedPreferenceChangeListener { preferences, key ->\n'
    '            if (key == "verzu_telegram_enabled") {\n'
    '                preferences.edit { putBoolean("verzu_auto_test_done", false) }\n'
    '            }\n'
    '            updatePreferences()\n'
    '        }',
)
replace_once(
    "app/src/main/java/io/github/romanvht/byedpi/fragments/MainSettingsFragment.kt",
    '        val storageAccess = findPreferenceNotNull<Preference>("storage_access")\n',
    '        val storageAccess = findPreferenceNotNull<Preference>("storage_access")\n'
    '        val telegramSupport = findPreferenceNotNull<SwitchPreference>("verzu_telegram_enabled")\n',
)
replace_once(
    "app/src/main/java/io/github/romanvht/byedpi/fragments/MainSettingsFragment.kt",
    '        privateDns.isVisible = mode == Mode.VPN && privateDnsState is PrivateDnsState.Configured\n',
    '        privateDns.isVisible = mode == Mode.VPN && privateDnsState is PrivateDnsState.Configured\n'
    '        telegramSupport.isVisible = mode == Mode.VPN\n',
)

print("VERZU patches applied:")
print("- YouTube + optional Telegram package allowlist")
print("- fail-closed behavior if no supported app is installed")
print("- combined YouTube / Telegram strategy test set")
print("- automatic best-strategy save")
print("- automatic scan on first connect / network-type change")
print("- VERZU branding and package ID")


# VERZU WINTER UI PATCH
# Keep visual changes in this script because CI checks out a clean pinned upstream tree.
def write_resource(relative_path: str, content: str) -> None:
    target = ROOT / relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")

def replace_layout_once(relative_path: str, old: str, new: str) -> None:
    target = ROOT / relative_path
    source = target.read_text(encoding="utf-8")
    if source.count(old) != 1:
        raise SystemExit(f"Expected one UI patch point in {relative_path}")
    target.write_text(source.replace(old, new, 1), encoding="utf-8")

# Two different winter palettes: a clear icy-blue home screen and a softer
# blue-violet settings surface. Layered translucent glows create depth without
# turning the interface into a cartoon.
write_resource(
    "app/src/main/res/drawable/verzu_winter_main.xml",
    """<?xml version="1.0" encoding="utf-8"?>
<layer-list xmlns:android="http://schemas.android.com/apk/res/android">
    <item>
        <shape android:shape="rectangle">
            <gradient android:angle="135" android:startColor="#EAF4FF"
                android:centerColor="#C7DDF8" android:endColor="#E8E8FF"
                android:type="linear" />
        </shape>
    </item>
    <item android:gravity="top|end" android:width="260dp" android:height="260dp"
        android:right="-72dp" android:top="-72dp">
        <shape android:shape="oval"><solid android:color="#66FFFFFF" /></shape>
    </item>
    <item android:gravity="bottom|start" android:width="230dp" android:height="230dp"
        android:left="-82dp" android:bottom="-88dp">
        <shape android:shape="oval"><solid android:color="#55A9C9F5" /></shape>
    </item>
    <item android:gravity="center|end" android:width="110dp" android:height="110dp"
        android:right="18dp">
        <shape android:shape="oval"><solid android:color="#33FFFFFF" /></shape>
    </item>
</layer-list>"""
)
write_resource(
    "app/src/main/res/drawable/verzu_winter_settings.xml",
    """<?xml version="1.0" encoding="utf-8"?>
<layer-list xmlns:android="http://schemas.android.com/apk/res/android">
    <item>
        <shape android:shape="rectangle">
            <gradient android:angle="45" android:startColor="#DCEBFF"
                android:centerColor="#D7DDF8" android:endColor="#F0E9FF"
                android:type="linear" />
        </shape>
    </item>
    <item android:gravity="top|start" android:width="210dp" android:height="210dp"
        android:left="-76dp" android:top="-78dp">
        <shape android:shape="oval"><solid android:color="#66FFFFFF" /></shape>
    </item>
    <item android:gravity="bottom|end" android:width="280dp" android:height="280dp"
        android:right="-110dp" android:bottom="-120dp">
        <shape android:shape="oval"><solid android:color="#44A8B9EF" /></shape>
    </item>
</layer-list>"""
)

replace_layout_once(
    "app/src/main/res/layout/activity_main.xml",
    '    android:orientation="vertical"\n    tools:context=".activities.MainActivity">',
    '    android:orientation="vertical"\n    android:background="@drawable/verzu_winter_main"\n    tools:context=".activities.MainActivity">'
)
replace_layout_once(
    "app/src/main/res/layout/activity_settings.xml",
    '    android:orientation="vertical">',
    '    android:orientation="vertical"\n    android:background="@drawable/verzu_winter_settings">'
)
replace_layout_once(
    "app/src/main/res/layout/activity_settings.xml",
    '        android:layout_weight="1" />',
    '        android:layout_weight="1"\n        android:background="@android:color/transparent" />'
)

# Frosted translucent cards over the winter backgrounds.
main_layout = ROOT / "app/src/main/res/layout/activity_main.xml"
main_xml = main_layout.read_text(encoding="utf-8")
main_xml = main_xml.replace(
    'app:cardCornerRadius="12dp"\n                app:strokeWidth="0dp">',
    'app:cardCornerRadius="16dp"\n                app:cardBackgroundColor="#DFFFFFFF"\n                app:strokeColor="#99FFFFFF"\n                app:strokeWidth="1dp">'
)
main_xml = main_xml.replace(
    'app:cardCornerRadius="70dp"\n                app:cardElevation="8dp"\n                app:strokeWidth="0dp"',
    'app:cardCornerRadius="70dp"\n                app:cardElevation="12dp"\n                app:cardBackgroundColor="#5976DF"\n                app:strokeColor="#99FFFFFF"\n                app:strokeWidth="2dp"'
)
main_layout.write_text(main_xml, encoding="utf-8")

# Apply a coherent icy blue / violet palette to both light and dark resource
# variants; the original preference and service behavior remains untouched.
themes = ROOT / "app/src/main/res/values/themes.xml"
theme_xml = themes.read_text(encoding="utf-8")
theme_xml = theme_xml.replace("#5976DF", "#526FD4").replace("#3C52A3", "#344C9C")
themes.write_text(theme_xml, encoding="utf-8")
night_themes = ROOT / "app/src/main/res/values-night/themes.xml"
if night_themes.is_file():
    night_xml = night_themes.read_text(encoding="utf-8")
    night_xml = night_xml.replace("#5976DF", "#718BEA").replace("#3C52A3", "#4059AD")
    night_themes.write_text(night_xml, encoding="utf-8")

# Open the existing Telegram community deep link inside the installed Telegram
# app. If Telegram is absent, fall back to the normal HTTPS link.
settings_fragment = "app/src/main/java/io/github/romanvht/byedpi/fragments/MainSettingsFragment.kt"
fragment_path = ROOT / settings_fragment
fragment = fragment_path.read_text(encoding="utf-8")
needle = '''        findPreferenceNotNull<Preference>("donate")
            .setOnPreferenceClickListener {
                showDonateDialog()
                true
            }
'''
addition = needle + '''
        findPreferenceNotNull<Preference>("telegram_group")
            .setOnPreferenceClickListener {
                openTelegramCommunity()
                true
            }
'''
if fragment.count(needle) != 1:
    raise SystemExit("Could not uniquely locate Telegram preference hook.")
fragment = fragment.replace(needle, addition, 1)
open_url_needle = '''    private fun openUrl(url: String) {
        val intent = Intent(Intent.ACTION_VIEW, url.toUri())
        startActivity(intent)
    }
'''
open_url_replacement = '''    private fun openTelegramCommunity() {
        val telegramUri = "tg://resolve?domain=byebyedpi_group".toUri()
        val packages = listOf("org.telegram.messenger", "org.thunderdog.challegram")
        for (packageName in packages) {
            val intent = Intent(Intent.ACTION_VIEW, telegramUri).setPackage(packageName)
            if (intent.resolveActivity(requireContext().packageManager) != null) {
                startActivity(intent)
                return
            }
        }
        openUrl("https://t.me/byebyedpi_group")
    }

''' + open_url_needle
if fragment.count(open_url_needle) != 1:
    raise SystemExit("Could not uniquely locate URL helper for Telegram deep link.")
fragment = fragment.replace(open_url_needle, open_url_replacement, 1)
fragment_path.write_text(fragment, encoding="utf-8")

print("- VERZU winter blue/violet visual theme")
print("- distinct home and settings backgrounds with frosted cards")
print("- Telegram DPI toggle and per-app VPN routing")
print("- Telegram community opens in the installed Telegram app when available")
