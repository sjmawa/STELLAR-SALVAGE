import math
import random

# ----------------------------------------------------------------------
# Hex grid (axial coordinates, pointy-top, radius 3)
# ----------------------------------------------------------------------
RADIUS = 3
HEX_SIZE = 34
MAP_CX, MAP_CY = 335, 250

DIRS = [(1, 0), (1, -1), (0, -1), (-1, 0), (-1, 1), (0, 1)]


def all_cells():
    cells = []
    for q in range(-RADIUS, RADIUS + 1):
        for r in range(-RADIUS, RADIUS + 1):
            s = -q - r
            if max(abs(q), abs(r), abs(s)) <= RADIUS:
                cells.append((q, r))
    return cells


ALL_CELLS = all_cells()
ALL_KEYS = set(ALL_CELLS)


def neighbors_of(q, r):
    out = []
    for dq, dr in DIRS:
        n = (q + dq, r + dr)
        if n in ALL_KEYS:
            out.append(n)
    return out


def pixel(q, r):
    """Axial hex coords -> screen pixel coords (pointy-top layout)."""
    x = MAP_CX + HEX_SIZE * math.sqrt(3) * (q + r / 2)
    y = MAP_CY + HEX_SIZE * 1.5 * r
    return (x, y)


def hex_points(cx, cy):
    """Six corner points of a pointy-top hexagon centered at (cx, cy)."""
    pts = []
    for i in range(6):
        a = math.radians(60 * i - 30)
        pts.append((cx + HEX_SIZE * 0.94 * math.cos(a), cy + HEX_SIZE * 0.94 * math.sin(a)))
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


PLAYER_START = (-3, 0)
AI_START = (3, 0)

VALUES = {
    (0, -3): 3, (0, 3): 3, (2, -3): 2, (-2, 3): 2, (-1, -2): 4, (1, 2): 4,
    (3, -3): 2, (-3, 3): 2, (1, -3): 3, (-1, 3): 3, (-2, -1): 5, (2, 1): 5, (0, 0): 4,
}

SEARCH_DEPTH = 6

# ----------------------------------------------------------------------
# Core game state (plain dict so cloning for search is cheap & explicit)
# ----------------------------------------------------------------------


def fresh_state(difficulty):
    return {
        "difficulty": difficulty,
        "over": False,
        "player_pos": PLAYER_START,
        "ai_pos": AI_START,
        "player_banked": 0,
        "ai_banked": 0,
        "values": dict(VALUES),
        "collapsed": set(),
    }


def clone_state(st):
    return {
        "difficulty": st["difficulty"],
        "over": st["over"],
        "player_pos": st["player_pos"],
        "ai_pos": st["ai_pos"],
        "player_banked": st["player_banked"],
        "ai_banked": st["ai_banked"],
        "values": dict(st["values"]),
        "collapsed": set(st["collapsed"]),
    }


def legal_moves(st, who):
    opp = "ai" if who == "player" else "player"
    q, r = st[who + "_pos"]
    opp_pos = st[opp + "_pos"]
    return [n for n in neighbors_of(q, r) if n not in st["collapsed"] and n != opp_pos]


def is_stuck(st, who):
    return not legal_moves(st, who)


def other_side(who):
    return "ai" if who == "player" else "player"


def apply_move(st, who, to):
    st["collapsed"].add(st[who + "_pos"])
    st[who + "_pos"] = to
    gained = 0
    if st["values"].get(to, 0) > 0:
        gained = st["values"][to]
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