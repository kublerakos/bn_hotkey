import threading
import dbus
import dbus.mainloop.glib
import secrets
import time
import gi

import numpy as np

from PIL import Image

gi.require_version('Gst', '1.0')

from log import log
from gi.repository import GLib # pyright: ignore[reportAttributeAccessIssue]
from gi.repository import Gst # pyright: ignore[reportAttributeAccessIssue]


class ScreenCaster:
    SUCCESS = 0

    def __init__(self, ready: threading.Event):
        dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
        Gst.init(None)

        self.loop = GLib.MainLoop()
        self.bus = dbus.SessionBus()

        proxy = self.bus.get_object(
            "org.freedesktop.portal.Desktop",
            "/org/freedesktop/portal/desktop"
        )

        self.portal = dbus.Interface(
            proxy,
            "org.freedesktop.portal.ScreenCast"
        )

        self.session = None
        self.streams = None
        self.pipeline = None
        self.appsink = None
        self.last_frame = None

        self.ready = ready

    def _wait_for_request(self, request_path):
        request = self.bus.get_object(
            "org.freedesktop.portal.Desktop",
            request_path
        )

        iface = dbus.Interface(
            request,
            "org.freedesktop.portal.Request"
        )

        iface.connect_to_signal("Response", self._on_response)

        self.response = None
        self.loop.run()

        return self.response

    def _on_response(self, response, results):
        self.response = (response, results)
        self.loop.quit()

    def create(self):
        token = secrets.token_hex(4)

        request = self.portal.CreateSession({
            "session_handle_token": token,
            "handle_token": token,
        })

        response, results = self._wait_for_request(request) # pyright: ignore[reportGeneralTypeIssues]

        if response != self.SUCCESS:
            return False

        self.session = results["session_handle"]
        return True

    def run(self):
        if not self.create():
            raise RuntimeError("Creating a session failed")

        if not self.select_sources():
            raise RuntimeError("Selecting a source failed")

        if self.start() is None:
            raise RuntimeError("Start failed")

        self.loop.run()

    def select_sources(self):
        request = self.portal.SelectSources(
            self.session,
            {
                "types": dbus.UInt32(2),
                "multiple": dbus.Boolean(False),
            }
        )

        response, results = self._wait_for_request(request) # pyright: ignore[reportGeneralTypeIssues]
        return response == self.SUCCESS

    def start(self):
        request = self.portal.Start(
            self.session,
            "",
            {}
        )

        response, results = self._wait_for_request(request) # pyright: ignore[reportGeneralTypeIssues]

        if response != self.SUCCESS:
            return None

        self.streams = results["streams"]

        node_id = int(self.streams[0][0])

        self._start_pipewire(node_id)

        return self.streams
    
    def stop(self):
        if self.pipeline is not None:
            self.pipeline.set_state(Gst.State.NULL)
            self.pipeline = None

        if self.loop.is_running():
            self.loop.quit()

        if self.session is not None:
            try:
                self.portal.Close(self.session)
            except Exception:
                pass

            self.session = None

    def _start_pipewire(self, node_id):
        pipeline = Gst.parse_launch(
            f"""
            pipewiresrc path={node_id}
                !
            videoconvert
                !
            video/x-raw,format=RGBA
                !
            appsink name=sink
                    emit-signals=true
                    sync=false
                    max-buffers=1
                    drop=true
            """
        )

        sink = pipeline.get_by_name("sink")
        sink.connect("new-sample", self._on_new_sample)

        pipeline.set_state(Gst.State.PLAYING)

        self.pipeline = pipeline
        self.appsink = sink

    def _on_new_sample(self, sink):
        start = time.time()
        sample = sink.emit("pull-sample")

        if sample is None:
            return Gst.FlowReturn.ERROR

        buffer = sample.get_buffer()
        caps = sample.get_caps()

        ok, mapinfo = buffer.map(Gst.MapFlags.READ)
        if not ok:
            return Gst.FlowReturn.ERROR

        try:
            s = caps.get_structure(0)

            width = s.get_value("width")
            height = s.get_value("height")

            frame = np.frombuffer(
                mapinfo.data,
                dtype=np.uint8
            ).reshape(height, width, 4)

            self.last_frame = frame.copy()
            self.ready.set()

        finally:
            buffer.unmap(mapinfo)

        end = time.time()
        # log.debug(f"Frame time: {end - start}")
        return Gst.FlowReturn.OK

    def get_last_frame(self):
        return self.last_frame

sc = None
def init(ready: threading.Event):
    global sc
    sc = ScreenCaster(ready)

    log.info("Screencast started")
    sc.run()

def stop():
    global sc
    if sc is not None:
        sc.stop()
        sc = None
        log.info("Screencast stopped")

def get_last_frame():
    global sc
    if sc is None:
        log.warning("ScreenCaster is not initalised")
        return None
    
    imgbytes = sc.get_last_frame()
    if imgbytes is None:
        log.warning("Something went wrong during capture, no image created")
        return None

    return Image.fromarray(imgbytes).convert("RGB")