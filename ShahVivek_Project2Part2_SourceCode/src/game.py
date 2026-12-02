# Vivek Shah - CS 670 - Project 2 Part 2

# game.py - The game engine.

# GameSetup builds a new game and tracks the state:
#  Players sorted into turn order (Scarlett, Mustard, White, Green, Peacock, Plum); each one is a HumanPlayer or an AIPlayer
#  All six character tokens on their start squares, even characters nobody plays
#  Weapons in six different random rooms
#  The envelope: one random card from each category (_select_solution)
#  The other 18 cards shuffled and dealt round-robin; some players may get one extra (_deal_cards)
#  A token's location is a room name (str) or a hallway square (row, col)
#  The game log: every suggestion, refutation and accusation, plus private notes (the cards shown to each player)

# CluedoGame adds the rules of play:
#  play(): turns in a fixed order, skipping eliminated players, until someone wins, everyone is eliminated, or QUIT; then reveals the envelope
#  movement: roll one die in a hallway; in a room, ROLL to leave by a door (1 step), take a secret passage with no roll, STAY if a suggestion moved you there, or PASS
#  suggestions: forced on entering a room; the suggested character and weapon move into the room
#  refutation: from the next player in turn order; the first player with a match shows ONE card (they choose which); the card is printed only in a line addressed to the suggester. Every player is then told what happened (observe_suggestion), which is how AI players learn.
#  accusations: at the start of a turn (type ACCUSE) or at the end of it. Correct = win immediately; wrong = eliminated (no more moving, suggesting or winning, but still refutes)

import random

from config import DIE_SIDES, REQUIRE_EXACT_ROLL, MIN_PLAYERS, MAX_PLAYERS, LAST_PLAYER_WINS, SHOW_AI_REASONING
from cards import CHARACTERS, WEAPONS, ROOMS, ALL_CARDS, TOKEN_SYMBOL
from board_layout import BOARD_MAP, ROOM_CODES, START_POSITIONS, SECRET_PASSAGES
from board import Board
from input_utils import GameQuit, validate_move, format_steps, path_to_steps, read_line, clear_screen
from player import HumanPlayer
from ai_player import AIPlayer

# Returned by the movement phase when a player chooses to accuse instead of moving.
ACCUSE = "ACCUSE"


