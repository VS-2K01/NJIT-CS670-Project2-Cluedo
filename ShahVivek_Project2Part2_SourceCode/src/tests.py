# Vivek Shah - CS 670 - Project 2 Part 2

# tests.py - Self-tests for the core rules.

# Part 1 checks: move parsing, move validation (walls, room walls, board edge, too many steps, exact roll, blocked squares, room entry ending the move, no re-entry), setup (envelope, dealing, weapons), token movement on suggestions, and refutation order.
# Part 2 checks: the knowledge base's inferences (including the three examples from the brief, hand sizes and wrong accusations), contradiction detection, accusations (win, elimination, last player remaining, eliminated players skipping turns but still refuting), the game log's privacy, a human accusing by typing ACCUSE, and complete AI games (AI players only accuse when certain, and are always right).

# Run with: python tests.py

import io
import re
import builtins
import contextlib

from config import MIN_PLAYERS, MAX_PLAYERS
from cards import CHARACTERS, WEAPONS, CATEGORY_OF
from board_layout import BOARD_MAP, ROOM_CODES, START_POSITIONS, SECRET_PASSAGES
from board import Board
from input_utils import parse_move_command, match_option, validate_move
from knowledge import KnowledgeBase, KnowledgeError, ENVELOPE
from game import CluedoGame


def quietly(function, *args, **kwargs):
    # Run a function without printing anything; return its result.
    with contextlib.redirect_stdout(io.StringIO()):
        return function(*args, **kwargs)


def suggestion_with(game, card):
    # A suggestion made of the envelope's cards, with `card` swapped into its own category.
    triple = dict(game.solution)
    triple[CATEGORY_OF[card]] = card
    return (triple["character"], triple["weapon"], triple["room"])


