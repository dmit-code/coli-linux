"""Exercise the graphical workflow on a virtual display, with a stub worker."""
from pathlib import Path
import os
import subprocess
import sys
import time
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "arch/overlay/airootfs/usr/local/lib/coli"))
import welcome as ui

ui.BACKGROUNDS = root / "rootfs/usr/share/backgrounds/coli"
ui.GRUB_DIR = root / "arch/overlay/airootfs/usr/share/coli/grub-preview"
ui.DEFAULTS = Path(sys.argv[1])
app = ui.Gtk.Application(application_id="org.colilinux.Smoke")
app.register(None)
theme = ui.Gtk.IconTheme.get_for_display(ui.Gdk.Display.get_default())
theme.add_search_path(str(root / "arch/overlay/airootfs/usr/share/icons"))
assert theme.has_icon("coli-linux")
ui.activate(app)
win = app.get_active_window()
assert win and win.names
assert ui.THEMES[win.theme.get_selected()] == "Orbit"
def snapshot(name):
    if not os.environ.get("COLI_PREVIEWS"):
        return
    target = Path(os.environ["COLI_PREVIEWS"])
    target.mkdir(parents=True, exist_ok=True)
    context = ui.GLib.MainContext.default()
    deadline = time.monotonic() + 0.7
    while time.monotonic() < deadline:
        context.iteration(False)
        time.sleep(0.005)
    subprocess.run(["import", "-window", "root", "-trim", "+repage", str(target / name)], check=True)


snapshot("01-welcome.png")
win.advance()
win.wp.set_selected(len(win.names) - 1)
win.accent.set_selected(1)
snapshot("02-style.png")
win.advance()
for i, name in enumerate(ui.THEMES):
    assert (ui.GRUB_DIR / (name.lower() + ".jpg")).is_file()
    win.theme.set_selected(i)
    assert f"  coli_theme={name.lower()}\n" in win.settings()["custom_commands"][0]
    snapshot(f"03-{name}.png")
win.advance()
snapshot("04-system.png")
win.host.set_text("bad name")
win.advance()
assert win.page == 3 and win.message.get_text()
win.host.set_text("coli-ci")
def scan():
    win.devices = [dict(path="/dev/vda", size=64 * (1024**3), model="QEMU Virtual Disk", serial="COLI-TEST")]
    win.drive.set_model(ui.Gtk.StringList.new(["Выбери диск", ui.installer.describe(win.devices[0])]))
    win.drive.set_selected(0)

win.scan = scan
win.advance()
win.advance()
assert win.page == 4 and win.message.get_text()
win.drive.set_selected(1)
win.layout.set_selected(1)
win.message.set_text("")
snapshot("05-disk.png")
win.advance()
win.login.set_text("dmit")
win.password.set_text("mock-only-example")
win.advance()
assert win.page == 5 and win.message.get_text()
win.repeat.set_text("mock-only-example")
win.message.set_text("")
snapshot("06-account.png")
win.advance()
assert win.page == 6 and not win.next.get_sensitive()
win.accept.set_active(True)
win.confirm.set_text("/dev/vdb")
assert not win.next.get_sensitive()
win.confirm.set_text("/dev/vda")
assert win.next.get_sensitive()
win.previous()
win.advance()
assert not win.next.get_sensitive() and not win.confirm.get_text()
win.accept.set_active(True)
win.confirm.set_text("/dev/vda")
snapshot("07-review.png")
with patch.object(ui.threading, "Thread") as thread:
    win.advance()
    thread.return_value.start.assert_called_once()
    request = thread.call_args.kwargs["args"][0]
    assert request["confirm"] == "/dev/vda" and request["theme"] == "Vector"
    assert win.page == 7 and win.running and not win.password.get_text()
    win.report(70, "Настройка системы и сети")
    snapshot("08-progress.png")
    win.finish(True, "Тест интерфейса завершён.")
    assert not win.running and win.bar.get_fraction() == 1
win.close()
print("Graphical installer, confirmation gate and mock progress OK")
