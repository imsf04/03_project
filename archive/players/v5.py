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
    t_start = time.time()
    board, edgeH, edgeV = state
    nr, nc = board.shape
    n_cells = nr * nc

    # --- 1. Static Topology Compiler & Cross-Turn Cache (Zero extra imports) ---
    cache = getattr(best_move, '_cache', None)
    if cache is None:
        cache = {}
        best_move._cache = cache

    key = (nr, nc, edgeH.tobytes(), edgeV.tobytes())
    env = cache.get(key)
    if env is None:
        cache.clear()
        full_mask = (1 << n_cells) - 1

        def conn(r, c, dr, dc):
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
            swar_dirs.append((e1, m4, step, 2 * step, 3 * step, 4 * step, 5 * step, e1 >> (4 * step)))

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
                    ((1 << ((r0 - dr) * nc + (c0 - dc))) if conn(r0, c0, -dr, -dc) else 0)
                    | ((1 << ((r4 + dr) * nc + (c4 + dc))) if conn(r4, c4, dr, dc) else 0)
                )
                pair = (m5, inh)
                for i_p, p in enumerate(pts):
                    local_win_masks[p].append(pair)
                    for i_p2, p2 in enumerate(pts):
                        if p != p2 and abs(i_p - i_p2) <= 2:
                            close_mates[p] |= (1 << p2)

        nbr_dirs = ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1))
        for r in range(nr):
            for c in range(nc):
                p = r * nc + c
                for dr, dc in nbr_dirs:
                    if conn(r, c, dr, dc):
                        close_mates[p] |= (1 << ((r + dr) * nc + (c + dc)))

        rr_g, cc_g = np.meshgrid(np.arange(nr), np.arange(nc), indexing='ij')
        c_dist = ((rr_g - (nr - 1) * 0.5) / max(nr, 1)) ** 2 + ((cc_g - (nc - 1) * 0.5) / max(nc, 1)) ** 2
        c_bonus = (1.0 - c_dist.ravel()).astype(np.float32)

        # Cross-Parity Hub Prior: couples Even/Odd diagonal subgrids via surviving H/V bridges
        topo_raw = 1.25 * ortho_deg + 0.80 * diag_deg + 0.28 * (ortho_deg * diag_deg) + 1.15 * c_bonus
        t_max = float(topo_raw.max()) if (topo_raw.size and topo_raw.max() > 0) else 1.0
        topo_prior = (topo_raw / t_max).tolist()
        best_opening_idx = int(np.argmax(topo_raw))

        rng_z = np.random.RandomState(5002 + nr * 31 + nc)
        zob_b = [int(rng_z.randint(1, (1 << 62) - 1, dtype=np.int64)) for _ in range(n_cells)]
        zob_w = [int(rng_z.randint(1, (1 << 62) - 1, dtype=np.int64)) for _ in range(n_cells)]
        rand_pool = rng_z.randint(0, 1048576, size=8192).tolist()

        env = {
            'full_mask': full_mask,
            'swar_dirs': tuple(swar_dirs),
            'close_mates': tuple(close_mates),
            'local_win_masks': tuple(tuple(x) for x in local_win_masks),
            'topo_prior': tuple(topo_prior),
            'best_open': best_opening_idx,
            'zob_b': tuple(zob_b),
            'zob_w': tuple(zob_w),
            'rand_pool': rand_pool,
            'r_ptr': 0,
            'saved_root': None,
            'saved_bb_b': 0,
            'saved_bb_w': 0,
        }
        cache[key] = env

    full_mask = env['full_mask']
    swar_dirs = env['swar_dirs']
    close_mates = env['close_mates']
    local_win_masks = env['local_win_masks']
    topo_prior = env['topo_prior']
    zob_b = env['zob_b']
    zob_w = env['zob_w']
    rand_pool = env['rand_pool']
    r_ptr = env['r_ptr']

    # --- 2. Bitboard State Encoding ---
    bb_b = 0
    bb_w = 0
    active_zone = 0
    flat = board.ravel()
    nz = np.flatnonzero(flat)
    stone_count = len(nz)
    if stone_count == 0:
        env['saved_root'] = None
        return divmod(env['best_open'], nc)

    for idx in nz:
        idx_i = int(idx)
        bit = 1 << idx_i
        if flat[idx_i] == 1:
            bb_b |= bit
        else:
            bb_w |= bit
        active_zone |= close_mates[idx_i]

    bb_me, bb_opp = (bb_b, bb_w) if color == 1 else (bb_w, bb_b)
    empty_all = full_mask & ~(bb_me | bb_opp)
    if empty_all == 0:
        return 0, 0
    if (empty_all & (empty_all - 1)) == 0:
        return divmod(empty_all.bit_length() - 1, nc)

    # --- 3. Unified CSA Bit-Parallel Analyzer & O(1) Incremental Primitives ---
    def check_win_local(bb, move_idx):
        return any((bb & m5) == m5 and not (bb & inh) for m5, inh in local_win_masks[move_idx])

    def new_wins_at_move(bb_after, b_other, move_idx):
        wins = 0
        for m5, inh in local_win_masks[move_idx]:
            if not (m5 & b_other) and not (bb_after & inh):
                missing = m5 & ~bb_after
                if missing and not (missing & (missing - 1)):
                    wins |= missing
        return wins

    def find_wins_swar(b_me, b_op):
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

    def eval_leaf_csa(b_me, b_op):
        """
        Single-pass 5-to-3 Carry-Save Adder leaf analyzer (~15.5 us):
        Extracts Exact-5 wins, 3-of-5 threats (t1, t2), live flag, and 1/2-stone potential simultaneously.
        """
        emp = full_mask & ~(b_me | b_op)
        raw_w = t1 = t2 = 0
        live_any = False
        pot_21 = 0
        for e1, m4, s1, s2, s3, s4, s5, e1_4 in swar_dirs:
            op_any = b_op | (b_op >> s1) | (b_op >> s2) | (b_op >> s3) | (b_op >> s4)
            vw = m4 & ~op_any & ~((b_me & e1) << s1) & ~((b_me >> s5) & e1_4)
            if not vw:
                continue
            live_any = True
            b0, b1, b2, b3, b4 = b_me, b_me >> s1, b_me >> s2, b_me >> s3, b_me >> s4
            sa = b0 ^ b1 ^ b2
            ca = (b0 & b1) | (b1 & b2) | (b0 & b2)
            bit0 = sa ^ b3 ^ b4
            cb = (sa & b3) | (b3 & b4) | (sa & b4)
            bit1 = ca ^ cb
            bit2 = ca & cb

            not_b2 = vw & ~bit2
            pot_21 += (not_b2 & ~bit1 & bit0).bit_count() + 6 * (not_b2 & bit1 & ~bit0).bit_count()

            if w4 := (vw & bit2 & ~bit1 & ~bit0):
                raw_w |= w4 | (w4 << s1) | (w4 << s2) | (w4 << s3) | (w4 << s4)

            if w3 := (not_b2 & bit1 & bit0):
                u0 = w3 & emp
                u1 = (w3 << s1) & emp
                u2 = (w3 << s2) & emp
                u3 = (w3 << s3) & emp
                u4 = (w3 << s4) & emp
                d_t1 = u0
                d_t2 = d_t1 & u1; d_t1 |= u1
                d_t2 |= d_t1 & u2; d_t1 |= u2
                d_t2 |= d_t1 & u3; d_t1 |= u3
                d_t2 |= d_t1 & u4; d_t1 |= u4
                t2 |= d_t2 | (t1 & d_t1)
                t1 |= d_t1

        return raw_w & emp, t1, t2, live_any, pot_21

    def analyze_full(b_me, b_op):
        """Root/Node full structural decomposition including Open-3 builders (hot2/fork2) & live cells."""
        emp = full_mask & ~(b_me | b_op)
        raw_w = t1 = t2 = hot2 = fork2 = live_cells = 0
        live_cnt = 0
        for e1, m4, s1, s2, s3, s4, s5, e1_4 in swar_dirs:
            op_any = b_op | (b_op >> s1) | (b_op >> s2) | (b_op >> s3) | (b_op >> s4)
            vw = m4 & ~op_any & ~((b_me & e1) << s1) & ~((b_me >> s5) & e1_4)
            if not vw:
                continue
            live_cnt += vw.bit_count()
            live_cells |= vw | (vw << s1) | (vw << s2) | (vw << s3) | (vw << s4)

            b0, b1, b2, b3, b4 = b_me, b_me >> s1, b_me >> s2, b_me >> s3, b_me >> s4
            sa = b0 ^ b1 ^ b2
            ca = (b0 & b1) | (b1 & b2) | (b0 & b2)
            bit0 = sa ^ b3 ^ b4
            cb = (sa & b3) | (b3 & b4) | (sa & b4)
            bit1 = ca ^ cb
            bit2 = ca & cb

            not_b2 = vw & ~bit2
            if w2 := (not_b2 & bit1 & ~bit0):
                d_h2 = (w2 | (w2 << s1) | (w2 << s2) | (w2 << s3) | (w2 << s4)) & emp
                fork2 |= hot2 & d_h2
                hot2 |= d_h2

            if w4 := (vw & bit2 & ~bit1 & ~bit0):
                raw_w |= w4 | (w4 << s1) | (w4 << s2) | (w4 << s3) | (w4 << s4)

            if w3 := (not_b2 & bit1 & bit0):
                u0 = w3 & emp
                u1 = (w3 << s1) & emp
                u2 = (w3 << s2) & emp
                u3 = (w3 << s3) & emp
                u4 = (w3 << s4) & emp
                d_t1 = u0
                d_t2 = d_t1 & u1; d_t1 |= u1
                d_t2 |= d_t1 & u2; d_t1 |= u2
                d_t2 |= d_t1 & u3; d_t1 |= u3
                d_t2 |= d_t1 & u4; d_t1 |= u4
                t2 |= d_t2 | (t1 & d_t1)
                t1 |= d_t1

        return raw_w & emp, t1, t2, hot2, fork2, live_cnt, (live_cells & emp)

    def iter_bits(mask):
        while mask:
            lsb = mask & -mask
            yield lsb.bit_length() - 1, lsb
            mask ^= lsb

    # --- 4. Symmetric Sword & Shield Root Solver + Dead-Board Instant Play ---
    my_wins, my_t1, my_t2, my_hot2, my_fork2, my_live_cnt, my_live_cells = analyze_full(bb_me, bb_opp)
    if my_wins:
        return divmod((my_wins & -my_wins).bit_length() - 1, nc)

    opp_wins, opp_t1, opp_t2, opp_hot2, opp_fork2, opp_live_cnt, opp_live_cells = analyze_full(bb_opp, bb_me)
    if opp_wins:
        best_idx = max(
            (idx for idx, _ in iter_bits(opp_wins)),
            key=lambda idx: topo_prior[idx] + (5.0 if (my_t2 >> idx) & 1 else (2.0 if (my_t1 >> idx) & 1 else 0.0)),
        )
        return divmod(best_idx, nc)

    b_live_cnt = my_live_cnt if color == 1 else opp_live_cnt
    w_live_cells = opp_live_cells if color == 1 else my_live_cells
    b_live_cells = my_live_cells if color == 1 else opp_live_cells

    if b_live_cnt == 0:
        target_mask = w_live_cells or empty_all
        best_idx = max((idx for idx, _ in iter_bits(target_mask)), key=topo_prior.__getitem__)
        return divmod(best_idx, nc)

    # (A) Sword: Exact-5 Offensive VCF Solver (up to 12 plies)
    vcf_deadline = t_start + 0.12
    vcf_failed = set()

    def solve_vcf(b_att, b_def, h_key, depth, deadline_ts):
        if depth <= 0 or h_key in vcf_failed or time.time() > deadline_ts:
            return -1
        _, a_t1, a_t2, _, _ = eval_leaf_csa(b_att, b_def)
        if not a_t1:
            vcf_failed.add(h_key)
            return -1
        for idx, bit in (*iter_bits(a_t2), *iter_bits(a_t1 & ~a_t2)):
            nb_att = b_att | bit
            w_after = new_wins_at_move(nb_att, b_def, idx)
            if not w_after:
                continue
            if w_after & (w_after - 1):
                return idx
            rep_idx = w_after.bit_length() - 1
            nb_def = b_def | w_after
            if check_win_local(nb_def, rep_idx):
                continue
            if solve_vcf(nb_att, nb_def, h_key ^ zob_b[idx] ^ zob_w[rep_idx], depth - 1, deadline_ts) != -1:
                return idx
        vcf_failed.add(h_key)
        return -1

    vcf_mv = solve_vcf(bb_me, bb_opp, 0, 12, vcf_deadline)
    if vcf_mv != -1:
        return divmod(vcf_mv, nc)

    # (B) Sword Stage 2: Shallow VCT (1-step quiet fork creating >=2 disjoint Open-4 threats)
    if stone_count >= 5 and not opp_t1:
        vct_cands = (my_t1 & my_hot2) | my_fork2
        if vct_cands:
            vct_list = sorted(
                ((topo_prior[idx], idx, bit) for idx, bit in iter_bits(vct_cands)),
                reverse=True,
            )[:6]
            for _, idx, bit in vct_list:
                if time.time() > t_start + 0.20:
                    break
                nb_me = bb_me | bit
                _, op_c_t1, _, _, _ = eval_leaf_csa(bb_opp, nb_me)
                _, _, my_next_t2, _, _ = eval_leaf_csa(nb_me, bb_opp)
                if my_next_t2 and not op_c_t1:
                    unstoppable_spots = 0
                    for n_idx, n_bit in iter_bits(my_next_t2):
                        w2 = new_wins_at_move(nb_me | n_bit, bb_opp, n_idx)
                        if w2 & (w2 - 1):
                            if unstoppable_spots == 0:
                                unstoppable_spots = n_bit | w2
                            else:
                                unstoppable_spots &= (n_bit | w2)
                                if unstoppable_spots == 0:
                                    return divmod(idx, nc)

    # (C) Symmetric Iron Shield: Detect & Refute Opponent's Multi-Ply VCF + Open-4 + Double-3 Forks!
    urgent_def_mask = 0
    verified_shield_mask = 0

    if opp_t2:
        for idx, bit in iter_bits(opp_t2):
            w_op = new_wins_at_move(bb_opp | bit, bb_me, idx)
            if w_op & (w_op - 1):
                urgent_def_mask |= (bit | w_op) & empty_all

    vcf_failed.clear()
    opp_vcf_deadline = time.time() + 0.12
    opp_kill_idx = solve_vcf(bb_opp, bb_me, 0, 10, opp_vcf_deadline)
    if opp_kill_idx != -1:
        shield_pool = (urgent_def_mask | opp_t1 | opp_fork2 | my_t1 | (1 << opp_kill_idx)) & empty_all
        shield_sorted = sorted(
            ((topo_prior[idx] + (3.0 if (urgent_def_mask >> idx) & 1 else 0.0), idx, bit) for idx, bit in iter_bits(shield_pool)),
            reverse=True,
        )[:14]
        refute_deadline = time.time() + 0.16
        for _, s_idx, s_bit in shield_sorted:
            if time.time() > refute_deadline:
                break
            nb_me = bb_me | s_bit
            my_w_after = new_wins_at_move(nb_me, bb_opp, s_idx)
            if my_w_after:
                rep_i = my_w_after.bit_length() - 1
                nb_opp = bb_opp | my_w_after
                if check_win_local(nb_opp, rep_i):
                    continue
                vcf_failed.clear()
                if solve_vcf(nb_opp, nb_me, 0, 8, refute_deadline) == -1:
                    verified_shield_mask |= s_bit
            else:
                vcf_failed.clear()
                if solve_vcf(bb_opp, nb_me, 0, 8, refute_deadline) == -1:
                    verified_shield_mask |= s_bit

        if verified_shield_mask:
            if (verified_shield_mask & (verified_shield_mask - 1)) == 0:
                return divmod(verified_shield_mask.bit_length() - 1, nc)
            urgent_def_mask = verified_shield_mask
        else:
            urgent_def_mask |= (1 << opp_kill_idx) | opp_t2

    opp_vct_forks = ((opp_t1 & opp_hot2) | opp_fork2) & empty_all

    if color == -1 and b_live_cnt <= 10 and not my_t1 and not opp_t1 and not opp_vct_forks and b_live_cells:
        best_idx = max(
            (idx for idx, _ in iter_bits(b_live_cells)),
            key=lambda idx: topo_prior[idx] + (1.5 if (w_live_cells >> idx) & 1 else 0.0),
        )
        return divmod(best_idx, nc)

    # --- 5. Branchless Algebra PUCT+RAVE + Dual-Scale Hybrid Evaluator ---
    E_CONST = 2.718281828459045
    K_RAVE = 240.0

    def generate_candidates(b_cur, b_other, act_zone, cur_color, is_root=False):
        emp = full_mask & ~(b_cur | b_other)
        c_wins, c_t1, c_t2, _, _ = eval_leaf_csa(b_cur, b_other)
        if c_wins:
            return [(c_wins & -c_wins).bit_length() - 1], [1.0], 1

        o_wins, o_t1, o_t2, _, _ = eval_leaf_csa(b_other, b_cur)
        if o_wins:
            return (
                [(o_wins & -o_wins).bit_length() - 1],
                [1.0],
                (-1 if (o_wins & (o_wins - 1)) else 0),
            )

        if is_root and verified_shield_mask:
            cand_mask = verified_shield_mask
        else:
            c_fk2 = my_fork2 if is_root else 0
            o_fk2 = opp_vct_forks if is_root else 0
            urg_m = urgent_def_mask if is_root else 0
            pollute_m = b_live_cells if (is_root and cur_color == -1 and b_live_cnt <= 35) else 0
            cand_mask = (act_zone & emp) | c_t1 | o_t1 | c_fk2 | o_fk2 | urg_m | pollute_m
            if not cand_mask:
                cand_mask = emp

        c_h2 = my_hot2 if is_root else 0
        c_fk2 = my_fork2 if is_root else 0
        o_h2 = opp_hot2 if is_root else 0
        o_fk2 = opp_vct_forks if is_root else 0
        urg_m = urgent_def_mask if is_root else 0
        pollute_m = b_live_cells if (is_root and cur_color == -1 and b_live_cnt <= 35) else 0

        att_w2, att_w1 = (7.6, 3.1) if cur_color == 1 else (5.8, 2.2)
        def_w2, def_w1 = (6.0, 2.3) if cur_color == 1 else (8.2, 3.5)

        scored = sorted(
            (
                (
                    topo_prior[idx]
                    + (att_w2 if (c_t2 & bit) else (att_w1 if (c_t1 & bit) else 0.0))
                    + (def_w2 if (o_t2 & bit) else (def_w1 if (o_t1 & bit) else 0.0))
                    + (2.5 if ((c_t1 & bit) and (c_h2 & bit)) else 0.0)
                    + (2.1 if (c_fk2 & bit) else (0.65 if (c_h2 & bit) else 0.0))
                    + (2.8 if (o_fk2 & bit) else (0.70 if (o_h2 & bit) else 0.0))
                    + (8.5 if (urg_m & bit) else 0.0)
                    + (1.2 if (pollute_m & bit) else 0.0),
                    idx,
                )
                for idx, bit in iter_bits(cand_mask)
            ),
            reverse=True,
        )[: (22 if is_root else 14)]

        moves = [idx for _, idx in scored]
        max_s = scored[0][0]
        exps = [E_CONST ** max(-10.0, min(6.0, (sc - max_s) * 0.85)) for sc, _ in scored]
        inv_sum = 1.0 / sum(exps)
        return moves, [x * inv_sum for x in exps], 0

    class MCTSNode:
        __slots__ = (
            'move', 'turn_color', 'moves', 'moves_mask', 'bit_to_idx', 'priors',
            'visits', 'values', 'amaf_visits', 'amaf_values', 'children',
            'valid_idxs', 'total_visits', 'status'
        )
        def __init__(self, move, turn_color, moves, priors, status):
            self.move = move
            self.turn_color = turn_color
            self.moves = moves
            self.bit_to_idx = {(1 << m): i for i, m in enumerate(moves)}
            self.moves_mask = sum((1 << m) for m in moves)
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

    root = None
    prev_root = env['saved_root']
    if prev_root is not None and not verified_shield_mask:
        prev_b, prev_w = env['saved_bb_b'], env['saved_bb_w']
        if not (prev_b & ~bb_b) and not (prev_w & ~bb_w):
            diff_b, diff_w = bb_b ^ prev_b, bb_w ^ prev_w
            if diff_b.bit_count() == 1 and diff_w.bit_count() == 1:
                b_first = diff_b if prev_root.turn_color == 1 else diff_w
                b_second = diff_w if prev_root.turn_color == 1 else diff_b
                i1 = prev_root.bit_to_idx.get(b_first, -1)
                if i1 != -1 and prev_root.children[i1] is not None:
                    mid = prev_root.children[i1]
                    i2 = mid.bit_to_idx.get(b_second, -1)
                    if i2 != -1 and mid.children[i2] is not None:
                        cand_r = mid.children[i2]
                        if cand_r.turn_color == color and cand_r.moves:
                            req_mask = urgent_def_mask | opp_vct_forks
                            if not (req_mask & ~cand_r.moves_mask):
                                root = cand_r

    if root is None:
        r_moves, r_priors, r_status = generate_candidates(bb_me, bb_opp, active_zone, color, is_root=True)
        if len(r_moves) == 1:
            return divmod(r_moves[0], nc)
        root = MCTSNode(-1, color, r_moves, r_priors, r_status)

    def evaluate_cutoff(b_cur, b_other, cur_color):
        c_w, c_t1, c_t2, c_live, c_pot21 = eval_leaf_csa(b_cur, b_other)
        if c_w:
            return 0.96
        o_w, o_t1, o_t2, o_live, o_pot21 = eval_leaf_csa(b_other, b_cur)
        if o_w & (o_w - 1):
            return 0.04

        b_live = c_live if cur_color == 1 else o_live
        if not b_live:
            return 0.02 if cur_color == 1 else 0.98

        draw_bias = -0.32 if cur_color == 1 else 0.32
        diff = (
            1.70 * (c_t2.bit_count() - o_t2.bit_count())
            + 0.38 * (c_t1.bit_count() - o_t1.bit_count())
            + 0.014 * (c_pot21 - o_pot21)
            + draw_bias
        )
        clamped = -8.0 if diff < -8.0 else (8.0 if diff > 8.0 else diff)
        return 1.0 / (1.0 + (E_CONST ** (-clamped)))

    def tactical_rollout(b_cur, b_other, act_zone, cur_color):
        nonlocal r_ptr
        start_color = cur_color
        played_b = 0
        played_w = 0
        w_cur = find_wins_swar(b_cur, b_other)
        w_oth = find_wins_swar(b_other, b_cur)

        for _ in range(12):
            occ = b_cur | b_other
            emp = full_mask & ~occ
            if not emp:
                return (1.0 if start_color == -1 else 0.0), played_b, played_w
            if w_cur:
                mv_bit = w_cur & -w_cur
                if cur_color == 1:
                    played_b |= mv_bit
                else:
                    played_w |= mv_bit
                return (1.0 if cur_color == start_color else 0.0), played_b, played_w
            if w_oth:
                if w_oth & (w_oth - 1):
                    return (0.0 if cur_color == start_color else 1.0), played_b, played_w
                mv_bit = w_oth
                mv_idx = mv_bit.bit_length() - 1
            else:
                cand = (act_zone & emp) or emp
                rv = rand_pool[r_ptr & 8191]
                r_ptr += 1
                sh1 = cand >> (off1 := rv % n_cells)
                idx1 = (off1 + (sh1 & -sh1).bit_length() - 1) if sh1 else ((cand & -cand).bit_length() - 1)
                sh2 = cand >> (off2 := (rv >> 9) % n_cells)
                idx2 = (off2 + (sh2 & -sh2).bit_length() - 1) if sh2 else ((cand & -cand).bit_length() - 1)
                mv_idx = idx1 if topo_prior[idx1] >= topo_prior[idx2] else idx2
                mv_bit = 1 << mv_idx

            b_cur |= mv_bit
            if cur_color == 1:
                played_b |= mv_bit
            else:
                played_w |= mv_bit
            act_zone |= close_mates[mv_idx]

            w_next_oth = new_wins_at_move(b_cur, b_other, mv_idx)
            b_cur, b_other = b_other, b_cur
            w_cur, w_oth = 0, w_next_oth
            cur_color = -cur_color

        v_cur = evaluate_cutoff(b_cur, b_other, cur_color)
        return (v_cur if cur_color == start_color else (1.0 - v_cur)), played_b, played_w

    if stone_count == 1:
        time_budget = 1.15
    elif stone_count <= 8:
        time_budget = 1.45
    elif stone_count <= 68:
        time_budget = 2.40
    elif stone_count <= 115:
        time_budget = 0.90
    else:
        time_budget = 0.22

    deadline = t_start + time_budget
    hard_cap = t_start + 4.45
    c_puct = 1.30
    iters = 0

    while True:
        if (iters & 31) == 0:
            now = time.time()
            if now >= deadline or now >= hard_cap or root.status != 0:
                break
            if iters >= 384 and len(root.moves) >= 2:
                elapsed = now - t_start
                if elapsed > 1e-4:
                    est_rem = int((iters / elapsed) * (deadline - now))
                    s_vis = sorted(root.visits, reverse=True)
                    if s_vis[0] - s_vis[1] > est_rem and s_vis[0] >= 200:
                        break
                    if iters >= 960 and s_vis[0] > s_vis[1] * 3.6:
                        break
                if not urgent_def_mask and not my_t1 and not opp_t1 and not opp_vct_forks:
                    qs = [
                        root.values[i] / v
                        for i, v in enumerate(root.visits)
                        if v >= 16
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
                    (3.0 * val + K_RAVE * (av_v / av)) / (K_RAVE + 3.0 * v) + sqrt_n * p / (1 + v)
                    for v, val, av, av_v, p in zip(vis, vals, a_vis, a_vals, pris)
                ]
                best_idx = scores.index(max(scores))
            elif v_idxs:
                best_idx = max(
                    v_idxs,
                    key=lambda i: (3.0 * vals[i] + K_RAVE * (a_vals[i] / a_vis[i])) / (K_RAVE + 3.0 * vis[i])
                    + sqrt_n * pris[i] / (1 + vis[i]),
                )
            else:
                node.status = -1
                break

            mv = node.moves[best_idx]
            mv_bit = 1 << mv
            b_cur |= mv_bit
            if node.turn_color == 1:
                path_b |= mv_bit
            else:
                path_w |= mv_bit
            path.append((node, best_idx))

            if check_win_local(b_cur, mv):
                if ch_list[best_idx] is None:
                    ch_list[best_idx] = MCTSNode(mv, -node.turn_color, [], [], -1)
                else:
                    ch_list[best_idx].status = -1
                node.status = 1
                break

            act_z |= close_mates[mv]
            b_cur, b_other = b_other, b_cur

            nxt = ch_list[best_idx]
            if nxt is None:
                if vis[best_idx] == 0 and node is not root:
                    break
                if not (full_mask & ~(b_cur | b_other)):
                    nxt_st = 1 if (-node.turn_color == -1) else -1
                    nxt = MCTSNode(mv, -node.turn_color, [], [], nxt_st)
                    ch_list[best_idx] = nxt
                    node = nxt
                    break
                c_mvs, c_prs, c_st = generate_candidates(b_cur, b_other, act_z, -node.turn_color, is_root=False)
                nxt = MCTSNode(mv, -node.turn_color, c_mvs, c_prs, c_st)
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
            leaf_val, roll_b, roll_w = tactical_rollout(b_cur, b_other, act_z, cur_col)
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
                    if c_idx in p_node.valid_idxs:
                        p_node.valid_idxs.remove(c_idx)
                    if not p_node.valid_idxs:
                        p_node.status = -1
                        leaf_val = 0.0
                        val_color = p_node.turn_color

    env['r_ptr'] = r_ptr
    env['saved_root'] = root
    env['saved_bb_b'] = bb_b
    env['saved_bb_w'] = bb_w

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

    diag_starts = (
        [(1, 1, max(0, -d), max(0, d)) for d in range(-(nr - 5), nc - 4)]
        + [(1, -1, max(0, s - nc + 1), s - max(0, s - nc + 1)) for s in range(4, nr + nc - 5)]
    )
    for dr, dc, r, c in diag_starts:
        while 0 <= r < nr and 0 <= c < nc:
            val = int(board[r, c])
            if val == 0:
                r += dr
                c += dc
                continue
            r0, c0 = r, c
            while 0 <= r + dr < nr and 0 <= c + dc < nc and int(board[r + dr, c + dc]) == val:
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
    current_color = +1
    auto_play = (abs(human_color) != 1)

    def place_and_update(r_pos, c_pos, stone_color):
        nonlocal gameover, congratulated, previous_move
        if previous_move is not None:
            pr, pc = previous_move
            draw_stone(surface, pr, pc, int(board[pr, pc]), highlight=False)

        board[r_pos, c_pos] = stone_color
        draw_stone(surface, r_pos, c_pos, stone_color, highlight=True)
        previous_move = (r_pos, c_pos)

        gameover, winning_line = check_result(state)
        if gameover and not congratulated:
            if int(winning_line[0, 0]) != -1:
                pr, pc = previous_move
                draw_stone(surface, pr, pc, int(board[pr, pc]), highlight=False)
                w_color = int(board[int(winning_line[0, 0]), int(winning_line[0, 1])])
                for kr, kc in winning_line.astype(int):
                    draw_stone(surface, int(kr), int(kc), w_color, highlight=True)
                print_result(surface, w_color)
            else:
                print_result(surface, 0)
            congratulated = True

    while running:
        for event in pg.event.get():
            if event.type == pg.QUIT:
                running = False
            elif (
                event.type == pg.MOUSEBUTTONDOWN
                and not gameover
                and not auto_play
                and current_color == human_color
            ):
                x, y = event.pos
                r = round((y - PAD_y) / SEP_y)
                c = round((x - PAD_x) / SEP_x)
                if 0 <= r < NUM_OF_ROWS and 0 <= c < NUM_OF_COLS and board[r, c] == 0:
                    gx = PAD_x + c * SEP_x
                    gy = PAD_y + r * SEP_y
                    if abs(x - gx) <= SEP_x * 0.48 and abs(y - gy) <= SEP_y * 0.48:
                        place_and_update(r, c, current_color)
                        current_color = -current_color

        if running and not gameover and (auto_play or current_color != human_color):
            pg.event.pump()
            r, c = best_move(state, current_color)
            for event in pg.event.get():
                if event.type == pg.QUIT:
                    running = False
            if not running:
                break
            if 0 <= r < NUM_OF_ROWS and 0 <= c < NUM_OF_COLS and board[r, c] == 0:
                place_and_update(r, c, current_color)
                current_color = -current_color
    ###########################################################################
    
    pg.quit()
    return state

if __name__ == '__main__':
    
    SEED = 5002 # used to initalize board; you can change it
    WINDOW_CAPTION += f' (seed: {SEED})'
    
    np.random.seed(SEED)
    state = main(human_color=+1)
