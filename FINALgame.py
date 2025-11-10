# game.py
# Maze Runner - AKS Edition (Retro Arcade polish)
# Single-file. Run: python game.py

import pygame, sys, random, heapq, math, wave, struct, tempfile, os, io

# ---------- Settings ----------
FPS = 60
SCREEN_WIDTH = 900
SCREEN_HEIGHT = 700
TITLE = "Maze Runner - AKS Edition (Retro)"

NUM_LEVELS = 20
DIFFICULTIES = {
    'Easy': {'scale': 1.0, 'time_mul': 1.2, 'hint': 3},
    'Normal': {'scale': 1.2, 'time_mul': 1.0, 'hint': 2},
    'Hard': {'scale': 1.5, 'time_mul': 0.8, 'hint': 1},
}

# ---------- Retro palette ----------
BG = (6, 10, 20)
RETRO_CYAN = (40, 255, 230)
RETRO_MAG = (255, 100, 180)
RETRO_YEL = (255, 220, 90)
PANEL = (14, 18, 28)
GRID = (32, 40, 60)
WHITE = (230, 230, 240)
ACCENT = RETRO_CYAN

MOVE_KEYS = {
    pygame.K_UP: (-1, 0), pygame.K_w: (-1, 0),
    pygame.K_DOWN: (1, 0), pygame.K_s: (1, 0),
    pygame.K_LEFT: (0, -1), pygame.K_a: (0, -1),
    pygame.K_RIGHT: (0, 1), pygame.K_d: (0, 1),
}

AKS_MESSAGES = [
    "AKS IS PROUD OF YOU!",
    "AKS SAYS YOU'RE LEGENDARY!",
    "AKS COMMENDS YOUR SKILL!",
    "AKS GIVES YOU A HIGH SCORE!"
]

# ---------- tiny generated beep sound helpers ----------
def generate_tone(duration=0.08, freq=600, volume=0.25, sample_rate=22050):
    n = int(sample_rate * duration)
    data = bytearray()
    for i in range(n):
        t = i / sample_rate
        # simple sine + linear decay
        val = int(volume * 32767 * math.sin(2*math.pi*freq*t) * (1 - t/duration))
        data += struct.pack('<h', val)
    # build wave in memory
    buf = io.BytesIO()
    wf = wave.open(buf, 'wb')
    wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sample_rate)
    wf.writeframes(data)
    wf.close()
    buf.seek(0)
    return buf

# Write sounds to temp files (works both in dev and frozen exe env)
snd_dir = tempfile.gettempdir()
_move_wav = os.path.join(snd_dir, 'mr_move.wav')
_win_wav  = os.path.join(snd_dir, 'mr_win.wav')
_click_wav= os.path.join(snd_dir, 'mr_click.wav')
if not os.path.exists(_move_wav):
    with open(_move_wav, 'wb') as f: f.write(generate_tone(0.04, 900, 0.18).read())
if not os.path.exists(_win_wav):
    with open(_win_wav, 'wb') as f: f.write(generate_tone(0.28, 520, 0.36).read())
if not os.path.exists(_click_wav):
    with open(_click_wav, 'wb') as f: f.write(generate_tone(0.06, 720, 0.22).read())

# ---------- Pygame init ----------
pygame.init()
try:
    pygame.mixer.init()
except Exception:
    pass

screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption(TITLE)
clock = pygame.time.Clock()

# Fonts: retro look (monospace)
TITLE_FONT = pygame.font.SysFont('Consolas', 42, bold=True)
UI_FONT = pygame.font.SysFont('Consolas', 20)
SM_FONT = pygame.font.SysFont('Consolas', 14)

# Load sounds safely
def load_sound(path):
    try:
        return pygame.mixer.Sound(path)
    except Exception:
        return None

SND_MOVE = load_sound(_move_wav)
SND_WIN = load_sound(_win_wav)
SND_CLICK = load_sound(_click_wav)

# ---------- Maze helpers ----------
def generate_maze_cols_rows(level_idx, difficulty):
    base = 12
    add = level_idx // 4
    scale = DIFFICULTIES[difficulty]['scale']
    cols = int((base + add) * scale)
    rows = int((base + add) * scale * 0.75)
    cols = max(8, min(48, cols))
    rows = max(6, min(36, rows))
    return cols, rows

