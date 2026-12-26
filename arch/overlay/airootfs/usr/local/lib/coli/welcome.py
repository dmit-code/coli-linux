#!/usr/bin/env python3
"""COLI Welcome and interactive installation assistant for the live session."""
import json
from pathlib import Path
import installer
import subprocess
import threading

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk
from coli_settings import ACCENTS, APPS, THEMES, ZONES, configure, wallpapers

GRUB_DIR = Path("/usr/share/coli/grub-preview")
BACKGROUNDS = Path("/usr/share/backgrounds/coli")
DEFAULTS = Path("/usr/share/coli/archinstall/defaults.json")
CSS = b"""
window.coli {background: #0c111d; color: #edf4ff;}
.rail {background: #101a2b; padding: 25px 20px;}
.brand {font-size: 19px; font-weight: 800; letter-spacing: 1px;}
.hero {font-size: 30px; font-weight: 800; letter-spacing: -0.5px;}
.muted {color: #acbbd4;}
.kicker {font-size: 11px; font-weight: 800; letter-spacing: 1.4px; color: #85baff;}
.step {padding: 8px; border-radius: 10px; color: #a9bad1;}
.active {background: #203657; color: #c9e2ff; font-weight: bold;}
.panel {background: #151f31; border-radius: 14px; padding: 16px;}
.warning {color: #ffc084;}
button {border-radius: 10px; padding: 9px 16px;}
button.primary {background: #8bc0ff; color: #081426; font-weight: bold;}
button.primary:disabled {background: #30425c; color: #9fb3d0;}
.swatch {border-radius: 12px; min-width: 24px; min-height: 24px;}
.blue {background: #3584e4;}
.purple {background: #9141ac;}
.teal {background: #2190a4;}
.orange {background: #ed5b00;}
.danger {background: #ffaf83; color: #1c0c06;}
progressbar trough {min-height: 12px; border-radius: 7px; background: #243856;}
progressbar progress {min-height: 12px; border-radius: 7px; background: #72baff;}
.footer {padding: 12px 24px; background: #101827;}
"""


def box(vertical=True, space=12):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,
                   spacing=space)


def label(text, style=""):
    widget = Gtk.Label(label=text, xalign=0, wrap=True)
    if style:
        widget.add_css_class(style)
    return widget


def button(text, fn):
    widget = Gtk.Button(label=text)
    widget.connect("clicked", lambda *_: fn())
    return widget


def row(parent, title, child):
    line = box(False)
    title = label(title)
    title.set_hexpand(True)
    line.append(title)
    line.append(child)
    parent.append(line)


