# Vivek Shah - CS 670 - Project 2 Part 2
## Fall 2026

A digital, command-line version of the classic murder-mystery board game **Cluedo**. It's written in Python with an object-oriented design, and includes a Jupyter notebook that walks through each module and runs the game.

Part 2 builds on Part 1 (the mansion, cards, dealing, dice movement, suggestions and refutations) and adds:
* **AI players:** computer-controlled detectives that keep a knowledge base (a "clue sheet"), make logical deductions from every suggestion and refutation, and choose their moves, suggestions and accusations from what they know. Any mix of human and AI players is allowed.
* **Accusations:** a correct accusation wins immediately and ends the game. A wrong accusation eliminates the player, who must still refute other players' suggestions.
* **Information tracking for human players:** `NOTES` shows confirmed and eliminated cards, and `LOG` shows every suggestion, refutation and accusation so far.

Human players share one screen and take turns at the keyboard.

---

## Project Files

The `.py` files are in the `src/` folder, and the notebook is in the `Colab Demo/` folder.

| File | Description |
|---|---|
| `main.py` | **Entry point.** Asks for the players (Human or AI), then starts the game |
| `config.py` | Rule settings: die size, exact-roll rule, player limits, last-player rule, AI reasoning default |
| `cards.py` | The 6 characters, 6 weapons and 9 rooms |
| `board_layout.py` | The mansion map, starting squares, secret passages and directions |
| `board.py` | `Board` class: square queries, doors, route finding, map checks, drawing |
| `input_utils.py` | Input helpers and move validation (`validate_move`) |
| `knowledge.py` | **New:** `KnowledgeBase`, the AI's clue sheet and inference engine |
| `player.py` | `Player` and `HumanPlayer` (keyboard prompts, notes, accusation prompt) |
| `ai_player.py` | **New:** `AIPlayer`, the computer-controlled detective |
| `game.py` | `GameSetup` (envelope, dealing, tokens, game log) and `CluedoGame` (turns, movement, suggestions, refutations, accusations) |
| `demos.py` | **New:** repeatable scenarios (movement, refutations, inference, accusations, a full AI game) |
| `tests.py` | Self-tests for Part 1 and Part 2 |
| `ShahVivek_Project2Part2_Demo.ipynb` | Guided notebook: explains each module, runs the demos and tests, and plays the game |

---

## Prerequisites & Dependencies

* **Python 3.8 or newer**
* **No third-party packages.** The game only uses the Python standard library (`random`, `re`, `collections`, `dataclasses`, `typing`, `io`, `contextlib`, `builtins`).
* **For the notebook:** Google Colab or Jupyter on your computer (`pip install notebook`).

---

## How to run

### 1. Clone the repository
```bash
git clone https://github.com/VS-2K01/NJIT-CS670-Project2-Cluedo.git
```

### 2. Navigate to the source code directory
```bash
cd NJIT-CS670-Project2-Cluedo/ShahVivek_Project2Part2_SourceCode/src
```

### 3. Run the Game

**Option A: terminal**
```bash
python main.py
```
To run the self-tests:
```bash
python tests.py
```
To run every demonstration scenario (no typing needed):
```bash
python demos.py
```

**Option B: Jupyter on your computer**
```bash
# Only if Jupyter isn't installed yet
pip install notebook
jupyter notebook "../Colab Demo/ShahVivek_Project2Part2_Demo.ipynb"
```
Then choose **Run → Run All Cells** and play in Section 10.

**Option C: Google Colab**
1. Go to <https://colab.research.google.com>, then **File → Open notebook → GitHub**. Paste `https://github.com/VS-2K01/NJIT-CS670-Project2-Cluedo` and open `ShahVivek_Project2Part2_Demo.ipynb`.
2. Click **Runtime → Run all**. The **Setup** cell (Section 1) downloads the code automatically and prints `Using the game files in: .../ShahVivek_Project2Part2_SourceCode/src`.
3. Scroll to the **Play the game** cell (Section 10) and type your answers in the input box under it.

