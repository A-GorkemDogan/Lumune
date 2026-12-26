# Security

**Reporting a problem:** please don't open a public issue. On this page's *Security* tab, choose *Report a vulnerability*; only the maintainer can see it. Say which version you used and how to repeat the problem. You can write in English or Turkish.

Only the newest version gets fixes.

## What Lumune promises

- It connects only to addresses on the home network. `at_home` in `bulb.py` refuses everything else, and the downloadable app is built without the parts that talk to websites.
- Pictures from the screen stay in memory for a moment. They are never saved or sent.
- The only file it keeps is `%APPDATA%\Lumune\settings.json`: your settings and the bulb's name, local address and hardware address. Qt also keeps a copy of the interface in `%LOCALAPPDATA%\Lumune\cache` so that it opens faster; the uninstaller deletes it.
- *Start with Windows* is off until you turn it on. It adds one entry to your own startup list, and uninstalling removes it.
- The installer adds a Windows Firewall rule so that the bulb can connect back. It covers only `Lumune.exe` and only devices on the same network. Lumune listens for a moment while it connects, and accepts only the address of your bulb.

## What it can't protect

Yeelight's LAN Control isn't encrypted and has no password. While it is on, anyone on the same network can see and change the light, with or without Lumune.
