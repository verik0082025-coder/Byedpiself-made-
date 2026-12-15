#!/usr/bin/env python3
"""Patch the pinned upstream ByeByeDPI source for a YouTube-only VERZU build."""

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
    ('<string name="app_name">ByeByeDPI</string>', '<string name="app_name">VERZU YouTube</string>'),
    ('<string name="notification_title">ByeByeDPI</string>', '<string name="notification_title">VERZU YouTube</string>'),
    ('<string name="version">ByeByeDPI</string>', '<string name="version">VERZU YouTube</string>'),
    ('<string name="title_test">Подбор стратегий</string>', '<string name="title_test">Автоподбор YouTube</string>'),
    ('<string name="main_btn_test">Подбор</string>', '<string name="main_btn_test">Подбор YouTube</string>'),
):
    if strings.count(old) != 1:
        raise SystemExit(f"Expected one string resource: {old}")
    strings = strings.replace(old, new, 1)
strings_path.write_text(strings, encoding="utf-8")

# Enforce YouTube-only routing in the VPN configuration.
replace_once(
    "app/src/main/java/io/github/romanvht/byedpi/services/NativeEngine.kt",
    '                appListType = preferences.getStringNotNull("applist_type", "disable"),\n'
    '                apps = preferences.getSelectedApps(),',
    '                appListType = "whitelist",\n'
    '                apps = listOf("com.google.android.youtube", "com.android.youtube.premium"),',
)

# Fail closed: never let an absent YouTube package turn an empty allowlist into a full-device VPN.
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
    '                        "No supported YouTube package is installed; refusing to route all apps through the VPN"\n'
    '                    )\n'
    '                }\n'
    '            }',
)

# Test strategies against YouTube domains only, not the general-purpose domain list.
replace_once(
    "app/src/main/java/io/github/romanvht/byedpi/services/TestService.kt",
    '        DomainListUtils.syncLists(this)\n'
    '        return TestSettings(DomainListUtils.getActiveDomains(this).toList(), commands, host, port,',
    '        val youtubeSites = assets.open("proxytest_youtube.sites").bufferedReader().use { reader ->\n'
    '            reader.readLines().map { it.trim() }.filter { it.isNotEmpty() && !it.startsWith("#") }\n'
    '        }\n'
    '        return TestSettings(youtubeSites, commands, host, port,',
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
        val networkKey = currentNetworkKey()
        if (preferences.getString("verzu_network_key", null) != networkKey) {
            preferences.edit(commit = true) {
                putString("verzu_network_key", networkKey)
                putBoolean("verzu_auto_test_done", false)
            }
        }

        if (!preferences.getBoolean("verzu_auto_test_done", false)) {
            Toast.makeText(this, "Подбираем лучшую стратегию для YouTube…", Toast.LENGTH_LONG).show()
            TestService.start(this)
            lifecycleScope.launch {
                TestService.awaitStopped()
                if (preferences.getBoolean("verzu_auto_test_done", false)) {
                    Toast.makeText(this@MainActivity, "Лучшая стратегия YouTube сохранена", Toast.LENGTH_SHORT).show()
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

print("VERZU patches applied:")
print("- YouTube package allowlist only")
print("- fail-closed behavior if YouTube is missing")
print("- YouTube-only strategy test set")
print("- automatic best-strategy save")
print("- automatic scan on first connect / network-type change")
print("- VERZU branding and package ID")
