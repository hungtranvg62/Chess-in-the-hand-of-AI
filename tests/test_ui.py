"""Tests for the UI helpers (owner: Joseph). No window and no sound is opened here."""
import random

import chess
import pygame
import pytest

from game.interface import MATE
from ui.app import (HUMAN, THEMES, App, captured_pieces, display_name, end_text, eval_fraction,
                    find_engines, material_balance, menu_choices, parse_args, score_after_move,
                    score_text)
from ui.effects import Burst, Confetti, Slide
from ui.sounds import SOUND_NAMES, TONES, SoundPlayer, make_tone, sound_for
from game.game import Game


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


# --- sounds: one sound per move, the most important one ---

def _sound(fen_or_moves, move):
    board = Game(fen_or_moves).board
    return sound_for(board, board.parse_san(move))


def test_normal_move_sound():
    assert _sound(None, "e4") == "move"


def test_capture_sound():
    assert _sound("e4 d5", "exd5") == "capture"


def test_castle_sound():
    assert _sound("e4 e5 Nf3 Nc6 Bc4 Bc5", "O-O") == "castle"


def test_promotion_sound():
    # Black keeps a pawn: king + knight vs bare king would be a draw (insufficient material).
    assert _sound("8/P7/8/7p/4k3/8/8/7K w - - 0 1", "a8=N") == "promote"


def test_check_beats_capture():
    assert _sound("e4 f5 exf5 g6", "fxg6") == "capture"          # not a check
    assert _sound("e4 f5 Qh5+ g6", "Qxg6+") == "check"           # capture that gives check


def test_checkmate_sound():
    assert _sound("f3 e5 g4", "Qh4#") == "checkmate"


def test_stalemate_plays_the_draw_sound():
    assert _sound("7k/8/6Q1/8/8/8/8/K7 w - - 0 1", "Qf7") == "draw"


def test_sound_for_does_not_change_the_board():
    board = chess.Board()
    sound_for(board, chess.Move.from_uci("e2e4"))
    assert board.fen() == chess.STARTING_FEN and not board.move_stack


def test_every_sound_has_a_tone_and_the_right_length():
    assert set(SOUND_NAMES) == {"move", "capture", "castle", "promote", "check",
                                "checkmate", "draw", "illegal", "start"}
    data = make_tone([(440, 100)], rate=8000, channels=2)
    assert len(data) == 800 * 2 * 2                               # samples x channels x 2 bytes
    assert all(TONES[name] for name in SOUND_NAMES)


# --- evaluation bar and score text ---

def test_eval_fraction():
    assert eval_fraction(None) == 0.5
    assert eval_fraction(0) == 0.5
    assert 0.5 < eval_fraction(100) < eval_fraction(500) < 1
    assert eval_fraction(-300) == pytest.approx(1 - eval_fraction(300))
    assert eval_fraction(MATE - 5) == 1.0
    assert eval_fraction(-(MATE - 5)) == 0.0


def test_score_text():
    assert score_text(None) == "–"
    assert score_text(150) == "+1.5"
    assert score_text(-200) == "-2.0"
    assert score_text(MATE - 3) == "+M2"                          # mate in 3 plies = 2 moves
    assert score_text(-(MATE - 2)) == "-M1"
    assert score_text(MATE) == "1-0" and score_text(-MATE) == "0-1"   # mate on the board


def test_mate_score_is_one_ply_closer_after_the_engine_move():
    # Issue #23: the engine finds "mate in 2" (3 plies) before its move; after the move
    # only 2 plies are left, so the bar must say M1, not M2.
    assert score_after_move(MATE - 3) == MATE - 2
    assert score_text(score_after_move(MATE - 3)) == "+M1"
    assert score_after_move(-(MATE - 3)) == -(MATE - 2)
    assert score_text(score_after_move(MATE - 1)) == "1-0"          # the move itself mates
    assert score_after_move(35) == 35 and score_after_move(None) is None


# --- captured pieces and material ---

def test_captured_pieces_after_a_pawn_trade():
    board = Game("e4 d5 exd5").board
    assert captured_pieces(board) == {chess.WHITE: [chess.PAWN], chess.BLACK: []}
    assert material_balance(board) == 1


def test_promotion_to_a_piece_type_that_was_taken():
    # Issue #23: both queens are traded, then White promotes to a new queen. Counting the
    # pieces on the board saw one white queen and showed nothing for Black.
    board = chess.Board("4k3/1P6/8/8/8/8/6K1/q6Q b - - 0 1")
    for san in ("Qxh1+", "Kxh1", "Kd7", "b8=Q"):
        board.push_san(san)
    assert captured_pieces(board) == {chess.WHITE: [chess.QUEEN], chess.BLACK: [chess.QUEEN]}


