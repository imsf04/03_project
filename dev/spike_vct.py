import pygame as pg
import numpy as np
import time

#%% Constants that may be modified during tests ###############################

COLOR_EDGE  = [209, 139,  71] # dark  brown
COLOR_BOARD = [255, 206, 158] # light brown
COLOR_STONE  = {+1: [  0,   0,   0], # black
                -1: [255, 255, 255]} # white
COLOR_BORDER = {+1: [ 75,  75,  75], # dark  grey
                -1: [235, 235, 235]} # light grey
COLOR_HIGHLIGHT = [255,   0,   0] # red

WINDOW_WIDTH  = 640
WINDOW_HEIGHT = 720
WINDOW_CAPTION = 'Five-in-a-row'

NUM_OF_ROWS = 17 # N_R
NUM_OF_COLS = 13 # N_C

PAD_x = WINDOW_WIDTH  / NUM_OF_COLS
PAD_y = WINDOW_HEIGHT / NUM_OF_ROWS

SEP_x = (WINDOW_WIDTH -2*PAD_x) / (NUM_OF_COLS-1) # separation between columns
SEP_y = (WINDOW_HEIGHT-2*PAD_y) / (NUM_OF_ROWS-1) # separation between rows

STONE_RADIUS = min(SEP_x, SEP_y) * 0.3

CONNECTIVITY_HORIZONTAL = .85 # C_H = P(a horizontal edge exists)
CONNECTIVITY_VERTICAL   = .7  # C_V = P(a vertical   edge exists)

#%% Utility functions that you can use ########################################

def draw_board(state):
    """ This function draws an empty board in the game window.
    """
    board, edgeH, edgeV = state
    
    surface = pg.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    surface.fill(COLOR_BOARD)

    def draw_line(xy1, xy2, thickness):
        pg.draw.line(surface, COLOR_EDGE, xy1, xy2, thickness)
    
    for r in range(NUM_OF_ROWS):
        for c in range(NUM_OF_COLS):
            x = PAD_x + c * SEP_x
            y = PAD_y + r * SEP_y
            pg.draw.circle(surface, COLOR_EDGE, (x, y), STONE_RADIUS/2)
            if c > 0: draw_line((x-SEP_x, y), (x, y), 3*edgeH[r, c-1])
            if r > 0: draw_line((x, y-SEP_y), (x, y), 3*edgeV[r-1, c])
                        
    pg.display.set_caption(WINDOW_CAPTION)
    pg.display.update()
    return surface

def draw_stone(surface, r, c, color, highlight=False):
    """ This function draws a stone in the rth row and cth column of
        the game board (0 <= r < NUM_OF_ROWS and 0 <= c < NUM_OF_COLS).
        
        If color = +1, the stone is black.
        If color = -1, the stone is white.
        If highlight = True, the stone has a highlighted border.
    """
    x = PAD_x + c * SEP_x
    y = PAD_y + r * SEP_y

    def draw_circle(color, width=0):
        pg.draw.circle(surface, color, [x, y], STONE_RADIUS, width)
    
    draw_circle(COLOR_STONE[color])
    draw_circle(COLOR_BORDER[color], 2)
    if highlight: draw_circle(COLOR_HIGHLIGHT, 3)
    pg.display.update()

def print_result(surface, winner):
    """ The function prints the game result
        in the upper left corner of the game window.
    """
    if   winner ==  0: msg, c = 'Draw!'      , COLOR_EDGE
    elif winner == +1: msg, c = 'Black wins!', COLOR_STONE[+1]
    elif winner == -1: msg, c = 'White wins!', COLOR_STONE[-1]
    
    font = pg.font.Font('freesansbold.ttf', 32)
    text = font.render(msg, True, c)
    textRect = text.get_rect()
    textRect.topleft = (0, 0)
    surface.blit(text, textRect)
    pg.display.update()

#%% Functions that you need to complete #######################################

