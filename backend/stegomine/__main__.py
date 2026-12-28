"""Run the workstation: python -m stegomine"""

import argparse

import uvicorn

from .api.app import FRONTEND_BUILD, create_app


def main() -> None:
    parser = argparse.ArgumentParser(prog="stegomine", description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    port = parser.parse_args().port
    if not FRONTEND_BUILD.is_dir():
        print("The interface is not built. Run the setup script first. Serving the API only.")
    print(f"STEGOMINE: http://127.0.0.1:{port}")
    uvicorn.run(create_app(), host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
