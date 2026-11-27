"""Build the Pygame game into a static site without changing source assets."""

from __future__ import annotations

import ast
import hashlib
import importlib.metadata
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile


ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build" / "browser"
STAGE = BUILD / "garden-of-eden"
DIST = ROOT / "dist"
CDN = "https://pygame-web.github.io/cdn/0.9.3/"
AUDIO_SUFFIXES = {".mp3", ".wav", ".ogg"}
ASSET_SUFFIXES = {".png", ".jpg", ".jpeg", ".tmx", ".tsx", ".ttf", ".otf"}
DIALOGUE_PORTRAITS = {
    "Sprites/Abel/Abel.png", "Sprites/Cain/Cain.png",
    "Sprites/Guardian/Guardian.png", "Sprites/Naga/Naga.png",
    "Sprites/Raziel/raziel.png", "Sprites/Mikhail/mikhail.png",
}
AUDIO_EFFECTS = {"bush_rustle.mp3", "Stone_Scrape.mp3"}


def clean_directory(path: Path) -> None:
    """Only remove generated directories inside this checkout."""
    resolved = path.resolve()
    resolved.relative_to(ROOT)
    if resolved == ROOT or resolved not in {STAGE.resolve(), DIST.resolve()}:
        raise ValueError(f"Refusing to clean unexpected path: {resolved}")
    if resolved.exists():
        shutil.rmtree(resolved)
    resolved.mkdir(parents=True)


def game_sources() -> list[Path]:
    return sorted(ROOT.glob("*.py"))


def referenced_audio(sources: list[Path]) -> list[Path]:
    """Collect the audio filenames actually used by game modules."""
    names = set()
    for source in sources:
        tree = ast.parse(source.read_text(encoding="utf-8-sig"), filename=str(source))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
                continue
            value = node.value
            if "\n" in value or "\r" in value:
                continue
            candidate = Path(value.replace("\\", "/"))
            if candidate.suffix.lower() in AUDIO_SUFFIXES:
                names.add(candidate.name)
    audio = [ROOT / "Audio" / name for name in sorted(names)]
    missing = [str(path.relative_to(ROOT)) for path in audio if not path.is_file()]
    if missing:
        raise FileNotFoundError("Referenced audio is missing: " + ", ".join(missing))
    if not audio:
        raise RuntimeError("No game audio references found; check the resource paths.")
    return audio


def ffmpeg_executable() -> str:
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        executable = shutil.which("ffmpeg")
        if executable:
            return executable
        raise RuntimeError("Install browser build tools: python -m pip install -r requirements-web.txt") from None


def audio_cache_path(source: Path) -> Path:
    digest = hashlib.sha256()
    with source.open("rb") as audio:
        for chunk in iter(lambda: audio.read(1048576), b""):
            digest.update(chunk)
    digest.update(f"vorbis:q={audio_quality(source)}:stereo:44100:v2".encode())
    return BUILD / "audio-cache" / f"{source.stem}-{digest.hexdigest()[:16]}.ogg"


def audio_quality(source: Path) -> int:
    """Keep effects at their existing quality; stream-size music at about 64 kbps."""
    return 3 if source.name in AUDIO_EFFECTS else 0


def stage_asset(source: Path, ffmpeg: str) -> None:
    """Resize large illustrations to their display size; keep sprite sheets intact."""
    relative = source.relative_to(ROOT)
    destination = STAGE / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    if relative.parts[0] == "StoryImages":
        width, height = 793, 650
        palette = True
    elif relative.as_posix() in DIALOGUE_PORTRAITS:
        width, height = 140, 140
        palette = False
    elif relative.parts[0] == "Sprites" and source.stem.endswith("Full"):
        width, height = 320, 480
        palette = False
    else:
        shutil.copy2(source, destination)
        return

    digest = hashlib.sha256(source.read_bytes())
    method = "palette256-sierra2_4a" if palette else "rgba"
    digest.update(f"{relative.as_posix()}:{width}:{height}:lanczos:{method}:2".encode())
    cached = BUILD / "image-cache" / f"{source.stem}-{digest.hexdigest()[:16]}.png"
    if not cached.is_file():
        cached.parent.mkdir(parents=True, exist_ok=True)
        print(f"Resizing {relative.as_posix()}", flush=True)
        scale = f"scale={width}:{height}:force_original_aspect_ratio=decrease:flags=lanczos"
        if palette:
            # Indexed PNG keeps crisp pixel-art edges without JPEG ringing.
            filters = ["-filter_complex", scale + ",split[a][b];[a]palettegen=stats_mode=single[p];[b][p]paletteuse=dither=sierra2_4a"]
        else:
            filters = ["-vf", scale]
        subprocess.run(
            [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
             "-i", str(source), *filters,
             "-frames:v", "1", "-update", "1", "-compression_level", "9", str(cached)],
            check=True,
        )
    shutil.copy2(cached, destination)


