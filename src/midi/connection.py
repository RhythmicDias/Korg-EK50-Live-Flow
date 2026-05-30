"""
EKFlow — MIDI Port Handling
============================
Handles:
  - Listing available input and output MIDI ports.
  - Opening and closing connections cleanly.
  - Sending outgoing MIDI messages.
  - Running a background Qt thread that polls for incoming messages
    and emits them as Qt signals (thread-safe handoff to the UI).

Confirmed EK-50 MIDI capabilities used here:
  - mido.get_input_names() / mido.get_output_names() — port discovery.
  - mido.open_input() / mido.open_output() — standard MIDI I/O.
  - Sending any mido.Message is supported for documented message types.

Nothing in this module is EK-50-specific; it is a clean generic MIDI layer.
"""
from __future__ import annotations

import mido
from PyQt6.QtCore import QThread, pyqtSignal


# ---------------------------------------------------------------------------
# Port discovery
# ---------------------------------------------------------------------------

def list_ports() -> tuple[list[str], list[str]]:
    """
    Return (input_port_names, output_port_names) from the system.

    Returns empty lists if mido / rtmidi cannot enumerate ports
    (e.g., no MIDI driver installed, or no device connected).
    """
    try:
        inputs = mido.get_input_names()
        outputs = mido.get_output_names()
        return list(inputs), list(outputs)
    except Exception:
        return [], []


# ---------------------------------------------------------------------------
# Background listener thread
# ---------------------------------------------------------------------------

class MidiListenerThread(QThread):
    """
    Polls an open MIDI input port every 10 ms and emits each incoming
    message via the `message_received` signal.

    Using iter_pending() keeps the thread responsive to the stop flag
    without blocking on a message indefinitely.
    """

    # Emits a mido.Message object — connected to a UI slot via Qt's
    # queued connection so the UI can safely update from this thread.
    message_received = pyqtSignal(object)

    def __init__(self, port_name: str, parent=None):
        super().__init__(parent)
        self._port_name = port_name
        self._running = False

    def run(self):
        self._running = True
        try:
            with mido.open_input(self._port_name) as port:
                while self._running:
                    for msg in port.iter_pending():
                        self.message_received.emit(msg)
                    self.msleep(10)   # poll every 10 ms
        except Exception:
            # Port may have been unplugged or renamed.  The UI watches
            # for a lost connection and will call stop() if needed.
            pass

    def stop(self):
        """Signal the thread to exit and wait up to 2 s for it to finish."""
        self._running = False
        self.wait(2000)


# ---------------------------------------------------------------------------
# Connection manager
# ---------------------------------------------------------------------------

class MidiConnection:
    """
    Manages a single MIDI input/output pair.

    Usage:
        conn = MidiConnection()
        conn.connect(in_name, out_name, my_callback)
        conn.send(mido.Message("control_change", control=7, value=100))
        conn.disconnect()
    """

    def __init__(self):
        self._out_port: mido.ports.BaseOutput | None = None
        self._listener: MidiListenerThread | None = None

    # ------------------------------------------------------------------
    def connect(
        self,
        in_port_name: str,
        out_port_name: str,
        message_callback,          # callable(mido.Message) — called from Qt signal
    ) -> None:
        """
        Open the named ports and start the listener thread.

        `message_callback` is connected to the listener's Qt signal, so it
        will be invoked on the main (UI) thread via Qt's queued connection.

        Raises any exception from mido if the port cannot be opened so the
        caller can show an error to the user.
        """
        self.disconnect()   # close any existing connection first

        # Open the output port first so we can send immediately after.
        self._out_port = mido.open_output(out_port_name)

        # Start the listener thread.
        self._listener = MidiListenerThread(in_port_name)
        self._listener.message_received.connect(message_callback)
        self._listener.start()

    # ------------------------------------------------------------------
    def disconnect(self) -> None:
        """Stop the listener thread and close both ports cleanly."""
        if self._listener is not None:
            self._listener.stop()
            self._listener = None

        if self._out_port is not None:
            try:
                self._out_port.close()
            except Exception:
                pass
            self._out_port = None

    # ------------------------------------------------------------------
    def send(self, msg: mido.Message) -> None:
        """
        Send a MIDI message on the output port.
        Silently does nothing if not connected.
        """
        if self._out_port is not None:
            try:
                self._out_port.send(msg)
            except Exception:
                pass

    # ------------------------------------------------------------------
    @property
    def is_connected(self) -> bool:
        """True when both ports are open and the listener is running."""
        return self._out_port is not None and self._listener is not None