def dfs_maze(cols, rows, seed=None):
    random.seed(seed)
    visited = [[False]*cols for _ in range(rows)]
    walls = [[[True,True,True,True] for _ in range(cols)] for _ in range(rows)]
    def neighbors(r,c):
        res=[]
        if r>0: res.append((r-1,c,0))
        if c<cols-1: res.append((r,c+1,1))
        if r<rows-1: res.append((r+1,c,2))
        if c>0: res.append((r,c-1,3))
        return res
    stack=[(0,0)]
    visited[0][0] = True
    while stack:
        r,c = stack[-1]
        neigh = [(nr,nc,d) for (nr,nc,d) in neighbors(r,c) if not visited[nr][nc]]
        if neigh:
            nr,nc,d = random.choice(neigh)
            walls[r][c][d] = False
            walls[nr][nc][(d+2)%4] = False
            visited[nr][nc] = True
            stack.append((nr,nc))
        else:
            stack.pop()
    return walls

def a_star(start, goal, walls, cols, rows):
    def neighbors(r,c):
        dirs = [(-1,0,0),(0,1,1),(1,0,2),(0,-1,3)]
        for dr,dc,d in dirs:
            nr, nc = r+dr, c+dc
            if 0<=nr<rows and 0<=nc<cols and not walls[r][c][d]:
                yield nr,nc
    sx,sy = start; gx,gy = goal
    open_set = []
    heapq.heappush(open_set, (0, sx, sy))
    came = {}
    g = {(sx,sy):0}
    def h(a,b): return abs(a[0]-b[0]) + abs(a[1]-b[1])
    while open_set:
        _, r, c = heapq.heappop(open_set)
        if (r,c)==(gx,gy):
            path=[(r,c)]
            while path[-1] in came:
                path.append(came[path[-1]])
            path.reverse()
            return path
        for nr,nc in neighbors(r,c):
            tg = g[(r,c)] + 1
            if (nr,nc) not in g or tg < g[(nr,nc)]:
                g[(nr,nc)] = tg
                pr = tg + h((nr,nc),(gx,gy))
                heapq.heappush(open_set,(pr,nr,nc))
                came[(nr,nc)] = (r,c)
    return None

# ---------- UI Button class ----------
class Button:
    def __init__(self, rect, text, action, color=RETRO_CYAN):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.action = action
        self.color = color
    def draw(self, surf, font, hover=False):
        bg = (50,40,60) if not hover else (80,60,90)
        pygame.draw.rect(surf, bg, self.rect, border_radius=6)
        pygame.draw.rect(surf, self.color, self.rect, 2, border_radius=6)
        txt = font.render(self.text, True, WHITE)
        surf.blit(txt, txt.get_rect(center=self.rect.center))
    def handle_event(self, ev):
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and self.rect.collidepoint(ev.pos):
            if SND_CLICK: SND_CLICK.play()
            if self.action: self.action()

# ---------- MazeLevel ----------
class MazeLevel:
    def __init__(self, idx, difficulty):
        self.idx = idx
        self.difficulty = difficulty
        self.cols, self.rows = generate_maze_cols_rows(idx, difficulty)
        seed = (idx+1) * 12345
        self.walls = dfs_maze(self.cols, self.rows, seed)
        self.start = (0,0)
        self.goal = (self.rows-1, self.cols-1)
        self.hint_path = None
        self.hint_used = 0

    def compute_hint(self, player_pos=None):
        st = player_pos if player_pos else self.start
        p = a_star(st, self.goal, self.walls, self.cols, self.rows)
        self.hint_path = p
        return p

