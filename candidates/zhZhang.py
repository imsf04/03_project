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

def best_move(state, color):
    """Choose a legal move with tactical checks and bounded UCT search."""
    board, edgeH, edgeV = state
    rows, cols = board.shape
    size = board.size
    position = np.append(board.ravel(), 2)  # sentinel for disconnected ends
    empty = np.flatnonzero(position == 0)
    if not empty.size:
        return -1, -1
    if empty.size == 1:
        return divmod(int(empty[0]), cols)

    # Cache the geometry for this search. Only axial lines need edges.
    r, c = np.indices(board.shape)
    windows, ends = [], []
    for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
        valid = ((r + 4 * dr < rows) & (c + 4 * dc >= 0)
                 & (c + 4 * dc < cols))
        rr, cc = r[valid], c[valid]
        connected = np.ones(rr.size, dtype=bool)
        for k in range(4):
            if dr == 0:
                connected &= edgeH[rr, cc + k]
            elif dc == 0:
                connected &= edgeV[rr + k, cc]
        rr, cc = rr[connected], cc[connected]
        starts = rr * cols + cc
        step = dr * cols + dc
        windows.append(starts[:, None] + np.arange(5) * step)
        neighbors = []
        for k in (-1, 5):
            nr, nc = rr + k * dr, cc + k * dc
            linked = (nr >= 0) & (nr < rows) & (nc >= 0) & (nc < cols)
            if dr == 0:
                linked[linked] = edgeH[nr[linked], np.minimum(nc, cc + 4)[linked]]
            elif dc == 0:
                linked[linked] = edgeV[np.minimum(nr, rr + 4)[linked], nc[linked]]
            neighbors.append(np.where(linked, nr * cols + nc, size))
        ends.append(np.column_stack(neighbors))
    windows = np.concatenate(windows)
    ends = np.concatenate(ends)
    center = (-np.abs(r - (rows - 1) / 2) - np.abs(c - (cols - 1) / 2)).ravel()
    weights = np.array([0.04, 1.0, 5.0, 32.0, 400.0, 0.0])

    def analyze(player):
        """Score legal moves and identify immediate wins for both sides."""
        stones = position[windows]
        neighbors = position[ends]
        vacancies = stones == 0
        targets = windows[vacancies]
        own = np.count_nonzero(stones == player, axis=1)
        other = np.count_nonzero(stones == -player, axis=1)
        own_open = (other == 0) & np.all(neighbors != player, axis=1)
        other_open = (own == 0) & np.all(neighbors != -player, axis=1)

        def scores(count, open_line):
            values = weights[count] * open_line
            return np.bincount(targets, np.broadcast_to(values[:, None], stones.shape)[vacancies],
                               minlength=size)

        attack = scores(own, own_open)
        defense = scores(other, other_open)
        wins = np.unique(windows[vacancies & (own_open & (own == 4))[:, None]])
        threats = np.unique(windows[vacancies & (other_open & (other == 4))[:, None]])
        priority = attack + 0.9 * defense + 0.001 * center
        return wins, threats, priority, attack.max(), defense.max()

    def candidates(player, width):
        wins, threats, priority, attack, defense = analyze(player)
        if wins.size:
            return wins[:1], True, 1.0
        legal = threats if threats.size else np.flatnonzero(position == 0)
        ranked = legal[np.argsort(-priority[legal], kind='stable')[:width]]
        estimate = np.tanh(np.log1p(attack) - np.log1p(defense)) * 0.65
        return ranked, False, estimate

    class Node:
        def __init__(self, move=None, wins=False):
            self.move = move
            self.wins = wins
            self.children = []
            self.pending = None
            self.has_win = False
            self.visits = 0
            self.value = 0.0  # measured from the root player's perspective

    moves, immediate_win, _ = candidates(color, 10)
    if immediate_win or moves.size == 1:
        return divmod(int(moves[0]), cols)

    fallback = int(moves[0])
    root = Node()
    root.pending = list(reversed(moves))
    deadline = time.perf_counter() + 0.22

    for _ in range(160):
        if time.perf_counter() >= deadline:
            break
        position[:-1] = board.ravel()
        node, player, remaining = root, color, empty.size
        path = [root]
        outcome = None

        # Traverse with UCT. Opponent nodes favor replies bad for the root.
        while not node.wins and remaining:
            if node.pending is None:
                moves, node.has_win, _ = candidates(player, 5)
                node.pending = list(reversed(moves))
            if node.pending:
                move = node.pending.pop()
                child = Node(move, node.has_win)
                node.children.append(child)
                position[move] = player
                node = child
                path.append(node)
                remaining -= 1
                player = -player
                break
            exploration = 1.2 * np.sqrt(np.log(node.visits))
            perspective = player * color
            node = max(node.children, key=lambda child:
                       perspective * child.value / child.visits
                       + exploration / np.sqrt(child.visits))
            position[node.move] = player
            path.append(node)
            player = -player
            remaining -= 1

        if node.wins:
            outcome = -player * color

        # Sample among promising moves, resolving wins and blocks first.
        for _ in range(8):
            if outcome is not None or not remaining:
                break
            moves, wins, _ = candidates(player, 4)
            if wins:
                outcome = player * color
                break
            index = 0 if np.random.random() < 0.65 else np.random.randint(len(moves))
            position[moves[index]] = player
            remaining -= 1
            player = -player

        if outcome is None:
            if not remaining:
                # The competition awards a full-board draw to White.
                outcome = -color
            else:
                _, wins, estimate = candidates(player, 1)
                outcome = player * color * (1.0 if wins else estimate)

        for node in path:
            node.visits += 1
            node.value += outcome

    if not root.children:
        return divmod(fallback, cols)
    best = max(root.children, key=lambda child: (child.visits, child.value / child.visits))
    return divmod(int(best.move), cols)


