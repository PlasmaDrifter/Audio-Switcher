"""Single-instance local IPC server and client for CLI control."""

from __future__ import annotations

import os
from collections.abc import Callable

from PyQt6 import QtCore, QtNetwork


def default_socket_name() -> str:
    """Return a per-user local socket identifier."""
    uid = os.getuid() if hasattr(os, "getuid") else 0
    return f"headphone-switch-{uid}"


class IPCServer(QtCore.QObject):
    """Listens on a QLocalServer for CLI control commands from secondary invocations."""

    command_received = QtCore.pyqtSignal(str)

    def __init__(
        self,
        handler: Callable[[str], str],
        socket_name: str | None = None,
        parent: QtCore.QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._handler = handler
        self._socket_name = socket_name or default_socket_name()
        self._server = QtNetwork.QLocalServer(self)
        self._server.newConnection.connect(self._on_new_connection)

    def start(self) -> bool:
        """Start listening; removes stale socket if no live server responds."""
        if self._server.listen(self._socket_name):
            return True
        if send_ipc_command("ping", socket_name=self._socket_name, timeout_ms=250) is not None:
            return False
        QtNetwork.QLocalServer.removeServer(self._socket_name)
        return self._server.listen(self._socket_name)

    def stop(self) -> None:
        """Close the local socket server."""
        self._server.close()

    @QtCore.pyqtSlot()
    def _on_new_connection(self) -> None:
        while self._server.hasPendingConnections():
            socket = self._server.nextPendingConnection()
            if socket is None:
                continue
            socket.readyRead.connect(lambda sock=socket: self._handle_socket(sock))
            socket.disconnected.connect(socket.deleteLater)

    def _handle_socket(self, socket: QtNetwork.QLocalSocket) -> None:
        raw = socket.readAll().data().decode("utf-8", errors="replace").strip()
        if not raw:
            return
        self.command_received.emit(raw)
        reply = self._handler(raw)
        socket.write((reply + "\n").encode("utf-8"))
        socket.flush()
        socket.disconnectFromServer()


def send_ipc_command(
    command: str,
    socket_name: str | None = None,
    timeout_ms: int = 800,
) -> str | None:
    """Send a command to a running instance and return its reply, or None if unreachable."""
    target = socket_name or default_socket_name()
    socket = QtNetwork.QLocalSocket()
    socket.connectToServer(target)
    if not socket.waitForConnected(timeout_ms):
        return None
    socket.write((command.strip() + "\n").encode("utf-8"))
    if not socket.waitForBytesWritten(timeout_ms):
        socket.abort()
        return None
    if not socket.waitForReadyRead(timeout_ms):
        socket.abort()
        return None
    response = socket.readAll().data().decode("utf-8", errors="replace").strip()
    socket.disconnectFromServer()
    return response
