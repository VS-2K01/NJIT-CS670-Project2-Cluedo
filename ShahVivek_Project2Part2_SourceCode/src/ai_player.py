# Vivek Shah - CS 670 - Project 2 Part 2

# ai_player.py - The computer-controlled (AI) player.

# AIPlayer answers the same decisions as HumanPlayer (the game engine calls the same choose_... methods), but every decision is driven by its KnowledgeBase:
#   Knowledge - it records every suggestion, refutation and wrong accusation it observes, and the knowledge base deduces new facts
#   Movement - it walks the shortest route to the nearest room worth suggesting in: a room that could still be the murder room, or, once the room is solved, a "safe" room (the solved room or one it holds) so refutations reveal only characters and weapons. It takes secret passages when they lead to such a room.
#   Suggestions - for each unsolved category it names the possible card whose owner is least known (most informative); for a solved category it names a card it holds (or the solved card), so nobody can refute that part and any refutation narrows the other categories
#   Refuting - if it holds several matching cards, it shows one the suggester has already seen, to give away as little as possible
#   Accusations - only when the knowledge base has narrowed the solution to exactly one character, one weapon and one room

from cards import ROOMS
from knowledge import KnowledgeBase, CATEGORY_CARDS
from input_utils import path_to_steps
from player import Player


