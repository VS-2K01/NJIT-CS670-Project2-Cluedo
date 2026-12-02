# Vivek Shah - CS 670 - Project 2 Part 2

# player.py - Players.

# Player stores a character, their hand, the cards they've been shown (and by whom), whether another player's suggestion moved them into a room (which gives them the STAY option), and whether they have been eliminated by a wrong accusation. It also defines the "hooks" the game calls to tell every player what happened (observe_suggestion, observe_accusation); AI players use them to update their knowledge base.

# HumanPlayer makes every decision by prompting at the keyboard. Its ask() method handles the commands that work at every prompt: BOARD, NOTES, LOG, HAND and HELP. NOTES and LOG are the information tracking for human players: NOTES shows which cards are confirmed or eliminated, and LOG shows every suggestion, refutation and accusation so far. The game engine (game.py) only calls the choose_... methods, so the rules stay in one place.

from cards import CHARACTERS, WEAPONS, ROOMS
from input_utils import HELP_TEXT, read_line, parse_move_command, format_steps, match_option, numbered


class Player:
    # Common data for every player.
    is_human = False
    is_ai = False

    def __init__(self, character):
        # Which token this player controls
        self.character = character
        # Cards dealt to this player
        self.hand = []
        # Card -> name of the player who showed it
        self.seen = {}
        # True if another player's suggestion pulled us into a room
        self.moved_by_suggestion = False
        # True after a wrong accusation: no more moving, suggesting or winning, but still refutes
        self.eliminated = False

    @property
    def kind(self):
        return "AI" if self.is_ai else "Human"

    # Hooks the game calls (they do nothing by default; AIPlayer overrides them)
    def start_game(self, game):
        # Called once, after the cards are dealt.
        pass

    def observe_suggestion(self, game, suggester, cards, passes, refuter, shown_card):
        # Called for EVERY player after each suggestion. shown_card is only given to the suggester.
        pass

    def observe_accusation(self, game, accuser, cards, correct):
        # Called for every player after each accusation.
        pass

    def accuses_at_start(self, game):
        # True if the player wants to accuse before moving (AI players, once they are certain).
        return False

    def wait_for_roll(self, game):
        # Human players press Enter (or type ACCUSE); other players just roll.
        return None

    def receive_card(self, card):
        self.hand.append(card)

    def observe_shown_card(self, card, shown_by):
        # Called when another player shows us a card during a refutation.
        self.seen[card] = shown_by

    def notes_text(self):
        # Simple notes: X = you hold it or were shown it, ? = not seen yet.
        lines = [f"Notes for {self.character}:"]
        for title, cards in (("Characters", CHARACTERS), ("Weapons", WEAPONS), ("Rooms", ROOMS)):
            lines.append(f"  {title}:")
            for card in cards:
                if card in self.hand:
                    lines.append(f"    [X] {card:<16} (in your hand)")
                elif card in self.seen:
                    lines.append(f"    [X] {card:<16} (shown to you by {self.seen[card]})")
                else:
                    lines.append(f"    [?] {card}")
        unknown = [card for card in CHARACTERS + WEAPONS + ROOMS if card not in self.hand and card not in self.seen]
        lines.append(f"  Still possible ({len(unknown)}): " + ", ".join(unknown))
        lines.append("  (Type LOG to see every suggestion, refutation and accusation so far.)")
        return "\n".join(lines)


