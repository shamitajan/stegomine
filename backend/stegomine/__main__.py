"""Run the workstation: python -m stegomine"""

import argparse
import contextlib
import socket
import sys

import uvicorn

from .api.app import FRONTEND_BUILD, create_app

HOST = "127.0.0.1"


def _port(text: str) -> int:
    if text.isascii() and text.isdigit() and 1 <= int(text) <= 65535:
        return int(text)
    raise argparse.ArgumentTypeError("choose a number from 1 to 65535")


def _listen(port: int) -> socket.socket:
    """Take the port before announcing the address, so the message is never wrong."""
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if sys.platform == "win32":
            # Without this, Windows lets two programs share a port.
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            # Allow a quick restart. This does not allow sharing a port in use.
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((HOST, port))
        listener.listen(128)
    except OSError:
        listener.close()
        raise
    return listener


def main() -> int:
    parser = argparse.ArgumentParser(prog="stegomine", description="Run STEGOMINE locally.")
    parser.add_argument("--port", type=_port, default=8000, help="default: 8000")
    port = parser.parse_args().port
    try:
        listener = _listen(port)
    except OSError:
        other = port + 1 if port < 65535 else 8000
        print(
            f"STEGOMINE cannot use port {port}. It may already be running, or another program "
            f"uses that port.\nTry another one, for example: --port {other}",
            file=sys.stderr,
        )
        return 1
    if not FRONTEND_BUILD.is_dir():
        print("The interface is not built, so only the API is available. Run the setup script.")
    print(f"STEGOMINE is running at http://{HOST}:{port}\nPress Ctrl+C to stop.", flush=True)
    server = uvicorn.Server(uvicorn.Config(create_app(), log_level="warning"))
    with contextlib.suppress(KeyboardInterrupt), listener:
        server.run(sockets=[listener])
    print("STEGOMINE has stopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
