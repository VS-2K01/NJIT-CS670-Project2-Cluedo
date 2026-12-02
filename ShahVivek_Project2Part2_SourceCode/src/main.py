# Vivek Shah - CS 670 - Project 2 Part 2

# main.py - Entry point for Cluedo Part 2.

# Asks how many players (2-6), which character each one uses, and whether each is a Human or an AI player. Then asks whether to show the AI players' reasoning (useful for demos, but it reveals what they know), and starts the game. Human players share one screen and take turns at the keyboard.

# Run with: python main.py

from config import MIN_PLAYERS, MAX_PLAYERS
from cards import CHARACTERS
from input_utils import GameQuit, read_line, match_option, numbered
from game import CluedoGame


def ask_number(prompt, low, high):
    # Ask until the user types a whole number between low and high.
    while True:
        raw = read_line(prompt)
        if raw.isdigit() and low <= int(raw) <= high:
            return int(raw)
        print(f"   Please enter a whole number from {low} to {high}.")


def ask_choice(prompt, choices, default):
    # Ask until the answer starts with one of `choices` (e.g. "H" or "A"); Enter picks the default.
    while True:
        answer = read_line(prompt).upper() or default
        for choice in choices:
            if answer.startswith(choice):
                return choice
        print(f"   Please type {' or '.join(choices)}.")


def configure_players():
    # Interactive setup. Returns (list of (character, is_ai) pairs, show_ai_reasoning).
    print("=" * 64)
    print("  CLUEDO - Part 2 (text edition with AI players)")
    print("=" * 64)
    print("Type QUIT at any prompt to stop.\n")
    count = ask_number(f"How many players ({MIN_PLAYERS}-{MAX_PLAYERS})? ", MIN_PLAYERS, MAX_PLAYERS)

    specs = []
    chosen = []
    for seat in range(1, count + 1):
        # Always number the full list, so each character keeps the same number (1 = Miss Scarlett ... 6 = Professor Plum).
        print(f"\nPlayer {seat}, choose a character:  {numbered(CHARACTERS)}")
        if chosen:
            print("   Already taken: " + ", ".join(chosen))
        while True:
            character = match_option(read_line("Character (number or name): "), CHARACTERS)
            if character and character not in chosen:
                break
            if character:
                print(f"   {character} is already taken - pick another character.")
            else:
                print("   Not recognized - pick one from the list above.")
        chosen.append(character)

        # Player 1 defaults to Human, everyone else to AI (just press Enter).
        default = "H" if seat == 1 else "A"
        kind = ask_choice(f"Is {character} a Human or an AI player? (H/A) [{default}]: ", ("H", "A"), default)
        specs.append((character, kind == "A"))

    show = False
    if any(is_ai for _, is_ai in specs):
        answer = ask_choice("\nShow the AI players' reasoning on screen? It reveals what they know - good for demos, not for a fair game. (y/N): ", ("Y", "N"), "N")
        show = answer == "Y"
    return specs, show


def main(seed=None):
    # Configure players, then play.
    try:
        specs, show_ai_reasoning = configure_players()
    except GameQuit:
        print("Setup canceled.")
        return None
    game = CluedoGame(specs, seed=seed, show_ai_reasoning=show_ai_reasoning)
    return game.play()


if __name__ == "__main__":
    main()
