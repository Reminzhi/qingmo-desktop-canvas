"""Single-instance guard using a local socket."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket


class SingleInstance(QObject):
    showRequested = Signal()

    def __init__(self, key: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._key = key
        self._server: QLocalServer | None = None

    def acquire(self) -> bool:
        probe = QLocalSocket(self)
        probe.connectToServer(self._key)
        if probe.waitForConnected(180):
            probe.write(b"show")
            probe.flush()
            probe.waitForBytesWritten(180)
            probe.disconnectFromServer()
            return False

        QLocalServer.removeServer(self._key)
        server = QLocalServer(self)
        server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        if not server.listen(self._key):
            return True
        self._server = server
        server.newConnection.connect(self._accept_connection)
        return True

    def _accept_connection(self) -> None:
        if self._server is None:
            return
        socket = self._server.nextPendingConnection()
        if socket is None:
            return
        socket.readyRead.connect(lambda current=socket: self._read_request(current))
        if socket.bytesAvailable():
            self._read_request(socket)

    def _read_request(self, socket: QLocalSocket) -> None:
        data = bytes(socket.readAll())
        if b"show" in data:
            self.showRequested.emit()
        socket.disconnectFromServer()
        socket.deleteLater()