def vendor_pytmx() -> None:
    """Bundle the pure Python map loader instead of installing it from PyPI on launch."""
    try:
        distribution = importlib.metadata.distribution("PyTMX")
    except importlib.metadata.PackageNotFoundError:
        raise RuntimeError("Install PyTMX from requirements-web.txt before building") from None
    if distribution.version != "3.32":
        raise RuntimeError("Install the pinned browser build tools from requirements-web.txt")
    spec = importlib.util.find_spec("pytmx")
    if spec is None or spec.origin is None:
        raise RuntimeError("Install PyTMX from requirements-web.txt before building")
    package = Path(spec.origin).parent
    destination = STAGE / "pytmx"
    destination.mkdir()
    for source in sorted(package.rglob("*.py")):
        if "__pycache__" in source.parts or "tests" in source.parts:
            continue
        target = destination / source.relative_to(package)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    license_file = next((item for item in distribution.files or () if item.name == "LICENSE"), None)
    if license_file is None:
        raise RuntimeError("The installed PyTMX distribution is missing its license")
    shutil.copy2(distribution.locate_file(license_file), destination / "LICENSE")
    (destination / "NOTICE").write_text(
        "PyTMX 3.32, Copyright (C) 2012-2023 Leif Theden.\n"
        "Unmodified Python source bundled under LGPL-3.0-or-later; see LICENSE.\n"
        "Upstream source: https://github.com/bitcraft/pytmx\n",
        encoding="utf-8",
    )
    print("Bundled PyTMX 3.32 for offline package imports", flush=True)


def stage_game() -> None:
    clean_directory(STAGE)
    ffmpeg = ffmpeg_executable()
    sources = game_sources()
    for source in sources:
        shutil.copy2(source, STAGE / source.name)
    vendor_pytmx()
    for asset in sorted(ROOT.iterdir()):
        if asset.is_file() and asset.suffix.lower() in ASSET_SUFFIXES:
            stage_asset(asset, ffmpeg)
    for folder in ("font", "Sprites", "StoryImages"):
        for asset in sorted((ROOT / folder).rglob("*")):
            if asset.is_file() and asset.suffix.lower() in ASSET_SUFFIXES:
                stage_asset(asset, ffmpeg)

    audio_files = referenced_audio(sources)
    audio_dir = STAGE / "Audio"
    audio_dir.mkdir()
    for source in audio_files:
        destination = audio_dir / source.with_suffix(".ogg").name
        cached = audio_cache_path(source)
        if source.suffix.lower() == ".ogg":
            shutil.copy2(source, destination)
        elif cached.is_file():
            shutil.copy2(cached, destination)
        else:
            print(f"Converting Audio/{source.name}", flush=True)
            cached.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(
                [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                 "-i", str(source), "-vn", "-ac", "2", "-ar", "44100",
                 "-c:a", "libvorbis", "-q:a", str(audio_quality(source)), str(cached)],
                check=True,
            )
            shutil.copy2(cached, destination)
    original_size = sum(path.stat().st_size for path in audio_files)
    converted_size = sum(path.stat().st_size for path in audio_dir.glob("*.ogg"))
    print(f"Staged {len(audio_files)} audio files: {original_size / 1048576:.1f} MiB -> {converted_size / 1048576:.1f} MiB", flush=True)


def build() -> None:
    if importlib.util.find_spec("pygbag") is None:
        raise RuntimeError("Install browser build tools: python -m pip install -r requirements-web.txt")
    stage_game()
    template = ROOT / "scripts" / "browser-template.tmpl"
    subprocess.run(
        [sys.executable, "-m", "pygbag", "--build", "--no_opt", "--PYBUILD", "3.12",
         "--cdn", CDN, "--template", str(template), "--icon", str(ROOT / "apple.png"),
         "--width", "793", "--height", "650", "--title", "The Garden of Eden", str(STAGE)],
        cwd=ROOT,
        check=True,
        env={**os.environ, "PYTHONUTF8": "1"},
    )
    output = STAGE / "build" / "web"
    index = output / "index.html"
    archive = output / "garden-of-eden.apk"
    web_archive = output / "garden-of-eden.tar.gz"
    if not all(path.is_file() for path in (index, archive, web_archive)):
        raise RuntimeError("Pygbag did not produce index.html and both game archives.")
    if archive.stat().st_size > 95_000_000:
        raise RuntimeError("The game archive exceeds the web build's 95 MB budget; optimize large assets before deploying.")
    with zipfile.ZipFile(archive) as package:
        names = package.namelist()
        if "assets/main.py" not in names:
            raise RuntimeError("The browser package does not contain main.py.")
        if "assets/pytmx/__init__.py" not in names or "assets/pytmx/LICENSE" not in names:
            raise RuntimeError("The browser package does not contain PyTMX and its license.")
        if any(Path(name).suffix.lower() in {".mp3", ".wav"} for name in names):
            raise RuntimeError("Unsupported audio was included in the browser package.")
    clean_directory(DIST)
    for name in ("index.html", "favicon.png", "garden-of-eden.apk", "garden-of-eden.tar.gz"):
        shutil.copy2(output / name, DIST / name)
    shutil.copy2(ROOT / "scripts" / "pygbag-LICENSE.txt", DIST / "pygbag-LICENSE.txt")
    print(f"\nBrowser build ready: {DIST}", flush=True)
    print(f"Game download: {archive.stat().st_size / 1048576:.1f} MiB", flush=True)
    print("Preview: python -m http.server 8000 --directory dist", flush=True)


if __name__ == "__main__":
    try:
        build()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Browser build failed: {error}") from error
