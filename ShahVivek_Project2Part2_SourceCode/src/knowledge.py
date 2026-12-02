# Vivek Shah - CS 670 - Project 2 Part 2

# knowledge.py - The AI player's knowledge base ("clue sheet") and inference engine.

# Representation: every card is in exactly ONE place - a player's hand or the envelope. For each card the knowledge base keeps the set of places it could still be (its "domain"), like the variables of a constraint satisfaction problem. Learning a fact shrinks a domain:
#   Cards I hold -> domain = {me}
#   Cards a specific player holds -> domain = {that player}
#   Cards a specific player does NOT hold -> that player is removed from the domain
#   Possible solutions -> cards whose domain still contains the envelope

# Extra constraints the knowledge base remembers:
#   "Player P holds at least one of these cards" (P showed a card that I didn't get to see)
#   "These three cards are not ALL in the envelope" (someone made a wrong accusation)
#   Hand sizes (public: everyone sees how many cards each player was dealt)
#   The envelope holds exactly one card of each category

# propagate() applies six inference rules over and over until nothing changes (iterative elimination). Every new fact is written to a deduction log together with its reason, so the AI's reasoning can be printed and explained.

from cards import CHARACTERS, WEAPONS, ROOMS, ALL_CARDS

ENVELOPE = "Envelope"
CATEGORY_CARDS = {"character": CHARACTERS, "weapon": WEAPONS, "room": ROOMS}


class KnowledgeError(Exception):
    # Raised if the facts contradict each other. This never happens in a fair game; the tests rely on it to catch bugs.
    pass


