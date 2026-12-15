// ScreenVeil Blur: live blurred privacy curtain inside GNOME Shell.
//
// Exports org.screenveil.Veil on the session bus with Show/Hide/Toggle/
// GetVisible. The veil is a Clutter.Clone of global.window_group with a
// BlurEffect, plus a translucent tint, added on top of the stage. Because it
// clones the real window actors, the blur is live, not a snapshot.
//
// Controlled by the Python daemon in this repo (veilctl toggle).

import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const BUS_NAME = 'org.screenveil.Veil';
const OBJECT_PATH = '/org/screenveil/Veil';
const BLUR_RADIUS = 2;
const DEFAULT_DOWNSCALE = 8;
const TINT = 'rgba(8, 10, 14, 0.42)';

const IFACE_XML = `<node>
  <interface name="org.screenveil.Veil">
    <method name="Show"/>
    <method name="Hide"/>
    <method name="Toggle"/>
    <method name="GetVisible">
      <arg type="b" direction="out"/>
    </method>
    <method name="GetBlur">
      <arg type="i" direction="out"/>
    </method>
    <method name="SetBlur">
      <arg type="i" direction="in"/>
      <arg type="i" direction="out"/>
    </method>
  </interface>
</node>`;

export default class ScreenVeilBlur extends Extension {
    enable() {
        this._visible = false;
        this._clone = null;
        this._tint = null;
        this._blur = null;
        this._grab = null;
        this._shownAt = 0;
        this._downscale = this._loadBlur();

        this._exported = Gio.DBusExportedObject.wrapJSObject(IFACE_XML, this);
        this._exported.export(Gio.DBus.session, OBJECT_PATH);
        this._nameId = Gio.bus_own_name_on_connection(
            Gio.DBus.session,
            BUS_NAME,
            Gio.BusNameOwnerFlags.NONE,
            null,
            null,
        );
        console.log('screenveil: extension enabled');
    }

    disable() {
        this._hide();
        if (this._exported) {
            this._exported.unexport();
            this._exported = null;
        }
        if (this._nameId) {
            Gio.bus_unown_name(this._nameId);
            this._nameId = 0;
        }
    }

    Show() {
        this._show();
    }

    Hide() {
        this._hide();
    }

    Toggle() {
        if (this._visible)
            this._hide();
        else
            this._show();
    }

    GetVisible() {
        return this._visible;
    }

    GetBlur() {
        return this._downscale;
    }

    SetBlur(level) {
        const value = Math.max(1, Math.min(16, Math.round(level)));
        this._downscale = value;
        this._saveBlur(value);
        if (this._visible) {
            this._hide();
            this._show();
        }
        return value;
    }

    _blurPath() {
        return GLib.build_filenamev([GLib.get_user_config_dir(), 'screenveil', 'blur']);
    }

    _loadBlur() {
        try {
            const [ok, data] = GLib.file_get_contents(this._blurPath());
            if (ok) {
                const value = parseInt(new TextDecoder().decode(data), 10);
                if (value >= 1 && value <= 16)
                    return value;
            }
        } catch (e) {
            // fall through to default
        }
        return DEFAULT_DOWNSCALE;
    }

    _saveBlur(value) {
        try {
            const dir = GLib.build_filenamev([GLib.get_user_config_dir(), 'screenveil']);
            GLib.mkdir_with_parents(dir, 0o700);
            GLib.file_set_contents(this._blurPath(), `${value}\n`);
        } catch (e) {
            console.error(`screenveil: save blur failed: ${e}`);
        }
    }

    _show() {
        if (this._visible)
            return;
        const stage = global.stage;
        const width = stage.get_width();
        const height = stage.get_height();
        const cloneWidth = Math.ceil(width / this._downscale);
        const cloneHeight = Math.ceil(height / this._downscale);

        this._clone = new Clutter.Clone({
            source: global.window_group,
            x: 0,
            y: 0,
            width: cloneWidth,
            height: cloneHeight,
        });
        this._blur = new Clutter.BlurEffect();
        this._blur.radius = BLUR_RADIUS;
        this._clone.add_effect(this._blur);
        this._clone.set_scale(this._downscale, this._downscale);

        this._tint = new St.Widget({
            reactive: true,
            can_focus: true,
            style: `background-color: ${TINT};`,
        });
        this._tint.set_position(0, 0);
        this._tint.set_size(width, height);
        this._tint.connect('button-press-event', this._on_click.bind(this));
        this._tint.connect('key-press-event', this._on_key.bind(this));

        Main.uiGroup.add_child(this._clone);
        Main.uiGroup.add_child(this._tint);

        try {
            this._grab = Main.pushModal(this._tint);
        } catch (e) {
            this._grab = null;
            console.error(`screenveil: modal grab failed: ${e}`);
        }
        this._tint.grab_key_focus();

        this._visible = true;
        this._shownAt = Date.now();
        console.log('screenveil: veiled');
    }

    _on_click(_actor, _event) {
        this._hide();
        return Clutter.EVENT_STOP;
    }

    _on_key(_actor, event) {
        const symbol = event.get_key_symbol();
        const state = event.get_state();
        if (symbol === Clutter.KEY_Escape) {
            this._hide();
            return Clutter.EVENT_STOP;
        }
        if (symbol === Clutter.KEY_h
            && (state & Clutter.ModifierType.CONTROL_MASK)
            && (state & Clutter.ModifierType.MOD1_MASK)
            && Date.now() - this._shownAt > 300) {
            this._hide();
            return Clutter.EVENT_STOP;
        }
        return Clutter.EVENT_PROPAGATE;
    }

    _hide() {
        if (!this._visible)
            return;
        if (this._grab) {
            try {
                Main.popModal(this._grab);
            } catch (e) {
                console.error(`screenveil: popModal failed: ${e}`);
            }
            this._grab = null;
        }
        if (this._tint) {
            this._tint.destroy();
            this._tint = null;
        }
        if (this._clone) {
            this._clone.destroy();
            this._clone = null;
        }
        this._blur = null;
        this._visible = false;
        console.log('screenveil: unveiled');
    }
}
