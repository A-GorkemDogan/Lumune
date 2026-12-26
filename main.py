"""Arayüzsüz sürüm: ekrandaki rengi ampule aktarır. Durdurmak için Ctrl+C."""
import argparse
import sys
import threading

import settings
from bulb import Bulb, find_bulbs, is_yeelight
from engine import Look, Screen, pick_lamp, run
from screens import displays


def main():
    saved = settings.load()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ip", default=saved["ip"], help="ampulün adresi (verilmezse otomatik bulunur)")
    p.add_argument("--screen", type=int, help="ekran numarası, soldan sağa: 1, 2... (verilmezse kayıtlı ekran)")
    p.add_argument("--min", type=int, default=saved["low"], help="en düşük parlaklık, 1-100")
    p.add_argument("--max", type=int, default=saved["high"], help="en yüksek parlaklık, 1-100")
    p.add_argument("--vivid", type=float, default=saved["vivid"], help="renk canlılığı, 0-1")
    p.add_argument("--speed", type=float, default=saved["speed"], help="tepki hızı, 0-1")
    p.add_argument("--seconds", type=float, help="bu kadar saniye sonra dur")
    p.add_argument("--dry-run", action="store_true", help="ampule dokunma, rengi yalnızca burada göster")
    a = p.parse_args()
    if not 1 <= a.min <= a.max <= 100 or not 0 <= a.vivid <= 1 or not 0 <= a.speed <= 1:
        p.error("1 <= min <= max <= 100, 0 <= vivid <= 1 ve 0 <= speed <= 1 olmalı")
    sys.stdout.reconfigure(encoding="utf-8")

    def show(rgb, bright, _):
        r, g, b = (round(c * 255) for c in rgb)
        print(f"\r\x1b[48;2;{r};{g};{b}m      \x1b[0m  #{r:02X}{g:02X}{b:02X}  parlaklık %{bright:<3}", end="", flush=True)

    found = displays()
    screen, bulb = Screen(found[a.screen - 1].id if a.screen and 0 < a.screen <= len(found) else saved["screen"]), None
    try:
        if not a.dry_run:
            ip = a.ip if a.ip and is_yeelight(a.ip) else pick_lamp(find_bulbs()).ip
            bulb = Bulb(ip)
            bulb.start()
            print(f"Ampul bağlı: {ip}. Durdurmak için Ctrl+C.")
        run(screen.grab, bulb, Look(a.vivid, a.speed, a.min, a.max), threading.Event(), seconds=a.seconds, on_color=show)
    except KeyboardInterrupt:
        pass
    except OSError as e:
        print(f"\nHata: {e}")
    finally:
        screen.close()
        if bulb is not None:
            print("\nAmpul eski hâline döndürüldü." if bulb.restore() else "\nAmpul eski hâline döndürülemedi.")


if __name__ == "__main__":
    main()
