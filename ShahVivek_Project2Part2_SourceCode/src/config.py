# Vivek Shah - CS 670 - Project 2 Part 2

# config.py - Rule settings for the Cluedo game.

# Change these constants to tweak the rules in one place.

# Rules
DIE_SIDES = 6               # the core game uses ONE standard six-sided die
REQUIRE_EXACT_ROLL = True   # you must use the whole roll unless you enter a room
MIN_PLAYERS = 2             # classic Cluedo is 3-6 players; 2 works fine too
MAX_PLAYERS = 6             # one player per character token

# Accusations
# If everyone else has accused wrongly, the last active player wins by default
LAST_PLAYER_WINS = True

# AI players
# Default for printing what AI players deduce (reveals their knowledge, so off for fair play)
SHOW_AI_REASONING = False
