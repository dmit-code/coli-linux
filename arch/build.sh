#!/usr/bin/env bash
# Сборка COLI Linux на базе Arch (archiso).
# Запускать на Arch Linux (виртуалка или установленная система), из любой папки:
#   bash arch/build.sh
# Готовый образ: build/arch-out/coli-linux-*.iso
#
# Нужны пакеты: sudo pacman -S --needed archiso dconf python grub ttf-dejavu fontconfig
# Перед сборкой обнови систему: sudo pacman -Syu
set -euo pipefail
export LC_ALL=C

ARCH_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$ARCH_DIR/.." && pwd)"
OVERLAY="$ARCH_DIR/overlay"
RELENG="${RELENG:-/usr/share/archiso/configs/releng}"
WORK_BASE="${WORKDIR:-/var/tmp}"
OUTDIR="${OUTDIR:-$ROOT/build/arch-out}"
LIVE_USER=coli

SUDO=""
if [ "$(id -u)" -ne 0 ]; then SUDO="sudo"; fi
die()  { echo "ОШИБКА: $*" >&2; exit 1; }
warn() { echo "!! $*" >&2; }

for c in grub-mkfont fc-match grub-install mkarchiso pacman dconf awk sed python3; do
  command -v "$c" >/dev/null 2>&1 || die "нет программы $c (поставь: sudo pacman -S --needed archiso dconf python grub ttf-dejavu fontconfig)"
done
[ -d "$RELENG" ] || die "нет шаблона $RELENG (пакет archiso)"
pacman -Si bash >/dev/null 2>&1 || die "база пакетов пустая: выполни sudo pacman -Syu"
mkdir -p -- "$WORK_BASE"
WORK_BASE="$(realpath -- "$WORK_BASE")"
free="$(df -BG --output=avail "$WORK_BASE" | tail -1 | tr -dc '0-9')"
NEED_GB="${NEED_GB:-15}"
[ "${free:-0}" -ge "$NEED_GB" ] || die "мало места в $WORK_BASE: свободно ${free:-0} ГБ, нужно хотя бы $NEED_GB"

echo "==> [1/8] Профиль: копия releng"
SESSION="$(mktemp -d -- "$WORK_BASE/coli.XXXXXXXX")"
P="$SESSION/profile"
trap 'rm -rf -- "$P"; rmdir -- "$SESSION" 2>/dev/null || echo "Рабочие файлы: $SESSION" >&2' EXIT
cp -r "$RELENG" "$P"

echo "==> [2/8] Название и метка образа"
sed -i -e 's|^iso_name=.*|iso_name="coli-linux"|' \
       -e 's|^iso_label="ARCH_|iso_label="COLI_|' \
       -e 's|^iso_publisher=.*|iso_publisher="COLI Linux"|' \
       -e 's|^iso_application=.*|iso_application="COLI Linux Live"|' "$P/profiledef.sh"
grep -E '^(iso_name|iso_label|iso_publisher|iso_application)=' "$P/profiledef.sh"

# GRUB is used for UEFI boot; keep Syslinux for legacy BIOS compatibility.
cat >> "$P/profiledef.sh" <<'EOF'
bootmodes=('bios.syslinux' 'uefi.grub')
EOF
mkdir -p "$P/grub"
[ -f "$OVERLAY/grub/grub.cfg" ] || die "нет профиля GRUB: $OVERLAY/grub/grub.cfg"
cp "$OVERLAY/grub/grub.cfg" "$P/grub/grub.cfg"
[ -f "$ROOT/isofs/boot/grub/coli-bg.png" ] || die "нет фона GRUB: $ROOT/isofs/boot/grub/coli-bg.png"
cp "$ROOT/isofs/boot/grub/coli-bg.png" "$P/grub/coli-bg.png"
bash "$ARCH_DIR/scripts/stage-grub.sh" "$P/grub/themes" live
grep -E '^bootmodes=' "$P/profiledef.sh"

