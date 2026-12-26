# Lumune

**Your screen's light, in your room.** Lumune makes your Yeelight color bulb follow whatever is on your screen: a game, a film, a music video, your desktop. When you're away from the computer, your phone sets the same light.

[Türkçe](README.tr.md)

![Lumune following the screen](docs/screen-en.png)

[<img src="docs/download-en.png" width="300" alt="Download for Windows">](../../releases/latest/download/Lumune-Setup.exe)
[<img src="docs/download-android-en.png" width="300" alt="Download for Android">](../../releases/latest/download/Lumune.apk)

Free, for Windows and Android. You don't need to know anything about code.

## What it does

- **Follows your screen.** It looks for the color that sets the mood of the scene instead of averaging everything into grey, and moves to it smoothly. Choose Calm, Balanced or Lively, or set your own feel.
- **Works with the screen you choose.** Laptop, monitor or TV. A screen you plug in while Lumune is running shows up by itself, and HDR colors are read correctly.
- **Keeps a color you like.** Hold the current color, or choose your own on the My color page: any color, or a white from candlelight to cool.
- **Flows between colors.** Pick two to six colors, or a ready set such as Aurora or Embers, and choose the speed. The light rests on each color and dims softly on its way to one that is far away. Save the ones you like under your own name.
- **Shows the light as a moon.** The ring glows in the color of your lamp, and the moon inside it is in tonight's real phase.
- **Gives your light back.** When you stop it, the bulb returns to the color and brightness it had before.

It speaks English and Turkish.

## On your phone

![Lumune on a phone: a color, a flow and the moon while the light is off](docs/phone-en.png)

The Android app sets a color, a white or a flow, and turns the light on and off. Following the screen needs the computer, but the two work together: while both are open, a change on one shows on the other right away. If the computer is following your screen and you pick a light on the phone, the phone takes over.

You need Android 8 or newer.

1. **Install it.** Open this page on your phone, press *Download for Android* and open `Lumune.apk`. Android asks whether your browser may install apps, because this one doesn't come from the Play Store. Allow it, go back and press *Install*.
2. **Turn on LAN Control** for your bulb in the Yeelight app, if you haven't yet. Your phone and your bulb must be on the same home network.
3. Open Lumune and **tap the moon.** On Android 17 your phone asks about *Nearby devices*. That is its name for devices on your home network; without it the app can't reach the bulb.

**A button in the panel you pull down from the top:** on the *Bulb* page press *Add to Quick Settings*, and you can turn the light on and off without opening the app. If you don't see that line, your Android is older than 13. Open the panel, press its edit button and drag Lumune into it.

A flow keeps going after you close the app on your phone, because the bulb runs it by itself.

## Will it work with my bulb?

| Bulb | |
|---|---|
| Yeelight color bulb (model `color`) | Works, this is the one it was made with |
| Other color Yeelight bulbs, light strips and lamps, and Yeelight-compatible Xiaomi color bulbs | Should work, not tried yet |
| White-only bulbs | No, they can't change color |
| Philips Hue, WiZ, LIFX, Govee, Tapo, Tuya / Smart Life | Not supported |

If you try another Yeelight model, please open an issue and say which one it was and how it went. That is the only way this table can grow.

On the computer you need 64-bit Windows 11 or Windows 10. It was made on Windows 11 and hasn't been tried on Windows 10 yet.

## Getting started on Windows

1. **Install it.** Press the download button above, open `Lumune-Setup.exe` and press *Install* in the middle of the moon. When the moon is full, press *Open*.
2. **Turn on LAN Control.** On your phone, open your bulb's settings in the Yeelight app and switch on *LAN Control*. Some models don't have this setting, and those can't be used.
3. **Use the same network.** Your computer and your bulb must be on the same home network.
4. In the window that opens, **click the middle of the moon.** Lumune looks for your bulb and connects to it. When your lamp lights up, you're done; from then on, just press *Start*.

**If Windows shows a blue "Windows protected your PC" window:** this happens with small free apps that don't pay for a signing certificate. Press *More info*, then *Run anyway*. Windows then asks whether to allow the installation; press *Yes*.

If you close the window while the light is on, Lumune keeps running next to the clock.

## If something isn't right

- **The bulb isn't found.** Check that it has power, that LAN Control is on, and that it is on the same network as your computer or phone. A guest network usually keeps devices apart.
- **The bulb is found but doesn't connect.** Install Lumune again; the installer allows your bulb to reach this computer. If you use another firewall or antivirus, allow Lumune there.
- **The light goes dark during a film.** Some streaming services hide protected video from other apps, so Lumune sees a black screen.
- **The light is too dim or too bright.** Move the two rings of the Brightness line. They set the light for the darkest and the brightest scenes.

To remove Lumune, open Windows *Settings*, then *Apps*, find Lumune and choose *Uninstall*. In the window that opens, click the middle of the moon once more. Your settings are kept unless you tick them.

## Privacy

Lumune reads a small grid of points from your screen, works out one color and forgets the picture. The picture is never saved or sent anywhere; your bulb only receives a color and a brightness.

- **It doesn't use the internet.** It only talks to addresses on your home network, and the code refuses to connect to anything else. There is no account, no ads and no statistics. It can't tell you about new versions either, so check this page for them.
- **The phone app asks for very little.** No location, camera, contacts or account. It uses only your home Wi-Fi, never mobile data, and keeps just the bulb you chose and your last light.
- **It keeps very little on your computer.** Your settings, your bulb's name and its address on your home network stay on your computer. Tick *Delete my settings too* when you uninstall to remove them as well.
- **Know what LAN Control does.** It is a feature of the bulb itself and it isn't encrypted: while it is on, anyone on the same network can see and change your light. Let guests use your router's guest network.

Download Lumune only from this page. If you find a security problem, [SECURITY.md](SECURITY.md) tells you how to report it.

## Want to help?

You can add another bulb brand or your own language, or build Lumune yourself: see [CONTRIBUTING.md](CONTRIBUTING.md). The green *Code* button on this page downloads the source code, not the app.

## License

Lumune is released under the [MIT license](LICENSE). It is built with Qt for Python, NumPy and Python on Windows and with Kotlin and Jetpack Compose on Android, which have [their own licenses](licenses/README.md).

Lumune is an independent project and is not affiliated with Yeelight or Xiaomi.
