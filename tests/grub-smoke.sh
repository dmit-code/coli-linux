#!/usr/bin/env bash
# Boot a small throwaway GRUB CD per theme. The VM has no writable disk.
set -euo pipefail
out="${1:?screenshot directory}"
mkdir -p "$out"
tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT
base="$tmp/cd/boot/grub"
bash arch/scripts/stage-grub.sh "$base/themes" live
bash arch/scripts/stage-grub.sh "$tmp/installed" installed
cp -R "$tmp/installed/orbit" "$base/themes/orbit-installed"
for name in midnight orbit vector orbit-installed; do
  cat > "$base/grub.cfg" <<EOF
insmod all_video
insmod gfxterm
insmod gfxmenu
insmod jpeg
insmod png
loadfont unicode
loadfont /boot/grub/themes/$name/menu.pf2
set gfxmode=1280x720,auto
terminal_output gfxterm
set theme=/boot/grub/themes/$name/theme.txt
export theme
set timeout=14
menuentry 'COLI Linux Live' --class arch { halt; }
menuentry 'UEFI Firmware Settings' --class efi { halt; }
menuentry 'Restart' --class reboot { halt; }
menuentry 'Power off' --class shutdown { halt; }
EOF
  if [[ "$name" == orbit-installed ]]; then
    sed -i '/^menuentry/,$d' "$base/grub.cfg"
    cat >> "$base/grub.cfg" <<'MENU'
menuentry 'COLI Linux' --class gnu-linux { halt; }
menuentry 'Advanced options for COLI Linux' { halt; }
menuentry 'UEFI Firmware Settings' { halt; }
menuentry 'BootManagerMenuApp (EFI BootNext)' --class os { halt; }
menuentry 'EFI Firmware Setup (EFI BootNext)' --class efi { halt; }
MENU
  fi
  grub-script-check "$base/grub.cfg"
  grub-mkrescue -o "$tmp/boot.iso" "$tmp/cd"
  {
    sleep 9
    echo "screendump $tmp/menu.ppm"
    sleep 1
    echo "sendkey down"
    sleep 1
    echo "screendump $tmp/next.ppm"
    sleep 1
    echo quit
  } | timeout 30 qemu-system-x86_64 -accel tcg -m 256 -display none -monitor stdio -vga std -nic none -cdrom "$tmp/boot.iso" > /dev/null
  convert "$tmp/menu.ppm" "$out/$name.png"
  convert "$tmp/next.ppm" "$out/$name-next.png"
  # Check the menu area independently of the changing countdown.
  for frame in menu next; do
    convert "$tmp/$frame.ppm" -crop 1280x320+0+200 +repage "$tmp/$frame.png"
  done
  if cmp -s "$tmp/menu.png" "$tmp/next.png"; then
    echo "Selection did not move for $name" >&2
    exit 1
  fi
done
