import math
import random

# ----------------------------------------------------------------------
# Hex grid (axial coordinates, pointy-top)
# ----------------------------------------------------------------------
DIRS = [(1, 0), (1, -1), (0, -1), (-1, 0), (-1, 1), (0, 1)]

# level key -> (radius, hex_size, display label)
# hex_size is chosen per-radius so the board just fits inside the map
# panel (vertical space is the binding constraint since the panel is
# wider than it is tall) — see the sizing check in the repo notes if
# you tweak MAP_PANEL dimensions later.
LEVELS = {
    "small": (4, 31, "Small"),
    "medium": (5, 25, "Medium"),
    "large": (6, 21, "Large"),
}
DEFAULT_LEVEL = "medium"


class HexGrid:
    """All the geometry for one radius/hex-size combo. Immutable once
    built, so game states can share a single instance instead of copying
    grid geometry on every clone."""

    def __init__(self, radius, hex_size, center=(335, 250)):
        self.radius = radius
        self.hex_size = hex_size
        self.cx, self.cy = center
        self.cells = self._all_cells()
        self.cell_set = set(self.cells)
        self.player_start = (-radius, 0)
        self.ai_start = (radius, 0)

    def _all_cells(self):
        cells = []
        for q in range(-self.radius, self.radius + 1):
            for r in range(-self.radius, self.radius + 1):
                s = -q - r
                if max(abs(q), abs(r), abs(s)) <= self.radius:
                    cells.append((q, r))
        return cells

    def neighbors_of(self, q, r):
        out = []
        for dq, dr in DIRS:
            n = (q + dq, r + dr)
            if n in self.cell_set:
                out.append(n)
        return out

    def pixel(self, q, r):
        """Axial hex coords -> screen pixel coords (pointy-top layout)."""
        x = self.cx + self.hex_size * math.sqrt(3) * (q + r / 2)
        y = self.cy + self.hex_size * 1.5 * r
        return (x, y)

    def hex_points(self, cx, cy):
        """Six corner points of a pointy-top hexagon centered at (cx, cy)."""
        pts = []
        for i in range(6):
            a = math.radians(60 * i - 30)
            pts.append((cx + self.hex_size * 0.94 * math.cos(a), cy + self.hex_size * 0.94 * math.sin(a)))
        return pts


def point_in_polygon(pt, poly):
    """Standard even-odd ray casting test."""
    x, y = pt
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi):
            inside = not inside
        j = i
    return inside


SEARCH_DEPTH = 6

# ----------------------------------------------------------------------
# Board generation — every cell is rolled independently, so the two
# starting positions are NOT guaranteed anything like an even split.
# ----------------------------------------------------------------------

SALVAGE_POOL = [2, 2, 3, 3, 3, 4, 4, 5]     # wrecks (2-3) more common than crystals (4-5)
WORMHOLE_POOL = [-2, -3, -3, -4]
CENTER_POOL = [3, 4, 4, 5, -3]               # the contested center tile is usually worth fighting for


def generate_board(grid, seed=None):
    rng = random.Random(seed)
    cells = set(grid.cells)
    cells.discard(grid.player_start)
    cells.discard(grid.ai_start)

    center = (0, 0)
    has_center = center in cells
    cells.discard(center)

    pool = list(cells)
    rng.shuffle(pool)

    values = {}
    n = len(pool)
    n_salvage = max(1, round(n * 0.32))
    n_wormhole = max(1, round(n * 0.14))

    idx = 0
    for _ in range(min(n_salvage, n - idx)):
        c = pool[idx]
        idx += 1
        values[c] = rng.choice(SALVAGE_POOL)
    for _ in range(min(n_wormhole, n - idx)):
        c = pool[idx]
        idx += 1
        values[c] = rng.choice(WORMHOLE_POOL)

    if has_center:
        values[center] = rng.choice(CENTER_POOL)

    return values


# ----------------------------------------------------------------------
# Core game state (plain dict so cloning for search is cheap & explicit)
# ----------------------------------------------------------------------