class AIPlayer(Player):
    # A logic-based computer player.
    is_ai = True

    def __init__(self, character, rng):
        super().__init__(character)
        # The game's random generator (repeatable with a seed)
        self.rng = rng
        # Built in start_game(), once the cards are dealt
        self.kb = None
        # Player -> cards I have shown them
        self.shown_to = {}
        # The room I'm heading for (for the reasoning printout)
        self.last_target = None

    # Printing the AI's reasoning (only when the game's show_ai_reasoning option is on)
    def think(self, game, text):
        if game.show_ai_reasoning:
            print(f"   [AI {self.character}] {text}")

    def _report_deductions(self, game):
        for line in self.kb.take_new_deductions():
            self.think(game, line)

    # Setting up and observing
    def start_game(self, game):
        hand_sizes = {p.character: len(p.hand) for p in game.players}
        self.kb = KnowledgeBase(self.character, [p.character for p in game.players], hand_sizes, self.hand)
        # Don't print the starting facts
        self.kb.take_new_deductions()

    def observe_suggestion(self, game, suggester, cards, passes, refuter, shown_card):
        self.kb.record_suggestion(suggester, cards, passes, refuter, shown_card)
        self._report_deductions(game)

    def observe_accusation(self, game, accuser, cards, correct):
        if not correct and accuser != self.character:
            self.kb.record_wrong_accusation(accuser, cards)
            self._report_deductions(game)

    # Accusations
    def accuses_at_start(self, game):
        # Accuse straight away at the start of the turn if the case is already solved.
        return self.kb.is_solved()

    def choose_accusation(self, game, ready=False):
        # Accuse ONLY when exactly one possibility remains in every category.
        if not self.kb.is_solved():
            self.think(game, f"Not accusing yet: {self.kb.summary()}.")
            return None
        self.think(game, "Exactly one character, weapon and room remain, so I am certain. Accusing.")
        return self.kb.solution()

    # Movement
    def _target_rooms(self, banned_room=None):
        # Rooms worth visiting, and why.
        candidates = set(self.kb.candidates("room"))
        if len(candidates) > 1:
            targets, why = candidates, "it could be the murder room"
        else:
            # The room is solved: suggest where refutations can only be about characters and weapons.
            targets = candidates | {room for room in ROOMS if room in self.hand}
            why = "the room is solved, so suggestions there only test characters and weapons"
        targets = targets - {banned_room}
        if not targets:
            targets, why = set(ROOMS) - {banned_room}, "any room lets me make a suggestion"
        return targets, why

    def _best_path(self, game, start, banned_room):
        # Shortest route (list of squares) from start to the nearest room worth visiting, or None.
        targets, why = self._target_rooms(banned_room)
        blocked = game.occupied_squares(exclude=self.character)
        path = game.board.shortest_path(start, targets, blocked)
        # Every target is blocked: settle for any reachable room
        if path is None:
            why = "my preferred rooms are blocked, so heading for any room"
            path = game.board.shortest_path(start, set(ROOMS) - {banned_room}, blocked)
        if path:
            destination = game.board.door_room[path[-1]]
            if destination != self.last_target:
                self.think(game, f"Heading for the {destination} ({len(path)} steps away): {why}.")
                self.last_target = destination
        return path

    def choose_room_action(self, game, room, options):
        # Starting a turn in a room: stay and suggest, take a useful secret passage, or roll to leave.
        targets, why = self._target_rooms()
        if "STAY" in options and room in targets:
            self.think(game, f"Staying in the {room} to suggest again: {why}.")
            return "STAY"
        passage = game.board.secret_passage_from(room)
        if "SECRET" in options and passage in self._target_rooms(room)[0]:
            self.think(game, f"Taking the secret passage to the {passage}: {why}.")
            return "SECRET"
        if "ROLL" in options:
            return "ROLL"
        if "SECRET" in options:
            return "SECRET"
        return "PASS"

    def choose_exit_door(self, game, room, doors):
        # Leave by the door closest to a room worth visiting.
        targets, _ = self._target_rooms(room)
        blocked = game.occupied_squares(exclude=self.character)
        best_index, best_distance = 0, float("inf")
        for i, (door, outside) in enumerate(doors):
            path = game.board.shortest_path(outside, targets, blocked)
            distance = len(path) if path else float("inf")
            if distance < best_distance:
                best_index, best_distance = i, distance
        return best_index

    def choose_move(self, game, start, steps_left, banned_room):
        # Hallway move: follow the best route for as many steps as the roll allows.
        path = self._best_path(game, start, banned_room)
        if not path:
            return "PASS"
        # Walk exactly `steps_left` squares along the route, or the whole route if a door is reached sooner.
        steps = path_to_steps(start, path[:steps_left])
        return steps

    # Suggestions
    def _pick_for_category(self, category):
        # Choose the card to name for one category, and the reason (for the reasoning printout).
        candidates = self.kb.candidates(category)
        if len(candidates) == 1:
            own = sorted(card for card in CATEGORY_CARDS[category] if card in self.hand)
            if own:
                card = self.rng.choice(own)
                return card, f"{category} already solved, so naming my own {card} (nobody can show it)"
            return candidates[0], f"{category} already solved, so naming {candidates[0]} (nobody can show it)"
        # Most informative: the possible card whose owner is least known.
        most_unknown = max(len(self.kb.possible[card]) for card in candidates)
        pool = sorted(card for card in candidates if len(self.kb.possible[card]) == most_unknown)
        card = self.rng.choice(pool)
        return card, f"{card} is one of {len(candidates)} possible {category}s"

    def choose_suggestion(self, game, room):
        # Pick the character and weapon to suggest; the room is always the one the AI is in.
        character, why_character = self._pick_for_category("character")
        weapon, why_weapon = self._pick_for_category("weapon")
        self.think(game, f"Suggesting {character}: {why_character}.")
        self.think(game, f"Suggesting the {weapon}: {why_weapon}.")
        return character, weapon

    # Refuting
    def choose_card_to_show(self, game, matching, suggester):
        # Prefer a card the suggester has already seen, then one I've shown anyone, so I reveal as little as possible.
        already_to_them = [c for c in matching if c in self.shown_to.get(suggester.character, set())]
        already_shown = [c for c in matching if any(c in cards for cards in self.shown_to.values())]
        pool = already_to_them or already_shown or matching
        card = self.rng.choice(sorted(pool))
        if len(matching) > 1:
            why = ("they have already seen it" if already_to_them else
                   "I have already shown it to someone" if already_shown else "none of these has been shown yet")
            self.think(game, f"Can refute with {', '.join(matching)}; showing {card} ({why}).")
        self.shown_to.setdefault(suggester.character, set()).add(card)
        return card
