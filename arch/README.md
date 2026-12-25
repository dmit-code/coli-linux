# COLI Linux на Arch (archiso)

Сборка образа: `bash arch/build.sh` на Arch Linux (виртуалка или установленная система). Скрипт запускай обычным пользователем, не через `sudo`.

Перед первой сборкой:

```bash
sudo pacman -Syu
sudo pacman -S --needed archiso git dconf python grub ttf-dejavu fontconfig
```

`arch/build.sh` копирует профиль `releng`, добавляет пакеты и настройки COLI, затем запускает `mkarchiso`. Готовый образ: `build/arch-out/coli-linux-*.iso`.

[Проверка сборки, GitHub Actions и тестирование в виртуальной машине](../docs/INSTALL.md)

## Установщик

В Live-сессии автоматически открывается COLI Welcome. Графический мастер GTK 4 позволяет выбрать фон и цвет GNOME, часовой пояс, имя компьютера и приложения. Временный JSON хранится в отдельной папке до выхода из Archinstall. Разметка и пароли вводятся в текстовом интерфейсе Archinstall внутри VTE. Резервный запуск в терминале с исходными настройками — `bash /usr/local/lib/coli/coli-installer.sh`.

Конфигурация остаётся управляемой мастером (`silent: false`): заранее выбраны профиль GNOME, GDM, GRUB, PipeWire и Firefox, но диск, разметка, пользователь и пароли не задаются автоматически. Перед подтверждением разметки нужно проверить выбранный диск.

При сборке `scripts/make_archinstall_defaults.py` создаёт конфиг Archinstall и вкладывает доступные фирменные ресурсы в его post-install команды. При стандартном выборе GNOME/GRUB они применяют обои COLI, логотипы из `hicolor`, настройки GNOME, тему GRUB и пересобирают `grub.cfg`.

## Загрузка и оформление

- `overlay/grub/grub.cfg` — UEFI-меню ISO с темой Midnight. При отсутствии темы используется резервный фон.
- Для старых BIOS оставлен Syslinux; GRUB используется для UEFI-загрузки ISO.
- Мастер передаёт выбранную тему в сценарий установки. Файлы берутся из `/usr/share/coli/grub/` и копируются в `/boot/grub/themes/coli-<имя>/`.
- Обои берутся из `rootfs/usr/share/backgrounds/coli/*.png`.
- Для оформления GNOME используются настройки `overlay/dconf/coli.d/00-coli`; текущая системная GTK/icon theme — Adwaita, поверх неё устанавливаются имеющиеся значки приложений COLI.
- `scripts/stage-grub.sh` подготавливает три темы из `overlay/grub/themes/` и генерирует шрифты PF2. Проверка `tests/grub-smoke.sh` загружает каждую тему на отдельном тестовом CD в QEMU и сравнивает меню до и после нажатия стрелки.

## Основные файлы

- `overlay/packages.add` — пакеты live-системы, включая `archinstall` и GRUB.
- `overlay/airootfs/` — файлы и настройки live-системы, включая русскоязычный запускатель.
- `scripts/make_archinstall_defaults.py` — генерация интерактивных настроек Archinstall и упаковка имеющегося оформления для целевой системы.
- `overlay/dconf/coli.d/00-coli` — настройки GNOME по умолчанию.
