"""Makes figures/ui_check.png (Section 4.5): Level 4 (White) gives check and finds a forced mate.

Runs the real app offscreen and saves its window. Run from the repository root:
    python docs/report/figures/make_ui_check.py
"""
import os
import sys
import time

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, os.getcwd())                 # run from the repository root

import chess
import pygame

from ui.app import App, HUMAN, THEMES

OUT = os.path.dirname(os.path.abspath(__file__))
FEN = "r2qr2k/1bp2p1B/1p3p1Q/3p4/1b1P4/5N2/PP2NPPP/n4K1R w - - 6 21"   # Exp 4, game 489


def frames(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        pygame.event.pump()
        app.update()
        app.draw()
        time.sleep(1 / 60)


def set_side(app, color, name):
    index = 0 if color == chess.WHITE else 1
    while app.side[color] != name:
        app.handle_click(app.buttons[index].rect.center)


app = App(start=FEN)
while app.theme.name != "Wood":               # light brown, as in Figure 1
    app._next_theme()
set_side(app, chess.BLACK, HUMAN)
set_side(app, chess.WHITE, "master")
before = len(app.game.board.move_stack)
end = time.time() + 30
while time.time() < end:
    frames(app, 0.1)
    if len(app.game.board.move_stack) > before and not app.slide and not app.thinking:
        frames(app, 0.8)
        break
app.draw()
pygame.image.save(app.screen, os.path.join(OUT, "ui_check.png"))
print("saved | last engine:", app.last_engine, "| moves:", app.game.move_list(), "| theme:", app.theme.name)
pygame.quit()
