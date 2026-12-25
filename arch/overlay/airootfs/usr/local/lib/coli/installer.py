"""COLI installer. JSON over stdin only. No shell or command line for passwords."""
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile

from coli_settings import configure

SHARE = Path("/usr/share/coli")
WALL = Path("/usr/share/backgrounds/coli")
GIB = 1024**3
LAYOUTS = ("Один раздел системы", "Отдельный раздел /home")
PACKAGES = """base fastfetch gnome-software linux linux-firmware grub efibootmgr dosfstools sudo networkmanager
gnome-shell gnome-session gdm gnome-control-center gnome-keyring nautilus gnome-console
gnome-text-editor gnome-settings-daemon xdg-desktop-portal-gnome xdg-user-dirs
pipewire pipewire-pulse pipewire-alsa wireplumber noto-fonts noto-fonts-emoji dconf
mesa gst-plugin-pipewire""".split()


def call(*args, data=None, timeout=None):
    return subprocess.run(args, input=data, text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, check=True, timeout=timeout).stdout


def eligible(d):
    return (d.get("type") == "disk" and not d.get("children")
            and d.get("ro") in (False, 0) and d.get("rm") in (False, 0)
            and d.get("tran") != "usb" and not any(d.get("mountpoints") or [])
            and not d.get("fstype") and not d.get("pttype")
            and int(d.get("size", 0)) >= 32 * GIB
            and bool(re.fullmatch(r"/dev/(?:[sv]d[a-z]+|nvme[0-9]+n[0-9]+|xvd[a-z]+)", d["path"])))


def disks():
    fields = "NAME,PATH,TYPE,SIZE,RO,RM,TRAN,MOUNTPOINTS,FSTYPE,PTTYPE,MODEL,SERIAL,WWN,MAJ:MIN"
    rows = json.loads(call("lsblk", "-bJ", "-o", fields, timeout=15))["blockdevices"]
    result = []
    for d in rows:
        if not eligible(d):
            continue
        node = Path("/sys/class/block") / Path(d["path"]).name
        try:
            seq = (node / "diskseq").read_text().strip()
            if not seq.isdigit() or any((node / "holders").iterdir()):
                continue
        except OSError:
            continue
        item = {k: d[k] for k in ("path", "size", "model", "serial", "wwn", "maj:min")}
        result.append(dict(item, seq=seq))
    return result


def describe(d):
    return f"{d['path']}  ·  {d['model'] or 'Диск'}  ·  {int(d['size'])/GIB:.1f} ГиБ"


def account(user, password):
    if not re.fullmatch(r"[a-z][a-z0-9_-]{0,30}", user) or user in {"root", "nobody", "daemon", "gdm", "bin", "sys", "wheel", "users"}:
        raise ValueError("Укажи свободное имя, начиная с латинской буквы a–z. Допустимы цифры, дефис и подчёркивание.")
    if not 8 <= len(password) <= 128 or any(c in password for c in "\n\r\x00"):
        raise ValueError("Пароль должен содержать от 8 до 128 символов.")


