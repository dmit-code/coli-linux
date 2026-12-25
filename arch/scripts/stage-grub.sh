#!/usr/bin/env bash
# Populate a temporary directory, never write to the source profile.
set -euo pipefail
src="$(cd "$(dirname "$0")/../overlay/grub/themes" && pwd)"
dest="${1:?destination directory required}"
mkdir -p "$dest"
for name in midnight orbit vector; do
  dir="$dest/$name"
  mkdir -p "$dir"
  cp "$src/$name/"{theme.txt,background.jpg,select_c.png} "$dir/"
  family="DejaVu Sans"
  if [[ "$name" == vector ]]; then family="DejaVu Sans Mono"; fi
  font="$(fc-match -f '%{file}' "$family")"
  [[ -f "$font" && "$font" == *DejaVu* ]] || { echo "Missing $family" >&2; exit 1; }
  grub-mkfont -s 20 -r 0x20-0x7e,0xa0-0x24f,0x400-0x4ff -o "$dir/menu.pf2" "$font"
done
