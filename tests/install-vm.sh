#!/usr/bin/env bash
# Fresh, disposable guest. Only the test QCOW2 is writable.
set -euo pipefail
iso="$(realpath "${1:?pass an x86_64 COLI ISO}")"
here="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
xorriso -osirrox on -indev "$iso" \
  -extract /arch/boot/x86_64/vmlinuz-linux kernel \
  -extract /arch/boot/x86_64/initramfs-linux.img initrd \
  -extract /boot/grub/grub.cfg grub.cfg
uuid="$(grep -oE 'archisosearchuuid=[^ ]+' grub.cfg | head -1)"
test -n "$uuid"
qemu-img create -f qcow2 disk.qcow2 54G
cp /usr/share/OVMF/OVMF_VARS_4M.fd vars.fd
cpu=max
if [[ -w /dev/kvm ]]; then cpu=host; fi
vm=(qemu-system-x86_64 -machine q35 -accel kvm -accel tcg -cpu "$cpu" -smp 2 -m 4096 -display none
  -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd
  -drive if=pflash,format=raw,file=vars.fd
  -drive file=disk.qcow2,format=qcow2,if=none,id=os
  -device virtio-blk-pci,drive=os,serial=COLI_TEST_ONLY)
timeout 1800 "${vm[@]}" -nic user,model=virtio-net-pci -no-reboot -serial file:guest.log -serial file:installer.log -monitor unix:monitor.sock,server,nowait \
  -cdrom "$iso" -kernel kernel -initrd initrd \
  -fw_cfg name=opt/worker,file="$here/arch/overlay/airootfs/usr/local/lib/coli/installer.py" \
  -fw_cfg name=opt/test,file="$here/tests/guest-install.sh" \
  -append "archisobasedir=arch $uuid console=ttyS0 systemd.unit=kernel-command-line.target modules_load=qemu_fw_cfg systemd.run=\"/usr/bin/bash /sys/firmware/qemu_fw_cfg/by_name/opt/test/raw\" systemd.run_success_action=poweroff systemd.run_failure_action=poweroff" &
pid=$!
for i in {1..24}; do
  if grep -qs COLI_GUEST_START installer.log || ! kill -0 "$pid" 2>/dev/null; then break; fi
  sleep 5
done
if ! grep -qs COLI_GUEST_START installer.log; then
  echo "Guest did not reach test service"
  grep -iE "command.line|failed|qemu_fw_cfg" guest.log | tail -25 || true
  tail -30 guest.log
  if [[ -S monitor.sock ]]; then
    python3 - <<'PY'
import socket,time
s=socket.socket(socket.AF_UNIX)
s.connect("monitor.sock")
s.sendall(b"screendump boot.ppm\n")
time.sleep(2)
s.sendall(b"quit\n")
PY
    convert boot.ppm "$RUNNER_TEMP/boot.png"
  fi
  exit 1
fi
wait "$pid" || tail -10 guest.log
cat installer.log
grep -q COLI_GUEST_PASS installer.log
{
  sleep 7
  echo "screendump $tmp/installed.ppm"
  sleep 65
  echo "screendump $tmp/login.ppm"
  sleep 1
  echo quit
} | timeout 95 "${vm[@]}" -nic none -monitor stdio >/dev/null
convert installed.ppm "$RUNNER_TEMP/installed.png"
convert login.ppm "$RUNNER_TEMP/login.png"
