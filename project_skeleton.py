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
    board, horizontal, vertical = state
    deadline = time.perf_counter() + getattr(best_move, "budget", 0.20)
    stride = board.shape[1] + 1

    def bits(array: np.ndarray) -> int:
        # One extra zero column separates successive rows in all four directions.
        padded = np.zeros((len(array), stride), dtype=bool)
        padded[:, :array.shape[1]] = array
        packed = np.packbits(padded, bitorder="little")
        return int.from_bytes(packed.tobytes(), "little")

    across = 1, bits(horizontal)
    down = stride, bits(vertical)
    down_left = stride - 1, -1
    down_right = stride + 1, -1
    directions = across, down, down_left, down_right

    def wins(stones: int) -> bool:
        for shift, edges in directions:
            starts = stones
            for _ in range(4):
                starts = stones & edges & (starts >> shift)
            # For any six, both of its five-stone windows have an extension.
            six = stones & edges & (starts >> shift)
            if starts & ~(six | (six << shift)):
                return True
        return False

    class Node:
        def __init__(self, own: int, other: int, turn: int, moves: list[int]) -> None:
            self.own = own
            self.other = other
            self.turn = turn
            self.won = wins(other)
            self.untried = [] if self.won else moves.copy()
            np.random.shuffle(self.untried)
            self.children = {}
            self.visits = 0
            self.wins = 0

        def expand(self) -> "Node":
            move = self.untried.pop()
            played = self.own | move
            remaining = self.untried + list(self.children)
            child = Node(self.other, played, -self.turn, remaining)
            self.children[move] = child
            return child

        def select(self) -> "Node":
            exploration = 2 * np.log(self.visits)
            def score(child: "Node") -> float:
                return child.wins / child.visits + np.sqrt(exploration / child.visits)
            return max(self.children.values(), key=score)

        def simulate(self) -> int:
            own, other, turn = self.own, self.other, self.turn
            remaining = self.untried.copy()
            np.random.shuffle(remaining)
            for move in remaining:
                own |= move
                if wins(own):
                    return turn
                own, other, turn = other, own, -turn
            return -1  # The tournament awards a full-board draw to White.

        def iterate(self) -> None:
            node = self
            path = [node]
            while not node.untried and node.children:
                node = node.select()
                path.append(node)
            if node.untried:
                node = node.expand()
                path.append(node)
            winner = -node.turn if node.won else node.simulate()
            for ancestor in path:
                ancestor.visits += 1
                ancestor.wins += winner == -ancestor.turn

        def tactic(self) -> tuple[str, int] | None:
            for move in self.untried:
                if wins(self.own | move):
                    return "win", move
            threats = [m for m in self.untried if wins(self.other | m)]
            if len(threats) == 1:
                return "block", threats[0]
            return None

        def search(self) -> tuple[str, int]:
            while True:
                self.iterate()
                if time.perf_counter() >= deadline:
                    break
            return "uct", max(self.children, key=lambda m: self.children[m].visits)

    empty_points = np.argwhere(board == 0)
    coords = {1 << (int(r) * stride + int(c)): (int(r), int(c)) for r, c in empty_points}
    root = Node(bits(board == color), bits(board == -color), color, list(coords))
    tactic = root.tactic() if getattr(best_move, "tactics", True) else None
    decision, choice = tactic or root.search()
    observer = getattr(best_move, "observe", None)
    if observer is not None:
        observer((decision, {coords[m]: (n.visits, n.wins / n.visits)
                          for m, n in root.children.items()}))
    r, c = coords[choice]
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
    # An empty border ends a run without wrapping to the other side.
    cells = np.pad(board, 1)
    stones = np.argwhere(cells)

    def connected(row: int, col: int, dr: int, dc: int, edges: np.ndarray | None) -> bool:
        same_color = cells[row, col] == cells[row + dr, col + dc]
        return same_color and (edges is None or edges[row - 1, col - 1])

    directions = ((0, 1, edgeH), (1, 0, edgeV), (1, 1, None), (1, -1, None))
    for dr, dc, edges in directions:
        for row, col in stones:
            if connected(row - dr, col - dc, dr, dc, edges):
                continue
            line = [(row, col)]
            while connected(row, col, dr, dc, edges):
                row += dr
                col += dc
                line.append((row, col))
            if len(line) == 5:
                return True, np.array(line) - 1
    if board.all():
        return True, np.full((5, 2), -1)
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