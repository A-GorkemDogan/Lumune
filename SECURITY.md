# Security

**Reporting a problem:** please don't open a public issue. On this page's *Security* tab, choose *Report a vulnerability*; only the maintainer can see it. Say which version you used and how to repeat the problem. You can write in English or Turkish.

Only the newest version gets fixes.

## What Lumune promises

**Everywhere**

- It connects only to addresses on the home network. `at_home` in `bulb.py` and `Home` in `android/…/core/Net.kt` refuse everything else.
- There is no account, no advertising and no statistics, and nothing about you is collected.

**On Windows**

- The downloadable app is built without the parts that talk to websites.
- Pictures from the screen stay in memory for a moment. They are never saved or sent.
- The only file it keeps is `%APPDATA%\Lumune\settings.json`: your settings, the flows you saved and the bulb's name, local address and hardware address. Qt also keeps a copy of the interface in `%LOCALAPPDATA%\Lumune\cache` so that it opens faster; the uninstaller deletes it.
- *Start with Windows* is off until you turn it on. It adds one entry to your own startup list, and uninstalling removes it.
- The installer adds a Windows Firewall rule so that the bulb can connect back. It covers only `Lumune.exe` and only devices on the same network. Lumune listens for a moment while it connects, and accepts only the address of your bulb.

**On Android**

- It asks for network permissions only. Android calls them *Internet*, *network state* and, from Android 17, *Nearby devices*. Every connection is tied to Wi-Fi or a cable network, so nothing can leave over mobile data or a VPN.
- It keeps the bulb you chose, your last light, the flows you saved and whether you added the button to the panel. Android's backups leave them out.
- It doesn't run in the background and sends no notifications. It talks to the bulb while the app or the panel with its button is open. Only Android itself can press that button.
- `Lumune.apk` is always signed with the same key. The certificate's SHA-256 is `09834fbf79ac8f18c880f10caa05651b6bf67378b754ff009b674fb33a65fe3f`; Android refuses an update that is signed with another one.

## What it can't protect

Yeelight's LAN Control isn't encrypted and has no password. While it is on, anyone on the same network can see and change the light, with or without Lumune.