class HumanPlayer(Player):
    # A player controlled through text prompts.
    is_human = True

    def ask(self, game, prompt):
        # Prompt for input, handling the commands that work at every prompt.
        while True:
            answer = read_line(prompt)
            command = answer.upper()
            if command == "BOARD":
                print(game.render_board())
            elif command == "NOTES":
                print(self.notes_text())
            elif command == "LOG":
                print(game.log_text(self))
            elif command == "HAND":
                print("Your cards: " + ", ".join(self.hand))
            elif command == "HELP":
                print(HELP_TEXT)
            else:
                return answer

    def _pick(self, game, prompt, options):
        # Ask until the answer matches exactly one of `options`.
        print("   " + numbered(options))
        while True:
            choice = match_option(self.ask(game, prompt), options)
            if choice:
                return choice
            print("   Not recognized - type the number or (part of) the name.")

    def wait_for_roll(self, game):
        # Returns "ACCUSE" if the player chose to accuse instead of rolling.
        answer = self.ask(game, f"{self.character}, press Enter to roll the dice (or type ACCUSE): ")
        return "ACCUSE" if answer.upper() == "ACCUSE" else None

    def choose_room_action(self, game, room, options):
        # Options: dict of action key -> description (ROLL, SECRET, STAY, PASS).
        print(f"{self.character}, you are in the {room}. What would you like to do?")
        labels = {}
        for key, description in options.items():
            label = key
            if key == "SECRET":
                destination = game.board.secret_passage_from(room)
                label = "SECRET_PASSAGE_TO_" + destination.upper().replace(" ", "_")
            labels[key] = label
            print(f"   {label:<32} {description}")
        while True:
            answer = self.ask(game, "Your choice: ").upper()
            if answer == "" and "ROLL" in options:
                # Enter = roll (convenience)
                return "ROLL"
            if answer.startswith("SECRET") and "SECRET" in options:
                return "SECRET"
            if answer in options:
                return answer
            print("   Please type one of: " + ", ".join(labels.values()))

    def choose_exit_door(self, game, room, doors):
        # doors: list of (door square, outside square). Returns the index of the chosen door.
        if len(doors) == 1:
            outside = doors[0][1]
            print(f"   You leave the {room} by its door onto row {outside[0]}, col {outside[1]}.")
            return 0
        print(f"   Doors out of the {room}:")
        for i, (door, outside) in enumerate(doors, start=1):
            print(f"     {i}) door at row {door[0]}, col {door[1]}  ->  step out to row {outside[0]}, col {outside[1]}")
        while True:
            answer = self.ask(game, f"Choose a door (1-{len(doors)}): ")
            if answer.isdigit() and 1 <= int(answer) <= len(doors):
                return int(answer) - 1
            print("   Please type one of the door numbers.")

    def choose_move(self, game, start, steps_left, banned_room):
        # Returns a list of (direction, count) steps, or the string 'PASS' or 'ACCUSE'.
        # Helpful hint: which rooms can be reached with this roll, and how.
        routes = game.routes_to_rooms(start, steps_left, banned_room, self.character)
        if routes:
            print("   Rooms you can reach this turn:")
            for room, distance, steps in routes:
                print(f"     {room:<14} {distance} step(s): {format_steps(steps)}")
        else:
            print("   No room is within reach this turn - you'll finish in a hallway.")
        while True:
            answer = self.ask(
                game,
                f"{self.character}, you have {steps_left} step(s) from row {start[0]}, col {start[1]}. "
                f"Enter your move (e.g., UP 2, RIGHT 2), PASS or ACCUSE: "
            )
            if answer.upper() in ("PASS", "ACCUSE"):
                return answer.upper()
            steps = parse_move_command(answer)
            if steps:
                return steps
            print("   Sorry, I didn't understand that. Example: UP 2, LEFT 1   (or U2 L1)")

    def choose_suggestion(self, game, room):
        # Returns (character, weapon). The room is always the player's current room;
        # it may also be typed as a third item, but it must be the room the player is in.
        print(f"   Characters: {numbered(CHARACTERS)}")
        print(f"   Weapons:    {numbered(WEAPONS)}")
        print(f"   Room:       the {room} (the room you are in; you may type it as a third item)")
        while True:
            answer = self.ask(game, f"{self.character}, you are in the {room}. Make a suggestion (Character, Weapon): ")
            parts = answer.split(",")
            if len(parts) in (2, 3):
                character = match_option(parts[0], CHARACTERS)
                weapon = match_option(parts[1], WEAPONS)
                named_room = match_option(parts[2], ROOMS) if len(parts) == 3 else room
                if character and weapon and named_room != room:
                    print(f"   You can only suggest the room you are in: the {room}.")
                    continue
                if character and weapon:
                    return character, weapon
            print(f"   Please give a character and a weapon separated by a comma, e.g. 'Mustard, Rope' or 'Mustard, Rope, {room}'.")

    def choose_card_to_show(self, game, matching, suggester):
        # The refuting player chooses which matching card to show.
        if len(matching) == 1:
            print(f"   {self.character}, you hold {matching[0]}, so you must show it to {suggester.character}.")
            return matching[0]
        print(f"   {self.character}, you can refute {suggester.character}'s suggestion. Choose ONE card to show:")
        return self._pick(game, "Card to show: ", matching)

    def choose_accusation(self, game, ready=False):
        # Returns (character, weapon, room), or None. ready=True means the player already typed ACCUSE.
        if not ready:
            answer = self.ask(game, f"{self.character}, make an accusation now? A wrong one eliminates you! (y/N): ")
            if answer.lower() not in ("y", "yes"):
                return None
        print(f"   {self.character}, make your accusation. It does not have to match the room you are in.")
        character = self._pick(game, "Accuse which character? ", CHARACTERS)
        weapon = self._pick(game, "With which weapon? ", WEAPONS)
        room = self._pick(game, "In which room? ", ROOMS)
        confirm = self.ask(game, f"Final answer: {character}, with the {weapon}, in the {room}? (y/N): ")
        if confirm.lower() in ("y", "yes"):
            return character, weapon, room
        print("   Accusation canceled.")
        return None
