"""Reference rules for Duel 2048."""

import random
from collections import Counter
from dataclasses import dataclass


ROWS = 4
COLS = 8
HALF_WIDTH = 4
ROUNDS = 500
MAX_PLY = ROUNDS * 4
RANDOM_RANGE = 720720
SKIP = -1
_DIRECTIONS = ((-1, 0), (1, 0), (0, -1), (0, 1))

Board = tuple[int, ...]


@dataclass(frozen=True)
class State:
    board: Board
    sequence: tuple[int, ...]
    ply: int = 0


def new_game(seed: int) -> State:
    """Start with an empty board and a seeded public sequence."""
    rng = random.Random(seed)
    sequence = tuple(rng.randrange(RANDOM_RANGE) for _ in range(ROUNDS))
    return State((0,) * (ROWS * COLS), sequence)


def _territory(column: int) -> int:
    return 1 if column < HALF_WIDTH else -1


def slide(board: Board, side: int, direction: int) -> Board:
    """Slide one side's tiles in direction 0 (up), 1 (down), 2 (left), or 3 (right)."""
    if type(side) is not int or side not in (1, -1):
        raise ValueError("side must be +1 or -1")
    if type(direction) is not int or not 0 <= direction < len(_DIRECTIONS):
        raise ValueError("direction must be in 0..3")

    dr, dc = _DIRECTIONS[direction]
    cells = list(board)
    merged = set()
    indices = range(ROWS * COLS)
    if direction in (1, 3):
        indices = range(ROWS * COLS - 1, -1, -1)

    # Every destination lies earlier in this traversal than its moving tile.
    for start in indices:
        tile = cells[start]
        if tile * side <= 0:
            continue
        end = start
        row, col = divmod(start, COLS)
        while True:
            row, col = row + dr, col + dc
            if not (0 <= row < ROWS and 0 <= col < COLS):
                break
            target = row * COLS + col
            other = cells[target]
            if other == 0:
                if _territory(col) != side:
                    break
                end = target
                continue
            if target not in merged and abs(other) == abs(tile):
                end = target
                tile += side
                merged.add(target)
            break

        if end != start:
            cells[start] = 0
            cells[end] = tile

    return tuple(cells)


def _placements(s: State, side: int) -> tuple[int, ...]:
    own_empty = []
    opposing_empty = []
    for index, tile in enumerate(s.board):
        if tile == 0:
            if _territory(index % COLS) == side:
                own_empty.append(index)
            else:
                opposing_empty.append(index)
    if own_empty:
        if side == -1:
            own_empty.reverse()
        rank = s.sequence[s.ply // 4] % len(own_empty)
        opposing_empty.append(own_empty[rank])
    return tuple(sorted(opposing_empty))


def legal(s: State) -> tuple[int, ...]:
    """Return legal action IDs at the current ply, or an empty tuple at the limit."""
    if s.ply >= MAX_PLY:
        return ()
    phase = s.ply % 4
    side = 1 if phase % 2 == 0 else -1
    if phase < 2:
        actions = _placements(s, side)
    else:
        actions = tuple(
            direction
            for direction in range(len(_DIRECTIONS))
            if slide(s.board, side, direction) != s.board
        )
    return actions or (SKIP,)


def step(s: State, a: int) -> State:
    """Apply a legal action and advance one ply."""
    if type(a) is not int or a not in legal(s):
        raise ValueError(f"illegal action {a!r} at ply {s.ply}")
    board = s.board
    if a != SKIP:
        phase = s.ply % 4
        if phase < 2:
            placed = _territory(a % COLS)
            board = board[:a] + (placed,) + board[a + 1:]
        else:
            side = 1 if phase == 2 else -1
            board = slide(board, side, a)
    return State(board, s.sequence, s.ply + 1)


def outcome(board: Board) -> int:
    """Compare A and B tile counts from highest level to lowest."""
    a = Counter(tile for tile in board if tile > 0)
    b = Counter(-tile for tile in board if tile < 0)
    for level in sorted(a.keys() | b.keys(), reverse=True):
        if a[level] != b[level]:
            return 1 if a[level] > b[level] else -1
    return 0