### TODO
def best_move(state, color):
    """ Given the current state=(board, edgeH, edgeV), 
        this function uses your designed strategy,
        which must be related to Monte Carlo tree search (MCTS),
        to select and return the best point (r, c) to place a stone at.
        
        If color = +1, the stone is black.
        If color = -1, the stone is white.
        
        Keep in mind that this function does not change board[r, c].
        
        You can write between the two rows of #.
    """
    ###########################################################################
    t_start = time.perf_counter()
    board, edgeH, edgeV = state
    nr, nc = board.shape
    n_cells = nr * nc

    # Reuse geometry across turns, including when the referee copies the arrays.
    cache = getattr(best_move, "_cache", None)
    if cache is None:
        cache = {}
        best_move._cache = cache

    key = (nr, nc, edgeH.tobytes(), edgeV.tobytes())
    env = cache.get(key)
    if env is None:
        cache.clear()
        full_mask = (1 << n_cells) - 1

        def conn(r: int, c: int, dr: int, dc: int) -> bool:
            rr, cc = r + dr, c + dc
            if not (0 <= rr < nr and 0 <= cc < nc):
                return False
            if dr == 0:
                return bool(edgeH[r, c] if dc == 1 else edgeH[r, c - 1])
            if dc == 0:
                return bool(edgeV[r, c] if dr == 1 else edgeV[r - 1, c])
            return True

        dirs_spec = ((0, 1, 1), (1, 0, nc), (1, 1, nc + 1), (1, -1, nc - 1))
        swar_dirs = []
        ortho_deg = np.zeros(n_cells, dtype=np.float32)
        diag_deg = np.zeros(n_cells, dtype=np.float32)
        close_mates = [0] * n_cells
        local_win_masks = [[] for _ in range(n_cells)]
        windows = []

        # Compile each connected run of five and its overline guards.
        for d_idx, (dr, dc, step) in enumerate(dirs_spec):
            if step <= 0:
                continue
            e1 = sum(
                (1 << (r * nc + c))
                for r in range(nr)
                for c in range(nc)
                if conn(r, c, dr, dc)
            )
            m4 = e1 & (e1 >> step) & (e1 >> (2 * step)) & (e1 >> (3 * step))
            if not m4:
                continue
            swar_dirs.append(
                (e1, m4, step, 2 * step, 3 * step, 4 * step, 5 * step, e1 >> (4 * step))
            )

            tmp = m4
            while tmp:
                lsb = tmp & -tmp
                i0 = lsb.bit_length() - 1
                tmp ^= lsb
                pts = (i0, i0 + step, i0 + 2 * step, i0 + 3 * step, i0 + 4 * step)
                m5 = sum(1 << p for p in pts)
                deg_arr = ortho_deg if d_idx < 2 else diag_deg
                for p in pts:
                    deg_arr[p] += 1.0
                r0, c0 = divmod(i0, nc)
                r4, c4 = divmod(pts[4], nc)
                inh = (
                    (1 << ((r0 - dr) * nc + (c0 - dc))) if conn(r0, c0, -dr, -dc) else 0
                ) | ((1 << ((r4 + dr) * nc + (c4 + dc))) if conn(r4, c4, dr, dc) else 0)
                pair = (m5, inh)
                windows.append(pair)
                for i_p, p in enumerate(pts):
                    local_win_masks[p].append(pair)
                    for i_p2, p2 in enumerate(pts):
                        if p != p2 and abs(i_p - i_p2) <= 2:
                            close_mates[p] |= 1 << p2

        nbr_dirs = (
            (0, 1),
            (0, -1),
            (1, 0),
            (-1, 0),
            (1, 1),
            (1, -1),
            (-1, 1),
            (-1, -1),
        )
        for r in range(nr):
            for c in range(nc):
                p = r * nc + c
                for dr, dc in nbr_dirs:
                    if conn(r, c, dr, dc):
                        close_mates[p] |= 1 << ((r + dr) * nc + (c + dc))

        rr_g, cc_g = np.meshgrid(np.arange(nr), np.arange(nc), indexing="ij")
        c_dist = ((rr_g - (nr - 1) * 0.5) / nr) ** 2 + (
            (cc_g - (nc - 1) * 0.5) / nc
        ) ** 2
        c_bonus = (1.0 - c_dist.ravel()).astype(np.float32)

        # Diagonals stay on one parity. Intact rows and columns connect both.
        topo_raw = (
            1.25 * ortho_deg
            + 0.80 * diag_deg
            + 0.28 * (ortho_deg * diag_deg)
            + 1.15 * c_bonus
        )
        topo_prior = (topo_raw / topo_raw.max()).tolist()
        best_opening_idx = int(np.argmax(topo_raw))

        rng = np.random.RandomState(5002 + nr * 31 + nc)
        rand_pool = rng.randint(0, 1048576, size=8192).tolist()

        env = {
            "full_mask": full_mask,
            "swar_dirs": tuple(swar_dirs),
            "close_mates": tuple(close_mates),
            "local_win_masks": tuple(tuple(x) for x in local_win_masks),
            "topo_prior": tuple(topo_prior),
            "best_open": best_opening_idx,
            "topo_order": sorted(
                ((score, i, 1 << i) for i, score in enumerate(topo_prior)),
                reverse=True,
            ),
            "windows": windows,
            "pairing": None,
            "rand_pool": rand_pool,
            "r_ptr": 0,
            "saved_root": None,
            "saved_bb_b": 0,
            "saved_bb_w": 0,
        }
        cache[key] = env

    full_mask = env["full_mask"]
    swar_dirs = env["swar_dirs"]
    close_mates = env["close_mates"]
    local_win_masks = env["local_win_masks"]
    topo_prior = env["topo_prior"]
    rand_pool = env["rand_pool"]
    r_ptr = env["r_ptr"]

    # Bit i represents point divmod(i, nc) in row-major order.
    bb_b = int.from_bytes(np.packbits(board == 1, bitorder="little"), "little")
    bb_w = int.from_bytes(np.packbits(board == -1, bitorder="little"), "little")
    stone_count = (bb_b | bb_w).bit_count()
    if stone_count == 0:
        env["saved_root"] = env["pairing"] = None
        return divmod(env["best_open"], nc)

    bb_me, bb_opp = (bb_b, bb_w) if color == 1 else (bb_w, bb_b)
    empty_all = full_mask & ~(bb_me | bb_opp)
    if empty_all == 0:
        return 0, 0
    if (empty_all & (empty_all - 1)) == 0:
        return divmod(empty_all.bit_length() - 1, nc)

    # Local updates are sufficient after resolving all previous winning points.
    def new_wins_at_move(bb_after: int, b_other: int, move_idx: int) -> int:
        wins = 0
        for m5, inh in local_win_masks[move_idx]:
            if not (m5 & b_other) and not (bb_after & inh):
                missing = m5 & ~bb_after
                if missing and not (missing & (missing - 1)):
                    wins |= missing
        return wins

    def paired_move(
        mates: dict[int, int], free: int, last_black: int
    ) -> tuple[int, int]:
        # Any pair with a white member is permanently covered.
        if last_black & free:
            bit = mates[last_black]
        elif free:
            bit = free & -free
        else:
            bit = empty_all & -empty_all
        if free:
            free &= ~(bit | mates[bit])
        idx = bit.bit_length() - 1
        env["pairing"] = (bb_b, bb_w | bit, mates, free, idx)
        return divmod(idx, nc)

    if color == -1 and env["pairing"] is not None:
        prev_black, expected_white, mates, free, last_white = env["pairing"]
        last_black = bb_b ^ prev_black
        # Only the exact successor can reuse this proof, even across copies.
        if bb_w == expected_white and last_black & bb_b and last_black.bit_count() == 1:
            # A new white finish requires the last white stone.
            if wins := new_wins_at_move(bb_w, bb_b, last_white):
                return divmod((wins & -wins).bit_length() - 1, nc)
            return paired_move(mates, free, last_black)
        env["pairing"] = None

    def find_wins_swar(b_me: int, b_op: int) -> int:
        raw = 0
        for e1, m4, s1, s2, s3, s4, s5, e1_4 in swar_dirs:
            vw = m4 & ~((b_me & e1) << s1) & ~((b_me >> s5) & e1_4)
            if not vw:
                continue
            b1, b2, b3, b4 = b_me >> s1, b_me >> s2, b_me >> s3, b_me >> s4
            b01 = vw & b_me & b1
            b34 = vw & b3 & b4
            b234 = b2 & b34
            b012 = b01 & b2
            raw |= (
                (b1 & b234)
                | ((b_me & b234) << s1)
                | ((b01 & b34) << s2)
                | ((b012 & b4) << s3)
                | ((b012 & b3) << s4)
            )
        return raw & full_mask & ~(b_me | b_op)

    def analyze(own: int, other: int, mode: str = "threats") -> tuple[int, ...]:
        """Count stones in all live five-cell windows in parallel.

        Each bit of a count plane represents the start of a window. Shift
        those bits back to the empty points that finish or extend the line.
        Fours threaten a win, doubles threaten two or more distinct wins.
        Threes extend a two-stone window, crosses do so on multiple axes.
        """
        empty = full_mask & ~(own | other)
        wins = fours = doubles = threes = crosses = 0
        live_count = live_cells = potential = 0
        for edges, starts, s1, s2, s3, s4, s5, end_edges in swar_dirs:
            blocked = (
                other | (other >> s1) | (other >> s2) | (other >> s3) | (other >> s4)
            )
            overlines = ((own & edges) << s1) | ((own >> s5) & end_edges)
            live = starts & ~(blocked | overlines)
            if not live:
                continue

            # Two carry-save additions give the ones, twos and fours bits.
            b1, b2, b3, b4 = own >> s1, own >> s2, own >> s3, own >> s4
            partial = own ^ b1 ^ b2
            carry1 = (own & b1) | ((own | b1) & b2)
            ones = partial ^ b3 ^ b4
            carry2 = (partial & b3) | ((partial | b3) & b4)
            twos = carry1 ^ carry2
            high = carry1 & carry2

            if four := live & high & ~ones:
                wins |= four | (four << s1) | (four << s2) | (four << s3) | (four << s4)
            if three := live & twos & ones:
                # An empty point hit twice creates two distinct winning points.
                for mask in (three, three << s1, three << s2, three << s3, three << s4):
                    points = mask & empty
                    doubles |= fours & points
                    fours |= points

            if mode == "score":
                live_count += live.bit_count()
                potential += (live & ones & ~(twos | high)).bit_count()
                potential += 6 * (live & twos & ~ones).bit_count()
            elif mode != "threats":
                if mode == "root":
                    live_count += live.bit_count()
                    live_cells |= (
                        live | (live << s1) | (live << s2) | (live << s3) | (live << s4)
                    )
                if two := live & twos & ~ones:
                    points = (
                        two | (two << s1) | (two << s2) | (two << s3) | (two << s4)
                    ) & empty
                    crosses |= threes & points
                    threes |= points
        return (
            wins & empty,
            fours,
            doubles,
            threes,
            crosses,
            live_count,
            live_cells & empty,
            potential,
        )

    def iter_bits(mask: int):
        """Yield (cell index, single bit) for each set bit, from low to high."""
        while mask:
            lsb = mask & -mask
            yield lsb.bit_length() - 1, lsb
            mask ^= lsb

    def pair_windows() -> tuple[dict[int, int], int] | None:
        """Cover every live black window with a disjoint pair of empty points."""
        remaining = sorted(
            {
                body & ~bb_b
                for body, ends in env["windows"]
                if not (body & bb_w or ends & bb_b)
            }
        )
        mates = {}
        free = 0
        while remaining:
            tight = min(remaining, key=int.bit_count)
            best = None
            # Prefer pairs covering many windows, then leaving more choices
            # in the uncovered windows. Remove both endpoints from future use.
            choices = tight
            for _, x in iter_bits(tight):
                choices ^= x
                for _, y in iter_bits(choices):
                    pair = x | y
                    rest = []
                    capacity = 0
                    for window in remaining:
                        if window & pair == pair:
                            continue
                        available = window & ~pair
                        size = available.bit_count()
                        if size < 2:
                            break
                        rest.append(available)
                        capacity += size
                    else:
                        rank = (len(rest), -capacity, pair)
                        if best is None or rank < best:
                            best, left = rank, rest
            if best is None:
                return None
            pair = best[2]
            x = pair & -pair
            y = pair ^ x
            mates[x], mates[y] = y, x
            free |= pair
            remaining = left
        return mates, free

    # Immediate wins take precedence over forced blocks.
    (
        my_wins,
        my_fours,
        my_doubles,
        my_threes,
        my_crosses,
        my_live_cnt,
        my_live_cells,
        _,
    ) = analyze(bb_me, bb_opp, "root")
    if my_wins:
        return divmod((my_wins & -my_wins).bit_length() - 1, nc)

    (
        opp_wins,
        opp_fours,
        opp_doubles,
        opp_threes,
        opp_crosses,
        opp_live_cnt,
        opp_live_cells,
        _,
    ) = analyze(bb_opp, bb_me, "root")
    if opp_wins:
        best_idx = max(
            (idx for idx, _ in iter_bits(opp_wins)),
            key=lambda idx: (
                topo_prior[idx]
                + (
                    5.0
                    if (my_doubles >> idx) & 1
                    else (2.0 if (my_fours >> idx) & 1 else 0.0)
                )
            ),
        )
        return divmod(best_idx, nc)

    b_live_cnt = my_live_cnt if color == 1 else opp_live_cnt
    w_live_cells = opp_live_cells if color == 1 else my_live_cells
    b_live_cells = my_live_cells if color == 1 else opp_live_cells

    if b_live_cnt == 0:
        target_mask = w_live_cells or empty_all
        best_idx = max(
            (idx for idx, _ in iter_bits(target_mask)), key=topo_prior.__getitem__
        )
        return divmod(best_idx, nc)

    def fork_replies(
        threats: int, attacker: int, defender: int, forcing: int, empty: int
    ) -> int:
        """A quiet move must stop every fork. A counter-four can play elsewhere."""
        quiet = empty
        for idx, bit in iter_bits(threats):
            finishes = new_wins_at_move(attacker | bit, defender, idx)
            stops = bit | finishes if finishes.bit_count() == 2 else bit
            quiet &= stops
            if not quiet:
                break
        return quiet | forcing

    vcf_failed = set()

    def solve_vcf(
        attacker: int, defender: int, depth: int, deadline: float
    ) -> int | None:
        """Attacker to play. Return a winning index, -1 for no VCF, or None if cut off."""
        if depth == 0 or time.perf_counter() >= deadline:
            return None
        position = (attacker, defender)
        if position in vcf_failed:
            return -1
        wins, fours, doubles = analyze(attacker, defender)[:3]
        if wins:
            return (wins & -wins).bit_length() - 1

        # A forced block can itself create a four. A defender win survives
        # any attacking move except occupation of that exact point.
        if fours and (counter := find_wins_swar(defender, attacker)):
            fours &= counter if counter.bit_count() == 1 else 0
        if winning_doubles := fours & doubles:
            return (winning_doubles & -winning_doubles).bit_length() - 1

        complete = True
        for idx, bit in iter_bits(fours):
            after = attacker | bit
            block = new_wins_at_move(after, defender, idx)
            reply = solve_vcf(after, defender | block, depth - 1, deadline)
            if reply is None:
                if time.perf_counter() >= deadline:
                    return None
                complete = False
            elif reply >= 0:
                return idx
        if not complete:
            return None
        vcf_failed.add(position)
        return -1

    vct_nodes = 0
    vct_cut = False
    vct_cache: dict[tuple[int, int, int], int] = {}

    def has_five(bb: int) -> bool:
        for m5, inh in env["windows"]:
            if (m5 & bb) == m5 and not (bb & inh):
                return True
        return False

    def vct_win_move(
        attacker: int, defender: int, depth: int, deadline: float
    ) -> int | None:
        """Bounded win-only threat search; None means the search was cut off."""
        nonlocal vct_nodes, vct_cut
        if depth <= 0 or time.perf_counter() >= deadline or vct_nodes >= 2400:
            vct_cut = True
            return None
        key = (attacker, defender, depth)
        cached = vct_cache.get(key)
        if cached is not None:
            return cached
        vct_nodes += 1
        empty = full_mask & ~(attacker | defender)
        if depth == 4:
            root_threats = analyze(attacker, defender)
            setattr(
                best_move,
                "vct_debug",
                {
                    "empty": empty.bit_count(),
                    "wins": (root_threats[0] & empty).bit_count(),
                    "opp_wins": (analyze(defender, attacker)[0] & empty).bit_count(),
                    "fours": (root_threats[1] & empty).bit_count(),
                    "doubles": (root_threats[2] & empty).bit_count(),
                    "crosses": (root_threats[4] & empty).bit_count(),
                },
            )
        if not empty or has_five(attacker):
            vct_cache[key] = -1
            return -1
        wins = analyze(attacker, defender)[0] & empty
        if wins:
            move = (wins & -wins).bit_length() - 1
            vct_cache[key] = move
            return move
        if analyze(defender, attacker)[0] & empty:
            vct_cache[key] = -1
            return -1
        threats = analyze(attacker, defender)
        candidates = (threats[1] | threats[2] | threats[4]) & empty
        if not candidates:
            vct_cache[key] = -1
            return -1
        ordered = sorted(
            ((topo_prior[idx], idx) for idx, _ in iter_bits(candidates)),
            reverse=True,
        )[:8]
        for _, idx in ordered:
            bit = 1 << idx
            after = attacker | bit
            if has_five(after):
                vct_cache[key] = idx
                return idx
            after_empty = full_mask & ~(after | defender)
            a_wins = analyze(after, defender)[0] & after_empty
            if analyze(defender, after)[0] & after_empty:
                continue
            if a_wins.bit_count() >= 2:
                vct_cache[key] = idx
                return idx
            if a_wins:
                replies = a_wins
            else:
                replies = (
                    analyze(after, defender)[1]
                    | analyze(defender, after)[1]
                    | analyze(defender, after)[4]
                ) & after_empty
                if not replies:
                    continue
            reply_order = sorted(
                ((topo_prior[i], i) for i, _ in iter_bits(replies)),
                reverse=True,
            )[:10]
            all_win = True
            for _, ridx in reply_order:
                defender_after = defender | (1 << ridx)
                if has_five(defender_after):
                    all_win = False
                    break
                result = vct_win_move(after, defender_after, depth - 1, deadline)
                if result is None:
                    return None
                if result < 0:
                    all_win = False
                    break
            if all_win:
                vct_cache[key] = idx
                return idx
        vct_cache[key] = -1
        return -1

    if my_fours or my_crosses:
        hit = vct_win_move(bb_me, bb_opp, 4, t_start + 0.60)
        setattr(best_move, "vct_trace", (vct_nodes, vct_cut, hit))
        if hit is not None and hit >= 0:
            return divmod(hit, nc)

    if my_fours:
        attack = solve_vcf(bb_me, bb_opp, 12, t_start + 0.12)
        if attack is not None and attack >= 0:
            return divmod(attack, nc)

    # A quiet move wins if no single defense stops all next-turn double fours
    # and the opponent has no forcing four to gain a tempo.
    if stone_count >= 5 and not opp_fours:
        builders = (my_fours & my_threes) | my_crosses
        targets = sorted(
            ((topo_prior[idx], idx, bit) for idx, bit in iter_bits(builders)),
            reverse=True,
        )
        for _, idx, bit in targets[:6]:
            if time.perf_counter() >= t_start + 0.20:
                break
            after = bb_me | bit
            next_doubles = analyze(after, bb_opp)[2]
            if next_doubles and not fork_replies(
                next_doubles, after, bb_opp, 0, empty_all ^ bit
            ):
                return divmod(idx, nc)

    # Two missing pairs that share a point already rule out a disjoint cover.
    if color == -1 and not opp_doubles:
        cover = pair_windows()
        if cover is not None:
            return paired_move(*cover, last_black=0)

    root_allowed = empty_all
    urgent_def_mask = 0
    opp_builders = (opp_fours & opp_threes) | opp_crosses
    if opp_doubles:
        root_allowed = fork_replies(opp_doubles, bb_opp, bb_me, my_fours, empty_all)
        if not root_allowed:
            return divmod((opp_doubles & -opp_doubles).bit_length() - 1, nc)
        urgent_def_mask = root_allowed

    if opp_fours:
        threat = solve_vcf(bb_opp, bb_me, 10, time.perf_counter() + 0.12)
        if threat is not None and threat >= 0:
            urgent_def_mask |= (1 << threat) & root_allowed
            priority = urgent_def_mask | my_fours | opp_fours | opp_crosses
            deadline = time.perf_counter() + 0.16
            refuted = checked = 0
            for group in (root_allowed & priority, root_allowed & ~priority):
                for _, bit in iter_bits(group):
                    if time.perf_counter() >= deadline:
                        break
                    # It is their turn immediately after our move, even if
                    # they must spend it blocking. Let solve_vcf play that block.
                    reply = solve_vcf(bb_opp, bb_me | bit, 8, deadline)
                    if reply == -1:
                        checked |= bit
                    elif reply is not None:
                        refuted |= bit
            if refuted != root_allowed:
                root_allowed &= ~refuted
                urgent_def_mask = (urgent_def_mask | checked) & root_allowed

    if root_allowed.bit_count() == 1:
        return divmod(root_allowed.bit_length() - 1, nc)

    active_zone = 0
    for idx, _ in iter_bits(bb_b | bb_w):
        active_zone |= close_mates[idx]

    # PUCT selection with RAVE estimates from rollout moves.
    E_CONST = np.e
    K_RAVE = 240.0

    def generate_candidates(
        b_cur: int, b_other: int, act_zone: int, cur_color: int, is_root: bool = False
    ) -> tuple[list[int], list[float], int, int]:
        emp = full_mask & ~(b_cur | b_other)
        if is_root:
            c_fours, c_doubles, c_threes, c_crosses = (
                my_fours,
                my_doubles,
                my_threes,
                my_crosses,
            )
            o_fours, o_doubles, o_threes, o_builders = (
                opp_fours,
                opp_doubles,
                opp_threes,
                opp_builders,
            )
            urgent = urgent_def_mask
            endgame = b_live_cells if cur_color == -1 and b_live_cnt <= 35 else 0
            allowed = root_allowed
        else:
            # Evaluate the side to play once at expansion, also in reused subtrees.
            c_wins, c_fours, c_doubles, c_threes, c_crosses = analyze(
                b_cur, b_other, "builders"
            )[:5]
            if c_wins:
                return [], [], 1, 0
            o_wins, o_fours, o_doubles = analyze(b_other, b_cur)[:3]
            if o_wins:
                if o_wins.bit_count() > 1:
                    return [], [], -1, 0
                return [o_wins.bit_length() - 1], [1.0], 0, 0
            if c_doubles:
                return [], [], 1, 0
            allowed = emp
            if o_doubles:
                allowed = fork_replies(o_doubles, b_other, b_cur, c_fours, emp)
                if not allowed:
                    return [], [], -1, 0
            o_threes = o_builders = urgent = endgame = 0

        cand_mask = allowed
        if allowed == emp:
            nearby = (
                (act_zone & emp)
                | c_fours
                | o_fours
                | c_crosses
                | o_builders
                | urgent
                | endgame
            )
            cand_mask = nearby or emp

        attack_double, attack_four = (7.6, 3.1) if cur_color == 1 else (5.8, 2.2)
        block_double, block_four = (6.0, 2.3) if cur_color == 1 else (8.2, 3.5)

        limit = 22 if is_root else 14
        special = c_fours | o_fours | c_threes | o_threes | urgent | endgame
        scored = []
        for idx, bit in iter_bits(cand_mask & special):
            score = topo_prior[idx]
            if bit & c_fours:
                score += attack_double if bit & c_doubles else attack_four
            if bit & o_fours:
                score += block_double if bit & o_doubles else block_four
            if bit & c_threes:
                if bit & c_fours:
                    score += 2.5
                score += 2.1 if bit & c_crosses else 0.65
            if bit & o_threes:
                score += 2.8 if bit & o_builders else 0.70
            if bit & urgent:
                score += 8.5
            if bit & endgame:
                score += 1.2
            scored.append((score, idx))

        # The first `limit` quiet points suffice even when no special point ranks.
        quiet = cand_mask & ~special
        if quiet.bit_count() <= limit:
            scored.extend((topo_prior[idx], idx) for idx, _ in iter_bits(quiet))
        else:
            needed = limit
            for score, idx, bit in env["topo_order"]:
                if quiet & bit:
                    scored.append((score, idx))
                    needed -= 1
                    if not needed:
                        break
        scored.sort(reverse=True)
        del scored[limit:]

        moves = [idx for _, idx in scored]
        max_s = scored[0][0]
        exps = [E_CONST ** max(-10.0, (sc - max_s) * 0.85) for sc, _ in scored]
        inv_sum = 1.0 / sum(exps)
        return moves, [x * inv_sum for x in exps], 0, allowed

    class MCTSNode:
        """Status is 1 for a win, -1 for a loss, or 0 for unresolved, from this turn."""

        __slots__ = (
            "turn_color",
            "moves",
            "moves_mask",
            "bit_to_idx",
            "priors",
            "visits",
            "values",
            "amaf_visits",
            "amaf_values",
            "children",
            "valid_idxs",
            "total_visits",
            "status",
            "remaining",
        )

        def __init__(
            self,
            turn_color: int,
            moves: list[int],
            priors: list[float],
            status: int,
            allowed: int,
        ) -> None:
            self.turn_color = turn_color
            self.moves = moves
            self.bit_to_idx = {1 << m: i for i, m in enumerate(moves)}
            self.moves_mask = sum(self.bit_to_idx)
            self.priors = priors
            k = len(moves)
            self.visits = [0] * k
            self.values = [0.0] * k
            self.amaf_visits = [2] * k
            self.amaf_values = [1.0] * k
            self.children = [None] * k
            self.valid_idxs = list(range(k))
            self.total_visits = 0
            self.status = status
            self.remaining = allowed & ~self.moves_mask

        def inherit(self, previous: "MCTSNode") -> None:
            # Priors and indices describe the fresh root. Statistics belong to moves.
            for bit, i in self.bit_to_idx.items():
                j = previous.bit_to_idx.get(bit)
                if j is None:
                    continue
                self.visits[i] = previous.visits[j]
                self.values[i] = previous.values[j]
                self.amaf_visits[i] = previous.amaf_visits[j]
                self.amaf_values[i] = previous.amaf_values[j]
                child = self.children[i] = previous.children[j]
                if child is not None:
                    if child.status == -1:
                        self.status = 1
                    elif child.status == 1:
                        self.valid_idxs.remove(i)
            self.total_visits = sum(self.visits)
            if not self.valid_idxs:
                self.widen()

        def widen(self) -> None:
            """If the shortlist loses, try the remaining legal moves before proving loss."""
            if not self.remaining:
                self.status = -1
                return
            moves = sorted(
                (i for i, _ in iter_bits(self.remaining)),
                key=topo_prior.__getitem__,
                reverse=True,
            )
            start = len(self.moves)
            count = len(moves)
            self.moves.extend(moves)
            self.moves_mask |= self.remaining
            self.remaining = 0
            self.bit_to_idx.update((1 << m, i) for i, m in enumerate(moves, start))
            self.priors.extend([1.0 / count] * count)
            self.visits.extend([0] * count)
            self.values.extend([0.0] * count)
            self.amaf_visits.extend([2] * count)
            self.amaf_values.extend([1.0] * count)
            self.children.extend([None] * count)
            self.valid_idxs = list(range(start, start + count))

    root = MCTSNode(
        color, *generate_candidates(bb_me, bb_opp, active_zone, color, True)
    )
    previous = env["saved_root"]
    if previous is not None and previous.turn_color == color:
        prev_b, prev_w = env["saved_bb_b"], env["saved_bb_w"]
        new_b, new_w = bb_b ^ prev_b, bb_w ^ prev_w
        if not (new_b & prev_b or new_w & prev_w):
            for bit in (new_b, new_w) if color == 1 else (new_w, new_b):
                i = previous.bit_to_idx.get(bit)
                if i is None or previous.children[i] is None:
                    break
                previous = previous.children[i]
            else:
                # A solved continuation can fall below the new root cutoff.
                if previous.status == 1:
                    for i, child in enumerate(previous.children):
                        if child is not None and child.status == -1:
                            return divmod(previous.moves[i], nc)
                root.inherit(previous)

    def evaluate_cutoff(b_cur: int, b_other: int, cur_color: int) -> float:
        c_wins, c_fours, c_doubles, _, _, c_live, _, c_potential = analyze(
            b_cur, b_other, "score"
        )
        if c_wins:
            return 0.96
        o_wins, o_fours, o_doubles, _, _, o_live, _, o_potential = analyze(
            b_other, b_cur, "score"
        )
        if o_wins & (o_wins - 1):
            return 0.04

        b_live = c_live if cur_color == 1 else o_live
        if not b_live:
            return 0.02 if cur_color == 1 else 0.98

        draw_bias = -0.32 if cur_color == 1 else 0.32
        diff = (
            1.70 * (c_doubles.bit_count() - o_doubles.bit_count())
            + 0.38 * (c_fours.bit_count() - o_fours.bit_count())
            + 0.014 * (c_potential - o_potential)
            + draw_bias
        )
        clamped = max(-8.0, min(8.0, diff))
        return 1.0 / (1.0 + (E_CONST ** (-clamped)))

    def tactical_rollout(
        b_cur: int, b_other: int, act_zone: int, cur_color: int, last_move: int
    ) -> tuple[float, int, int]:
        nonlocal r_ptr
        start_color = cur_color
        played_b = 0
        played_w = 0
        # Every tree move came from an unresolved node: it could not win
        # immediately and it blocked any existing threat. Only its lines changed.
        w_oth = new_wins_at_move(b_other, b_cur, last_move)

        for _ in range(12):
            occ = b_cur | b_other
            emp = full_mask & ~occ
            if not emp:
                return (1.0 if start_color == -1 else 0.0), played_b, played_w

            if w_oth:
                if w_oth & (w_oth - 1):
                    return (
                        (0.0 if cur_color == start_color else 1.0),
                        played_b,
                        played_w,
                    )
                mv_bit = w_oth
                mv_idx = mv_bit.bit_length() - 1
            else:
                cand = (act_zone & emp) or emp
                rv = rand_pool[r_ptr & 8191]
                r_ptr += 1
                sh1 = cand >> (off1 := rv % n_cells)
                idx1 = (
                    (off1 + (sh1 & -sh1).bit_length() - 1)
                    if sh1
                    else ((cand & -cand).bit_length() - 1)
                )
                sh2 = cand >> (off2 := (rv >> 9) % n_cells)
                idx2 = (
                    (off2 + (sh2 & -sh2).bit_length() - 1)
                    if sh2
                    else ((cand & -cand).bit_length() - 1)
                )
                mv_idx = idx1 if topo_prior[idx1] >= topo_prior[idx2] else idx2
                mv_bit = 1 << mv_idx

            b_cur |= mv_bit
            if cur_color == 1:
                played_b |= mv_bit
            else:
                played_w |= mv_bit
            act_zone |= close_mates[mv_idx]

            w_oth = new_wins_at_move(b_cur, b_other, mv_idx)
            b_cur, b_other = b_other, b_cur
            cur_color = -cur_color

        v_cur = evaluate_cutoff(b_cur, b_other, cur_color)
        return (
            (v_cur if cur_color == start_color else (1.0 - v_cur)),
            played_b,
            played_w,
        )

    if stone_count == 1:
        time_budget = 5.0
    elif stone_count <= 8:
        time_budget = 5.0
    elif stone_count <= 68:
        time_budget = 5.0
    elif stone_count <= 115:
        time_budget = 5.0
    else:
        time_budget = 5.0

    deadline = t_start + time_budget

    c_puct = 1.30
    iters = 0

    while root.status == 0:
        if (iters & 31) == 0:
            now = time.perf_counter()
            if now >= deadline:
                break
            if len(root.valid_idxs) == 1 and not root.remaining:
                break
            if iters >= 384 and len(root.valid_idxs) >= 2:
                elapsed = now - t_start
                if elapsed > 1e-4:
                    est_rem = int((iters / elapsed) * (deadline - now))
                    s_vis = sorted(
                        (root.visits[i] for i in root.valid_idxs), reverse=True
                    )
                    if s_vis[0] - s_vis[1] > est_rem and s_vis[0] >= 200:
                        break
                    if iters >= 960 and s_vis[0] > s_vis[1] * 3.6:
                        break
                if (
                    not urgent_def_mask
                    and not my_fours
                    and not opp_fours
                    and not opp_builders
                ):
                    qs = [
                        root.values[i] / root.visits[i]
                        for i in root.valid_idxs
                        if root.visits[i] >= 16
                    ]
                    if qs:
                        max_q = max(qs)
                        if color == -1 and max_q >= 0.91 and stone_count >= 50:
                            break
                        if color == 1 and max_q <= 0.09 and stone_count >= 65:
                            break

        iters += 1
        node = root
        b_cur, b_other = bb_me, bb_opp
        act_z = active_zone
        path = []
        path_b = 0
        path_w = 0

        while node.status == 0:
            vis = node.visits
            vals = node.values
            a_vis = node.amaf_visits
            a_vals = node.amaf_values
            pris = node.priors
            ch_list = node.children
            v_idxs = node.valid_idxs
            sqrt_n = ((node.total_visits + 1) ** 0.5) * c_puct

            if len(v_idxs) == len(vis):
                scores = [
                    (3.0 * val + K_RAVE * (av_v / av)) / (K_RAVE + 3.0 * v)
                    + sqrt_n * p / (1 + v)
                    for v, val, av, av_v, p in zip(vis, vals, a_vis, a_vals, pris)
                ]
                best_idx = scores.index(max(scores))
            else:
                best_idx = max(
                    v_idxs,
                    key=lambda i: (
                        (3.0 * vals[i] + K_RAVE * (a_vals[i] / a_vis[i]))
                        / (K_RAVE + 3.0 * vis[i])
                        + sqrt_n * pris[i] / (1 + vis[i])
                    ),
                )

            mv = node.moves[best_idx]
            mv_bit = 1 << mv
            b_cur |= mv_bit
            if node.turn_color == 1:
                path_b |= mv_bit
            else:
                path_w |= mv_bit
            path.append((node, best_idx))

            act_z |= close_mates[mv]
            b_cur, b_other = b_other, b_cur

            nxt = ch_list[best_idx]
            if nxt is None:
                if vis[best_idx] == 0 and node is not root:
                    break
                if (b_cur | b_other) == full_mask:
                    # A full board without five awards the game to White.
                    nxt = MCTSNode(-node.turn_color, [], [], node.turn_color, 0)
                else:
                    candidates = generate_candidates(
                        b_cur, b_other, act_z, -node.turn_color
                    )
                    nxt = MCTSNode(-node.turn_color, *candidates)
                ch_list[best_idx] = nxt
                node = nxt
                break
            node = nxt

        roll_b = 0
        roll_w = 0
        if node.status != 0:
            leaf_val = 1.0 if node.status == 1 else 0.0
            val_color = node.turn_color
        else:
            cur_col = -path[-1][0].turn_color
            leaf_val, roll_b, roll_w = tactical_rollout(
                b_cur, b_other, act_z, cur_col, mv
            )
            val_color = cur_col

        all_b = path_b | roll_b
        all_w = path_w | roll_w

        for p_node, c_idx in reversed(path):
            p_node.total_visits += 1
            p_node.visits[c_idx] += 1
            r_p = leaf_val if p_node.turn_color == val_color else (1.0 - leaf_val)
            p_node.values[c_idx] += r_p

            tmp_m = (all_b if p_node.turn_color == 1 else all_w) & p_node.moves_mask
            b_map = p_node.bit_to_idx
            a_vis = p_node.amaf_visits
            a_vals = p_node.amaf_values
            while tmp_m:
                lsb = tmp_m & -tmp_m
                m_i = b_map[lsb]
                a_vis[m_i] += 1
                a_vals[m_i] += r_p
                tmp_m ^= lsb

            ch = p_node.children[c_idx]
            if ch is not None and p_node.status == 0:
                if ch.status == -1:
                    p_node.status = 1
                    leaf_val = 1.0
                    val_color = p_node.turn_color
                elif ch.status == 1:
                    p_node.valid_idxs.remove(c_idx)
                    if not p_node.valid_idxs:
                        p_node.widen()
                        if p_node.status == -1:
                            leaf_val = 0.0
                            val_color = p_node.turn_color

    env["r_ptr"] = r_ptr
    env["saved_root"] = root
    env["saved_bb_b"] = bb_b
    env["saved_bb_w"] = bb_w

    win_moves = [
        root.moves[i]
        for i, ch in enumerate(root.children)
        if ch is not None and ch.status == -1
    ]
    if win_moves:
        return divmod(win_moves[0], nc)

    pool = root.valid_idxs or range(len(root.moves))
    best_i = max(
        pool,
        key=lambda i: (root.visits[i], root.values[i] / (root.visits[i] or 1)),
    )
    r, c = divmod(root.moves[best_i], nc)
    ###########################################################################
    return r, c

