import Gio from 'gi://Gio';
import Shell from 'gi://Shell';
import St from 'gi://St';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const launchers = [
    ['folder', 'org.gnome.Nautilus.desktop'],
    ['web', 'firefox.desktop', 'org.gnome.Epiphany.desktop'],
    ['edit', 'org.gnome.TextEditor.desktop'],
    ['terminal', 'org.gnome.Console.desktop', 'org.gnome.Ptyxis.desktop'],
    ['settings', 'org.gnome.Settings.desktop'],
    ['store', 'org.gnome.Software.desktop'],
];

export default class Midnight extends Extension {
    enable() {
        this._dock = new St.BoxLayout({style_class: 'coli-dock'});
        this._apps = Shell.AppSystem.get_default();
        this._signals = [];
        const watch = (obj, signal, callback) =>
            this._signals.push([obj, obj.connect(signal, callback)]);
        watch(this._apps, 'installed-changed', () => this._populate());
        watch(this._apps, 'app-state-changed', () => this._refresh());
        watch(Main.layoutManager, 'monitors-changed', () => this._place());
        // Shell can animate directly into Overview without emitting 'showing'.
        watch(Main.layoutManager, 'startup-complete', () => Main.overview.hide());
        watch(Main.layoutManager.overviewGroup, 'notify::visible', () => {
            this._dock.visible = !Main.layoutManager.overviewGroup.visible;
        });
        watch(Main.overview, 'showing', () => this._dock.hide());
        watch(Main.overview, 'hidden', () => this._dock.show());
        watch(this._dock, 'notify::width', () => this._place());
        watch(this._dock, 'notify::height', () => this._place());
        Main.layoutManager.addChrome(this._dock, {affectsStruts: true, trackFullscreen: true});
        this._populate();
        if (Main.overview.visible || Main.layoutManager.overviewGroup.visible)
            this._dock.hide();
    }

    _place() {
        const monitor = Main.layoutManager.primaryMonitor;
        if (monitor)
            this._dock.set_position(monitor.x + Math.round((monitor.width - this._dock.width) / 2),
                monitor.y + monitor.height - this._dock.height);
    }

    _populate() {
        this._dock.destroy_all_children();
        this._buttons = [];
        const add = (name, icon, click) => {
            const button = new St.Button({style_class: 'coli-launcher', can_focus: true,
                accessible_name: name, child: new St.Icon({gicon: icon, icon_size: 34})});
            button.connect('clicked', click);
            this._dock.add_child(button);
            return button;
        };
        add('Обзор', Gio.icon_new_for_string('coli-linux'), () => Main.overview.toggle());
        for (const [icon, ...ids] of launchers) {
            const app = ids.map(id => this._apps.lookup_app(id)).find(Boolean);
            if (!app)
                continue;
            const glyph = Gio.icon_new_for_string(this.path + '/' + icon + '.svg');
            this._buttons.push([app, add(app.get_name(), glyph, () => app.activate())]);
        }
        this._refresh();
        this._place();
    }

    _refresh() {
        for (const [app, button] of this._buttons) {
            if (app.state === Shell.AppState.RUNNING)
                button.add_style_class_name('coli-running');
            else
                button.remove_style_class_name('coli-running');
        }
    }

    disable() {
        for (const [object, id] of this._signals)
            object.disconnect(id);
        this._signals = [];
        Main.layoutManager.removeChrome(this._dock);
        this._dock.destroy();
        this._buttons = this._dock = this._apps = null;
    }
}