def check_result(state):
    """Return the first connected line of exactly five, or the draw status."""
    board, edgeH, edgeV = state
    rows, cols = board.shape

    def connected(r, c, dr, dc):
        if dr == 0:
            return edgeH[r, c if dc > 0 else c - 1]
        if dc == 0:
            return edgeV[r if dr > 0 else r - 1, c]
        return True

    for r, c in zip(*np.nonzero(board)):
        color = board[r, c]
        for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
            er, ec = r + 4 * dr, c + 4 * dc
            if not (0 <= er < rows and 0 <= ec < cols):
                continue
            pr, pc = r - dr, c - dc
            if (0 <= pr < rows and 0 <= pc < cols and board[pr, pc] == color
                    and connected(r, c, -dr, -dc)):
                continue
            nr, nc = er + dr, ec + dc
            if (0 <= nr < rows and 0 <= nc < cols and board[nr, nc] == color
                    and connected(er, ec, dr, dc)):
                continue
            if all(board[r + k * dr, c + k * dc] == color
                   and connected(r + (k - 1) * dr, c + (k - 1) * dc, dr, dc)
                   for k in range(1, 5)):
                return True, np.array([(r + k * dr, c + k * dc) for k in range(5)])
    return not np.any(board == 0), np.full((5, 2), -1, dtype=int)


def main(human_color):
    """Run human versus AI (+1/-1) or watch AI versus AI (0).

    Return the final board and edges.
    """
    board = np.zeros((NUM_OF_ROWS, NUM_OF_COLS), dtype=int)
    edgeH = np.random.random((NUM_OF_ROWS, NUM_OF_COLS - 1)) < CONNECTIVITY_HORIZONTAL
    edgeV = np.random.random((NUM_OF_ROWS - 1, NUM_OF_COLS)) < CONNECTIVITY_VERTICAL
    state = board, edgeH, edgeV
    if human_color not in (+1, -1, 0):
        return state

    pg.init()
    try:
        surface = draw_board(state)
        clock = pg.time.Clock()
        player = +1
        gameover = False
        previous_move = None
        self_play = human_color == 0
        next_move_at = 0

        while True:
            move = None
            for event in pg.event.get():
                if event.type == pg.QUIT:
                    return state
                if (gameover or player != human_color or move is not None
                        or event.type != pg.MOUSEBUTTONDOWN or event.button != 1):
                    continue
                x, y = event.pos
                r = round((y - PAD_y) / SEP_y)
                c = round((x - PAD_x) / SEP_x)
                if 0 <= r < board.shape[0] and 0 <= c < board.shape[1] and board[r, c] == 0:
                    move = r, c

            if (not gameover and player != human_color
                    and pg.time.get_ticks() >= next_move_at):
                move = best_move(state, player)
                pg.event.pump()
                if pg.event.peek(pg.QUIT):
                    return state
                # Discard clicks made while the computer was thinking.
                pg.event.clear(pg.MOUSEBUTTONDOWN)

            if move is not None:
                if previous_move is not None:
                    pr, pc = previous_move
                    draw_stone(surface, pr, pc, int(board[pr, pc]))
                r, c = move
                board[r, c] = player
                draw_stone(surface, r, c, player, highlight=True)
                previous_move = move
                gameover, line = check_result(state)
                if gameover:
                    winner = 0
                    if line[0, 0] != -1:
                        winner = int(board[tuple(line[0])])
                        if not np.any(np.all(line == (r, c), axis=1)):
                            draw_stone(surface, r, c, player)
                        for wr, wc in line:
                            draw_stone(surface, wr, wc, winner, highlight=True)
                    print_result(surface, winner)
                player = -player
                if self_play:
                    next_move_at = pg.time.get_ticks() + 180

            clock.tick(60)
    finally:
        pg.quit()


if __name__ == '__main__':
    
    SEED = 5002 # used to initalize board; you can change it
    WINDOW_CAPTION += f' (seed: {SEED})'
    
    np.random.seed(SEED)
    state = main(human_color=+1)