### TODO
def check_result(state):
    """ Given the current state=(board, edgeH, edgeV),
        this function checks if a player has already won the game.
        
        This function returns (gameover, winning_line).
        
        gameover: bool
            * True if a player has won or the game ends in a draw.
            * False if the game has not yet ended.
        
        winning_line: a 5*2 NumPy array
            * The positions (r, c) of the five stones that make a player win.
            * If no one wins (yet), its 10 elements are all -1.
            
        You can write between the two rows of #.
    """
    ###########################################################################
    board, edgeH, edgeV = state
    nr, nc = board.shape

    for r in range(nr):
        c = 0
        while c < nc:
            val = int(board[r, c])
            if val == 0:
                c += 1
                continue
            c0 = c
            while c + 1 < nc and edgeH[r, c] and int(board[r, c + 1]) == val:
                c += 1
            if c - c0 + 1 == 5:
                return True, np.array([[r, k] for k in range(c0, c + 1)])
            c += 1

    for c in range(nc):
        r = 0
        while r < nr:
            val = int(board[r, c])
            if val == 0:
                r += 1
                continue
            r0 = r
            while r + 1 < nr and edgeV[r, c] and int(board[r + 1, c]) == val:
                r += 1
            if r - r0 + 1 == 5:
                return True, np.array([[k, c] for k in range(r0, r + 1)])
            r += 1

    diag_starts = [(1, 1, max(0, -d), max(0, d)) for d in range(-(nr - 5), nc - 4)] + [
        (1, -1, max(0, s - nc + 1), s - max(0, s - nc + 1))
        for s in range(4, nr + nc - 5)
    ]
    for dr, dc, r, c in diag_starts:
        while 0 <= r < nr and 0 <= c < nc:
            val = int(board[r, c])
            if val == 0:
                r += dr
                c += dc
                continue
            r0, c0 = r, c
            while (
                0 <= r + dr < nr
                and 0 <= c + dc < nc
                and int(board[r + dr, c + dc]) == val
            ):
                r += dr
                c += dc
            if r - r0 + 1 == 5:
                return True, np.array([[r0 + k * dr, c0 + k * dc] for k in range(5)])
            r += dr
            c += dc

    if not np.any(board == 0):
        return True, np.ones((5, 2)) * -1
    ###########################################################################
    return False, np.ones((5, 2)) * -1