def test_promotion_with_capture_and_en_passant():
    board = chess.Board("r3k3/1P6/8/8/8/8/8/4K3 w - - 0 1")
    board.push_san("bxa8=Q+")
    assert captured_pieces(board) == {chess.WHITE: [chess.ROOK], chess.BLACK: []}
    board = Game("e4 a6 e5 d5 exd6").board
    assert captured_pieces(board) == {chess.WHITE: [chess.PAWN], chess.BLACK: []}


def test_a_fen_start_has_nothing_captured_yet():
    board = chess.Board("6k1/5ppp/8/8/8/8/8/R3K3 w - - 0 1")
    assert captured_pieces(board) == {chess.WHITE: [], chess.BLACK: []}


def test_end_text():
    assert end_text(Game("f3 e5 g4 Qh4")) == ("Checkmate!", "Black wins")
    stalemate = Game("7k/5Q2/8/8/8/8/8/K7 b - - 0 1")
    assert end_text(stalemate) == ("Draw", "Stalemate")


# --- effects (fake clock, no window) ---

def test_slide_reaches_the_end():
    clock = FakeClock()
    slide = Slide(None, (0, 0), (80, 160), chess.E4, duration=0.15, clock=clock)
    assert slide.position() == (0, 0) and not slide.done
    clock.now = 0.075
    x, y = slide.position()
    assert 40 < x < 80 and 80 < y < 160                           # ease-out: past half-way
    clock.now = 0.2
    assert slide.position() == (80, 160) and slide.done


def test_burst_and_confetti_finish():
    clock = FakeClock()
    burst = Burst((100, 100), (255, 0, 0), rng=random.Random(1), clock=clock)
    confetti = Confetti(pygame.Rect(0, 0, 640, 640), rng=random.Random(1), clock=clock)
    assert not burst.done and not confetti.done
    clock.now = 20.0
    assert burst.done and confetti.done


def test_effects_draw_on_a_surface():
    clock = FakeClock()
    screen = pygame.Surface((200, 200))
    Burst((100, 100), (255, 0, 0), rng=random.Random(1), clock=clock).draw(screen)
    confetti = Confetti(pygame.Rect(0, 0, 200, 200), rng=random.Random(1), clock=clock)
    clock.now = 1.0
    confetti.draw(screen)                                         # must not raise


# --- app wiring ---

def test_themes_have_all_colours():
    assert len(THEMES) >= 3
    for theme in THEMES:
        assert all(len(c) == 3 for c in (theme.light, theme.dark, theme.highlight, theme.hint))


def test_engine_menu_lists_every_level_with_search():
    engines = find_engines()
    assert "random_player" in engines and "alphabeta" in engines
    assert all(callable(search) for search in engines.values())


# --- level names and --fen (issue #26) ---

def test_level_names():
    assert display_name("greedy") == "Level 1 - Easy"
    assert display_name("minimax") == "Level 2 - Medium"
    assert display_name("alphabeta") == "Level 3 - Hard"
    assert display_name("master") == "Level 4 - Master"
    assert display_name(HUMAN) == HUMAN
    assert display_name("my_engine") == "my_engine"                 # unknown: file name


def test_menu_lists_levels_in_order_and_hides_random_player():
    engines = dict.fromkeys(["random_player", "master", "my_engine", "alphabeta", "greedy"])
    assert menu_choices(engines) == [HUMAN, "greedy", "alphabeta", "master", "my_engine"]
    engines["minimax"] = None                                       # Level 2 appears when ready
    assert menu_choices(engines)[:5] == [HUMAN, "greedy", "minimax", "alphabeta", "master"]
    real = menu_choices(find_engines())
    assert real[0] == HUMAN and "random_player" not in real


FEN = "6k1/5ppp/8/8/8/8/8/R3K3 w - - 0 1"


def test_fen_option():
    assert parse_args([]).fen is None
    assert parse_args(["--fen", FEN]).fen == FEN
    for bad in ("not a fen", "8/8/8/8/8/8/8/K6K w - - 0 1"):        # unreadable / no black king
        with pytest.raises(SystemExit):
            parse_args(["--fen", bad])


@pytest.fixture
def headless(monkeypatch):
    """Open the app without a real window or sound card (works in CI)."""
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    yield
    pygame.quit()


def test_app_starts_from_the_fen_and_new_game_goes_back(headless):
    app = App(start=FEN)
    assert app.game.board.fen() == FEN
    app.game.play("Ra8#")
    assert app.game.board.is_checkmate()
    app.new_game()
    assert app.game.board.fen() == FEN
    assert "random_player" not in app.choices


# --- sound (issue #23) ---

class MissingMixer:
    """What pygame puts in place of pygame.mixer when it was built without sound."""

    def __getattr__(self, name):
        raise NotImplementedError("mixer module not available")


def test_no_mixer_module_means_no_sound_but_no_crash(monkeypatch):
    monkeypatch.setattr(pygame, "mixer", MissingMixer())
    player = SoundPlayer()
    assert not player.available
    player.play("move")                                             # does nothing, no error