class GameSetup:
    # Creates a new game (envelope, deal, tokens) and offers helpers to inspect the state.

    def __init__(self, player_specs, seed=None, show_ai_reasoning=SHOW_AI_REASONING):
        # player_specs - one entry per player: a character name (human) or a (character name, is_ai) pair
        # seed - optional number for repeatable dice/shuffles
        # show_ai_reasoning - print what AI players deduce and why (for demos; reveals their knowledge)
        specs = [(spec, False) if isinstance(spec, str) else tuple(spec) for spec in player_specs]
        characters = [character for character, _ in specs]
        if not MIN_PLAYERS <= len(characters) <= MAX_PLAYERS:
            raise ValueError(f"Cluedo needs {MIN_PLAYERS}-{MAX_PLAYERS} players.")
        if len(set(characters)) != len(characters):
            raise ValueError("Each player must use a different character.")

        self.rng = random.Random(seed)
        self.show_ai_reasoning = show_ai_reasoning
        self.board = Board(BOARD_MAP, ROOM_CODES, START_POSITIONS, SECRET_PASSAGES)

        # Players take turns in the classic order: Scarlett, Mustard, White, Green, Peacock, Plum.
        ordered = sorted(specs, key=lambda spec: CHARACTERS.index(spec[0]))
        self.players = [AIPlayer(character, self.rng) if is_ai else HumanPlayer(character)
                        for character, is_ai in ordered]

        # Where every token is: a room name (str) or a hallway square (row, col).
        # All six characters are on the board
        self.token_location = dict(START_POSITIONS)
        # Weapon -> Room name
        self.weapon_location = {}
        # The confidential envelope
        self.solution = {}
        self.turn_number = 0
        self.winner = None
        self.game_over = False
        # Game log entries: (turn number, text, private_to) - private_to is None for public entries
        self.events = []
        # With two or more humans sharing the screen, private moments get a "look away" screen
        self.shared_screen = sum(p.is_human for p in self.players) > 1

        self._place_weapons()
        self._select_solution()
        self._deal_cards()
        for player in self.players:
            # AI players build their knowledge base here
            player.start_game(self)

    # Setup Steps
    def _place_weapons(self):
        # Put each weapon in a different random room.
        for weapon, room in zip(WEAPONS, self.rng.sample(ROOMS, len(WEAPONS))):
            self.weapon_location[weapon] = room

    def _select_solution(self):
        # Secretly choose one character, one weapon and one room for the envelope.
        self.solution = {
            "character": self.rng.choice(CHARACTERS),
            "weapon": self.rng.choice(WEAPONS),
            "room": self.rng.choice(ROOMS),
        }

    def _deal_cards(self):
        # Shuffle the remaining 18 cards and deal them round-robin (some may get one extra).
        deck = [card for card in ALL_CARDS if card not in self.solution.values()]
        self.rng.shuffle(deck)
        for i, card in enumerate(deck):
            self.players[i % len(self.players)].receive_card(card)

    # Helper Functions
    def roll_die(self):
        return self.rng.randint(1, DIE_SIDES)

    @staticmethod
    def is_in_room(location):
        # Rooms are stored as names (str); hallway squares as (row, col) tuples.
        return isinstance(location, str)

    def location_of(self, player):
        return self.token_location[player.character]

    def describe_location(self, location):
        if self.is_in_room(location):
            return f"the {location}"
        return f"the hallway at row {location[0]}, col {location[1]}"

    def occupied_squares(self, exclude=None):
        # Hallway squares holding a token (optionally ignoring one character's own token).
        return {
            loc for name, loc in self.token_location.items()
            if name != exclude and not self.is_in_room(loc)
        }

    def player_for(self, character):
        # The Player controlling a character, or None if nobody is playing that character.
        for player in self.players:
            if player.character == character:
                return player
        return None

    def active_players(self):
        # Players who have not been eliminated.
        return [p for p in self.players if not p.eliminated]

    def solution_tuple(self):
        return (self.solution["character"], self.solution["weapon"], self.solution["room"])

    def hand_screen_to(self, player, reason):
        # Before private information appears, ask everyone except `player` to look away.
        if self.shared_screen and player.is_human:
            read_line(f"\n>>> {player.character} only: {reason}. Everyone else look away, then press Enter... ")

    def hide_screen(self, player):
        # Afterwards, clear the private information off the screen before it is passed back.
        if self.shared_screen and player.is_human:
            read_line(f">>> {player.character}, press Enter to hide this and pass the screen back... ")
            clear_screen()

    def message_for(self, player, text):
        # Print a line addressed to one player (e.g. the card they were shown).
        # An AI player's private messages are hidden unless its reasoning is being shown,
        # otherwise a human at the screen would see cards they're not entitled to.
        if player.is_human or self.show_ai_reasoning:
            print(f"   [Message for {player.character}] {text}")

    # Game log (information tracking for human players)
    def log_public(self, text):
        self.events.append((self.turn_number, text, None))

    def log_private(self, player, text):
        self.events.append((self.turn_number, text, player.character))

    def log_text(self, player):
        # Everything this player is allowed to see: public entries plus their own private ones.
        lines = [f"Game log for {player.character} (private entries are marked *):"]
        visible = [(turn, text, private_to) for turn, text, private_to in self.events
                   if private_to is None or private_to == player.character]
        if not visible:
            lines.append("   Nothing has happened yet.")
        for turn, text, private_to in visible:
            lines.append(f"   Turn {turn:>3}{' *' if private_to else '  '} {text}")
        return "\n".join(lines)

    def routes_to_rooms(self, start, max_steps, banned_room=None, exclude_character=None):
        # Rooms reachable within max_steps, with the shortest route to each (used for hints).
        blocked = self.occupied_squares(exclude=exclude_character)
        routes = []
        for room in ROOMS:
            if room == banned_room:
                continue
            path = self.board.shortest_path(start, {room}, blocked)
            if path and len(path) <= max_steps:
                routes.append((room, len(path), path_to_steps(start, path)))
        return sorted(routes, key=lambda route: route[1])

    def render_board(self):
        # The map with hallway tokens drawn on it, plus what's inside each room.
        hallway_tokens = {
            loc: TOKEN_SYMBOL[name]
            for name, loc in self.token_location.items()
            if not self.is_in_room(loc)
        }
        lines = [self.board.render(hallway_tokens), ""]
        lines.append("Tokens: " + "  ".join(f"{TOKEN_SYMBOL[n]}={n}" for n in CHARACTERS))
        lines.append("Rooms:  " + "  ".join(f"{code}={name}" for code, name in ROOM_CODES.items()))
        lines.append("        (lowercase letter = door, X = center, . = hallway)")
        lines.append("Inside the rooms:")
        for room in ROOMS:
            people = [n for n, loc in self.token_location.items() if loc == room]
            weapons = [w for w, loc in self.weapon_location.items() if loc == room]
            if people or weapons:
                lines.append(f"   {room:<14} " + ", ".join(people + weapons))
        return "\n".join(lines)


