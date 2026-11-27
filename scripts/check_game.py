"""Exercise scene startup and frame rendering without opening a desktop window.

Run with the same Python environment as the game: python scripts/check_game.py.
A subprocess deadline also catches a scene that stops yielding to asyncio.
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]


async def check_scenes() -> None:
    print("Importing game scenes with SDL dummy drivers...", flush=True)
    import pygame
    import MainMenuPage
    import CharactersPage
    import Prologue
    import Start
    import TheNaga
    import TheTwins
    import TheGuardian
    import TheStatues
    import TheGarden

    # Resolve assets independently of the shell's working directory.
    os.chdir(tempfile.gettempdir())
    from resource_path import audio_path, resource_path

    assert Path(resource_path("StartMap.tmx")).is_file()
    assert Path(audio_path("GoldenBrown_ChipTune.mp3")).is_file()

    flips = 0
    original_flip = pygame.display.flip

    def counted_flip() -> None:
        nonlocal flips
        original_flip()
        flips += 1

    pygame.display.flip = counted_flip

    async def check(label, factory) -> None:
        pygame.event.clear()
        first_flip = flips
        print(f"Checking {label}", flush=True)
        task = asyncio.create_task(factory())
        try:
            async def wait_for_frames():
                while flips - first_flip < 4:
                    if task.done():
                        await task
                        raise AssertionError(f"{label} returned before rendering four frames")
                    await asyncio.sleep(0)

            await asyncio.wait_for(wait_for_frames(), timeout=8)
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
            await asyncio.wait_for(task, timeout=3)
            assert pygame.display.get_surface() is not None, f"{label} destroyed the shared display"
            print(f"PASS {label}: rendered {flips - first_flip} frames and returned", flush=True)
        finally:
            if not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

    try:
        await check("MainMenuPage.main", MainMenuPage.main)
        await check("CharactersPage.main", CharactersPage.main)
        await check("Prologue.run", lambda: Prologue.Prologue(MainMenuPage.screen, MainMenuPage.clock).run())
        for module in (Start, TheNaga, TheTwins, TheGuardian, TheStatues, TheGarden):
            await check(f"{module.__name__}.main", module.main)
        # Use the same God type passed by the final garden into the escape chain.
        for module in (TheStatues, TheGuardian, TheTwins, TheNaga):
            await check(f"{module.__name__}.god_main", lambda module=module: module.god_main(TheGarden.God()))
        await check("Start.god_epilogue", Start.god_epilogue)
    finally:
        pygame.display.flip = original_flip
        pygame.quit()
    print("All 14 scene smoke checks passed.", flush=True)


def main() -> int:
    if "--worker" not in sys.argv:
        try:
            result = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "--worker"],
                cwd=ROOT,
                timeout=90,
                check=False,
            )
        except subprocess.TimeoutExpired:
            print("FAIL: smoke checks timed out; the last reported scene may not yield.", file=sys.stderr)
            return 1
        return result.returncode

    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT))
    asyncio.run(check_scenes())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