---

## How to Play

| Situation | What to type |
|---|---|
| Number of Players | `2` – `6` |
| Choose a Character | Its number or name (e.g. `1` or `scarlett`) |
| Human or AI | `H` or `A` (press Enter for the default: Player 1 is Human, everyone else is AI) |
| Show AI Reasoning | `Y` to print what the AI players deduce (good for demos; it reveals their knowledge) or `N` |
| Roll the Die | Press **Enter** (or type `ACCUSE` to make an accusation instead) |
| Move in a Hallway | `UP 2, RIGHT 3` or `U2 R3` (The game lists the rooms you can reach and the exact commands), `PASS`, or `ACCUSE` |
| Start of Turn in a Room | `ROLL` (leave by a door), `SECRET_PASSAGE_TO_<ROOM>`, `STAY` (only if a suggestion moved you there), `PASS` or `ACCUSE` |
| Make a Suggestion | `Character, Weapon`, e.g. `Mustard, Rope` or `2, 5`. You may add the room (`Mustard, Rope, Study`), but it must be the room you are in. |
| End of Turn | `y` to make an accusation, or press **Enter** to skip |
| Any Prompt | `BOARD`, `NOTES`, `LOG`, `HAND`, `HELP`, `QUIT` (Quitting ends the game and reveals the envelope) |

### Your First Game, Step by Step

