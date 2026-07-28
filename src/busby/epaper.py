from __future__ import annotations

import argparse
import logging
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Sequence
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from PIL import Image, ImageOps


PANEL_WIDTH = 960
PANEL_HEIGHT = 680
DEFAULT_URL = "http://127.0.0.1:8080/"
DEFAULT_OUTPUT = Path("/var/lib/busby/epaper.png")
DEFAULT_CHROMIUM = Path("/usr/lib/chromium/chromium")
DEFAULT_DRIVER_PATH = Path(
    "/opt/waveshare/e-Paper/RaspberryPi_JetsonNano/python/lib"
)


def epaper_url(url: str) -> str:
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query["epaper"] = "1"
    return urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment)
    )


def prepare_image(source: Path, destination: Path) -> Image.Image:
    with Image.open(source) as screenshot:
        image = screenshot.convert("L")
        if image.size != (PANEL_WIDTH, PANEL_HEIGHT):
            image = image.resize(
                (PANEL_WIDTH, PANEL_HEIGHT),
                Image.Resampling.LANCZOS,
            )
        image = ImageOps.autocontrast(image, cutoff=1)
        # Busby has an intentionally high-contrast e-paper stylesheet, so a
        # fixed threshold keeps text crisp without noisy photographic dithering.
        monochrome = image.point(lambda value: 255 if value >= 180 else 0, mode="1")
        destination.parent.mkdir(parents=True, exist_ok=True)
        monochrome.save(destination, format="PNG")
        return monochrome.copy()


def render_board(
    *,
    url: str,
    output: Path,
    chromium: Path = DEFAULT_CHROMIUM,
) -> Image.Image:
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix=".epaper-chromium-",
        dir=output.parent,
    ) as profile_name:
        raw = Path(profile_name) / "board.png"
        command = [
            str(chromium),
            "--headless",
            "--no-sandbox",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--disable-background-networking",
            "--use-angle=gles",
            "--hide-scrollbars",
            "--run-all-compositor-stages-before-draw",
            "--virtual-time-budget=5000",
            f"--user-data-dir={profile_name}",
            f"--screenshot={raw}",
            f"--window-size={PANEL_WIDTH},{PANEL_HEIGHT}",
            epaper_url(url),
        ]
        try:
            completed = subprocess.run(
                command,
                check=False,
                capture_output=True,
                text=True,
                timeout=60,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RuntimeError(f"Unable to render the Busby board: {exc}") from exc
        if completed.returncode != 0 or not raw.exists():
            detail = completed.stderr.strip().splitlines()
            suffix = detail[-1] if detail else f"exit {completed.returncode}"
            raise RuntimeError(f"Chromium did not create the e-paper image: {suffix}")
        return prepare_image(raw, output)


def display_image(
    image: Image.Image,
    *,
    driver_path: Path = DEFAULT_DRIVER_PATH,
) -> None:
    sys.path.insert(0, str(driver_path))
    try:
        from waveshare_epd import epd13in3k
    except ImportError as exc:
        raise RuntimeError(
            f"Cannot import the Waveshare 13.3-inch K driver from {driver_path}"
        ) from exc

    epd = None
    sleeping = False
    try:
        epd = epd13in3k.EPD()
        epd.init()
        epd.display(epd.getbuffer(image))
        epd.sleep()
        sleeping = True
    finally:
        if epd is not None and not sleeping:
            epd13in3k.epdconfig.module_exit(cleanup=True)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="busby-epaper",
        description="Render Busby and refresh a Waveshare 13.3-inch K e-paper panel.",
    )
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--chromium", type=Path, default=DEFAULT_CHROMIUM)
    parser.add_argument("--driver-path", type=Path, default=DEFAULT_DRIVER_PATH)
    parser.add_argument(
        "--render-only",
        action="store_true",
        help="create the 960x680 monochrome image without touching the panel",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        image = render_board(
            url=args.url,
            output=args.output,
            chromium=args.chromium,
        )
        if args.render_only:
            logging.info("Rendered e-paper preview to %s", args.output)
        else:
            display_image(image, driver_path=args.driver_path)
            logging.info("Refreshed e-paper panel and returned it to sleep")
    except RuntimeError as exc:
        logging.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
