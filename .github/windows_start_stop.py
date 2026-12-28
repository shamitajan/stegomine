"""Start STEGOMINE with scripts/start.ps1, use it, and stop it with a real Ctrl+C. Windows only.

Ctrl+C reaches every program in a console, so STEGOMINE gets a console of its own.
"""

import ctypes
import json
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent.parent
PORT = 8155
URL = f"http://127.0.0.1:{PORT}"
COMMAND = [
    "powershell",
    "-ExecutionPolicy",
    "Bypass",
    "-File",
    r"scripts\start.ps1",
    "--port",
    str(PORT),
]
# Runs in a separate process, because joining another console means leaving the current one.
PRESS_CTRL_C = """
import ctypes, sys
kernel = ctypes.WinDLL("kernel32", use_last_error=True)
kernel.FreeConsole()
if not kernel.AttachConsole(int(sys.argv[1])):
    sys.exit(f"AttachConsole failed with error {ctypes.get_last_error()}")
kernel.SetConsoleCtrlHandler(None, True)
if not kernel.GenerateConsoleCtrlEvent(0, 0):
    sys.exit(f"GenerateConsoleCtrlEvent failed with error {ctypes.get_last_error()}")
"""


def check(passed: bool, text: str) -> None:
    print(("ok: " if passed else "FAILED: ") + text, flush=True)
    if not passed:
        raise SystemExit(f"::error title=Start and stop::{text}")


def wait_until_ready(process: subprocess.Popen) -> dict:
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline and process.poll() is None:
        try:
            with urlopen(f"{URL}/api/v1/health", timeout=5) as response:
                return json.load(response)
        except (URLError, TimeoutError):
            time.sleep(0.5)
    return {}


def port_is_free() -> bool:
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            probe.bind(("127.0.0.1", PORT))
        except OSError:
            return False
    return True


def run(log: Path) -> None:
    # A program can inherit "ignore Ctrl+C" from the service that runs this job. Clear it first.
    ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)
    with log.open("wb") as output:
        process = subprocess.Popen(
            COMMAND,
            cwd=ROOT,
            stdout=output,
            stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NEW_CONSOLE,
        )
    try:
        health = wait_until_ready(process)
        check(health.get("status") == "ok", f"the service answers: {health}")
        with urlopen(URL, timeout=10) as response:
            check(b"STEGOMINE" in response.read(), "the interface is served")

        subprocess.run([sys.executable, "-c", PRESS_CTRL_C, str(process.pid)], check=True)
        try:
            process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            check(False, "the start script ends within 20 seconds of Ctrl+C")
        print(f"ok: the start script ended with exit code {process.returncode}")
        text = log.read_text(errors="replace")
        check(f"STEGOMINE is running at {URL}" in text, "the address was shown")
        check("STEGOMINE has stopped." in text, "the service shut down by itself")
        check("Traceback" not in text, "no technical error was shown")
        check(port_is_free(), "the port is free again")
    finally:
        # Only matters after a failure: end the start script and the service it started.
        if process.poll() is None:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], check=False)


def main() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        log = Path(folder) / "output.txt"
        try:
            run(log)
        finally:
            print("--- output of the start script ---")
            print(log.read_text(errors="replace") if log.exists() else "none")


if __name__ == "__main__":
    main()