def run_part2_tests():
    # Knowledge base: the three inference examples from the Part 2 brief
    players = ["Miss Scarlett", "Colonel Mustard", "Mrs. White", "Reverend Green"]
    sizes = {"Miss Scarlett": 5, "Colonel Mustard": 5, "Mrs. White": 4, "Reverend Green": 4}
    hand = ["Reverend Green", "Candlestick", "Conservatory", "Dining Room"]
    suggestion = ("Colonel Mustard", "Revolver", "Study")

    kb = KnowledgeBase("Mrs. White", players, sizes, hand)
    kb.record_suggestion("Miss Scarlett", suggestion, [], "Colonel Mustard")
    assert [(p, c) for p, c, _ in kb.at_least_one] == [("Colonel Mustard", frozenset(suggestion))]

    kb = KnowledgeBase("Mrs. White", players, sizes, hand)
    kb.record_suggestion("Miss Scarlett", suggestion, ["Colonel Mustard", "Mrs. White", "Reverend Green"], None)
    for card in suggestion:
        assert kb.possible[card] == {"Miss Scarlett", ENVELOPE}     # only the suggester or the envelope

    kb = KnowledgeBase("Mrs. White", players, sizes, hand)
    kb.record_suggestion("Colonel Mustard", ("Professor Plum", "Revolver", "Study"), ["Mrs. White", "Reverend Green"], "Miss Scarlett")
    kb.record_suggestion("Mrs. White", suggestion, [], "Reverend Green")
    assert kb.owner_of("Colonel Mustard") == "Reverend Green"        # Green must hold Mustard

    # Nobody refutes MY suggestion: the cards I don't hold must be in the envelope
    kb = KnowledgeBase("Mrs. White", players, sizes, hand)
    kb.record_suggestion("Mrs. White", ("Professor Plum", "Rope", "Conservatory"), ["Reverend Green", "Miss Scarlett", "Colonel Mustard"], None)
    assert kb.owner_of("Professor Plum") == ENVELOPE and kb.owner_of("Rope") == ENVELOPE
    assert kb.candidates("character") == ["Professor Plum"] and kb.candidates("weapon") == ["Rope"]

    # A wrong accusation: if two of its cards are in the envelope, the third is not
    kb.record_wrong_accusation("Miss Scarlett", ("Professor Plum", "Rope", "Study"))
    assert "Study" not in kb.candidates("room")

    # Hand sizes: once all of a player's cards are known, everything else is ruled out for them
    mine = ["Miss Scarlett", "Colonel Mustard", "Mrs. White", "Candlestick", "Dagger", "Lead Pipe", "Kitchen", "Ballroom", "Conservatory"]
    theirs = ["Reverend Green", "Mrs. Peacock", "Revolver", "Rope", "Dining Room", "Billiard Room", "Library", "Lounge", "Hall"]
    kb = KnowledgeBase("Mrs. White", ["Mrs. White", "Reverend Green"], {"Mrs. White": 9, "Reverend Green": 9}, mine)
    for card in theirs:
        kb.record_suggestion("Mrs. White", (card, "Dagger", "Kitchen"), [], "Reverend Green", shown_card=card)
    assert kb.solution() == ("Professor Plum", "Wrench", "Study")

    # Contradictions are detected (being shown a card I hold is impossible)
    kb = KnowledgeBase("Mrs. White", players, sizes, hand)
    try:
        kb.record_suggestion("Mrs. White", ("Reverend Green", "Rope", "Hall"), [], "Reverend Green", shown_card="Reverend Green")
        assert False, "contradiction not detected"
    except KnowledgeError:
        pass

    # Accusations: wrong -> eliminated but still refutes; correct -> wins and ends the game
    g = CluedoGame([(c, True) for c in CHARACTERS[:3]], seed=7)
    scarlett, mustard, white = g.players
    wrong = next((c, w, r) for c in CHARACTERS for w in WEAPONS for r in ("Kitchen", "Hall") if (c, w, r) != g.solution_tuple())
    assert quietly(g.resolve_accusation, scarlett, wrong) is False
    assert scarlett.eliminated and not g.game_over and g.active_players() == [mustard, white]
    card = scarlett.hand[0]
    assert quietly(g._refute, white, suggestion_with(g, card)) == ("Miss Scarlett", card)   # still refutes
    assert quietly(g.resolve_accusation, mustard, g.solution_tuple()) is True
    assert g.game_over and g.winner is mustard

    # Last player remaining wins by default
    g = CluedoGame([(c, True) for c in CHARACTERS[:3]], seed=8)
    wrong = next((c, w, r) for c in CHARACTERS for w in WEAPONS for r in ("Kitchen", "Hall") if (c, w, r) != g.solution_tuple())
    quietly(g.resolve_accusation, g.players[0], wrong)
    quietly(g.resolve_accusation, g.players[1], wrong)
    assert g.game_over and g.winner is g.players[2]

    # Eliminated players never take another turn
    g = CluedoGame([(c, True) for c in CHARACTERS[:3]], seed=9)
    g.players[0].eliminated = True
    with contextlib.redirect_stdout(io.StringIO()) as out:
        g.play(max_turns=6)
    assert not re.search(rf"Turn \d+: {g.players[0].character} ", out.getvalue())
    assert re.search(rf"Turn \d+: {g.players[1].character} ", out.getvalue())

    # Game log privacy: only the suggester and the refuter see which card was shown
    g = CluedoGame([("Miss Scarlett", False), ("Colonel Mustard", True), ("Mrs. White", True)], seed=1)
    card = g.players[1].hand[0]
    assert quietly(g._refute, g.players[0], suggestion_with(g, card)) == ("Colonel Mustard", card)
    # The suggester sees the card
    assert f"showed you {card}" in g.log_text(g.players[0])
    # The refuter sees it too
    assert f"You showed {card}" in g.log_text(g.players[1])
    # Nobody else learns which card
    assert "showed you" not in g.log_text(g.players[2])
    assert "You showed" not in g.log_text(g.players[2])

    # A human can accuse by typing ACCUSE at the roll prompt (scripted keyboard input)
    g = CluedoGame([("Miss Scarlett", False), ("Colonel Mustard", True)], seed=3)
    answers = iter(["ACCUSE", g.solution["character"], g.solution["weapon"], g.solution["room"], "y"])
    real_input = builtins.input
    builtins.input = lambda prompt="": next(answers)
    try:
        winner = quietly(g.play, max_turns=10)
    finally:
        builtins.input = real_input
    assert winner is g.players[0] and g.turn_number == 1

    # A human can also accuse from the move prompt, after rolling
    g = CluedoGame([("Miss Scarlett", False), ("Colonel Mustard", True)], seed=3)
    answers = iter(["", "ACCUSE", g.solution["character"], g.solution["weapon"], g.solution["room"], "y"])
    builtins.input = lambda prompt="": next(answers)
    try:
        winner = quietly(g.play, max_turns=10)
    finally:
        builtins.input = real_input
    assert winner is g.players[0] and g.turn_number == 1

    # Suggestions: the room may be typed too, but only the room the player is in is accepted
    g = CluedoGame([("Miss Scarlett", False), ("Colonel Mustard", True)], seed=3)
    answers = iter(["Plum, Rope, Kitchen", "Plum, Rope, Study", "Plum, Rope"])
    builtins.input = lambda prompt="": next(answers)
    try:
        assert quietly(g.players[0].choose_suggestion, g, "Study") == ("Professor Plum", "Rope")
        assert quietly(g.players[0].choose_suggestion, g, "Study") == ("Professor Plum", "Rope")
    finally:
        builtins.input = real_input

    # Shared screen: with two humans, private moments wait for Enter; with one human they don't
    g = CluedoGame([("Miss Scarlett", False), ("Colonel Mustard", False), ("Mrs. White", True)], seed=4)
    prompts = []
    builtins.input = lambda prompt="": prompts.append(prompt) or "1"
    try:
        card = g.players[1].hand[0]
        quietly(g._refute, g.players[0], suggestion_with(g, card))
    finally:
        builtins.input = real_input
    # Refuter: look away + hide; suggester: look away + hide
    assert sum(">>>" in p for p in prompts) == 4
    assert not CluedoGame([("Miss Scarlett", False), ("Mrs. White", True)], seed=4).shared_screen

    # Shared screen: a human's cards are shown only after everyone else is asked to look away
    g = CluedoGame([("Miss Scarlett", False), ("Colonel Mustard", False)], seed=4)
    prompts = []
    builtins.input = lambda prompt="": prompts.append(prompt) or "QUIT"
    try:
        with contextlib.redirect_stdout(io.StringIO()) as out:
            g.play()
    finally:
        builtins.input = real_input
    assert prompts[0].strip().startswith(">>> Miss Scarlett only: see your cards")
    assert "Your cards:" not in out.getvalue()

    # Rule 6: a player's last unknown card must be common to every card set they have refuted
    six = ["Miss Scarlett", "Colonel Mustard", "Mrs. White", "Reverend Green", "Mrs. Peacock", "Professor Plum"]
    kb = KnowledgeBase("Mrs. White", six, {p: 3 for p in six}, ["Reverend Green", "Candlestick", "Conservatory"])
    kb.record_suggestion("Mrs. White", ("Mrs. Peacock", "Dagger", "Hall"), ["Reverend Green", "Mrs. Peacock"], "Professor Plum", shown_card="Dagger")
    kb.record_suggestion("Mrs. White", ("Mrs. Peacock", "Rope", "Hall"), ["Reverend Green", "Mrs. Peacock"], "Professor Plum", shown_card="Rope")
    kb.record_suggestion("Miss Scarlett", ("Colonel Mustard", "Wrench", "Study"), ["Colonel Mustard", "Mrs. White", "Reverend Green", "Mrs. Peacock"], "Professor Plum")
    kb.record_suggestion("Colonel Mustard", ("Miss Scarlett", "Revolver", "Study"), ["Mrs. White", "Reverend Green", "Mrs. Peacock"], "Professor Plum")
    assert kb.owner_of("Study") == "Professor Plum"

    # Complete AI games: AI players only accuse when certain, so they are never wrong
    for seed in range(20):
        g = CluedoGame([(c, True) for c in CHARACTERS[:2 + seed % 5]], seed=seed)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            winner = g.play(max_turns=3000)
        assert winner is not None and "WRONG!" not in out.getvalue(), f"seed {seed}"
        assert winner.kb.solution() == g.solution_tuple()


