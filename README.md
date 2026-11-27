# The Garden of Eden

A Pygame adventure with a desktop version and a browser version built with [Pygbag](https://pygame-web.github.io/wiki/pygbag/).

## Run on Windows

Install Python 3.10 or newer, then run these commands from this folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python main.py
```

On macOS or Linux, use `.venv/bin/python` instead of `.\.venv\Scripts\python`.

The entry point is `main.py`. Use a clean virtual environment: `pygame` and `pygame-ce` share the same import name and should not be installed together.

## Play in a local browser

Install the browser build tools, build, then serve the generated site:

```powershell
.\.venv\Scripts\python -m pip install -r requirements-web.txt
.\.venv\Scripts\python scripts/build_web.py
.\.venv\Scripts\python -m http.server 8000 --directory dist
```

Open [localhost:8000](http://localhost:8000), wait for the first download, then click anywhere on the start screen or press Enter. Clicking the black margins also starts the game. A desktop browser and keyboard are required. Opening `dist/index.html` directly as a file will not work.

The build copies game code, maps, images, and fonts to a staging folder. It includes only audio referenced by the game and converts music to smaller OGG files using the FFmpeg binary provided by `imageio-ffmpeg`. Large story illustrations use indexed PNG and portraits are resized to their display size. Source assets are unchanged, and conversions are cached under `build/browser`. PyTMX is bundled with its license, and levels load when entered. The loading screen shows the current stage and game download progress. The Pygbag 0.9.3 loader template is included in `scripts`, along with its MIT license. The first visit still downloads the Python/WebAssembly runtime and pygame from Pygbag's CDN, so playing requires an internet connection.

## Deploy on Vercel

Commit the changes and import this GitHub repository into [Vercel](https://vercel.com/new). Use the repository root as the Root Directory and **Other** as the Framework Preset. The checked-in `vercel.json` supplies the install command, build command, and `dist` output directory. No environment variables or backend server are needed.

If the existing Vercel project has custom framework/build settings, set the framework to **Other** and clear the old overrides so the repository configuration applies. Then redeploy the updated commit.

Vercel serves the generated browser game as static files. It cannot display a desktop Pygame window from `main.py`; the Pygbag build is what makes the same game playable in a browser. See [Vercel's build settings documentation](https://vercel.com/docs/builds/configure-a-build).

If you add another audio track, add its filename to the allowlist at the end of `.vercelignore` as well. Unused music is excluded from source uploads.

Use the GitHub import for source deployments: the original artwork makes the source folder large. The generated `dist` folder is the smaller static website; both game archives must be deployed because the loader uses `.tar.gz` on Vercel and `.apk` on itch.io.

## Check scene startup

```powershell
.\.venv\Scripts\python -B scripts/check_game.py
```

This runs 14 scenes with dummy video/audio drivers, checks that they render frames and yield to the event loop, and exits them with Escape. It also verifies asset loading from outside the project directory. It checks startup and navigation, not a complete gameplay playthrough.

## Controls

Use the arrow keys or WASD to move. Follow the on-screen prompts for interaction, dialogue, and retry controls. Press Escape to leave a scene and return to the menu.