class CluedoGame(GameSetup):
    # Full game: GameSetup's state plus the rules for each turn.

    # Main Loop
    def play(self, max_turns=None):
        # Take turns in order until someone wins, everyone is eliminated, or QUIT is typed.
        # Returns the winning Player, or None.
        self._print_welcome()
        seat = 0
        try:
            while not self.game_over:
                if max_turns is not None and self.turn_number >= max_turns:
                    print(f"\nStopping: the turn limit of {max_turns} was reached.")
                    break
                player = self.players[seat % len(self.players)]
                seat += 1
                if player.eliminated:
                    # Eliminated players never take another turn.
                    continue
                self.turn_number += 1
                self.take_turn(player)
        except GameQuit:
            print("\nGame stopped. Thanks for playing!")

        s = self.solution
        print(f"\nThe envelope contained: {s['character']}, with the {s['weapon']}, in the {s['room']}.")
        return self.winner

    def _print_welcome(self):
        # Opening banner: turn order and how many cards each player was dealt.
        print("=" * 64)
        print("  A murder has been committed in the mansion!")
        print("  One character, one weapon and one room are sealed in the envelope.")
        print("=" * 64)
        print("Turn order: " + "  ->  ".join(f"{p.character} ({p.kind})" for p in self.players))
        for p in self.players:
            print(f"   {p.character} was dealt {len(p.hand)} cards.")

    def take_turn(self, player):
        # One full turn: optional accusation, movement, suggestion (if a room was entered), optional accusation.
        print("\n" + "=" * 64)
        print(f"Turn {self.turn_number}: {player.character} ({player.kind})")
        print("=" * 64)
        if player.is_human:
            if self.shared_screen:
                # Two or more humans share the screen: show this player's cards to them alone, then hide them
                self.hand_screen_to(player, "see your cards")
                print("Your cards: " + ", ".join(player.hand))
                self.hide_screen(player)
            print(self.render_board())
            print(f"\nYou are in {self.describe_location(self.location_of(player))}.")
            if not self.shared_screen:
                print("Your cards: " + ", ".join(player.hand))
            print("(Type BOARD, NOTES, LOG, HAND or HELP at any prompt - or QUIT to stop.)")
        else:
            print(f"{player.character} is in {self.describe_location(self.location_of(player))}.")
            if self.show_ai_reasoning:
                player.think(self, f"Possible solutions: {player.kb.summary()}.")

        # An accusation can be made at the start of the turn
        if player.accuses_at_start(self):
            self.accusation_phase(player, ready=True)
            return

        room_to_suggest_in = self.movement_phase(player)
        if room_to_suggest_in == ACCUSE:
            self.accusation_phase(player, ready=True)
            return
        if room_to_suggest_in:
            self.suggestion_phase(player, room_to_suggest_in)

        # The STAY option lasts one turn only
        player.moved_by_suggestion = False

        # An accusation can be made at the end of the turn, after the suggestion.
        self.accusation_phase(player)

    # Movement
    def movement_phase(self, player):
        # Move the player. Returns the room they must suggest in, ACCUSE, or None.
        location = self.location_of(player)
        if self.is_in_room(location):
            return self._turn_from_room(player, location)

        if player.wait_for_roll(self) == ACCUSE:
            return ACCUSE
        roll = self.roll_die()
        print(f"{player.character}, your roll is {roll}.")
        return self._walk(player, location, roll)

    def _turn_from_room(self, player, room):
        # A player starting in a room must roll to leave, or may use a secret passage.
        occupied = self.occupied_squares(exclude=player.character)
        free_doors = [(door, outside) for door, outside in self.board.doors_of(room) if outside not in occupied]
        passage = self.board.secret_passage_from(room)

        options = {}
        if free_doors:
            options["ROLL"] = "roll the die and leave through a door"
        else:
            print(f"   Every door out of the {room} is blocked by another token.")
        if passage:
            options["SECRET"] = f"take the secret passage to the {passage} (no roll needed)"
        if player.moved_by_suggestion:
            options["STAY"] = f"stay in the {room} and make a suggestion (you were moved here)"
        options["PASS"] = "stay here this turn (no suggestion)"
        options[ACCUSE] = "make a formal accusation (ends your turn)"

        action = player.choose_room_action(self, room, options)

        if action == ACCUSE:
            return ACCUSE
        if action == "SECRET":
            self.token_location[player.character] = passage
            print(f"{player.character} takes the secret passage from the {room} to the {passage}.")
            return passage
        if action == "STAY":
            print(f"{player.character} stays in the {room}.")
            return room
        if action == "PASS":
            print(f"{player.character} stays in the {room} this turn.")
            return None

        # ROLL: leaving a room always needs a dice roll.
        if player.wait_for_roll(self) == ACCUSE:
            return ACCUSE
        roll = self.roll_die()
        print(f"{player.character}, your roll is {roll}.")
        index = player.choose_exit_door(self, room, free_doors)
        door, outside = free_doors[index]
        # Stepping out costs 1 step
        self.token_location[player.character] = outside
        print(f"{player.character} leaves the {room} onto row {outside[0]}, col {outside[1]} (1 step used).")
        return self._walk(player, outside, roll - 1, banned_room=room)

    def _walk(self, player, start, steps_left, banned_room=None):
        # Ask for a hallway move until it's legal, then apply it. Returns the room entered, if any.
        if steps_left <= 0:
            return None
        occupied = self.occupied_squares(exclude=player.character)
        while True:
            choice = player.choose_move(self, start, steps_left, banned_room)
            if choice == ACCUSE:
                return ACCUSE
            if choice == "PASS":
                print(f"{player.character} stays at {self.describe_location(start)}.")
                return None
            result = validate_move(self.board, start, choice, steps_left, occupied,
                                   REQUIRE_EXACT_ROLL, banned_room)
            if result.ok:
                break
            # Explain, then ask again (AI moves are planned on the same board, so they are always legal)
            print("   Invalid move: " + result.message)

        if result.room:
            self.token_location[player.character] = result.room
            print(f"{player.character} moves {format_steps(choice)} and enters the {result.room}.")
            if result.steps_used < sum(count for _, count in choice):
                print("   (Movement ends as soon as you enter a room.)")
            return result.room

        self.token_location[player.character] = result.end
        print(f"{player.character} moves {format_steps(choice)} to row {result.end[0]}, col {result.end[1]}.")
        return None

    # Suggestions
    def suggestion_phase(self, player, room):
        # Ask for a suggestion, move the named tokens into the room, then ask the other players to refute.
        character, weapon = player.choose_suggestion(self, room)
        print(f'\n{player.character}: "I suggest it was {character}, with the {weapon}, in the {room}."')
        self.move_tokens_for_suggestion(character, weapon, room)
        self._refute(player, (character, weapon, room))

    def move_tokens_for_suggestion(self, character, weapon, room):
        # The suggested character and weapon are brought into the room immediately.
        if self.token_location[character] != room:
            self.token_location[character] = room
            print(f"   {character}'s token is moved into the {room}.")
            summoned = self.player_for(character)
            if summoned is not None:
                # They may suggest here next turn
                summoned.moved_by_suggestion = True
        if self.weapon_location[weapon] != room:
            self.weapon_location[weapon] = room
            print(f"   The {weapon} is moved into the {room}.")

    def _refute(self, suggester, suggestion):
        # Go around the table from the suggester's left until someone can show a card.
        # Eliminated players are still asked. Returns (refuter's character, card) or None.
        n = len(self.players)
        start = self.players.index(suggester)
        passes = []
        result = None
        for offset in range(1, n):
            other = self.players[(start + offset) % n]
            matching = [card for card in suggestion if card in other.hand]
            if not matching:
                print(f"   {other.character} cannot refute.")
                passes.append(other.character)
                continue
            self.hand_screen_to(other, f"choose a card to show {suggester.character}")
            card = other.choose_card_to_show(self, matching, suggester)
            self.hide_screen(other)
            print(f"   {other.character} shows a card to {suggester.character}.")
            self.hand_screen_to(suggester, f"see the card {other.character} showed you")
            self.message_for(suggester, f"{other.character} showed you: {card}")
            self.hide_screen(suggester)
            suggester.observe_shown_card(card, other.character)
            result = (other.character, card)
            break
        else:
            print("   Nobody could refute the suggestion!")

        # Public log entry: who suggested what, who couldn't refute, who showed a card.
        names = ", ".join(suggestion)
        parts = [f"{suggester.character} suggested {names}."]
        if passes:
            parts.append(f"Could not refute: {', '.join(passes)}.")
        parts.append(f"{result[0]} showed a card." if result else "Nobody could refute.")
        self.log_public(" ".join(parts))
        if result:
            # Private entries: only the suggester and the refuter know which card it was.
            refuter = self.player_for(result[0])
            self.log_private(suggester, f"{refuter.character} showed you {result[1]}.")
            self.log_private(refuter, f"You showed {result[1]} to {suggester.character}.")

        # Tell every player what happened. Only the suggester learns which card was shown.
        for player in self.players:
            player.observe_suggestion(self, suggester.character, suggestion, passes,
                                      result[0] if result else None,
                                      result[1] if (result and player is suggester) else None)
        return result

    # Accusations
    def accusation_phase(self, player, ready=False):
        # Ask the player for an accusation (ready=True: they already chose to accuse).
        accusation = player.choose_accusation(self, ready)
        if accusation is not None:
            self.resolve_accusation(player, accusation)

    def resolve_accusation(self, player, accusation):
        # Check an accusation against the envelope. Returns True if it was correct.
        character, weapon, room = accusation
        print(f'\n{player.character}: "I accuse {character}, with the {weapon}, in the {room}!"')
        correct = tuple(accusation) == self.solution_tuple()
        self.log_public(f"{player.character} accused {character}, {weapon}, {room} - "
                        f"{'CORRECT' if correct else 'wrong, eliminated'}.")
        for other in self.players:
            other.observe_accusation(self, player.character, tuple(accusation), correct)

        if correct:
            print(f"*** CORRECT! {player.character} has solved the mystery and wins the game! ***")
            self.winner = player
            self.game_over = True
            return True

        player.eliminated = True
        print(f"WRONG! {player.character} is eliminated: no more moving, suggesting or winning, "
              f"but they must still show cards to refute suggestions.")
        active = self.active_players()
        if not active:
            print("Every player has accused wrongly - nobody solves the mystery!")
            self.game_over = True
        elif len(active) == 1 and LAST_PLAYER_WINS:
            self.winner = active[0]
            self.game_over = True
            print(f"*** {self.winner.character} is the last detective standing and wins by default! ***")
        return False