echo "==> [3/8] Пакеты установщика и рабочего стола"
missing=()
while read -r pkg rest || [[ -n "$pkg" ]]; do
  [[ -z "$pkg" || "$pkg" == \#* ]] && continue
  [[ -z "$rest" || "$rest" == \#* ]] || die "неверная строка packages.add: $pkg $rest"
  if ! pacman -Si -- "$pkg" >/dev/null 2>&1; then
    missing+=("$pkg")
  elif ! grep -Fxq -- "$pkg" "$P/packages.x86_64"; then
    echo "$pkg" >> "$P/packages.x86_64"
  fi
done < "$OVERLAY/packages.add"
(( ${#missing[@]} == 0 )) || die "недоступны пакеты: ${missing[*]}"
if [[ "${1:-}" == check ]]; then
  echo "Зависимости и пакеты проверены"
  exit 0
fi

# --- ФИКС КОНФЛИКТА VIRTUALBOX ---
# Удаляем "-nox" версию (она часто идет по умолчанию в archiso) и оставляем только GUI версию
sed -i '/^virtualbox-guest-utils-nox$/d' "$P/packages.x86_64"
if ! grep -qx "virtualbox-guest-utils" "$P/packages.x86_64"; then
  echo "virtualbox-guest-utils" >> "$P/packages.x86_64"
fi
# ---------------------------------

echo "   в образе будет пакетов: $(grep -c -v -e '^#' -e '^$' "$P/packages.x86_64")"

echo "==> [4/8] Меню загрузки: названия и заставка"
for f in "$P"/grub/*.cfg "$P"/syslinux/*.cfg "$P"/efiboot/loader/entries/*.conf "$P"/efiboot/loader/loader.conf; do
  [ -f "$f" ] && sed -i 's/Arch Linux/COLI Linux/g' "$f"
done
for f in "$P"/grub/*.cfg "$P"/syslinux/*.cfg "$P"/efiboot/loader/entries/*.conf; do
  [ -f "$f" ] && sed -i '/archisosearchuuid=%ARCHISO_UUID%/ { /splash/! s/archisosearchuuid=%ARCHISO_UUID%/& quiet splash/ }' "$f"
done
echo "   пунктов с quiet splash: $(cat "$P"/grub/*.cfg "$P"/syslinux/*.cfg "$P"/efiboot/loader/entries/*.conf 2>/dev/null | grep -c 'quiet splash' || true)"
if [ -f "$OVERLAY/syslinux/splash.png" ] && [ -d "$P/syslinux" ]; then
  cp "$OVERLAY/syslinux/splash.png" "$P/syslinux/splash.png"
fi

echo "==> [5/8] Файлы COLI поверх системы (airootfs)"
cp -a "$OVERLAY/airootfs/." "$P/airootfs/"
cp -a "$ARCH_DIR/midnight/." "$P/airootfs/"
mkdir -p "$P/airootfs/usr/share/coli/grub"
bash "$ARCH_DIR/scripts/stage-grub.sh" "$P/airootfs/usr/share/coli/grub" installed

# обои пользователя берём из rootfs/ репозитория
WP_SRC="$ROOT/rootfs/usr/share/backgrounds/coli"
WP_DST="$P/airootfs/usr/share/backgrounds/coli"
shopt -s nullglob
wallpapers=("$WP_SRC"/*.png)
shopt -u nullglob
if (( ${#wallpapers[@]} )); then
  mkdir -p "$WP_DST" "$P/airootfs/usr/share/gnome-background-properties"
  cp "$WP_SRC"/*.png "$WP_DST/"
  [ -f "$WP_DST/wallpaper.png" ] || cp "${wallpapers[0]}" "$WP_DST/wallpaper.png"
  {
    echo '<?xml version="1.0"?>'
    echo '<!DOCTYPE wallpapers SYSTEM "gnome-wp-list.dtd">'
    echo '<wallpapers>'
    for f in "$WP_DST"/*.png; do
      b="$(basename "$f")"
      [ "$b" = "wallpaper.png" ] && continue
      echo '  <wallpaper deleted="false">'
      echo "    <name>COLI Linux - ${b%.png}</name>"
      echo "    <filename>/usr/share/backgrounds/coli/$b</filename>"
      echo "    <filename-dark>/usr/share/backgrounds/coli/$b</filename-dark>"
      echo '    <options>zoom</options>'
      echo '    <shade_type>solid</shade_type>'
      echo '    <pcolor>#05070D</pcolor>'
      echo '    <scolor>#05070D</scolor>'
      echo '  </wallpaper>'
    done
    echo '</wallpapers>'
  } > "$P/airootfs/usr/share/gnome-background-properties/coli-wallpapers.xml"
  echo "   обои: $(ls "$WP_SRC"/*.png | wc -l) шт."
else
  die "в rootfs/usr/share/backgrounds/coli нет PNG"
fi

echo "==> [6/8] Настройки GNOME и профиль установщика"
mkdir -p "$P/airootfs/etc/dconf/db"
dconf compile "$P/airootfs/etc/dconf/db/coli" "$OVERLAY/dconf/coli.d"
dconf compile "$P/airootfs/etc/dconf/db/gdm" "$P/airootfs/etc/dconf/db/gdm.d"
python3 "$ARCH_DIR/scripts/make_archinstall_defaults.py" \
  --repo-root "$ROOT" --overlay "$OVERLAY" --live-root "$P/airootfs" \
  --output "$P/airootfs/usr/share/coli/archinstall/defaults.json"

echo "==> [7/8] Живой пользователь, службы, заставка"
A="$P/airootfs/etc"
touch "$A/group" "$A/gshadow"
grep -q "^$LIVE_USER:" "$A/passwd"  || echo "$LIVE_USER:x:1000:1000:COLI Live:/home/$LIVE_USER:/bin/bash" >> "$A/passwd"
grep -q "^$LIVE_USER:" "$A/group"   || echo "$LIVE_USER:x:1000:" >> "$A/group"
grep -q "^wheel:" "$A/group"        || echo "wheel:x:998:" >> "$A/group"
grep -q "^$LIVE_USER:" "$A/shadow"  || echo "$LIVE_USER::14871::::::" >> "$A/shadow"
grep -q "^$LIVE_USER:" "$A/gshadow" || echo "$LIVE_USER:!::" >> "$A/gshadow"
grep -q "^wheel:" "$A/gshadow"      || echo "wheel:!::" >> "$A/gshadow"
for f in group gshadow; do
  awk -F: -v OFS=: -v u="$LIVE_USER" '
    $1 ~ /^(wheel|audio|video|storage|optical|power|network|input)$/ { if ($4 == "") $4 = u; else if (index("," $4 ",", "," u ",") == 0) $4 = $4 "," u }
    { print }' "$A/$f" > "$A/$f.new" && mv "$A/$f.new" "$A/$f"
done

SD="$A/systemd/system"
mkdir -p "$SD/multi-user.target.wants" "$SD/network-online.target.wants" "$SD/bluetooth.target.wants"
# сетевые службы releng (systemd-networkd, iwd) заменяем на NetworkManager
find "$SD" -type l \( -name 'systemd-networkd*' -o -name 'iwd.service' \) -delete 2>/dev/null || true
ln -sfn /usr/lib/systemd/system/gdm.service                         "$SD/display-manager.service"
ln -sfn /usr/lib/systemd/system/NetworkManager.service              "$SD/multi-user.target.wants/NetworkManager.service"
ln -sfn /usr/lib/systemd/system/NetworkManager-dispatcher.service   "$SD/dbus-org.freedesktop.nm-dispatcher.service"
ln -sfn /usr/lib/systemd/system/NetworkManager-wait-online.service  "$SD/network-online.target.wants/NetworkManager-wait-online.service"
ln -sfn /usr/lib/systemd/system/bluetooth.service                   "$SD/bluetooth.target.wants/bluetooth.service"
ln -sfn /usr/lib/systemd/system/vboxservice.service                 "$SD/multi-user.target.wants/vboxservice.service"
ln -sfn /usr/lib/systemd/system/graphical.target                    "$SD/default.target"

MK="$A/mkinitcpio.conf.d/archiso.conf"
if [ -f "$MK" ]; then
  if ! grep -q 'plymouth' "$MK"; then
    if grep -q -E '^HOOKS=.*\bkms\b' "$MK"; then
      sed -i -E '/^HOOKS=/ s/\bkms\b/kms plymouth/' "$MK"
    else
      sed -i -E '/^HOOKS=/ s/\budev\b/udev plymouth/' "$MK"
    fi
  fi
  grep '^HOOKS' "$MK"
else
  warn "нет $MK: заставка Plymouth в initramfs не подключена"
fi

sed -i '/^file_permissions=(/a\
  ["/etc/sudoers.d/g_wheel"]="0:0:0440"\
  ["/usr/lib/coli/play-startup-sound"]="0:0:0755"' "$P/profiledef.sh"
grep -q 'g_wheel' "$P/profiledef.sh" || warn "не удалось добавить права в profiledef.sh (file_permissions)"

echo "==> [8/8] Сборка образа (долго: 15-30 минут)"
mkdir -p -- "$OUTDIR"
mkdir "$SESSION/out"
if [[ -n "${ISO_VERSION:-}" ]]; then
  [[ "$ISO_VERSION" =~ ^[0-9][0-9A-Za-z._-]*$ ]] || die "неверная версия ISO"
  printf '\niso_version="%s"\n' "$ISO_VERSION" >> "$P/profiledef.sh"
fi
$SUDO mkarchiso -r -v -w "$SESSION/work" -o "$SESSION/out" "$P"
shopt -s nullglob
images=("$SESSION/out"/coli-linux-*.iso)
(( ${#images[@]} == 1 )) || die "ожидался один образ COLI"
image="${images[0]}"
name="${image##*/}"
if [[ -n "$SUDO" ]]; then
  sudo chown "$(id -u):$(id -g)" -- "$image"
fi
mv -T -- "$image" "$OUTDIR/$name"
rmdir "$SESSION/out" || warn "проверь дополнительные файлы в $SESSION/out"
(cd "$OUTDIR" && sha256sum "$name" > "$name.sha256" && sha256sum -c "$name.sha256")
echo "Готово: $OUTDIR/$name"