# ---------- Game ----------
class MazeGame:
    def __init__(self):
        self.running = True
        self.state = 'menu'  # menu, playing, level_select, instructions, pause, timeup, level_complete
        self.current_level_idx = 0
        self.difficulty = 'Normal'
        self.levels = [MazeLevel(i, self.difficulty) for i in range(NUM_LEVELS)]
        self.player_pos = [0,0]
        self.cell_size = 20
        self.offset_x = 60
        self.offset_y = 90
        self.hints_left = DIFFICULTIES[self.difficulty]['hint']
        self.time_left = 0
        self.level_start_ticks = 0
        self.selection_index = 0
        self.aj_message = ""
        self.create_ui()
        self.menu_anim = 0.0

    def create_ui(self):
        # menu buttons
        midx = SCREEN_WIDTH//2
        self.menu_buttons = [
            Button((midx-140, 220, 280, 54), "PLAY", self.start_play, color=RETRO_YEL),
            Button((midx-140, 290, 280, 54), "LEVELS", self.open_level_select, color=RETRO_CYAN),
            Button((midx-140, 360, 280, 54), "INSTRUCTIONS", self.open_instructions, color=RETRO_MAG),
            Button((midx-140, 430, 280, 54), "QUIT", self.quit_game, color=WHITE),
        ]
        # pause menu
        self.pause_buttons = [
            Button((SCREEN_WIDTH//2-140, 260, 280, 50), "RESUME", self._action_resume, color=RETRO_CYAN),
            Button((SCREEN_WIDTH//2-140, 330, 280, 50), "RESTART", self._action_restart, color=RETRO_YEL),
            Button((SCREEN_WIDTH//2-140, 400, 280, 50), "MAIN MENU", self._action_mainmenu, color=RETRO_MAG),
        ]
        # level complete
        self.levelcomplete_buttons = [
            Button((SCREEN_WIDTH//2-140, 270, 280, 50), "REPLAY", self._action_restart, color=RETRO_CYAN),
            Button((SCREEN_WIDTH//2-140, 340, 280, 50), "NEXT LEVEL", self._action_next_level, color=RETRO_YEL),
            Button((SCREEN_WIDTH//2-140, 410, 280, 50), "MAIN MENU", self._action_mainmenu, color=RETRO_MAG),
        ]
        # level select grid "back" button
        self.back_button = Button((20,20,140,42), "MAIN MENU", self._action_mainmenu, color=RETRO_MAG)
        # in-game nav: prev/next/pause
        self.ingame_buttons = [
            Button((SCREEN_WIDTH-170, SCREEN_HEIGHT-60, 150, 44), "NEXT →", self._action_next_level, color=RETRO_YEL),
            Button((20, SCREEN_HEIGHT-60, 150, 44), "← PREV", self._action_prev_level, color=RETRO_YEL),
            Button((SCREEN_WIDTH//2-75, SCREEN_HEIGHT-60, 150, 44), "PAUSE", self._open_pause, color=RETRO_CYAN),
        ]

    # ---------- Actions ----------
    def start_play(self):
        self.state = 'playing'
        self.load_level(self.current_level_idx)

    def open_level_select(self):
        self.state = 'level_select'

    def open_instructions(self):
        self.state = 'instructions'

    def quit_game(self):
        self.running = False

    def load_level(self, idx):
        self.current_level_idx = idx
        self.current_level = self.levels[idx]
        self.player_pos = [self.current_level.start[0], self.current_level.start[1]]
        # compute layout
        max_w = SCREEN_WIDTH - 2*self.offset_x
        max_h = SCREEN_HEIGHT - self.offset_y - 40
        self.cell_size = max(8, min(28, max_w // self.current_level.cols, max_h // self.current_level.rows))
        total_w = self.cell_size * self.current_level.cols
        total_h = self.cell_size * self.current_level.rows
        self.offset_x = (SCREEN_WIDTH - total_w)//2
        self.offset_y = 90
        base_time = (self.current_level.cols * self.current_level.rows) // 6
        self.time_left = int(base_time * DIFFICULTIES[self.difficulty]['time_mul'])
        self.level_start_ticks = pygame.time.get_ticks()
        self.hints_left = DIFFICULTIES[self.difficulty]['hint']
        self.current_level.hint_path = None
        self.aj_message = random.choice(AKS_MESSAGES)

    def _action_resume(self):
        self.state = 'playing'

    def _action_restart(self):
        self.load_level(self.current_level_idx)
        self.state = 'playing'

    def _action_mainmenu(self):
        self.state = 'menu'

    def _action_next_level(self):
        if self.current_level_idx + 1 < NUM_LEVELS:
            self.load_level(self.current_level_idx + 1)
            self.state = 'playing'
        else:
            # wrap or go to menu - go to menu
            self.state = 'menu'

    def _action_prev_level(self):
        if self.current_level_idx > 0:
            self.load_level(self.current_level_idx - 1)
            self.state = 'playing'

    def _open_pause(self):
        self.state = 'pause'

    # ---------- Drawing helpers (retro style) ----------
    def draw_title_header(self):
        # scanline title with slight pulse
        pulse = (math.sin(self.menu_anim*2.2)+1)/2
        glow = int(100 + pulse*155)
        title_surf = TITLE_FONT.render("MAZE RUNNER", True, (glow, 220, 255))
        sub = UI_FONT.render("AKS EDITION  —  RETRO ARCADE", True, RETRO_YEL)
        screen.blit(title_surf, (20, 8))
        screen.blit(sub, (20, 56))

    def draw_menu(self):
        screen.fill(BG)
        # subtle grid background
        for x in range(0, SCREEN_WIDTH, 32):
            pygame.draw.line(screen, (10,12,18), (x,0),(x,SCREEN_HEIGHT))
        for y in range(0, SCREEN_HEIGHT, 28):
            pygame.draw.line(screen, (8,9,12), (0,y),(SCREEN_WIDTH,y))
        # animated title
        self.menu_anim += 0.02
        self.draw_title_header()
        # draw menu panel
        panel = pygame.Rect(SCREEN_WIDTH//2-320, 180, 640, 360)
        pygame.draw.rect(screen, PANEL, panel, border_radius=8)
        pygame.draw.rect(screen, RETRO_CYAN, panel, 2, border_radius=8)
        # buttons
        mx,my = pygame.mouse.get_pos()
        for b in self.menu_buttons:
            hover = b.rect.collidepoint(mx,my)
            b.draw(screen, UI_FONT, hover)
        # footer small hints
        hint = SM_FONT.render("Use Arrow keys or WASD to move. Reach the green goal.", True, WHITE)
        screen.blit(hint, (20, SCREEN_HEIGHT-28))

    def draw_instructions(self):
        screen.fill(BG)
        self.draw_title_header()
        scr = pygame.Surface((760,460))
        scr.fill(PANEL)
        pygame.draw.rect(scr, RETRO_CYAN, scr.get_rect(), 2)
        lines = [
            "INSTRUCTIONS",
            "",
            "- Move: Arrow keys or WASD",
            "- Press H for a hint (limited per level)",
            "- Reach the green square to complete level",
            "- Use PAUSE / NEXT / PREV buttons",
            "",
            "Retro mode: enjoy the pixel vibes!",
        ]
        y = 18
        for i,l in enumerate(lines):
            f = UI_FONT if i!=0 else TITLE_FONT
            txt = f.render(l, True, WHITE if i!=0 else RETRO_YEL)
            scr.blit(txt, (16, y))
            y += 36 if i==0 else 28
        screen.blit(scr, (70,120))
        # back button
        mx,my = pygame.mouse.get_pos()
        hover = self.back_button.rect.collidepoint(mx,my)
        self.back_button.draw(screen, UI_FONT, hover=hover)

    def draw_level_select(self):
        screen.fill(BG)
        self.draw_title_header()
        # grid of level buttons
        cols_display = 8
        btn_w, btn_h, spacing = 68, 36, 10
        start_x = (SCREEN_WIDTH - (btn_w*cols_display + spacing*(cols_display-1)))//2
        y0 = 140
        for i in range(NUM_LEVELS):
            r = i // cols_display
            c = i % cols_display
            x = start_x + c*(btn_w + spacing)
            y = y0 + r*(btn_h + spacing)
            rect = pygame.Rect(x,y,btn_w,btn_h)
            color = (40,200,140) if i == self.current_level_idx else GRID
            pygame.draw.rect(screen, color, rect, border_radius=6)
            pygame.draw.rect(screen, RETRO_CYAN, rect, 2, border_radius=6)
            txt = UI_FONT.render(str(i+1), True, WHITE)
            screen.blit(txt, txt.get_rect(center=rect.center))
        # back button
        mx,my = pygame.mouse.get_pos()
        hover = self.back_button.rect.collidepoint(mx,my)
        self.back_button.draw(screen, UI_FONT, hover=hover)

    def draw_playing(self):
        screen.fill(BG)
        # small left HUD panel
        pygame.draw.rect(screen, PANEL, (12,12,220,72), border_radius=6)
        pygame.draw.rect(screen, RETRO_CYAN, (12,12,220,72), 2, border_radius=6)
        lvltext = UI_FONT.render(f"Level {self.current_level_idx+1}/{NUM_LEVELS}", True, RETRO_YEL)
        screen.blit(lvltext, (24,20))
        diff = UI_FONT.render(f"Difficulty: {self.difficulty}", True, WHITE)
        screen.blit(diff, (24,44))
        # maze drawing
        lvl = self.current_level
        cs = self.cell_size; ox = self.offset_x; oy = self.offset_y
        # background panel
        panel = pygame.Rect(ox-8, oy-8, cs*lvl.cols+16, cs*lvl.rows+16)
        pygame.draw.rect(screen, (8,10,14), panel, border_radius=6)
        pygame.draw.rect(screen, RETRO_CYAN, panel, 2, border_radius=6)
        # draw walls
        for r in range(lvl.rows):
            for c in range(lvl.cols):
                x = ox + c*cs
                y = oy + r*cs
                walls = lvl.walls[r][c]
                if walls[0]: pygame.draw.line(screen, RETRO_CYAN, (x,y),(x+cs,y), 2)
                if walls[1]: pygame.draw.line(screen, RETRO_CYAN, (x+cs,y),(x+cs,y+cs), 2)
                if walls[2]: pygame.draw.line(screen, RETRO_CYAN, (x,y+cs),(x+cs,y+cs), 2)
                if walls[3]: pygame.draw.line(screen, RETRO_CYAN, (x,y),(x,y+cs), 2)
        # hint path (if any)
        if lvl.hint_path:
            for (pr,pc) in lvl.hint_path:
                hx = ox + pc*cs + cs//2; hy = oy + pr*cs + cs//2
                pygame.draw.circle(screen, RETRO_YEL, (hx,hy), max(2, cs//6))
        # start & goal
        sx = ox + lvl.start[1]*cs; sy = oy + lvl.start[0]*cs
        gx = ox + lvl.goal[1]*cs; gy = oy + lvl.goal[0]*cs
        pygame.draw.rect(screen, (60,200,120), (sx+cs//4, sy+cs//4, cs//2, cs//2))
        pygame.draw.rect(screen, (120,255,140), (gx+cs//4, gy+cs//4, cs//2, cs//2))
        # player
        px = ox + self.player_pos[1]*cs + cs//2; py = oy + self.player_pos[0]*cs + cs//2
        pygame.draw.circle(screen, RETRO_MAG, (px,py), max(4, cs//3))
        # bottom buttons (prev/next/pause)
        mx,my = pygame.mouse.get_pos()
        for b in self.ingame_buttons:
            hover = b.rect.collidepoint(mx,my)
            b.draw(screen, UI_FONT, hover)
        # top-right small back button
        hover = self.back_button.rect.collidepoint(mx,my)
        self.back_button.draw(screen, UI_FONT, hover=hover)

    def draw_pause(self):
        # overlay
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0,0,0,170))
        screen.blit(overlay, (0,0))
        t = TITLE_FONT.render("PAUSED", True, RETRO_YEL)
        screen.blit(t, (SCREEN_WIDTH//2 - t.get_width()//2, 120))
        mx,my = pygame.mouse.get_pos()
        for b in self.pause_buttons:
            hover = b.rect.collidepoint(mx,my)
            b.draw(screen, UI_FONT, hover)

    def draw_level_complete(self):
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0,0,0,200))
        screen.blit(overlay, (0,0))
        t = TITLE_FONT.render("LEVEL COMPLETE", True, RETRO_CYAN)
        screen.blit(t, (SCREEN_WIDTH//2 - t.get_width()//2, 120))
        sub = UI_FONT.render(self.aj_message, True, RETRO_YEL)
        screen.blit(sub, (SCREEN_WIDTH//2 - sub.get_width()//2, 180))
        mx,my = pygame.mouse.get_pos()
        for b in self.levelcomplete_buttons:
            hover = b.rect.collidepoint(mx,my)
            b.draw(screen, UI_FONT, hover)

    # ---------- Event handling ----------
    def handle_events(self):
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                self.running = False
            # MENU
            if self.state == 'menu':
                for b in self.menu_buttons:
                    b.handle_event(ev)
                if ev.type == pygame.KEYDOWN:
                    if ev.key == pygame.K_UP:
                        self.selection_index = (self.selection_index - 1) % len(self.menu_buttons)
                    elif ev.key == pygame.K_DOWN:
                        self.selection_index = (self.selection_index + 1) % len(self.menu_buttons)
                    elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        idx = self.selection_index
                        if 0 <= idx < len(self.menu_buttons):
                            self.menu_buttons[idx].action()
            # INSTRUCTIONS
            elif self.state == 'instructions':
                self.back_button.handle_event(ev)
            # LEVEL SELECT
            elif self.state == 'level_select':
                if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                    mx,my = ev.pos
                    cols_display = 8
                    btn_w, btn_h, spacing = 68, 36, 10
                    start_x = (SCREEN_WIDTH - (btn_w*cols_display + spacing*(cols_display-1)))//2
                    y0 = 140
                    for i in range(NUM_LEVELS):
                        r = i // cols_display
                        c = i % cols_display
                        x = start_x + c*(btn_w + spacing)
                        rect = pygame.Rect(x, y0 + r*(btn_h + spacing), btn_w, btn_h)
                        if rect.collidepoint((mx,my)):
                            self.load_level(i); self.state='playing'; break
                self.back_button.handle_event(ev)
            # PLAYING
            elif self.state == 'playing':
                # ingame buttons clicks
                for b in self.ingame_buttons:
                    b.handle_event(ev)
                self.back_button.handle_event(ev)
                if ev.type == pygame.KEYDOWN:
                    if ev.key == pygame.K_ESCAPE:
                        self.state = 'pause'
                    elif ev.key == pygame.K_h:
                        if self.hints_left > 0:
                            player_cell = (self.player_pos[0], self.player_pos[1])
                            self.current_level.compute_hint(player_pos=player_cell)
                            self.hints_left -= 1
                            self.current_level.hint_used += 1
                    elif ev.key in MOVE_KEYS:
                        dr,dc = MOVE_KEYS[ev.key]
                        self.try_move(dr,dc)
            # PAUSE
            elif self.state == 'pause':
                for b in self.pause_buttons:
                    b.handle_event(ev)
                self.back_button.handle_event(ev)
            # LEVEL COMPLETE
            elif self.state == 'level_complete':
                for b in self.levelcomplete_buttons:
                    b.handle_event(ev)
                self.back_button.handle_event(ev)

    # ---------- Movement & Update ----------
    def try_move(self, dr, dc):
        r,c = self.player_pos
        nr, nc = r + dr, c + dc
        lvl = self.current_level
        if not (0 <= nr < lvl.rows and 0 <= nc < lvl.cols): return
        dir_map = {(-1,0):0,(0,1):1,(1,0):2,(0,-1):3}
        d = dir_map.get((dr,dc))
        if d is None: return
        if not lvl.walls[r][c][d]:
            self.player_pos = [nr, nc]
            if SND_MOVE: SND_MOVE.play()
            if (nr, nc) == lvl.goal:
                if SND_WIN: SND_WIN.play()
                self.aj_message = random.choice(AKS_MESSAGES)
                self.state = 'level_complete'

    def update(self):
        # keep selection index in range
        self.selection_index %= max(1, len(self.menu_buttons))

    # ---------- Main loop ----------
    def run(self):
        while self.running:
            self.handle_events()
            self.update()
            if self.state == 'menu':
                self.draw_menu()
            elif self.state == 'instructions':
                self.draw_instructions()
            elif self.state == 'level_select':
                self.draw_level_select()
            elif self.state == 'playing':
                self.draw_playing()
            elif self.state == 'pause':
                self.draw_playing(); self.draw_pause()
            elif self.state == 'level_complete':
                self.draw_playing(); self.draw_level_complete()
            pygame.display.flip()
            clock.tick(FPS)
        pygame.quit()
        sys.exit()

if __name__ == '__main__':
    MazeGame().run()