def run_self_tests():
    b = Board(BOARD_MAP, ROOM_CODES, START_POSITIONS, SECRET_PASSAGES)

    # Parsing
    assert parse_move_command("UP 2, RIGHT 3") == [("UP", 2), ("RIGHT", 3)]
    assert parse_move_command("u2 l1") == [("UP", 2), ("LEFT", 1)]
    assert parse_move_command("down") == [("DOWN", 1)]
    assert parse_move_command("jump 3") is None
    assert parse_move_command("") is None
    assert match_option("mustard", CHARACTERS) == "Colonel Mustard"
    assert match_option("3", WEAPONS) == "Lead Pipe"
    # Ambiguous -> None
    assert match_option("mrs", CHARACTERS) is None

    # Move Validation (Miss Scarlett)
    scarlett = START_POSITIONS["Miss Scarlett"]
    assert validate_move(b, scarlett, [("UP", 1)], 1, set()).ok
    # Lounge wall
    assert not validate_move(b, scarlett, [("LEFT", 1)], 1, set()).ok
    # Off the board
    assert not validate_move(b, scarlett, [("DOWN", 1)], 1, set()).ok
    # More than the roll
    assert not validate_move(b, scarlett, [("UP", 4)], 3, set()).ok
    # Must use the full roll
    assert not validate_move(b, scarlett, [("UP", 1)], 3, set()).ok
    assert validate_move(b, scarlett, [("UP", 1)], 3, set(), exact=False).ok
    # Blocked by a token
    assert not validate_move(b, scarlett, [("UP", 1)], 1, {(23, 7)}).ok
    # Lounge door is just below
    entered = validate_move(b, (18, 5), [("DOWN", 3)], 6, set())
    assert entered.ok and entered.room == "Lounge" and entered.steps_used == 1
    assert not validate_move(b, (18, 5), [("DOWN", 1)], 6, set(), banned_room="Lounge").ok

    # Setup: envelope and dealing
    for players in range(MIN_PLAYERS, MAX_PLAYERS + 1):
        g = CluedoGame(CHARACTERS[:players], seed=players)
        cats = sorted(CATEGORY_OF[card] for card in g.solution.values())
        assert cats == ["character", "room", "weapon"]
        dealt = [card for p in g.players for card in p.hand]
        assert len(dealt) == 18 and len(set(dealt)) == 18
        assert not set(dealt) & set(g.solution.values())
        sizes = [len(p.hand) for p in g.players]
        assert max(sizes) - min(sizes) <= 1
        assert len(set(g.weapon_location.values())) == len(WEAPONS)

    # Suggestions move tokens
    g = CluedoGame(["Miss Scarlett", "Colonel Mustard", "Mrs. White"], seed=5)
    g.token_location["Miss Scarlett"] = "Kitchen"
    with contextlib.redirect_stdout(io.StringIO()):
        g.move_tokens_for_suggestion("Colonel Mustard", "Rope", "Kitchen")
    assert g.token_location["Colonel Mustard"] == "Kitchen"
    assert g.weapon_location["Rope"] == "Kitchen"
    assert g.player_for("Colonel Mustard").moved_by_suggestion

    # Refutation order: the first player to the suggester's left with a match shows it
    g = CluedoGame(["Miss Scarlett", "Colonel Mustard", "Mrs. White", "Reverend Green"], seed=1)
    # Four humans would get "look away" screens that wait for Enter; this test only checks the order
    g.shared_screen = False
    scarlett, mustard, white, green = g.players
    scarlett.hand, mustard.hand = ["Dagger"], ["Rope"]
    white.hand, green.hand = ["Kitchen"], ["Wrench"]
    with contextlib.redirect_stdout(io.StringIO()):
        result = g._refute(mustard, ("Mrs. White", "Wrench", "Kitchen"))
    # White (next after Mustard) refutes, not Green
    assert result == ("Mrs. White", "Kitchen")
    assert mustard.seen == {"Kitchen": "Mrs. White"}
    with contextlib.redirect_stdout(io.StringIO()):
        result = g._refute(white, ("Professor Plum", "Revolver", "Hall"))
    # Nobody holds any of these
    assert result is None

    run_part2_tests()
    print("All self-tests passed.")


if __name__ == "__main__":
    run_self_tests()
