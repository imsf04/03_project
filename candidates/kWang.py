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
    board, edgeH, edgeV = state
    rows, cols = board.shape
    size = board.size
    # The last cell is a sentinel for the end of a connected line.
    position = np.append(board.ravel(), 0)
    empty = np.flatnonzero(position[:size] == 0)
    if not len(empty):
        raise ValueError("best_move requires an empty intersection")

    # Split the four directions into connected lines, then list their five-cell
    # windows. Remember both neighbours so that a six cannot score as a five.
    windows, ends = [], []
    for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
        def connected(r, c):
            if not (0 <= r + dr < rows and 0 <= c + dc < cols):
                return False
            if dr == 0:
                return edgeH[r, c]
            if dc == 0:
                return edgeV[r, c]
            return True

        for r in range(rows):
            for c in range(cols):
                pr, pc = r - dr, c - dc
                if 0 <= pr < rows and 0 <= pc < cols and connected(pr, pc):
                    continue
                track = []
                rr, cc = r, c
                while True:
                    track.append(rr * cols + cc)
                    if not connected(rr, cc):
                        break
                    rr, cc = rr + dr, cc + dc
                for j in range(len(track) - 4):
                    windows.append(track[j:j + 5])
                    ends.append((track[j - 1] if j else size,
                                 track[j + 5] if j + 5 < len(track) else size))

    if not windows or len(empty) == 1:
        return divmod(int(empty[0]), cols)
    windows = np.asarray(windows)
    before, after = np.asarray(ends).T
    flat_windows = windows.ravel()
    weights = np.array([1, 4, 20, 110, 850, 0])

    def assess(cells, player):
        """Return legal-move priorities and the two sides' direct threats."""
        values = cells[windows]
        own = np.count_nonzero(values == player, axis=1)
        opp = np.count_nonzero(values == -player, axis=1)
        own_open = (opp == 0) & (cells[before] != player) & (cells[after] != player)
        opp_open = (own == 0) & (cells[before] != -player) & (cells[after] != -player)

        def completions(mask):
            lines = windows[mask]
            return np.unique(lines[cells[lines] == 0])

        wins = completions(own_open & (own == 4))
        blocks = completions(opp_open & (opp == 4))
        line_scores = weights[own] * own_open + 0.95 * weights[opp] * opp_open
        scores = np.bincount(flat_windows, weights=np.repeat(line_scores, 5),
                             minlength=size)
        scores[cells[:size] != 0] = -np.inf
        return scores, wins, blocks

    def candidates(scores, blocks, width):
        moves = blocks if len(blocks) else np.flatnonzero(np.isfinite(scores))
        return moves[np.argsort(-scores[moves], kind='stable')[:width]]

    scores, wins, blocks = assess(position, color)
    if len(wins):
        return divmod(int(wins[np.argmax(scores[wins])]), cols)
    if len(blocks) == 1:
        return divmod(int(blocks[0]), cols)

    # Each node's value is measured from the root player's perspective.
    # UCT reverses the exploitation term on the opponent's turn.
    class Node:
        def __init__(self):
            self.visits = 0
            self.value = 0.0
            self.children = {}
            self.pending = None

    root = Node()
    root.pending = list(reversed(candidates(scores, blocks, 7)))
    start = time.perf_counter()
    for iteration in range(56):
        if iteration and time.perf_counter() - start >= 0.32:
            break
        cells = position.copy()
        player = color
        node = root
        path = [node]
        reward = None

        while reward is None:
            if node.pending is None:
                priorities, win_now, must_block = assess(cells, player)
                if len(win_now):
                    reward = player * color
                    break
                node.pending = list(reversed(candidates(priorities, must_block, 4)))
            if node.pending:
                move = node.pending.pop()
                child = Node()
                node.children[move] = child
                cells[move] = player
                player = -player
                path.append(child)
                break
            if not node.children:
                reward = -color  # competition awards a full-board draw to White
                break
            def uct(child):
                return (player * color * child.value / child.visits
                        + 1.25 * np.sqrt(np.log(node.visits) / child.visits))
            move, node = max(node.children.items(), key=lambda item: uct(item[1]))
            cells[move] = player
            player = -player
            path.append(node)

        # A short stochastic rollout keeps move latency suitable for live play.
        if reward is None:
            for depth in range(7):
                priorities, win_now, must_block = assess(cells, player)
                if len(win_now):
                    reward = player * color
                    break
                moves = candidates(priorities, must_block, 3)
                if not len(moves):
                    reward = -color
                    break
                if depth == 6:
                    # Modest value for a nonterminal leaf, below a proven win.
                    def potential(side):
                        values = cells[windows]
                        counts = (values == side).sum(axis=1)
                        live = ((values != -side).all(axis=1)
                                & (cells[before] != side) & (cells[after] != side))
                        return weights[counts[live]].sum()
                    our, their = potential(color), potential(-color)
                    reward = 0.5 * (our - their) / (our + their + 1)
                    break
                pick = 0 if np.random.random() < 0.72 else np.random.randint(len(moves))
                cells[moves[pick]] = player
                player = -player
        for visited in path:
            visited.visits += 1
            visited.value += reward

    move = max(root.children, key=lambda m: (root.children[m].visits,
                                              root.children[m].value, scores[m]))
    return divmod(int(move), cols)

    ###########################################################################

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
    rows, cols = board.shape
    for r, c in zip(*np.nonzero(board)):
        stone = board[r, c]
        for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
            def continues(rr, cc, step):
                nr, nc = rr + step * dr, cc + step * dc
                if not (0 <= nr < rows and 0 <= nc < cols) or board[nr, nc] != stone:
                    return False
                if dr == 0:
                    return edgeH[rr, min(cc, nc)]
                if dc == 0:
                    return edgeV[min(rr, nr), cc]
                return True

            if continues(r, c, -1):
                continue
            rr, cc = r, c
            length = 1
            while length <= 5 and continues(rr, cc, 1):
                rr, cc = rr + dr, cc + dc
                length += 1
            if length == 5:
                line = [(r + k * dr, c + k * dc) for k in range(5)]
                return True, np.array(line, dtype=int)
    return bool(np.all(board != 0)), np.full((5, 2), -1, dtype=int)

    ###########################################################################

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
    turn = +1
    running = human_color in (+1, -1)
    clock = pg.time.Clock()

    def place(move):
        nonlocal previous_move, turn, gameover, congratulated
        r, c = move
        if previous_move is not None:
            pr, pc = previous_move
            draw_stone(surface, pr, pc, board[pr, pc])
        board[r, c] = turn
        draw_stone(surface, r, c, turn, highlight=True)
        previous_move = (r, c)
        gameover, line = check_result(state)
        if gameover and not congratulated:
            winner = 0
            if line[0, 0] >= 0:
                winner = turn
                for wr, wc in line:
                    draw_stone(surface, wr, wc, winner, highlight=True)
            print_result(surface, winner)
            congratulated = True
        turn = -turn

    while running:
        for event in pg.event.get():
            if event.type == pg.QUIT:
                running = False
                break
            if (event.type == pg.MOUSEBUTTONDOWN and event.button == 1
                    and not gameover and turn == human_color):
                x, y = event.pos
                r = round((y - PAD_y) / SEP_y)
                c = round((x - PAD_x) / SEP_x)
                if (0 <= r < NUM_OF_ROWS and 0 <= c < NUM_OF_COLS
                        and abs(x - (PAD_x + c * SEP_x)) <= SEP_x * 0.45
                        and abs(y - (PAD_y + r * SEP_y)) <= SEP_y * 0.45
                        and board[r, c] == 0):
                    place((r, c))
        if running and not gameover and turn != human_color:
            place(best_move(state, turn))
        clock.tick(60)

    ###########################################################################
    
    pg.quit()
    return state

if __name__ == '__main__':
    
    SEED = 5002 # used to initalize board; you can change it
    WINDOW_CAPTION += f' (seed: {SEED})'
    
    np.random.seed(SEED)
    state = main(human_color=+1)