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
import St from 'gi://St';

import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const BUS_NAME = 'org.screenveil.Veil';
const OBJECT_PATH = '/org/screenveil/Veil';
const BLUR_RADIUS = 70;
const TINT = 'rgba(8, 10, 14, 0.42)';

const IFACE_XML = `<node>
  <interface name="org.screenveil.Veil">
    <method name="Show"/>
    <method name="Hide"/>
    <method name="Toggle"/>
    <method name="GetVisible">
      <arg type="b" direction="out"/>
    </method>
  </interface>
</node>`;

export default class ScreenVeilBlur extends Extension {
    enable() {
        this._visible = false;
        this._clone = null;
        this._tint = null;
        this._blur = null;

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

    _show() {
        if (this._visible)
            return;
        const stage = global.stage;
        const width = stage.get_width();
        const height = stage.get_height();

        this._clone = new Clutter.Clone({
            source: global.window_group,
            x: 0,
            y: 0,
            width,
            height,
        });
        this._blur = new Clutter.BlurEffect();
        this._blur.radius = BLUR_RADIUS;
        this._clone.add_effect(this._blur);

        this._tint = new St.Widget({
            reactive: true,
            style: `background-color: ${TINT};`,
        });
        this._tint.set_position(0, 0);
        this._tint.set_size(width, height);

        stage.add_child(this._clone);
        stage.add_child(this._tint);
        this._visible = true;
        console.log('screenveil: veiled');
    }

    _hide() {
        if (!this._visible)
            return;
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
