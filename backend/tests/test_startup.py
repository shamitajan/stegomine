import signal
import socket
import subprocess
import sys
from urllib.request import urlopen

import pytest


def start(port):
    return subprocess.Popen(  # noqa: S603
        [sys.executable, "-m", "stegomine", "--port", str(port)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


@pytest.fixture
def port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@pytest.mark.skipif(sys.platform == "win32", reason="Ctrl+C cannot be sent to one process there")
def test_starts_answers_and_stops_cleanly(port):
    process = start(port)
    try:
        assert f"http://127.0.0.1:{port}" in process.stdout.readline()
        with urlopen(f"http://127.0.0.1:{port}/api/v1/health", timeout=10) as response:  # noqa: S310
            assert response.status == 200
        process.send_signal(signal.SIGINT)
        output, errors = process.communicate(timeout=10)
    finally:
        process.kill()
    assert process.returncode == 0
    assert "has stopped" in output
    assert "Traceback" not in errors
    # The port is free again at once.
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        probe.bind(("127.0.0.1", port))


def test_busy_port_is_explained(port):
    with socket.socket() as other:
        other.bind(("127.0.0.1", port))
        other.listen()
        process = start(port)
        output, errors = process.communicate(timeout=30)
    assert process.returncode == 1
    assert "running at" not in output
    assert f"cannot use port {port}" in errors
    assert "Traceback" not in errors


@pytest.mark.parametrize("value", ["0", "65536", "abc", "-5"])
def test_invalid_ports(value):
    process = start(value)
    _, errors = process.communicate(timeout=30)
    assert process.returncode == 2
    assert "Traceback" not in errors
