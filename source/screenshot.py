#!/usr/bin/env python3
"""Screenshot the active KWin window (cursor excluded) via D-Bus.

Deps: dbus-python + Pillow.  Run it inside your KDE session.
Usage: ./shoot_active.py [out.png]
"""
import os
import select
import sys

import dbus
from PIL import Image

SERVICE = "org.kde.KWin.ScreenShot2"
PATH = "/org/kde/KWin/ScreenShot2"

# QImage::Format -> Pillow (mode, rawmode). KWin hands out raw memory, which
# is BGRA on little-endian for the 32-bit formats.
QIMAGE_FORMATS = {
    4: ("RGBA", "BGRA"),   # Format_RGB32
    5: ("RGBA", "BGRA"),   # Format_ARGB32
    6: ("RGBA", "BGRA"),   # Format_ARGB32_Premultiplied
    13: ("RGB", "RGB"),    # Format_RGB888
    17: ("RGBA", "RGBA"),  # Format_RGBA8888
    18: ("RGBA", "RGBX"),  # Format_RGBX8888
    19: ("RGB", "BGR"),    # Format_BGR888
}

def grab_active_window(options=None):
    iface = dbus.Interface(dbus.SessionBus().get_object(SERVICE, PATH), SERVICE)

    read_fd, write_fd = os.pipe()
    try:
        # KWin writes the pixels into the fd we hand it; we read the other end.
        reply = iface.CaptureActiveWindow(
            dbus.Dictionary(options or {"include-cursor": False}, signature="sv"),
            dbus.types.UnixFd(os.dup(write_fd)),
        )
    finally:
        os.close(write_fd)

    try:
        if reply.get("type") != "raw":
            raise RuntimeError(f"unexpected screenshot type: {reply.get('type')}")

        width, height = int(reply["width"]), int(reply["height"])
        stride = int(reply["stride"])
        wanted = stride * height

        data = bytearray()
        while len(data) < wanted:
            if not select.select([read_fd], [], [], 10)[0]:
                raise TimeoutError("timed out waiting for the pixels")
            chunk = os.read(read_fd, wanted - len(data))
            if not chunk:
                break
            data += chunk
    finally:
        os.close(read_fd)

    mode, rawmode = QIMAGE_FORMATS[int(reply["format"])]
    return Image.frombuffer(
        mode, (width, height), bytes(data), "raw", rawmode, stride, 1
    ).convert("RGB")

if __name__ == "__main__":
    try:
        image = grab_active_window()
    except dbus.exceptions.DBusException as e:
        sys.exit(f"{e.get_dbus_name()}: {e.get_dbus_message()}")

    out = sys.argv[1] if len(sys.argv) > 1 else "active_window.png"
    image.save(out)
    print(f"{image.width}x{image.height} -> {out}")