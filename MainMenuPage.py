import os.path
import asyncio

import pygame
import sys
import os
from display_scaler import DisplayScaler
from difficulty_config import validate_modifiers
from resource_path import audio_path

# --- Init ---
pygame.init()

# --- Startup Validation ---
print("=== Garden of Eden - Difficulty System Validation ===")
validation_errors = validate_modifiers()
if validation_errors:
    print("WARNING: Difficulty configuration validation failed!")
    for error in validation_errors:
        print(f"  - {error}")
    print("Falling back to Normal Mode for all levels.")
else:
    print("Difficulty configuration validated successfully.")
print("=" * 50)
WIDTH, HEIGHT = 793, 650
screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
pygame.display.set_caption("Garden of Eden")
clock = pygame.time.Clock()

# Create display scaler for letterboxing/pillarboxing
scaler = DisplayScaler(WIDTH, HEIGHT)
# Create game surface at native resolution
game_surface = pygame.Surface((WIDTH, HEIGHT))

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(BASE_DIR, "font", "PixelifySans-VariableFont_wght.ttf")

background = pygame.image.load(os.path.join(BASE_DIR, "GardenBG.jpg")).convert()
background = pygame.transform.scale(background, (WIDTH, HEIGHT))

pygame.mixer.init()

# --- Colors ---
BLACK       = (0, 0, 0)
WHITE       = (255, 255, 255)
GOLD        = (255, 251, 243)
GOLD_HOVER  = (255, 227, 161)
DARK_GOLD   = (222, 143, 21)
GRAY        = (211, 199, 212)
GRAY_TEXT   = (211, 199, 212)

# --- Fonts ---
title_font  = pygame.font.Font(FONT, 72)
menu_font   = pygame.font.Font(FONT, 36)

# --- Button config ---
BUTTON_W, BUTTON_H = 260, 56
buttons = [
    {"label": "Start",      "id": "start",      "enabled": True},
    {"label": "Characters", "id": "characters", "enabled": True},  # Now enabled!
    {"label": "Exit",       "id": "exit",       "enabled": True},
]

def get_button_rects():
    rects = []
    total_h = len(buttons) * BUTTON_H + (len(buttons) - 1) * 20
    start_y = HEIGHT // 2 - total_h // 2 + 30
    for i in range(len(buttons)):
        x = WIDTH // 2 - BUTTON_W // 2
        y = start_y + i * (BUTTON_H + 20)
        rects.append(pygame.Rect(x, y, BUTTON_W, BUTTON_H))
    return rects

def draw_menu(mouse_pos):
    game_surface.blit(background, (0, 0))

    # --- Decorative horizontal rule ---
    rule_y = HEIGHT // 2 - 130
    pygame.draw.line(game_surface, DARK_GOLD, (WIDTH // 2 - 200, rule_y), (WIDTH // 2 + 200, rule_y), 1)

    # --- Title ---
    title_surf = title_font.render("Garden of Eden", True, GOLD)
    title_rect = title_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 170))
    game_surface.blit(title_surf, title_rect)

    # --- Decorative rule below title ---
    pygame.draw.line(game_surface, DARK_GOLD, (WIDTH // 2 - 200, rule_y + 10), (WIDTH // 2 + 200, rule_y + 10), 1)

    # --- Buttons ---
    rects = get_button_rects()
    for i, (btn, rect) in enumerate(zip(buttons, rects)):
        hovered   = rect.collidepoint(mouse_pos) and btn["enabled"]
        enabled   = btn["enabled"]

        # Choose colors
        if not enabled:
            border_col = GRAY
            text_col   = GRAY_TEXT
            fill_col   = None
        elif hovered:
            border_col = GOLD_HOVER
            text_col   = BLACK
            fill_col   = GOLD_HOVER
        else:
            border_col = GOLD
            text_col   = GOLD
            fill_col   = None

        # Fill on hover
        if fill_col:
            pygame.draw.rect(game_surface, fill_col, rect, border_radius=4)

        # Border
        pygame.draw.rect(game_surface, border_col, rect, width=2, border_radius=4)

        # Label
        label_surf = menu_font.render(btn["label"], True, text_col)
        label_rect = label_surf.get_rect(center=rect.center)
        game_surface.blit(label_surf, label_rect)

        # "Soon" tag for disabled
        if not enabled:
            soon_font = pygame.font.SysFont("Georgia", 13, italic=True)
            soon_surf = soon_font.render("coming soon", True, GRAY_TEXT)
            soon_rect = soon_surf.get_rect(midleft=(rect.right + 10, rect.centery))
            game_surface.blit(soon_surf, soon_rect)

    # Scale and display the game surface with letterboxing/pillarboxing
    scaler.display(screen, game_surface)
    pygame.display.flip()

def play_menu_music():
    pygame.mixer.music.load(audio_path("GoldenBrown_ChipTune.mp3"))
    pygame.mixer.music.set_volume(0.5)
    pygame.mixer.music.play(-1)


# --- Main Loop ---
async def main():
    play_menu_music()
    if sys.platform == "emscripten":
        import platform

        draw_menu((-1, -1))
        platform.window.finishGameLoading()
    while True:
        # Get window mouse position and transform to game coordinates
        window_mouse_pos = pygame.mouse.get_pos()
        window_width, window_height = screen.get_size()
        mouse_pos = scaler.transform_mouse_pos(window_mouse_pos, window_width, window_height)
        
        # If mouse is in black bars, use a position outside the game area
        if mouse_pos is None:
            mouse_pos = (-1, -1)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                # Transform click position to game coordinates
                click_pos = scaler.transform_mouse_pos(event.pos, window_width, window_height)
                if click_pos is None:
                    continue  # Click was in black bars, ignore it
                    
                rects = get_button_rects()
                for btn, rect in zip(buttons, rects):
                    if rect.collidepoint(click_pos) and btn["enabled"]:
                        if btn["id"] == "exit":
                            return
                        elif btn["id"] == "start":
                            from Prologue import Prologue

                            pygame.mixer.music.fadeout(500)
                            p = Prologue(screen, clock)
                            await p.run()
                            import Start

                            await Start.main()
                            play_menu_music()
                        elif btn["id"] == "characters":
                            import CharactersPage

                            await CharactersPage.main()
                            if not pygame.mixer.music.get_busy():
                                play_menu_music()


        draw_menu(mouse_pos)
        clock.tick(60)
        await asyncio.sleep(0)

if __name__ == "__main__":
    asyncio.run(main())
