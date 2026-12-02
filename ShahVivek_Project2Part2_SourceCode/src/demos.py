# Vivek Shah - CS 670 - Project 2 Part 2

# demos.py - Repeatable demonstrations of the game's features (no typing needed).

# Each function sets up a scenario with fixed cards, runs it through the real game engine and prints the result. They are used in the notebook and are handy for the documentation's testing screenshots:
#   demo_movement() - valid and invalid moves
#   demo_refutations() - a specific card shown, the refuter choosing between cards, only one card to refute, nobody able to refute
#   demo_inference_examples() - the three inference examples from the Part 2 brief, worked by the knowledge base
#   demo_accusations() - correct accusation (win), incorrect accusation (elimination), last player remaining
#   demo_ai_game() - a full game between AI players with their reasoning printed

# Run with: python demos.py

from cards import ALL_CARDS
from board_layout import BOARD_MAP, ROOM_CODES, START_POSITIONS, SECRET_PASSAGES
from board import Board
from input_utils import parse_move_command, validate_move
from knowledge import KnowledgeBase
from game import CluedoGame


def banner(title):
    # Print a section heading.
    print("\n" + "#" * 72)
    print(f"#  {title}")
    print("#" * 72)


def rigged_game(hands, solution, humans=(), show_ai_reasoning=False):
    # A game whose cards are chosen by hand: hands = {character: [cards]}, solution = (character, weapon, room).
    # Characters listed in `humans` are human players; everyone else is an AI player.
    dealt = [card for cards in hands.values() for card in cards]
    assert sorted(dealt + list(solution)) == sorted(ALL_CARDS), "every card must be dealt or in the envelope"
    game = CluedoGame([(character, character not in humans) for character in hands], seed=0,
                      show_ai_reasoning=show_ai_reasoning)
    game.solution = dict(zip(("character", "weapon", "room"), solution))
    for player in game.players:
        player.hand = list(hands[player.character])
        # Rebuild AI knowledge for the new hand
        player.start_game(game)
    return game


# The same fixed deal is used by several demos (4 players: 5, 5, 4, 4 cards).
HANDS = {
    "Miss Scarlett":   ["Colonel Mustard", "Rope", "Kitchen", "Hall", "Wrench"],
    "Colonel Mustard": ["Mrs. White", "Dagger", "Ballroom", "Library", "Lounge"],
    "Mrs. White":      ["Reverend Green", "Candlestick", "Conservatory", "Dining Room"],
    "Reverend Green":  ["Mrs. Peacock", "Revolver", "Billiard Room", "Miss Scarlett"],
}
SOLUTION = ("Professor Plum", "Lead Pipe", "Study")


def demo_movement():
    # Valid and invalid moves, checked by the same validate_move the game uses.
    banner("MOVEMENT TESTS - valid and invalid moves (Miss Scarlett starts at row 24, col 7)")
    board = Board(BOARD_MAP, ROOM_CODES, START_POSITIONS, SECRET_PASSAGES)
    scarlett = START_POSITIONS["Miss Scarlett"]
    cases = [
        ("Valid: UP 3 with a roll of 3", scarlett, "UP 3", 3, set(), None),
        ("Invalid: LEFT 1 runs into the Lounge wall", scarlett, "LEFT 1", 1, set(), None),
        ("Invalid: DOWN 1 leaves the board", scarlett, "DOWN 1", 1, set(), None),
        ("Invalid: UP 5 with a roll of 3 (too many steps)", scarlett, "UP 5", 3, set(), None),
        ("Invalid: UP 1 with a roll of 3 (must use the whole roll)", scarlett, "UP 1", 3, set(), None),
        ("Invalid: UP 1 onto another player's square", scarlett, "UP 1", 1, {(23, 7)}, None),
        ("Valid: DOWN 3 from (18,5) enters the Lounge after 1 step", (18, 5), "DOWN 3", 6, set(), None),
        ("Invalid: re-entering the Lounge on the turn you left it", (18, 5), "DOWN 1", 6, set(), "Lounge"),
    ]
    for label, start, command, roll, occupied, banned in cases:
        result = validate_move(board, start, parse_move_command(command), roll, occupied, banned_room=banned)
        print(f"{'OK ' if result.ok else 'NO '} {label:<58} -> {result.message}")
    print("Unreadable input:", repr("fly north"), "->", parse_move_command("fly north"),
          "(the game asks again instead of crashing)")