class KnowledgeBase:
    # One AI player's private knowledge about where every card is.

    def __init__(self, me, players, hand_sizes, my_hand):
        # me - this AI's character
        # players - every player's character, in turn order
        # hand_sizes - {character: number of cards dealt} (public information)
        # my_hand - the cards this AI was dealt
        self.me = me
        self.players = list(players)
        self.hand_sizes = dict(hand_sizes)
        self.owners = self.players + [ENVELOPE]

        # The clue sheet: card -> set of places it could still be.
        self.possible = {card: set(self.owners) for card in ALL_CARDS}
        # Pending "at least one" facts: (player, frozenset of cards, description)
        self.at_least_one = []
        # Wrong accusations: (frozenset of three cards, description)
        self.not_all_in_envelope = []
        # Cards whose location has already been announced in the log
        self._settled = set()
        # Every deduction made, in order, and the ones not yet reported
        self.deductions = []
        self._unreported = []

        # Starting knowledge: my own hand.
        for card in my_hand:
            self._assign(card, me, "it is in my hand", log=False)
        for card in ALL_CARDS:
            if card not in my_hand:
                self._eliminate(card, me, "it is not in my hand")
        self._note(f"Start: I hold {', '.join(my_hand)}.")
        self.propagate()

    # Recording deductions
    def _note(self, text):
        self.deductions.append(text)
        self._unreported.append(text)

    def take_new_deductions(self):
        # Return the deductions made since the last call (used to print the AI's reasoning).
        new, self._unreported = self._unreported, []
        return new

    # The two basic updates
    def _assign(self, card, owner, reason, log=True):
        # Fact: `card` is held by `owner` (a player or the envelope). Returns True if this is new.
        domain = self.possible[card]
        if owner not in domain:
            raise KnowledgeError(f"{card} cannot be with {owner} ({reason}).")
        self._settled.add(card)
        if domain == {owner}:
            return False
        self.possible[card] = {owner}
        if log:
            if owner == ENVELOPE:
                self._note(f"{card} IS in the envelope ({reason}).")
            else:
                self._note(f"{owner} holds {card} ({reason}).")
        return True

    def _eliminate(self, card, owner, reason, log=True):
        # Fact: `card` is NOT held by `owner`. Returns True if this is new.
        domain = self.possible[card]
        if owner not in domain:
            return False
        if len(domain) == 1:
            raise KnowledgeError(f"{card} has nowhere left to be once {owner} is ruled out ({reason}).")
        domain.discard(owner)
        if log and owner == ENVELOPE:
            self._note(f"{card} is not in the envelope ({reason}).")
        return True

    # Observations from the game
    def record_suggestion(self, suggester, cards, passes, refuter, shown_card=None):
        # Returns every deduction made because of this observation.
        # suggester - who made the suggestion
        # cards - (character, weapon, room)
        # passes - players who said they could not refute (in order)
        # refuter - the player who showed a card, or None if nobody could
        # shown_card - the card shown, ONLY if it was shown to me
        start = len(self.deductions)
        names = ", ".join(cards)
        if refuter is None:
            self._note(f"Observed: {suggester} suggested {names} - nobody could refute.")
        else:
            self._note(f"Observed: {suggester} suggested {names} - {refuter} showed a card" + (f" to me: {shown_card}." if shown_card else "."))

        # Players who could not refute hold none of the three cards.
        for player in passes:
            for card in cards:
                self._eliminate(card, player, f"{player} could not refute {names}")
        others = [p for p in passes if p != self.me]
        if others:
            self._note(f"{', '.join(others)} {'holds' if len(others) == 1 else 'hold'} none of {names}.")

        if refuter is not None and refuter != self.me:
            if shown_card is not None:
                self._assign(shown_card, refuter, f"{refuter} showed it to me")
            else:
                # I didn't see the card: the refuter holds at least one of the three.
                self.at_least_one.append((refuter, frozenset(cards), f"{refuter} showed a card for {names}"))
                self._note(f"{refuter} holds at least one of {names}.")
        self.propagate()
        return self.deductions[start:]

    def record_wrong_accusation(self, accuser, cards):
        # A wrong accusation proves the three cards are not ALL in the envelope.
        start = len(self.deductions)
        names = ", ".join(cards)
        self.not_all_in_envelope.append((frozenset(cards), f"{accuser}'s accusation ({names}) was wrong"))
        self._note(f"Observed: {accuser} accused {names} and was wrong, so these are not all in the envelope.")
        self.propagate()
        return self.deductions[start:]

    # Inference
    def propagate(self):
        # Apply every inference rule until no rule finds anything new. Returns the new deductions.
        start = len(self.deductions)
        changed = True
        while changed:
            changed = False
            changed |= self._rule_only_one_place_left()
            changed |= self._rule_envelope_one_per_category()
            changed |= self._rule_hand_sizes()
            changed |= self._rule_at_least_one()
            changed |= self._rule_wrong_accusations()
            changed |= self._rule_last_unknown_card()
        return self.deductions[start:]

    def _rule_only_one_place_left(self):
        # Rule 1: if a card can only be in one place, it is there.
        changed = False
        for card in ALL_CARDS:
            domain = self.possible[card]
            if len(domain) == 1 and card not in self._settled:
                self._settled.add(card)
                owner = next(iter(domain))
                if owner == ENVELOPE:
                    self._note(f"{card} IS in the envelope (no player can hold it).")
                else:
                    self._note(f"{owner} holds {card} (it cannot be anywhere else).")
                changed = True
        return changed

    def _rule_envelope_one_per_category(self):
        # Rule 2: the envelope holds exactly one character, one weapon and one room.
        changed = False
        for category, cards in CATEGORY_CARDS.items():
            in_envelope = [c for c in cards if self.possible[c] == {ENVELOPE}]
            if len(in_envelope) > 1:
                raise KnowledgeError(f"Two {category}s can't both be in the envelope: {in_envelope}.")
            if in_envelope:
                ruled_out = [card for card in cards if card != in_envelope[0] and self._eliminate(card, ENVELOPE, "", log=False)]
                if ruled_out:
                    changed = True
                    self._note(f"The envelope's {category} is {in_envelope[0]}, so {', '.join(ruled_out)} {'is' if len(ruled_out) == 1 else 'are'} not in it.")
            maybe = [c for c in cards if ENVELOPE in self.possible[c]]
            if not maybe:
                raise KnowledgeError(f"No {category} is left that could be in the envelope.")
            if len(maybe) == 1:
                changed |= self._assign(maybe[0], ENVELOPE, f"every other {category} is accounted for")
        return changed

    def _rule_hand_sizes(self):
        # Rule 3: a player holds exactly as many cards as they were dealt.
        changed = False
        for player in self.players:
            size = self.hand_sizes[player]
            known = [c for c in ALL_CARDS if self.possible[c] == {player}]
            maybe = [c for c in ALL_CARDS if player in self.possible[c] and len(self.possible[c]) > 1]
            if len(known) > size or len(known) + len(maybe) < size:
                raise KnowledgeError(f"{player}'s hand size ({size}) doesn't fit the known facts.")
            if maybe and len(known) == size:
                # All of their cards are known, so they hold nothing else.
                for card in maybe:
                    changed |= self._eliminate(card, player, f"all {size} of {player}'s cards are known")
            elif maybe and len(known) + len(maybe) == size:
                # Exactly enough possible cards remain to fill their hand, so they hold all of them.
                for card in maybe:
                    changed |= self._assign(card, player, f"{player} has {size} cards and only these could be theirs")
        return changed

    def _rule_at_least_one(self):
        # Rule 4: "P holds at least one of these" + "P can't hold the others" -> P holds the last one.
        changed = False
        still_open = []
        for player, cards, description in self.at_least_one:
            if any(self.possible[c] == {player} for c in cards):
                # Already satisfied by a known card, so it tells us nothing more
                continue
            options = [c for c in cards if player in self.possible[c]]
            if not options:
                raise KnowledgeError(f"{description}, but {player} can't hold any of them.")
            if len(options) == 1:
                others = ", ".join(sorted(set(cards) - {options[0]}))
                changed |= self._assign(options[0], player, f"{description}, and {player} can't hold {others}")
                continue
            still_open.append((player, cards, description))
        self.at_least_one = still_open
        return changed

    def _rule_wrong_accusations(self):
        # Rule 5: if two cards of a wrong accusation are in the envelope, the third is not.
        changed = False
        for cards, description in self.not_all_in_envelope:
            confirmed = [c for c in cards if self.possible[c] == {ENVELOPE}]
            if len(confirmed) == 2:
                (third,) = set(cards) - set(confirmed)
                changed |= self._eliminate(third, ENVELOPE, f"{description}, and the other two cards are in it")
        return changed

    def _rule_last_unknown_card(self):
        # Rule 6: if a player has only ONE card left that I don't know, that card must satisfy every open
        # "holds at least one of" fact about them, so it is one of the cards those facts have in common.
        changed = False
        for player in self.players:
            unknown_slots = self.hand_sizes[player] - sum(1 for c in ALL_CARDS if self.possible[c] == {player})
            facts = [{c for c in cards if player in self.possible[c]} for p, cards, _ in self.at_least_one if p == player and not any(self.possible[c] == {player} for c in cards)]
            if unknown_slots != 1 or len(facts) < 2:
                continue
            common = set.intersection(*facts)
            if not common:
                raise KnowledgeError(f"{player}'s last unknown card can't satisfy every card they showed.")
            for card in ALL_CARDS:
                if card not in common and player in self.possible[card] and len(self.possible[card]) > 1:
                    changed |= self._eliminate(card, player, f"{player} has one unknown card left, and it must be one of {', '.join(sorted(common))}")
        return changed

    # Queries
    def owner_of(self, card):
        # The known holder of a card (a player or ENVELOPE), or None if not known yet.
        domain = self.possible[card]
        return next(iter(domain)) if len(domain) == 1 else None

    def candidates(self, category):
        # Cards of a category that could still be in the envelope.
        return [c for c in CATEGORY_CARDS[category] if ENVELOPE in self.possible[c]]

    def is_solved(self):
        return all(len(self.candidates(category)) == 1 for category in CATEGORY_CARDS)

    def solution(self):
        # (character, weapon, room) once solved, else None.
        if not self.is_solved():
            return None
        return tuple(self.candidates(category)[0] for category in ("character", "weapon", "room"))

    def solution_count(self):
        # How many (character, weapon, room) combinations are still possible.
        count = 1
        for category in CATEGORY_CARDS:
            count *= len(self.candidates(category))
        return count

    def summary(self):
        # One-line summary of the remaining possibilities.
        parts = [f"{len(self.candidates(cat))} {cat}{'s' if len(self.candidates(cat)) != 1 else ''}" for cat in CATEGORY_CARDS]
        return f"{' x '.join(parts)} = {self.solution_count()} possible solution(s)"

    def clue_sheet(self):
        # The full clue sheet as a table: X = holds it, . = ruled out, ? = still possible.
        short = [p.split()[-1][:8] for p in self.players] + ["Envelope"]
        header = f"{'Card':<15}" + "".join(f"{name:>9}" for name in short)
        lines = [f"Clue sheet for {self.me}  (X = holds it   . = ruled out   ? = possible)", header, "-" * len(header)]
        for category, cards in CATEGORY_CARDS.items():
            for card in cards:
                cells = []
                for owner in self.owners:
                    domain = self.possible[card]
                    cells.append("X" if domain == {owner} else ("?" if owner in domain else "."))
                lines.append(f"{card:<15}" + "".join(f"{cell:>9}" for cell in cells))
            lines.append("")
        if self.at_least_one:
            lines.append("Open 'holds at least one of' facts:")
            for player, cards, _ in self.at_least_one:
                lines.append(f"   {player}: {', '.join(sorted(cards))}")
        lines.append("Remaining: " + self.summary())
        return "\n".join(lines)
