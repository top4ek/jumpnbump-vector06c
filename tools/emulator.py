"""System v6emul IPC v2. Key codes follow v6core's core/keyboard.h."""
import socket
import struct
import subprocess
import time

import msgpack


LEFT, UP, RIGHT = 0x25, 0x26, 0x27
TAB, ENTER, ESCAPE, LBRACKET = 9, 13, 27, 0xDB


class Emulator:
    def __init__(self, rom):
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
        self.process = subprocess.Popen(
            ["v6emul", "--serve", "-tcp-port", str(port), "-rom", str(rom),
             "-load-addr", "256", "-speed", "100%", "-frame-mode", "borderless"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            deadline = time.monotonic() + 5
            while True:
                try:
                    self.connection = socket.create_connection(("127.0.0.1", port), timeout=.2)
                    break
                except OSError:
                    if self.process.poll() is not None or time.monotonic() >= deadline:
                        raise RuntimeError("v6emul IPC did not start")
                    time.sleep(.02)
            self.connection.settimeout(15)
            info = self.request(-5)
            if info.get("protocolVersion") != 2:
                raise RuntimeError(f"Expected v6emul IPC v2, got {info.get('protocolVersion')}")
            missing = {-5, -3, 2, 4, 16, 47, 50}.difference(info.get("commands", []))
            if missing:
                raise RuntimeError(f"v6emul lacks IPC commands: {sorted(missing)}")
            self.request(2)
        except BaseException:
            self.close()
            raise

    def receive(self, size):
        data = bytearray()
        while len(data) < size:
            part = self.connection.recv(size - len(data))
            if not part:
                raise EOFError("v6emul disconnected")
            data.extend(part)
        return bytes(data)

    def request(self, command, data=None):
        payload = msgpack.packb({"cmd": command, "data": data or {}}, use_bin_type=True)
        self.connection.sendall(struct.pack("<I", len(payload)) + payload)
        size, = struct.unpack("<I", self.receive(4))
        if size > 8 * 1024 * 1024:
            raise ValueError("Unexpected IPC response size")
        response = msgpack.unpackb(self.receive(size), raw=False)
        if not response.get("ok"):
            raise RuntimeError(response)
        return response["data"]

    def frames(self, count):
        result = self.request(50, {"haltExit": False, "maxFrames": count, "maxCycles": 0})
        self.request(2)
        return result

    def start_match(self):
        """Start the default match through the public keyboard/menu boundary."""
        self.frames(120)
        self.request(47, {"scancode": ENTER, "action": 1})
        self.frames(8)
        self.request(47, {"scancode": ENTER, "action": 0})
        self.frames(100)

    def frame(self):
        frame = self.request(-3)
        size = frame["width"] * frame["height"] * 4
        if len(frame["pixels"]) != size:
            raise ValueError("Incomplete frame")
        return frame

    def close(self):
        if hasattr(self, "connection"):
            try:
                self.connection.settimeout(1)
                self.request(4)
            except (OSError, EOFError, RuntimeError, ValueError):
                self.process.terminate()
            finally:
                self.connection.close()
        else:
            self.process.terminate()
        try:
            self.process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
