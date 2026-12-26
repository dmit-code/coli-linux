#!/usr/bin/env bash
# Populate a temporary directory, never write to the source profile.
set -euo pipefail
src="$(cd "$(dirname "$0")/../overlay/grub/themes" && pwd)"
dest="${1:?destination directory required}"
target="${2:-installed}"
[[ "$target" == live || "$target" == installed ]] || exit 2
mkdir -p "$dest"
for name in midnight orbit vector; do
  dir="$dest/$name"
  mkdir -p "$dir"
  cp "$src/$name/"{theme.txt,background.jpg,select_c.png} "$dir/"
  family="DejaVu Sans"
  size=20
  if [[ "$name" == orbit ]]; then
    size=22
    if [[ "$target" == installed ]]; then
      # Generated kernel and firmware entries are longer than the Live labels.
      sed -i -e "s/^  left = 30%$/  left = 22%/" -e "s/^  width = 40%$/  width = 56%/" "$dir/theme.txt"
    fi
    cp "$src/orbit/"select_{e,w}.png "$dir/"
    mkdir -p "$dir/icons"
    cp "$src/orbit/icons/"*.png "$dir/icons/"
    for class in coli gnu-linux gnu os; do cp "$dir/icons/arch.png" "$dir/icons/$class.png"; done
    cp "$dir/icons/efi.png" "$dir/icons/fwsetup.png"
  fi
  if [[ "$name" == vector ]]; then family="DejaVu Sans Mono"; fi
  font="$(fc-match -f '%{file}' "$family")"
  [[ -f "$font" && "$font" == *DejaVu* ]] || { echo "Missing $family" >&2; exit 1; }
  grub-mkfont -s "$size" -r 0x20-0x7e,0xa0-0x24f,0x400-0x4ff,0x2190-0x2193 -o "$dir/menu.pf2" "$font"
done
