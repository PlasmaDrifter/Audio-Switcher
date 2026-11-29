"""Background PipeWire/PulseAudio event monitor using pactl subscribe."""

from __future__ import annotations

import subprocess
import threading

from PyQt6 import QtCore

RELEVANT_EVENTS = ("sink", "source", "card", "server")


class AudioMonitor(QtCore.QObject):
    """Watches pactl subscribe events and emits debounced audio_changed signals."""

    audio_changed = QtCore.pyqtSignal()
    _raw_event = QtCore.pyqtSignal()

    def __init__(self, debounce_ms: int = 120, parent: QtCore.QObject | None = None) -> None:
        super().__init__(parent)
        self._stop_event = threading.Event()
        self._proc: subprocess.Popen[str] | None = None
        self._thread: threading.Thread | None = None
        self._debounce = QtCore.QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(debounce_ms)
        self._debounce.timeout.connect(self.audio_changed.emit)
        self._raw_event.connect(self._schedule_refresh)

    def start(self) -> None:
        """Start background pactl subscribe listener thread."""
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._listen_loop, name="pactl-monitor", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop the background monitor and terminate pactl subscribe."""
        self._stop_event.set()
        self._debounce.stop()
        proc = self._proc
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=1.5)
            except (subprocess.SubprocessError, OSError):
                try:
                    proc.kill()
                except OSError:
                    pass
        self._proc = None

    @QtCore.pyqtSlot()
    def _schedule_refresh(self) -> None:
        self._debounce.start()

    def _listen_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                proc = subprocess.Popen(
                    ["pactl", "subscribe"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    text=True,
                    bufsize=1,
                )
                self._proc = proc
            except OSError:
                if self._stop_event.wait(2.0):
                    return
                continue

            if proc.stdout is not None:
                while not self._stop_event.is_set():
                    line = proc.stdout.readline()
                    if not line:
                        break
                    lower = line.lower()
                    if any(token in lower for token in RELEVANT_EVENTS):
                        self._raw_event.emit()

            try:
                proc.wait(timeout=1.0)
            except (subprocess.SubprocessError, OSError):
                proc.kill()
            self._proc = None
            if not self._stop_event.is_set():
                self._stop_event.wait(1.5)
