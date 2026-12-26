#!/usr/bin/env bash
# Executed only in a QEMU guest via systemd.run, never added to the live filesystem.
set -eu
exec >/dev/ttyS1 2>&1
echo COLI_GUEST_START
plymouth quit || true
trap 'echo "Guest step failed at line $LINENO"' ERR
udevadm settle
lsblk -o NAME,SIZE,TYPE,SERIAL
test "$(systemd-detect-virt)" = qemu || test "$(systemd-detect-virt)" = kvm
test "$(lsblk -dnro SERIAL /dev/vda)" = COLI_TEST_ONLY
echo "Configuring network"
systemctl start systemd-resolved.service NetworkManager.service
nm-online -q -t 90
echo "Preparing keyring"
systemctl start pacman-init.service || test -s /etc/pacman.d/gnupg/pubring.gpg
cd /run
test -s /usr/local/lib/coli/installer.py
export PYTHONPATH=/usr/local/lib/coli
python3 -u - <<'PY'
import installer, subprocess, secrets
devices = installer.disks()
assert len(devices) == 1 and devices[0]["path"] == "/dev/vda" and devices[0]["serial"] == "COLI_TEST_ONLY", devices
req = dict(disk=devices[0], user="colitest", password=secrets.token_urlsafe(24),
           host="coli-test", wall="wallpaper-a.png", theme="Orbit", apps=[],
           accent="teal", zone="UTC", separate=True, confirm="/dev/vda", accepted=True)
try:
    installer.install(req)
except subprocess.CalledProcessError as e:
    if 'chpasswd' not in e.cmd:
        print(e.stderr[-1400:])
    raise
PY
mount -o ro /dev/vda2 /mnt
grep -q 'coli-orbit/theme.txt' /mnt/boot/grub/grub.cfg
test -s /mnt/boot/grub/themes/coli-orbit/icons/gnu-linux.png
test -s /mnt/boot/grub/themes/coli-orbit/menu.pf2
grep -q '^colitest:' /mnt/etc/passwd
grep -q '/home' /mnt/etc/fstab
grep -q 'wallpaper-a.png' /mnt/etc/dconf/db/coli.d/90-personal
test -s /mnt/boot/vmlinuz-linux
test -s /mnt/boot/initramfs-linux.img
test -s /mnt/usr/share/gnome-shell/extensions/midnight@coli.linux/extension.js
test -s /mnt/usr/share/coli/orbit.txt
test -x /mnt/usr/bin/fastfetch
test -s /mnt/etc/dconf/db/gdm
mount -o ro /dev/vda3 /mnt/home
for file in gtk-4.0/gtk.css fastfetch/config.jsonc; do
    cmp "/mnt/etc/skel/.config/$file" "/mnt/home/colitest/.config/$file"
done
umount /mnt/home
umount /mnt
echo COLI_GUEST_PASS
