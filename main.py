# /// script
# dependencies = ["pygame-ce"]
# ///
"""Desktop entry point and pygbag's browser entry point."""
import asyncio
import sys

async def main():
    pygame_module = None
    if sys.platform == "emscripten":
        import platform

        platform.window.setGameLoadingStage("Opening the menu...")
        await asyncio.sleep(0)
    try:
        # Metadata installs pygame on the web; catch a failed download here too.
        import pygame

        pygame_module = pygame
        import MainMenuPage

        await MainMenuPage.main()
    except Exception:
        if sys.platform == "emscripten":
            platform.window.showGameLoadingError()
        raise
    finally:
        if pygame_module is not None:
            pygame_module.quit()


if __name__ == "__main__":
    asyncio.run(main())
