# Troubleshooting

## Setup

| Message or symptom | What to do |
| --- | --- |
| "Python 3.11 or later was not found" on Windows | Install Python from python.org and open a new PowerShell window. The Microsoft Store placeholder does not count |
| "Running scripts is disabled on this system" | Use the full command with `-ExecutionPolicy Bypass`. It applies to that one command only |
| "Node.js 22.15 or later is needed" | Update Node.js, then open a new terminal |
| "The Python environment was not created" on Debian or Ubuntu | Run `sudo apt install python3-venv` |
| A package fails to install | Check the internet connection. Setup needs it, but running STEGOMINE does not. Very new Python versions may lack ready-made packages, so try one release earlier |
| "Access is denied" when repeating setup on Windows | Stop STEGOMINE first |

## Start

| Message or symptom | What to do |
| --- | --- |
| "STEGOMINE cannot use port 8000" | It may already be running. Otherwise add `--port 8001` |
| "The interface is not built" | Run the setup script again and look for errors |
| "Open STEGOMINE on localhost" | Use http://127.0.0.1:8000. Other addresses are refused on purpose |
| Blank page after an update | Run the setup script again, then reload the page |

## Use

| Message or symptom | What to do |
| --- | --- |
| "Only PNG images are supported" | Open the picture in an image editor and save it as PNG. Renaming the file is not enough |
| "16-bit PNG images are not supported" | Save it with 8 bits per channel |
| "That image is no longer in this session" | Images are removed after an hour without use, or when newer ones need the space. Open it again |
| "A STEGOMINE payload is present but damaged" | The pixels were changed after hiding, often by an app that compresses images. Get the original PNG file |
| "The password is wrong, or the payload was deliberately altered" | These two cases cannot be told apart. A lost password cannot be recovered |
| STEGOMINE 1.0.0 finds no payload in an image made with 1.1.0 | The payload is in other bit planes than the lowest ones. Open it with 1.1.0 or later |
| "That experiment is no longer in this session" | Figures are removed after an hour without use, or with their image. Run it again |
| A repeated experiment shows different figures | Check that the original image and the payload are the same as before |
| An ordinary image shows a statistical anomaly | This can happen, most often with small pictures and drawings. See [the measured rates](benchmark.md) |