def layout(size, separate):
    if type(separate) is not bool or size < 32 * GIB:
        raise ValueError("Для системы нужно от 32 ГиБ.")
    table = "label: gpt\nsize=1GiB, type=U\n"
    if separate:
        if size < 48 * GIB:
            raise ValueError("Для отдельного /home нужен диск от 48 ГиБ.")
        root = min(96, max(32, size // (2 * GIB)))
        return table + f"size={root}GiB, type=L\ntype=L\n", f"EFI 1 ГиБ   ·   / {root} ГиБ   ·   /home остальное"
    return table + "type=L\n", "EFI 1 ГиБ   ·   / всё оставшееся место"


def validate_target(target, confirmation, available):
    if target not in available or confirmation != target["path"]:
        raise ValueError("Диск изменился или не подтверждён. Обнови список и проверь выбор.")


def check_empty(path):
    if call("wipefs", "--noheadings", "--output", "TYPE", path).strip():
        raise ValueError("На устройстве обнаружена разметка или файловая система.")


def check_device(d):
    path = d["path"]
    info = os.stat(path, follow_symlinks=False)
    if not stat.S_ISBLK(info.st_mode) or f"{os.major(info.st_rdev)}:{os.minor(info.st_rdev)}" != d["maj:min"]:
        raise ValueError("Устройство заменено.")
    seq = (Path("/sys/class/block") / Path(path).name / "diskseq").read_text().strip()
    if seq != d["seq"]:
        raise ValueError("Устройство переподключено.")


def partitions(d, count):
    check_device(d)
    row = json.loads(call("lsblk", "-J", "-o", "NAME,PATH,TYPE,MOUNTPOINTS", d["path"]))["blockdevices"][0]
    def number(x):
        return int((Path("/sys/class/block") / Path(x["path"]).name / "partition").read_text())
    nodes = sorted(row.get("children", []), key=number)
    if len(nodes) != count or any(x["type"] != "part" or x.get("children") or any(x["mountpoints"]) for x in nodes):
        raise ValueError("Не удалось подтвердить новую разметку.")
    paths = [x["path"] for x in nodes]
    for i, path in enumerate(paths, 1):
        parent = Path("/sys/class/block", Path(path).name).resolve(strict=True).parent.name
        if parent != Path(d["path"]).name or number(nodes[i - 1]) != i:
            raise ValueError("Раздел не принадлежит выбранному диску.")
        check_empty(path)
    return paths


def emit(percent, message):
    print(json.dumps([percent, message], ensure_ascii=False), flush=True)


def bootstrap(root, packages):
    try:
        call("pacstrap", "-K", str(root), *packages)
    finally:
        # pacstrap -K can leave a host agent holding the new keyring open.
        keyring = root / "etc/pacman.d/gnupg"
        if keyring.is_dir():
            call("gpgconf", "--homedir", str(keyring), "--kill", "gpg-agent")


def install(req):
    if not Path("/sys/firmware/efi/efivars").is_dir():
        raise ValueError("Загрузи Live-образ в режиме UEFI.")
    d, user, password = req["disk"], req["user"], req.pop("password")
    account(user, password)
    table, _ = layout(int(d["size"]), req["separate"])
    if req["accepted"] is not True:
        raise ValueError("Нет подтверждения.")
    validate_target(d, req["confirm"], disks())
    base = json.loads((SHARE / "archinstall/defaults.json").read_text())
    cfg = configure(base, req["host"], req["zone"], req["apps"], req["accent"],
                    req["wall"], WALL, req["theme"])
    packages = PACKAGES + cfg["packages"]
    for cmd in ("pacstrap", "sfdisk", "wipefs", "mkfs.fat", "mkfs.ext4", "arch-chroot",
                "genfstab", "udevadm", "mount", "umount", "pacman"):
        if not shutil.which(cmd):
            raise ValueError(f"В образе нет {cmd}.")
    if user in {line.split(":")[0] for line in Path("/etc/passwd").read_text().splitlines()} - {"coli"}:
        raise ValueError("Это имя занято системной службой.")
    if not os.path.isdir("/run/archiso"):
        raise ValueError("Запусти установщик из Live-сессии COLI.")
    emit(3, "Проверка зеркал и пакетов")
    call("pacman", "-Sy", "--noconfirm", timeout=180)
    call("pacman", "-Sp", "--noconfirm", *packages, timeout=90)
    call("udevadm", "settle", "--timeout=15")
    validate_target(d, req["confirm"], disks())
    check_device(d)
    check_empty(d["path"])
    check_device(d)
    emit(10, "Создание таблицы GPT и разделов")
    call("sfdisk", "--lock=nonblock", "--wipe", "never", "--wipe-partitions", "never",
         d["path"], data=table)
    call("udevadm", "settle", "--timeout=30")
    parts = partitions(d, 3 if req["separate"] else 2)
    emit(17, "Форматирование новых разделов")
    for i, part in enumerate(parts):
        check_device(d)
        if i == 0:
            call("mkfs.fat", "-F", "32", part)
        else:
            call("mkfs.ext4", "-q", part)
    root = Path(tempfile.mkdtemp(prefix="coli-target-", dir="/run"))
    mounts = []
    try:
        for i, suffix in [(1, ""), (0, "efi"), (2, "home")][:len(parts)]:
            check_device(d)
            directory = root / suffix
            directory.mkdir(exist_ok=True)
            call("mount", parts[i], str(directory))
            mounts.append(directory)
        emit(24, "Загрузка и установка Arch Linux и GNOME. Это может занять несколько минут.")
        bootstrap(root, packages)
        emit(70, "Настройка системы и сети")
        (root / "etc/fstab").write_text(call("genfstab", "-U", str(root)))
        (root / "etc/hostname").write_text(cfg["hostname"] + "\n")
        (root / "etc/locale.gen").write_text("en_US.UTF-8 UTF-8\nru_RU.UTF-8 UTF-8\n")
        (root / "etc/locale.conf").write_text("LANG=ru_RU.UTF-8\n")

        def inside(*args, data=None):
            return call("arch-chroot", str(root), *args, data=data)

        inside("ln", "-sf", "/usr/share/zoneinfo/" + cfg["timezone"], "/etc/localtime")
        inside("locale-gen")
        inside("mkinitcpio", "-P")
        inside("systemctl", "enable", "NetworkManager", "gdm")
        emit(78, "Установка загрузчика GRUB")
        inside("grub-install", "--target=x86_64-efi", "--efi-directory=/efi",
               "--bootloader-id=COLI", "--removable", "--no-nvram")
        emit(85, "Применение темы и обоев")
        for script in cfg["custom_commands"]:
            inside("/bin/bash", "-se", data=script)
        # Install /etc/skel before useradd copies the new profile.
        emit(93, "Создание учётной записи")
        inside("useradd", "-m", "-G", "wheel", "-s", "/bin/bash", user)
        inside("chpasswd", data=user + ":" + password + "\n")
        inside("passwd", "-l", "root")
        rule = root / "etc/sudoers.d/10-coli"
        rule.write_text("%wheel ALL=(ALL:ALL) ALL\n")
        rule.chmod(0o440)
        inside("visudo", "-cf", "/etc/sudoers")
        if not (root / "efi/EFI/BOOT/BOOTX64.EFI").is_file() or not (root / "boot/grub/grub.cfg").is_file():
            raise ValueError("Не найдены файлы загрузчика.")
        emit(98, "Сохранение изменений")
        call("sync", "-f", str(root))
    finally:
        for path in reversed(mounts):
            call("umount", str(path))
        root.rmdir()
    emit(100, "Установка завершена. Выключи компьютер, извлеки Live-носитель и загрузи систему с диска.")


def main():
    if os.geteuid() != 0:
        raise SystemExit(1)
    os.umask(0o022)
    try:
        with open("/run/coli-install.lock", "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            install(json.load(sys.stdin))
    except subprocess.CalledProcessError as error:
        # Never echo command input, passwords, or raw subprocess output.
        tool = error.cmd[2] if error.cmd[0] == "arch-chroot" else error.cmd[0]
        emit(-1, f"Ошибка {tool} (код {error.returncode}). Проверь сеть, разметку и свободное место.")
        return 1
    except ValueError as error:
        emit(-1, str(error))
        return 1
    except Exception as error:
        emit(-1, f"Установка остановлена ({type(error).__name__}). Проверь диск и подключение к сети.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
