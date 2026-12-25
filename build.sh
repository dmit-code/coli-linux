#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
case "${1:-all}" in
  all|check) exec bash "$root/arch/build.sh" "${1:-all}" ;;
  deps)
    [[ -f /etc/arch-release ]] || { echo "Для сборки нужен Arch Linux" >&2; exit 1; }
    runner=()
    if (( EUID != 0 )); then runner=(sudo); fi
    exec "${runner[@]}" pacman -Syu --needed archiso git dconf python grub ttf-dejavu fontconfig
    ;;
  *) echo "Usage: bash build.sh [deps|check|all]" >&2; exit 2 ;;
esac