1. **Start the game.** Run `python main.py`. Enter the number of players (2–6). For each player, pick a character by number (1 = Miss Scarlett, 2 = Colonel Mustard, 3 = Mrs. White, 4 = Reverend Green, 5 = Mrs. Peacock, 6 = Professor Plum) or by name, then choose `H` (Human) or `A` (AI). If there are AI players, choose whether to show their reasoning. Turns always go in character order, skipping characters nobody picked. Unpicked characters stay on the board and can still be pulled into rooms by suggestions.
2. **Read the board.** The map prints at the start of every human turn. Rows are numbered down the left side (0–24) and columns across the top (0–23; the tens digit is on the upper line). Positions are given as *row, col*.
   * `.` = hallway, capital letters = rooms (the legend is under the map), a lowercase letter = a door, `X` = the center (you can't enter it), `1`–`6` = character tokens.
   * Under the map you'll see which characters and weapons are in each room, where you are, and your cards.
3. **Take a turn in a hallway.** Press **Enter** to roll. The game lists the rooms you can reach with that roll and the exact command for each. Type your move, for example `UP 2, RIGHT 3`. You must use the whole roll unless you step onto a door; entering a room ends your move. If a move is illegal (a wall, another token, too many or too few steps), the game says why and asks again. Type `PASS` to stay where you are.
4. **Make a suggestion.** When you enter a room, type a character and a weapon, for example `Mustard, Rope` or `2, 5`. The room is always the one you're in. The suggested character's token and the weapon move into that room.
5. **Refute.** The game asks the other players in turn order. If you hold one of the suggested cards, the game shows it for you; if you hold more than one, choose which to show by number. AI players refute automatically. When two or more humans share the screen, the game asks everyone else to look away before a player chooses a card to show or sees the card they were shown, and clears the screen afterwards.
6. **Keep track.** Type `NOTES` to see which cards are confirmed (in your hand), eliminated (shown to you) or still possible. Type `LOG` to see every suggestion, who couldn't refute, who showed a card, and every accusation; your private entries are marked `*`.
7. **Start a turn in a room.** Choose from the menu:
   * `ROLL` to leave by a door. If there are several doors, pick one by number. Stepping out uses 1 step of your roll.
   * `SECRET_PASSAGE_TO_<ROOM>` (Kitchen, Study, Conservatory and Lounge only). This needs no roll, and you must then make a suggestion.
   * `STAY`, only if another player's suggestion moved you there.
   * `PASS`, or `ACCUSE`.
8. **Accuse.** When you think you know the answer, type `ACCUSE` at the roll prompt, the room menu or the move prompt, or answer `y` when asked at the end of your turn. Pick the character, weapon and room, then confirm. The accusation doesn't have to name the room you're in.
   * **Correct:** you win and the game ends.
   * **Wrong:** you're eliminated. You can no longer move, suggest or win, but you must still show cards when others make suggestions.
9. **Game over.** The game ends when someone accuses correctly, or when only one player is left (they win by default). Type `QUIT` at any prompt to stop early. The envelope is revealed at the end.

**Main Rules Implemented**
* One six-sided die. Movement is horizontal or vertical along hallway squares only, and two tokens can't share a hallway square.
* You must use your whole roll **unless** you enter a room. Entering a room ends your move.
* Rooms can only be entered and left through doors. Leaving a room needs a roll, and stepping out of the door uses 1 step. You can't re-enter the room you just left on the same turn.
* Secret passages (Kitchen ↔ Study, Conservatory ↔ Lounge) need no roll.
* Entering a room means you must make a suggestion. The suggested character and weapon tokens are moved into that room.
* Refutation goes around the table from the next player. The first player who can shows **one** card (they choose which), which appears only in a line addressed to the suggester (`[Message for <player>]`).
* Accusations are made during your own turn. A correct accusation wins immediately; a wrong one eliminates you, but you still refute. If everyone else is eliminated, the last player remaining wins.
* AI players only accuse when their knowledge base has narrowed the solution to exactly one character, one weapon and one room.

### The AI Players

Each AI player keeps a `KnowledgeBase` (`knowledge.py`). For every card it stores the set of places the card could still be: a player's hand or the envelope. From every suggestion it observes, it records who couldn't refute (they hold none of the cards), who showed a card (they hold at least one of the cards, or exactly the card if it was shown to the AI), and wrong accusations. Six inference rules then run until nothing new is learned:
1. A card that can only be in one place is there.
2. The envelope holds exactly one card of each category.
3. Each player holds exactly as many cards as they were dealt.
4. If a player showed a card for three cards and can't hold two of them, they hold the third.
5. If two cards of a wrong accusation are in the envelope, the third isn't.
6. If a player has only one unknown card left, it must be a card common to every set of cards they've shown a card for.

The AI (`ai_player.py`) uses this knowledge to:
* walk to rooms that could still be the murder room,
* suggest the cards whose owners are least known (or its own cards for categories that are already solved),
* show the card that gives away the least when refuting, and
* accuse only when it is certain.

Choose `Y` for "Show AI reasoning" during setup, or run `python demos.py`, to watch its deductions.

### Troubleshooting

| Problem | Fix |
|---|---|
| `python: command not found`, or Windows opens the Microsoft Store | Use `python3` (Mac/Linux) or `py` (Windows). If neither works, install Python from <https://www.python.org/downloads/>; on Windows, tick **"Add Python to PATH"** during setup. |
| `can't open file 'main.py'` | You aren't in the `src` folder. Repeat step 2. |
| `jupyter: command not found` | Run `pip install notebook`, or start it with `python -m notebook "../Colab Demo/ShahVivek_Project2Part2_Demo.ipynb"`. |
| Colab: "Couldn't find the Part 2 .py files" | Run the **Setup** cell (Section 1) first, and check you have internet access. |
| Colab: the game seems stuck | It's waiting for you. Type in the input box under the **Play the game** cell. |
| The AI turns scroll past quickly | That's normal: AI players move instantly. Scroll up, or type `LOG` on your turn to see what happened. |

---

## How the Files Fit Together

Imports only flow one way, so no two files import each other:

```
config.py   cards.py   board_layout.py
        \       |       /
         board.py   input_utils.py   knowledge.py
                \      /                 |
               player.py ----------> ai_player.py
                     \                  /
                          game.py
                             |
              main.py     demos.py      (tests.py imports from all of them)
```
