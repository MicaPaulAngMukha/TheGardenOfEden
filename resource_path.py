"""Locate bundled assets on desktop, in PyInstaller, and in the browser."""
import sys
import os

def resource_path(relative_path):
    """
    Get absolute path to resource, works for dev and for PyInstaller.
    
    When running as a PyInstaller executable, files are extracted to a temp folder.
    This function returns the correct path whether running from source or as exe.
    """
    base_path = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    # The web build converts audio to Ogg; desktop keeps the original files.
    if sys.platform == "emscripten" and relative_path.lower().endswith((".mp3", ".wav")):
        relative_path = os.path.splitext(relative_path)[0] + ".ogg"
    return os.path.join(base_path, relative_path)


def audio_path(filename):
    """Use the tracked Audio directory with its exact case on all platforms."""
    return resource_path(os.path.join("Audio", filename))
