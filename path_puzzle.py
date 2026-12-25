from collections import deque
import pygame

pygame.init()

WIDTH, HEIGHT = 640, 720
GRID_SIZE = 5
TILE_SIZE = 100
BOARD_OFFSET_X = (WIDTH - GRID_SIZE * TILE_SIZE) // 2
BOARD_OFFSET_Y = 120

# दिशाएँ: 0=Up, 1=Right, 2=Down, 3=Left
DIRS = [(0, -1), (1, 0), (0, 1), (-1, 0)]
OPPOSITE = {0: 2, 1: 3, 2: 0, 3: 1}

# टाइल प्रकार: (बेस कनेक्शन सेट, रोटेट हो सकता है या नहीं)
# "straight": [0, 2], "curve": [0, 1], "tee": [0, 1, 2], "source": [1], "target": [3]
LEVELS = [
    [
        [("source", 1, False), ("straight", 1, True), ("curve", 2, True), ("none", 0, False), ("none", 0, False)],
        [("none", 0, False), ("none", 0, False), ("curve", 3, True), ("curve", 1, True), ("none", 0, False)],
        [("none", 0, False), ("none", 0, False), ("none", 0, False), ("curve", 3, True), ("target", 3, False)],
        [("none", 0, False), ("none", 0, False), ("none", 0, False), ("none", 0, False), ("none", 0, False)],
        [("none", 0, False), ("none", 0, False), ("none", 0, False), ("none", 0, False), ("none", 0, False)],
    ],
    [
        [("source", 1, False), ("tee", 1, True), ("curve", 2, True), ("none", 0, False), ("none", 0, False)],
        [("none", 0, False), ("straight", 0, True), ("curve", 0, True), ("curve", 1, True), ("none", 0, False)],
        [("none", 0, False), ("curve", 1, True), ("straight", 1, True), ("tee", 3, True), ("target", 3, False)],
        [("none", 0, False), ("none", 0, False), ("none", 0, False), ("none", 0, False), ("none", 0, False)],
        [("none", 0, False), ("none", 0, False), ("none", 0, False), ("none", 0, False), ("none", 0, False)],
    ],
]

BASE_OPENINGS = {
    "none": [],
    "straight": [0, 2],
    "curve": [0, 1],
    "tee": [0, 1, 2],
    "source": [1],
    "target": [3],
}


def get_openings(kind: str, rot: int) -> set[int]:
    return {(d + rot) % 4 for d in BASE_OPENINGS[kind]}


def clone_level(idx: int):
    return [[list(cell) for cell in row] for row in LEVELS[idx]]


def solve_bfs(board):
    start = None
    target = None
    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            kind = board[r][c][0]
            if kind == "source":
                start = (r, c)
            elif kind == "target":
                target = (r, c)

    if not start or not target:
        return set(), False

    visited = {start}
    queue = deque([start])

    while queue:
        r, c = queue.popleft()
        kind, rot, _ = board[r][c]
        openings = get_openings(kind, rot)

        for d in openings:
            dr, dc = DIRS[d]
            nr, nc = r + dr, c + dc
            if 0 <= nr < GRID_SIZE and 0 <= nc < GRID_SIZE and (nr, nc) not in visited:
                nkind, nrot, _ = board[nr][nc]
                nopenings = get_openings(nkind, nrot)
                if OPPOSITE[d] in nopenings:
                    visited.add((nr, nc))
                    queue.append((nr, nc))

    return visited, target in visited


def draw_tile(screen, r, c, cell, powered: bool, font):
    kind, rot, rotatable = cell
    x = BOARD_OFFSET_X + c * TILE_SIZE
    y = BOARD_OFFSET_Y + r * TILE_SIZE
    rect = pygame.Rect(x, y, TILE_SIZE, TILE_SIZE)

    bg = (36, 44, 58) if rotatable else (28, 33, 43)
    pygame.draw.rect(screen, bg, rect, border_radius=8)
    pygame.draw.rect(screen, (70, 82, 102), rect, width=2, border_radius=8)

    if kind == "none":
        return

    center = (x + TILE_SIZE // 2, y + TILE_SIZE // 2)
    color = (64, 224, 160) if powered else (175, 188, 208)
    openings = get_openings(kind, rot)

    for d in openings:
        dr, dc = DIRS[d]
        end = (center[0] + dc * (TILE_SIZE // 2), center[1] + dr * (TILE_SIZE // 2))
        pygame.draw.line(screen, color, center, end, width=12)

    if kind == "source":
        pygame.draw.circle(screen, (255, 196, 54), center, 18)
    elif kind == "target":
        pygame.draw.circle(screen, (255, 92, 118), center, 18)
    else:
        pygame.draw.circle(screen, color, center, 8)

    if not rotatable and kind not in ("source", "target"):
        pygame.draw.circle(screen, (235, 235, 245), (x + 14, y + 14), 4)


def main():
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Path Puzzle (Pygame)")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("arial", 24, bold=True)
    small_font = pygame.font.SysFont("arial", 18)

    level_idx = 0
    moves = 0
    board = clone_level(level_idx)

    running = True
    while running:
        powered_cells, solved = solve_bfs(board)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:
                    board = clone_level(level_idx)
                    moves = 0
                elif event.key == pygame.K_n and solved:
                    level_idx = (level_idx + 1) % len(LEVELS)
                    board = clone_level(level_idx)
                    moves = 0
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mx, my = event.pos
                c = (mx - BOARD_OFFSET_X) // TILE_SIZE
                r = (my - BOARD_OFFSET_Y) // TILE_SIZE
                if 0 <= r < GRID_SIZE and 0 <= c < GRID_SIZE:
                    if not solved and board[r][c][2]:
                        board[r][c][1] = (board[r][c][1] + 1) % 4
                        moves += 1

        screen.fill((18, 22, 30))

        header = font.render(f"Level {level_idx + 1}/{len(LEVELS)}   |   Moves: {moves}", True, (240, 244, 248))
        screen.blit(header, (BOARD_OFFSET_X, 36))

        hint = small_font.render("Click tile to rotate  |  R: Restart  |  N: Next (when solved)", True, (165, 178, 198))
        screen.blit(hint, (BOARD_OFFSET_X, 76))

        for r in range(GRID_SIZE):
            for c in range(GRID_SIZE):
                draw_tile(screen, r, c, board[r][c], (r, c) in powered_cells, small_font)

        if solved:
            msg = "Solved! Press N for Next Level" if level_idx + 1 < len(LEVELS) else "All Levels Cleared! Press N to Replay"
            banner = font.render(msg, True, (64, 224, 160))
            screen.blit(banner, (BOARD_OFFSET_X, 650))

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()


if __name__ == "__main__":
    main()
