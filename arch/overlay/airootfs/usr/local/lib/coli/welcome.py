#!/usr/bin/env python3
"""COLI Welcome and interactive installation assistant for the live session."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Vte", "3.91")
from gi.repository import Gdk, GLib, Gtk, Vte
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
.step {padding: 12px; border-radius: 10px; color: #a9bad1;}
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
        super().__init__(application=app, title="COLI Linux", default_width=900, default_height=620)
        self.add_css_class("coli")
        self.connect("close-request", lambda *_: self.running)
        self.running = False
        self.temp = None
        self.page = 0
        self.names = wallpapers(BACKGROUNDS)
        self.root = box(False, 0)
        self.set_child(self.root)
        self.rail = box()
        self.rail.add_css_class("rail")
        self.root.append(self.rail)
        logo = Gtk.Image.new_from_icon_name("coli-linux")
        logo.set_pixel_size(56)
        logo.set_halign(Gtk.Align.START)
        self.rail.append(logo)
        self.rail.append(label("COLI Linux", "brand"))
        self.rail.append(label("LIVE  /  x86_64", "kicker"))
        self.steps = []
        for i, name in enumerate(["Знакомство", "Оформление", "Загрузка", "Система", "Проверка"]):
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
        for i, title in enumerate(["Добро пожаловать", "Твой рабочий стол", "Тема GRUB", "Параметры системы", "Перед установкой"]):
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
        self.body.append(self.message)
        footer = box(False)
        footer.add_css_class("footer")
        self.body.append(footer)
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
        intro, design, boot, system, review = self.pages
        banner = self.picture(intro, 180)
        if self.names:
            banner.set_filename(str(BACKGROUNDS / self.names[0]))
        intro.append(label("Сейчас COLI работает с загрузочного носителя. Попробуй GNOME или настрой будущую систему. Диск можно будет выбрать только в Archinstall.", "muted"))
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
        self.summary = label("", "panel")
        review.append(self.summary)
        review.append(label("Дальше откроется текстовый Archinstall. Выбери диск, разметку и учётную запись в нём. Для перехода используй стрелки и Enter."))
        review.append(label("Форматирование удалит данные на выбранных разделах. Проверь модель и размер диска до подтверждения.", "warning"))
        self.accept = Gtk.CheckButton(label="Я проверю диск и разметку в Archinstall")
        self.accept.connect("toggled", lambda w: self.next.set_sensitive(w.get_active()))
        review.append(self.accept)

    def change_theme(self, *_):
        i = self.theme.get_selected()
        self.boot_image.set_filename(str(GRUB_DIR / (THEMES[i].lower() + ".jpg")))
        style = ["Голубое выделение и объёмный вихрь.", "Синее выделение и компактный заголовок.",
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
        self.back.set_label("Попробовать COLI" if index == 0 else "Назад")
        self.next.set_label(["Настроить", "Далее", "Далее", "Проверить", "Открыть Archinstall"][index])
        self.accept.set_active(False)
        self.next.set_sensitive(index != 4)

    def previous(self):
        if self.page:
            self.show_page(self.page - 1)
        else:
            self.close()

    def advance(self):
        try:
            if self.page < 3:
                self.show_page(self.page + 1)
                return
            cfg = self.settings()
            if self.page == 3:
                apps = ", ".join(n for n, p in APPS.items() if p in cfg["packages"]) or "без дополнительных программ"
                self.summary.set_text(f"{cfg['hostname']}   ·   {cfg['timezone']}\n\n"
                                      f"Фон {self.wp.get_selected()+1}   ·   {list(ACCENTS)[self.accent.get_selected()]}\n\nGRUB   ·   {THEMES[self.theme.get_selected()]}\n\n{apps}")
                self.show_page(4)
            elif self.accept.get_active() and not self.running:
                if not shutil.which("archinstall") or not shutil.which("sudo"):
                    raise ValueError("Не найдены archinstall или sudo.")
                self.temp = tempfile.TemporaryDirectory(prefix="coli-")
                path = Path(self.temp.name) / "settings.json"
                path.write_text(json.dumps(cfg), encoding="utf-8")
                self.terminal(["/usr/bin/sudo", "/usr/bin/archinstall", "--config", str(path)])
        except (OSError, ValueError, KeyError) as exc:
            self.message.set_text(str(exc))

    def terminal(self, argv):
        self.running = True
        self.rail.set_visible(False)
        self.body.set_visible(False)
        self.console = box(space=5)
        self.console.set_hexpand(True)
        self.root.append(self.console)
        self.status = label("  Archinstall   /   Проверь выбранный диск перед форматированием.", "kicker")
        self.console.append(self.status)
        self.term = Vte.Terminal()
        self.term.set_vexpand(True)
        self.term.set_font_scale(0.9)
        self.term.set_scrollback_lines(0)
        self.console.append(self.term)
        self.done = button("Вернуться к настройкам", self.restore)
        self.done.set_visible(False)
        self.console.append(self.done)
        self.term.connect("child-exited", self.exited)
        self.maximize()
        self.term.grab_focus()
        try:
            self.term.spawn_async(Vte.PtyFlags.DEFAULT, None, argv, None, GLib.SpawnFlags.DEFAULT,
                                  None, None, -1, None, self.spawned, None)
        except Exception as exc:
            self.finish(str(exc))

    def spawned(self, terminal, pid, error, *_):
        if error:
            self.finish(str(error))

    def exited(self, terminal, status):
        code = os.waitstatus_to_exitcode(status)
        self.finish(f"Процесс завершён с кодом {code}. Проверь вывод выше перед перезагрузкой.")

    def finish(self, text):
        self.running = False
        self.status.set_text(text)
        if self.temp:
            self.temp.cleanup()
            self.temp = None
        self.done.set_visible(True)

    def restore(self):
        self.root.remove(self.console)
        self.term = self.console = None
        self.rail.set_visible(True)
        self.body.set_visible(True)
        self.unmaximize()
        self.show_page(3)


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
