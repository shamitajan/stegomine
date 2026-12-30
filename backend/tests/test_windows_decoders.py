"""The JPEG decoders of Windows, which Paint, Photos and the Explorer use. Runs on Windows only."""

import subprocess
import sys
import warnings

import numpy as np
import pytest
from conftest import photo
from PIL import Image

from stegomine.analysis.colors import check_colors
from stegomine.analysis.findings import statistical_findings
from stegomine.analysis.statistics import measure

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="needs the decoders of Windows")

GDI = """
Add-Type -AssemblyName System.Drawing
$image = [System.Drawing.Image]::FromFile('{source}')
$image.Save('{target}', [System.Drawing.Imaging.ImageFormat]::Png)
$image.Dispose()
"""
WIC = """
Add-Type -AssemblyName PresentationCore
$frame = [System.Windows.Media.Imaging.BitmapFrame]::Create(
    [Uri]'{source}', 'PreservePixelFormat', 'OnLoad')
$encoder = New-Object System.Windows.Media.Imaging.PngBitmapEncoder
$encoder.Frames.Add([System.Windows.Media.Imaging.BitmapFrame]::Create($frame))
$stream = [System.IO.File]::Create('{target}')
$encoder.Save($stream)
$stream.Close()
"""


@pytest.mark.parametrize("subsampling", [0, 2], ids=["full color", "half color"])
@pytest.mark.parametrize("script", [GDI, WIC], ids=["GDI+", "WIC"])
def test_pictures_opened_by_windows_raise_no_alarm(tmp_path, script, subsampling, request):
    source, target = tmp_path / "a.jpg", tmp_path / "a.png"
    Image.fromarray(photo(640, 480)).save(source, quality=90, subsampling=subsampling)
    command = script.format(source=source, target=target)
    program = ["powershell", "-NoProfile", "-Command", command]
    subprocess.run(program, check=True, timeout=120)  # noqa: S603
    pixels = np.asarray(Image.open(target).convert("RGB"))
    colors = check_colors(pixels)
    found = statistical_findings(measure(pixels), colors)[-1]
    share = colors.impossible / colors.checked
    warnings.warn(f"{request.node.name}: {found.level}, {share:.4%} impossible", stacklevel=1)
    assert found.level != "anomaly"
