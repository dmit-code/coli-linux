#!/usr/bin/env bash
# Capture a Live session on a diskless machine. Run inside a fresh CI runner.
set -euo pipefail
out="${RUNNER_TEMP:?}"
iso="$(realpath "$1")"
cd "$out"
mkdir -p captures
trap 'for file in *.ppm; do if test -s "$file"; then convert "$file" "captures/${file%.ppm}.png"; fi; done' EXIT
{
  sleep 190
  echo 'screendump welcome.ppm'
  echo 'sendkey esc'
  sleep 3
  echo 'sendkey alt-f4'
  sleep 4
  echo 'screendump desktop.ppm'
  echo 'sendkey alt-f2'
  sleep 2
  for k in n a u t i l u s ret; do echo "sendkey $k"; sleep 0.5; done
  sleep 9
  echo 'screendump files.ppm'
  echo 'sendkey alt-f4'
  sleep 3
  echo 'sendkey alt-f2'
  sleep 2
  for k in k g x ret; do echo "sendkey $k"; sleep 0.5; done
  sleep 9
  for k in f a s t f e t c h ret; do echo "sendkey $k"; sleep 0.25; done
  sleep 6
  echo 'screendump orbit.ppm'
  sleep 1
  echo quit
} | timeout 295 qemu-system-x86_64 -machine q35 -accel kvm -accel tcg -cpu max -smp 2 -m 4096 \
  -vga virtio -display none -monitor stdio -nic none -boot d -cdrom "$iso" \
  -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd \
  -drive if=pflash,format=raw,snapshot=on,file=/usr/share/OVMF/OVMF_VARS_4M.fd >/dev/null
