"""Exercise GTK and a harmless child process on a virtual display."""
from pathlib import Path
import os
import subprocess
import sys
import time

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
win.advance()
assert win.page == 4 and not win.next.get_sensitive()
win.accept.set_active(True)
assert win.next.get_sensitive()
snapshot("05-review.png")
win.previous()
assert win.page == 3
win.terminal(["/bin/sh", "-c", "echo COLI; exit 7"])
deadline = time.monotonic() + 10
context = ui.GLib.MainContext.default()
while win.running and time.monotonic() < deadline:
    context.iteration(False)
    time.sleep(0.01)
assert "кодом 7" in win.status.get_text(), win.status.get_text()
win.restore()
assert not win.running and win.body.get_visible()
win.close()
print("Welcome, review gate and VTE child status OK")