def fresh_state(difficulty, level=DEFAULT_LEVEL, seed=None, center=None):
    radius, hex_size, _ = LEVELS[level]
    grid = HexGrid(radius, hex_size, center=center) if center else HexGrid(radius, hex_size)
    return {
        "difficulty": difficulty,
        "level": level,
        "over": False,
        "grid": grid,
        "player_pos": grid.player_start,
        "ai_pos": grid.ai_start,
        "player_banked": 0,
        "ai_banked": 0,
        "values": generate_board(grid, seed=seed),
        "collapsed": set(),
    }


def clone_state(st):
    return {
        "difficulty": st["difficulty"],
        "level": st["level"],
        "over": st["over"],
        "grid": st["grid"],  # immutable for the life of the game — share, don't copy
        "player_pos": st["player_pos"],
        "ai_pos": st["ai_pos"],
        "player_banked": st["player_banked"],
        "ai_banked": st["ai_banked"],
        "values": dict(st["values"]),
        "collapsed": set(st["collapsed"]),
    }


def other_side(who):
    return "ai" if who == "player" else "player"


def legal_moves(st, who):
    opp = other_side(who)
    q, r = st[who + "_pos"]
    opp_pos = st[opp + "_pos"]
    return [n for n in st["grid"].neighbors_of(q, r) if n not in st["collapsed"] and n != opp_pos]


def is_stuck(st, who):
    return not legal_moves(st, who)


def apply_move(st, who, to):
    st["collapsed"].add(st[who + "_pos"])
    st[who + "_pos"] = to
    gained = 0
    val = st["values"].get(to, 0)
    if val != 0:
        gained = val
        st[who + "_banked"] += gained
        st["values"][to] = 0
    return gained


# ----------------------------------------------------------------------
# Minimax with alpha-beta pruning
# ----------------------------------------------------------------------


def evaluate(st):
    ai_mob = len(legal_moves(st, "ai"))
    pl_mob = len(legal_moves(st, "player"))
    return (st["ai_banked"] - st["player_banked"]) * 1.0 + (ai_mob - pl_mob) * 0.35


def terminal_evaluate(st):
    return (st["ai_banked"] - st["player_banked"]) * 1.0


def minimax(st, depth, alpha, beta, turn, counter):
    counter[0] += 1
    moves = legal_moves(st, turn)
    if not moves:
        # `turn` is stranded. If the other side is stranded too, the run
        # is over. Otherwise their turn is skipped (for free — no depth
        # spent) and play passes straight to the other side, who keeps
        # moving solo until they either bank more salvage or get stuck
        # themselves.
        opp = other_side(turn)
        if not legal_moves(st, opp):
            return terminal_evaluate(st)
        return minimax(st, depth, alpha, beta, opp, counter)
    if depth == 0:
        return evaluate(st)

    if turn == "ai":
        best = -math.inf
        for m in moves:
            s2 = clone_state(st)
            apply_move(s2, "ai", m)
            v = minimax(s2, depth - 1, alpha, beta, "player", counter)
            if v > best:
                best = v
            if best > alpha:
                alpha = best
            if alpha >= beta:
                break
        return best
    else:
        worst = math.inf
        for m in moves:
            s2 = clone_state(st)
            apply_move(s2, "player", m)
            v = minimax(s2, depth - 1, alpha, beta, "ai", counter)
            if v < worst:
                worst = v
            if worst < beta:
                beta = worst
            if alpha >= beta:
                break
        return worst


def ai_hard_move(st):
    moves = legal_moves(st, "ai")
    best_move, best_val = None, -math.inf
    counter = [0]
    alpha, beta = -math.inf, math.inf
    for m in moves:
        s2 = clone_state(st)
        apply_move(s2, "ai", m)
        v = minimax(s2, SEARCH_DEPTH - 1, alpha, beta, "player", counter)
        if v > best_val:
            best_val, best_move = v, m
        if best_val > alpha:
            alpha = best_val
    note = f"searched {counter[0]} nodes, depth {SEARCH_DEPTH}, eval {best_val:.1f}"
    return best_move, note


def ai_easy_move(st):
    moves = legal_moves(st, "ai")
    best_move, best_score = moves[0], -math.inf
    for m in moves:
        s2 = clone_state(st)
        apply_move(s2, "ai", m)
        gained = st["values"].get(m, 0)
        mob = len(legal_moves(s2, "ai"))
        score = gained * 2 + mob * 0.5 + random.random() * 0.1
        if score > best_score:
            best_score, best_move = score, m
    return best_move, None