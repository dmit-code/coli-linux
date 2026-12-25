"""COLI installer settings. No privileged operations or account data."""
import copy
import re
from zoneinfo import available_timezones

THEMES = ("Midnight", "Orbit", "Vector")
ACCENTS = {"Синий": "blue", "Бирюзовый": "teal", "Фиолетовый": "purple", "Оранжевый": "orange"}
APPS = {"Firefox": "firefox", "VLC": "vlc", "LibreOffice": "libreoffice-fresh", "Git": "git"}
ZONES = sorted(z for z in available_timezones() if "/" in z and not z.startswith(("Etc/", "posix/", "right/")))


def wallpapers(folder):
    choices = sorted(p.name for p in folder.glob("*.png")
                     if p.is_file() and re.fullmatch(r"[A-Za-z0-9_-]+\.png", p.name))
    if len(choices) > 1 and "wallpaper.png" in choices:
        choices.remove("wallpaper.png")
    return choices


def configure(base, hostname, zone, apps, accent, wallpaper, folder, theme="Midnight"):
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", hostname):
        raise ValueError("Имя компьютера — от 1 до 63 символов a–z, 0–9 и дефис внутри имени.")
    if zone not in ZONES and zone != "UTC":
        raise ValueError("Выбери часовой пояс из списка.")
    if accent not in ACCENTS.values() or wallpaper not in wallpapers(folder):
        raise ValueError("Проверь выбранные обои и цвет.")
    if not set(apps).issubset(APPS.values()):
        raise ValueError("Неизвестный пакет.")
    if base.get("silent") is not False or base.get("script") != "guided" or any(
        key in base for key in ("disk_config", "user_config", "root_password", "disk_encryption")
    ):
        raise ValueError("Нужен интерактивный профиль COLI без разметки и учётных данных.")
    config = copy.deepcopy(base)
    if theme not in THEMES:
        raise ValueError("Неизвестная тема GRUB.")
    if theme != "Midnight":
        first = config["custom_commands"][0]
        if first.count("  coli_theme=midnight\n") != 1:
            raise ValueError("Профиль COLI не поддерживает выбор темы GRUB.")
        config["custom_commands"][0] = first.replace("  coli_theme=midnight\n", f"  coli_theme={theme.lower()}\n")
    config.update(hostname=hostname, timezone=zone, packages=list(apps))
    uri = "file:///usr/share/backgrounds/coli/" + wallpaper
    config["custom_commands"].append(f"""set -eu
cat > /etc/dconf/db/coli.d/90-personal <<'COLI_SETTINGS'
[org/gnome/desktop/interface]
accent-color='{accent}'

[org/gnome/desktop/background]
picture-uri='{uri}'
picture-uri-dark='{uri}'

[org/gnome/desktop/screensaver]
picture-uri='{uri}'
COLI_SETTINGS
dconf update""")
    return config
