import dbus
import dbus.mainloop.glib
import time
from log import log
from PIL import Image
from gi.repository import GLib # pyright: ignore[reportAttributeAccessIssue]

class Screenshotter():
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

    def request_screenshot(self):
        self.starttime = time.time()
        handle_path = self.iface.Screenshot(
            "",
            {
                "interactive": False,
                "handle_token": "example_token"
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
            file_uri = self.last_result.get("uri")
            file = file_uri[6:] # Cuts file:// part so /home/... remains
            log.info(f"Screenshot saved to {file}")
            return Image.open(file).convert("RGB")

    def on_response(self, response, results):
        # response: uint32 (0=success, 1=cancel, 2=error)
        if response == self.SUCCESS:
            self.last_result = results
        elif response == self.CANCELLED:
            self.last_result = None
        elif response == self.ERROR:
            self.last_result = None

        self.loop.quit()
        self.endtime = time.time()
        log.debug(f"Screenshot received in {self.endtime - self.starttime}")

shotter = Screenshotter()