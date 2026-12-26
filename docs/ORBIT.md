# COLI Orbit для GRUB 2

В UEFI-меню нового Live ISO по умолчанию загружается Orbit. В графическом
мастере на шаге «Загрузка» можно выбрать Orbit, Midnight или Vector.
Этот выбор не меняет GNOME и Fastfetch. В режиме Legacy BIOS на носителе
используется Syslinux. Пункты меню установленной системы формирует GRUB.

## Смена темы на установленной COLI Linux

Инструкция рассчитана на COLI Linux с GRUB 2 и файлом /boot/grub/grub.cfg,
в том числе сборку №47. Изменения делай в установленной системе.
Старый Live ISO при этом не изменится. Переустановка загрузчика не требуется.

1. Распакуй ZIP. Открой терминал в каталоге, где лежат theme.txt,
   menu.pf2 и папка icons. Если в системе есть отдельный раздел /boot,
   проверь, что он смонтирован.
2. Скопируй тему в отдельную папку и сохрани резервную копию настроек.
   Если одна из команд завершилась ошибкой, остановись и проверь причину.

```bash
sudo mkdir -p /boot/grub/themes/coli-orbit-v2
sudo cp -R theme.txt menu.pf2 background.jpg select_c.png select_e.png select_w.png icons /boot/grub/themes/coli-orbit-v2/
sudo cp -an /etc/default/grub /etc/default/grub.before-orbit
sudoedit /etc/default/grub
```

3. Замени значение GRUB_THEME в открытом файле, оставив только одну активную
   строку с этим параметром. Остальные настройки сохрани.

```bash
GRUB_THEME="/boot/grub/themes/coli-orbit-v2/theme.txt"
```

4. Сгенерируй временную конфигурацию. Убедись, что в ней есть тема и
   пункты загрузки. Активируй её только при успешных проверках.

```bash
sudo grub-mkconfig -o /boot/grub/grub.cfg.orbit &&
sudo grub-script-check /boot/grub/grub.cfg.orbit &&
sudo grep -F 'coli-orbit-v2/theme.txt' /boot/grub/grub.cfg.orbit &&
sudo grep '^menuentry ' /boot/grub/grub.cfg.orbit &&
sudo mv /boot/grub/grub.cfg.orbit /boot/grub/grub.cfg
```

После перезагрузки стрелки меняют выделение, Enter запускает выбранный пункт.
Время автозагрузки берётся из GRUB_TIMEOUT. При нажатии клавиши отсчёт
останавливается. На установленной системе вместо Live будут её ядра и
доступные пункты прошивки.

## Возврат прежней темы

Верни прежнее значение GRUB_THEME из /etc/default/grub.before-orbit
через sudoedit и выполни `sudo grub-mkconfig -o /boot/grub/grub.cfg`.