def demo_refutations():
    # Refutation cases: one card to show, a choice of cards, refutation order, and nobody able to refute.
    banner("SUGGESTION AND REFUTATION SCENARIOS (Miss Scarlett is human; the others are AI)")
    game = rigged_game(HANDS, SOLUTION, humans=("Miss Scarlett",))
    scarlett = game.player_for("Miss Scarlett")
    cases = [
        ("Only one card to refute: Mustard holds just one of the three (Dagger), so he must show it",
         ("Professor Plum", "Dagger", "Study")),
        ("The refuter chooses: Mustard holds two of the three (Mrs. White, Ballroom) and picks one",
         ("Mrs. White", "Lead Pipe", "Ballroom")),
        ("Order: Mustard and White cannot refute, so Green (third in line) shows a card",
         ("Professor Plum", "Revolver", "Study")),
        ("Nobody can refute (these are the envelope cards)",
         SOLUTION),
    ]
    for title, suggestion in cases:
        print(f"\n--- {title}")
        print(f'Miss Scarlett suggests: {", ".join(suggestion)}')
        game.move_tokens_for_suggestion(suggestion[0], suggestion[1], suggestion[2])
        game._refute(scarlett, suggestion)
    print("\nThe card shown only appears in the [Message for ...] line; everyone else just sees that a card was shown.")
    print("\nThe game log after these suggestions, as Miss Scarlett sees it (type LOG in a game):")
    print(game.log_text(scarlett))


def demo_inference_examples():
    # The three inference examples from the Part 2 brief, worked by the knowledge base.
    banner("AI INFERENCE - the three examples from the Part 2 brief")
    players = list(HANDS)
    sizes = {p: len(cards) for p, cards in HANDS.items()}
    me = "Mrs. White"
    suggestion = ("Colonel Mustard", "Revolver", "Study")

    print("\nExample 1: Player A (Scarlett) suggests Mustard, Revolver, Study and Player B (Mustard) shows a card.")
    kb = KnowledgeBase(me, players, sizes, HANDS[me])
    for line in kb.record_suggestion("Miss Scarlett", suggestion, passes=[], refuter="Colonel Mustard"):
        print("   AI:", line)

    print("\nExample 2: Player A (Scarlett) suggests Mustard, Revolver, Study and nobody can refute.")
    kb = KnowledgeBase(me, players, sizes, HANDS[me])
    for line in kb.record_suggestion("Miss Scarlett", suggestion,
                                     passes=["Colonel Mustard", "Mrs. White", "Reverend Green"], refuter=None):
        print("   AI:", line)
    print("   Where each card could still be:")
    for card in suggestion:
        print(f"      {card:<16} {sorted(kb.possible[card])}")

    print("\nExample 3: the AI (White) asks Mustard, Revolver, Study; only Player B (Green) refutes,")
    print("           and the AI already knows Green holds neither Revolver nor Study.")
    kb = KnowledgeBase(me, players, sizes, HANDS[me])
    kb.record_suggestion("Colonel Mustard", ("Professor Plum", "Revolver", "Study"),
                         passes=["Mrs. White", "Reverend Green"], refuter="Miss Scarlett")
    kb.take_new_deductions()
    print("   Earlier: Green could not refute Plum, Revolver, Study -> Green holds none of them.")
    for line in kb.record_suggestion(me, suggestion, passes=[], refuter="Reverend Green"):
        print("   AI:", line)


def demo_accusations():
    # A wrong accusation (elimination, still refuting), a correct accusation, and the last player remaining.
    banner("ACCUSATIONS - correct, incorrect (elimination) and last player remaining")

    print("\n--- Incorrect accusation: Colonel Mustard is eliminated")
    game = rigged_game(HANDS, SOLUTION, humans=("Miss Scarlett",))
    mustard = game.player_for("Colonel Mustard")
    game.resolve_accusation(mustard, ("Mrs. Peacock", "Rope", "Kitchen"))
    print("Active players now:", ", ".join(p.character for p in game.active_players()))
    print("Mustard can no longer move or suggest, but must still refute. Scarlett suggests White, Lead Pipe, Ballroom:")
    game._refute(game.player_for("Miss Scarlett"), ("Mrs. White", "Lead Pipe", "Ballroom"))

    print("\n--- Correct accusation: Mrs. White wins and the game ends immediately")
    game.resolve_accusation(game.player_for("Mrs. White"), SOLUTION)
    print("Game over:", game.game_over, "| winner:", game.winner.character)

    print("\n--- Last player remaining: everyone else accuses wrongly")
    game = rigged_game(HANDS, SOLUTION)
    for name in ("Miss Scarlett", "Colonel Mustard", "Mrs. White"):
        game.resolve_accusation(game.player_for(name), ("Mrs. Peacock", "Rope", "Kitchen"))
    print("Game over:", game.game_over, "| winner:", game.winner.character if game.winner else None)


def demo_ai_game(seed=2024, players=("Miss Scarlett", "Colonel Mustard", "Mrs. White", "Professor Plum")):
    # A complete game between AI players with their reasoning printed; returns the winner.
    banner(f"FULL AI GAME with reasoning shown (seed {seed})")
    game = CluedoGame([(name, True) for name in players], seed=seed, show_ai_reasoning=True)
    winner = game.play(max_turns=500)
    if winner is not None and winner.is_ai:
        print(f"\nThe winner's final clue sheet:\n{winner.kb.clue_sheet()}")
    return winner


if __name__ == "__main__":
    demo_movement()
    demo_refutations()
    demo_inference_examples()
    demo_accusations()
    demo_ai_game()