### TODO
def main(human_color):
    """ This function is the cornerstone of the program.
        In short, it creates a game window, initializes the game,
        and updates the game according to two players' movements.
        
        If human_color = +1, you are Black, and the computer is White.
        If human_color = -1, you are White, and the computer is Black.
        Otherwise, the window is closed.
       (Optionally, it shows a game between the computer and itself.)
        
        The computer places its stones according to best_move(state, color).
        
        Several variables (running, gameover, congratulated, previous_move)
        have been defined for you.
        You must update them according to the progress of the game.
        
        You can write between the two rows of #.
    """
    pg.init()
    board = np.zeros((NUM_OF_ROWS, NUM_OF_COLS)).astype(int)

    random = np.random.random
    edgeH = random((NUM_OF_ROWS, NUM_OF_COLS-1)) < CONNECTIVITY_HORIZONTAL
    edgeV = random((NUM_OF_ROWS-1, NUM_OF_COLS)) < CONNECTIVITY_VERTICAL

    state = (board, edgeH, edgeV)
    surface = draw_board(state)
    
    running = True # turns False once you try to close the game window
    gameover = False # turns True once the game has ended
    congratulated = False # turns True once the game result is printed
    
    previous_move = None # after the first move, it stores the position
                         # (r, c) at which a stone has just been placed
    
    ###########################################################################   
    
    def mouse_move(_state: tuple, _color: int) -> tuple[int, int] | None:
        nonlocal running
        event = pg.event.wait()
        running = event.type != pg.QUIT
        if event.type == pg.MOUSEBUTTONDOWN:
            x, y = event.pos
            return round((y - PAD_y) / SEP_y), round((x - PAD_x) / SEP_x)
        return None

    players = {1: best_move, -1: best_move, human_color: mouse_move}
    color = 1
    winning_line = None
    while running and human_color in (-1, 1):
        if gameover:
            if not congratulated:
                winner = 0
                for row, col in winning_line[(winning_line >= 0).all(axis=1)]:
                    winner = board[row, col]
                    draw_stone(surface, row, col, winner, highlight=True)
                print_result(surface, winner)
                congratulated = True
            running = pg.event.wait().type != pg.QUIT
            continue

        move = players[color](state, color)
        if move not in zip(*np.nonzero(board == 0)):
            continue
        if previous_move is not None:
            draw_stone(surface, *previous_move, board[previous_move])
        board[move] = color
        draw_stone(surface, *move, color, highlight=True)
        previous_move = move
        gameover, winning_line = check_result(state)
        pg.event.clear(pg.MOUSEBUTTONDOWN)  # Pending clicks belong to the ending turn.
        color = -color
                
    ###########################################################################
    
    pg.quit()
    return state

if __name__ == '__main__':
    
    SEED = 5002 # used to initalize board; you can change it
    WINDOW_CAPTION += f' (seed: {SEED})'
    
    np.random.seed(SEED)
    state = main(human_color=+1)