class Assistant(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="COLI Installer", default_width=900, default_height=620)
        self.add_css_class("coli")
        self.connect("close-request", lambda *_: self.running)
        self.running = False
        self.devices = []
        self.page = 0
        self.names = wallpapers(BACKGROUNDS)
        self.root = box(False, 0)
        self.set_child(self.root)
        self.rail = box(space=7)
        self.rail.add_css_class("rail")
        self.root.append(self.rail)
        logo = Gtk.Image.new_from_icon_name("coli-linux")
        logo.set_pixel_size(56)
        logo.set_halign(Gtk.Align.START)
        self.rail.append(logo)
        self.rail.append(label("COLI Linux", "brand"))
        self.rail.append(label("LIVE  /  x86_64", "kicker"))
        self.steps = []
        for i, name in enumerate(["Знакомство", "Оформление", "Загрузка", "Система", "Диск", "Профиль", "Проверка", "Установка"]):
            item = label(f"0{i+1}    {name}", "step")
            self.steps.append(item)
            self.rail.append(item)
        boot = "UEFI" if Path("/sys/firmware/efi").exists() else "BIOS"
        info = label("GNOME   ·   " + boot, "muted")
        info.set_valign(Gtk.Align.END)
        info.set_vexpand(True)
        self.rail.append(info)
        self.body = box(space=0)
        self.body.set_hexpand(True)
        self.root.append(self.body)
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_vexpand(True)
        self.body.append(self.stack)
        self.pages = []
        for i, title in enumerate(["Добро пожаловать", "Твой рабочий стол", "Тема GRUB", "Параметры системы", "Диск и разделы", "Учётная запись", "Перед установкой", "Установка COLI Linux"]):
            scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
            page = box(space=15)
            for edge in ("top", "bottom", "start", "end"):
                getattr(page, "set_margin_" + edge)(26)
            page.append(label("COLI   /   НАСТРОЙКА", "kicker"))
            page.append(label(title, "hero"))
            scroll.set_child(page)
            self.stack.add_named(scroll, str(i))
            self.pages.append(page)
        self.populate()
        self.message = label("", "warning")
        self.message.set_margin_start(24)
        self.message.set_margin_end(24)
        self.message.set_max_width_chars(68)
        self.body.append(self.message)
        footer = box(False)
        footer.add_css_class("footer")
        self.body.append(footer)
        self.footer = footer
        self.back = button("Назад", self.previous)
        footer.append(self.back)
        spacer = box()
        spacer.set_hexpand(True)
        footer.append(spacer)
        self.next = button("Настроить", self.advance)
        self.next.add_css_class("primary")
        footer.append(self.next)
        self.show_page(0)

    def picture(self, page, height):
        image = Gtk.Picture()
        image.set_content_fit(Gtk.ContentFit.COVER)
        image.set_size_request(240, height)
        image.set_vexpand(True)
        page.append(image)
        return image

    def populate(self):
        intro, design, boot, system, disk, profile, review, progress = self.pages
        banner = self.picture(intro, 180)
        if self.names:
            banner.set_filename(str(BACKGROUNDS / self.names[0]))
        intro.append(label("Сейчас COLI работает с загрузочного носителя. Попробуй GNOME или настрой будущую систему. Для установки нужен пустой внутренний диск от 32 ГиБ и загрузка в режиме UEFI.", "muted"))
        row(intro, "Для установки нужен интернет", button("Настройки сети", self.network))
        self.preview = self.picture(design, 155)
        self.wp = Gtk.DropDown.new_from_strings([f"Фон {i+1}" for i in range(len(self.names))])
        self.wp.connect("notify::selected", self.refresh)
        row(design, "Обои рабочего стола", self.wp)
        self.accent = Gtk.DropDown.new_from_strings(list(ACCENTS))
        colors = box(False)
        self.swatch = box()
        self.swatch.set_valign(Gtk.Align.CENTER)
        colors.append(self.swatch)
        colors.append(self.accent)
        self.accent.connect("notify::selected", self.recolor)
        self.recolor()
        row(design, "Цвет выделения GNOME", colors)
        self.refresh()
        self.boot_image = self.picture(boot, 180)
        self.boot_image.set_content_fit(Gtk.ContentFit.CONTAIN)
        self.theme = Gtk.DropDown.new_from_strings(list(THEMES))
        self.theme.set_selected(THEMES.index("Orbit"))
        self.theme.connect("notify::selected", self.change_theme)
        row(boot, "Меню загрузки", self.theme)
        self.caption = label("", "muted")
        boot.append(self.caption)
        self.change_theme()
        self.host = Gtk.Entry(text="coli", max_length=63)
        row(system, "Имя компьютера", self.host)
        self.zones = ["UTC"] + ZONES
        self.zone = Gtk.DropDown.new_from_strings(self.zones)
        self.zone.set_enable_search(True)
        row(system, "Часовой пояс", self.zone)
        system.append(label("ПРОГРАММЫ", "kicker"))
        apps = box()
        apps.add_css_class("panel")
        self.checks = {}
        for name, pkg in APPS.items():
            check = Gtk.CheckButton(label=name, active=pkg == "firefox")
            apps.append(check)
            self.checks[pkg] = check
        system.append(apps)
        system.append(label("Базовый профиль включает GNOME, GDM, GRUB, PipeWire и NetworkManager.", "muted"))
        row(disk, "Накопитель", button("Обновить список", self.scan))
        self.drive = Gtk.DropDown()
        disk.append(self.drive)
        self.identity = label("", "muted")
        disk.append(self.identity)
        self.layout = Gtk.DropDown.new_from_strings(list(installer.LAYOUTS))
        self.drive.connect("notify::selected", self.describe_disk)
        self.layout.connect("notify::selected", self.describe_disk)
        row(disk, "Схема GPT", self.layout)
        self.scheme = label("", "panel")
        disk.append(self.scheme)
        disk.append(label("Показаны только диски без видимых разделов и файловых систем. USB-носители исключены. Будут созданы EFI и ext4. Для отдельного /home нужно от 48 ГиБ.", "muted"))
        self.login = Gtk.Entry(max_length=31, placeholder_text="например, dmit")
        self.password = Gtk.PasswordEntry(show_peek_icon=True)
        self.repeat = Gtk.PasswordEntry(show_peek_icon=True)
        row(profile, "Имя пользователя", self.login)
        row(profile, "Пароль", self.password)
        row(profile, "Повтори пароль", self.repeat)
        profile.append(label("Имя начинается со строчной латинской буквы. Пароль — от 8 до 128 символов. Эта учётная запись сможет выполнять административные команды через sudo.", "muted"))
        self.summary = label("", "panel")
        review.append(self.summary)
        self.warning = label("", "warning")
        review.append(self.warning)
        self.confirm = Gtk.Entry()
        self.accept = Gtk.CheckButton(label="Я проверил диск и разрешаю его разметку и форматирование")
        self.accept.connect("toggled", self.gate)
        self.confirm.connect("changed", self.gate)
        review.append(self.confirm)
        review.append(self.accept)
        self.status = label("", "brand")
        self.status.set_max_width_chars(42)
        self.bar = Gtk.ProgressBar()
        self.phase = label("", "muted")
        progress.append(self.status)
        progress.append(self.bar)
        progress.append(self.phase)
        self.advice = label("", "panel")
        progress.append(self.advice)
        self.exit_button = button("Закрыть", self.close)
        progress.append(self.exit_button)

    def scan(self):
        self.devices = []
        self.drive.set_model(Gtk.StringList.new([]))
        if not Path("/sys/firmware/efi/efivars").is_dir():
            self.scheme.set_text("Перезагрузи компьютер в режиме UEFI. В режиме BIOS доступна только Live-сессия или резервный Archinstall.")
            return
        try:
            self.devices = installer.disks()
        except (OSError, ValueError, subprocess.SubprocessError):
            self.scheme.set_text("Не удалось прочитать список дисков. Попробуй обновить его.")
            return
        self.drive.set_model(Gtk.StringList.new(["Выбери диск"] + [installer.describe(d) for d in self.devices]))
        self.drive.set_selected(0)
        self.describe_disk()

    def selected(self):
        index = self.drive.get_selected()
        if not 1 <= index <= len(self.devices):
            raise ValueError("Выбери пустой диск.")
        return self.devices[index - 1]

    def describe_disk(self, *_):
        self.identity.set_text("")
        try:
            d = self.selected()
            self.identity.set_text("Серийный номер: " + (d["serial"] or "не указан"))
            self.scheme.set_text(installer.layout(int(d["size"]), bool(self.layout.get_selected()))[1])
        except ValueError as exc:
            self.scheme.set_text(str(exc) if self.devices else "Нет подходящих дисков. В виртуальной машине подключи пустой диск от 32 ГиБ.")

    def gate(self, *_):
        if self.page == 6:
            self.next.set_sensitive(self.accept.get_active() and self.confirm.get_text() == self.selected()["path"])

    def change_theme(self, *_):
        i = self.theme.get_selected()
        self.boot_image.set_filename(str(GRUB_DIR / (THEMES[i].lower() + ".jpg")))
        style = ["Голубое выделение и объёмный вихрь.", "Меню по центру, иконки и голубое выделение.",
                 "Сетка, широкое меню и моноширинный шрифт."][i]
        self.caption.set_text(style + " Пример меню в QEMU. После установки пункты зависят от системы, таймер — 10 секунд.")

    def recolor(self, *_):
        self.swatch.set_css_classes(["swatch", list(ACCENTS.values())[self.accent.get_selected()]])

    def refresh(self, *_):
        if self.names:
            self.preview.set_filename(str(BACKGROUNDS / self.names[self.wp.get_selected()]))

    def network(self):
        try:
            subprocess.Popen(["gnome-control-center", "network"])
        except OSError as exc:
            self.message.set_text(str(exc))

    def settings(self):
        if not self.names:
            raise ValueError("Не найдены обои COLI.")
        return configure(json.loads(DEFAULTS.read_text(encoding="utf-8")),
                         self.host.get_text().strip(), self.zones[self.zone.get_selected()],
                         [pkg for pkg, w in self.checks.items() if w.get_active()],
                         list(ACCENTS.values())[self.accent.get_selected()],
                         self.names[self.wp.get_selected()], BACKGROUNDS, THEMES[self.theme.get_selected()])

    def show_page(self, index):
        self.page = index
        self.message.set_text("")
        self.stack.set_visible_child_name(str(index))
        for i, item in enumerate(self.steps):
            (item.add_css_class if i == index else item.remove_css_class)("active")
        self.footer.set_visible(index != 7)
        self.back.set_label("Попробовать COLI" if index == 0 else "Назад")
        self.next.set_label(["Настроить", "Далее", "Далее", "Выбрать диск", "Далее",
                             "Проверить", "Установить COLI Linux", ""][index])
        self.accept.set_active(False)
        self.confirm.set_text("")
        self.next.set_sensitive(index != 6)

    def previous(self):
        if self.running:
            return
        if self.page:
            self.show_page(self.page - 1)
        else:
            self.close()

    def advance(self):
        if self.running:
            return
        try:
            if self.page == 3:
                self.settings()
                self.scan()
            elif self.page == 4:
                installer.layout(int(self.selected()["size"]), bool(self.layout.get_selected()))
            elif self.page == 5:
                installer.account(self.login.get_text(), self.password.get_text())
                if self.password.get_text() != self.repeat.get_text():
                    raise ValueError("Пароли не совпадают.")
                d = self.selected()
                cfg = self.settings()
                apps = ", ".join(n for n, pkg in APPS.items() if pkg in cfg["packages"]) or "только базовые"
                self.summary.set_text(
                    f"{installer.describe(d)}   ·   {d['serial'] or 'без номера'}\n"
                    f"{self.scheme.get_text()}\n\n"
                    f"{self.login.get_text()}@{cfg['hostname']}   ·   {cfg['timezone']}\n"
                    f"GNOME   ·   Фон {self.wp.get_selected()+1}   ·   {list(ACCENTS)[self.accent.get_selected()]}\n"
                    f"GRUB   ·   {THEMES[self.theme.get_selected()]}   ·   {apps}")
                self.warning.set_text(f"Всё содержимое {d['path']} будет потеряно. Для подтверждения введи {d['path']} вручную.")
                self.confirm.set_placeholder_text(d["path"])
            elif self.page == 6:
                if not self.accept.get_active() or self.confirm.get_text() != self.selected()["path"]:
                    raise ValueError("Подтверди выбранный диск.")
                self.start()
                return
            self.show_page(self.page + 1)
        except (OSError, ValueError, KeyError) as exc:
            self.message.set_text(str(exc))

    def start(self):
        cfg = self.settings()
        request = dict(disk=self.selected(), confirm=self.confirm.get_text(), accepted=self.accept.get_active(),
                       user=self.login.get_text(), password=self.password.get_text(),
                       host=cfg["hostname"], zone=cfg["timezone"], apps=cfg["packages"],
                       accent=list(ACCENTS.values())[self.accent.get_selected()],
                       wall=self.names[self.wp.get_selected()], theme=THEMES[self.theme.get_selected()],
                       separate=bool(self.layout.get_selected()))
        self.running = True
        self.show_page(7)
        self.exit_button.set_visible(False)
        self.advice.set_text("Не выключай компьютер и не извлекай носитель. Полоса показывает завершение этапов, загрузка пакетов может занять время.")
        self.report(0, "Подготовка")
        self.password.set_text("")
        self.repeat.set_text("")
        self.inhibitor = self.get_application().inhibit(
            self, Gtk.ApplicationInhibitFlags.SUSPEND | Gtk.ApplicationInhibitFlags.LOGOUT, "Установка COLI Linux")
        threading.Thread(target=self.worker, args=(request,), daemon=True).start()

    def worker(self, request):
        result = -1
        message = "Не удалось запустить установщик. Проверь права и перезапусти Live-систему."
        try:
            with subprocess.Popen(["/usr/bin/sudo", "-n", "/usr/bin/python3", "-E", "-s",
                                   "/usr/local/lib/coli/installer.py"], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  text=True, encoding="utf-8") as child:
                child.stdin.write(json.dumps(request))
                child.stdin.close()
                request.clear()
                for line in child.stdout:
                    percent, message = json.loads(line)
                    if 0 <= percent < 100:
                        GLib.idle_add(self.report, percent, message)
                    result = percent
                if child.wait() != 0 and result != -1:
                    result, message = -1, "Процесс установки был прерван."
        except (OSError, ValueError):
            result, message = -1, "Связь с установщиком прервана."
        GLib.idle_add(self.finish, result == 100, message)

    def report(self, percent, text):
        self.status.set_text(text)
        self.bar.set_fraction(percent / 100)
        self.phase.set_text(f"{percent}%   ·   {self.selected()['path']}")
        return False

    def finish(self, success, text):
        self.running = False
        if self.inhibitor:
            self.get_application().uninhibit(self.inhibitor)
        if success:
            self.report(100, "COLI Linux готов к запуску")
        else:
            self.status.set_text("Установка остановлена")
        self.advice.set_text(text)
        self.exit_button.set_visible(True)
        return False


def activate(app):
    window = app.get_active_window()
    if not window:
        Gtk.Settings.get_default().set_property("gtk-application-prefer-dark-theme", True)
        css = Gtk.CssProvider()
        css.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        window = Assistant(app)
    window.present()


if __name__ == "__main__":
    app = Gtk.Application(application_id="org.colilinux.Welcome")
    app.connect("activate", activate)
    raise SystemExit(app.run())
