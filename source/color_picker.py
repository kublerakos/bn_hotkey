import dbus
import dbus.mainloop.glib
import time
from log import log
from PIL import Image
from gi.repository import GLib # pyright: ignore[reportAttributeAccessIssue]

class ColorPicker():
    SUCCESS = 0
    CANCELLED = 1
    ERROR = 2

    def __init__(self):
        dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
        self.loop = GLib.MainLoop()
        self.bus = dbus.SessionBus()
        proxy = self.bus.get_object(
            "org.freedesktop.portal.Desktop",
            "/org/freedesktop/portal/desktop"
        )
        self.iface = dbus.Interface(proxy, "org.freedesktop.portal.Screenshot")

    def request_pixel_color(self):
        self.starttime = time.time()
        handle_path = self.iface.PickColor(
            "",
            {
                "handle_token": "bn_hotkey"
            }
        )

        # Create proxy for the returned request object
        request = self.bus.get_object(
            "org.freedesktop.portal.Desktop",
            handle_path
        )

        request_iface = dbus.Interface(
            request,
            "org.freedesktop.portal.Request"
        )

        # Connect ONLY to this request's signal
        request_iface.connect_to_signal("Response", self.on_response)

        self.loop.run()

        if self.last_result == None:
            return None
        else:
            dbus_rgb = dict(self.last_result)["color"]
            converted = tuple(round(float(dbus_double) * 255) for dbus_double in list(dbus_rgb))
            assert len(converted) == 3 and all([isinstance(i, int) for i in converted])
            return converted

    def on_response(self, response, results):
        if response == self.SUCCESS:
            self.last_result = results
        elif response == self.CANCELLED:
            self.last_result = None
        elif response == self.ERROR:
            self.last_result = None

        self.loop.quit()
        self.endtime = time.time()
        log.debug(f"Received color in {self.endtime - self.starttime}")

picker = ColorPicker()

if __name__ == "__main__":
    picker.request_pixel_color()