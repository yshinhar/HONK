"""
HONK: ETERNAL FLAME — Ultimate Edition
RMB (Hold) = JUMP / GLIDE
LMB = HONK (mid-air boost + ability effect)
SCROLL WHEEL (Press) = ACTIVATE ABILITY (charge with 3 kills)
ESC = QUIT | F = FULLSCREEN

ABILITIES — set by the LAST enemy you kill:
  normal skull   →  TIME STOP    (freeze everything briefly)
  spiky          →  SHOCK RING   (electric ring orbits goose, zaps nearby enemies for 4s)
  shooter eyeball→  FIRE SHOT    (honk spawns homing eyeball shots for 5s)
  bat            →  GHOST DASH   (3s phase through platforms going UP only)
  jelly          →  DOUBLE JUMP  (8s of double jump — RMB again in mid-air!)
  reaper         →  SOUL REAP    (instantly kill all on-screen enemies)
"""

import pygame, sys, math, random, array, os

pygame.init()
pygame.mixer.init(frequency=22050, size=-16, channels=2)

INFO  = pygame.display.Info()
W, H  = INFO.current_w, INFO.current_h
screen = pygame.display.set_mode((W, H), pygame.FULLSCREEN)
pygame.display.set_caption("HONK")

FPS           = 60
GRAVITY       = 0.55
GRAVITY_FALL  = 1.05
GLIDE_GRAV    = 0.04
JUMP_VY       = -17.5
MIN_JUMP_VY   = -6.5
BOUNCE_VY     = -14.5
HONK_BOOST    = -14.0
COYOTE_FRAMES = 8
JUMP_BUFFER   = 14
GROUND_Y      = int(H * 0.85)
TARGET_X      = int(W * 0.22)

# Distance between shop encounters (in score-meters)
SHOP_INTERVAL = 2000

DARKBG = (20, 5, 0)
RED    = (230, 30, 10)
DKRED  = (110, 15, 5)
ORANGE = (255, 90, 0)
AMBER  = (255, 175, 30)
CREAM  = (255, 255, 255)
BEAK   = (255, 130, 0)
WHITE  = (255, 255, 255)
BLACK  = (10, 2, 0)
GOLD   = (255, 215, 0)
PURPLE = (160, 40, 255)
CYAN   = (0, 255, 255)
GRAY   = (100, 100, 100)
GREEN  = (50, 200, 50)
TEAL   = (0, 200, 180)
PINK   = (255, 80, 180)
SOUL_BLUE = (60, 140, 255)

ABILITY_INFO = {
    "normal":  ("TIME STOP",    CYAN),
    "spiky":   ("SHOCK RING",   AMBER),
    "shooter": ("FIRE SHOT",    ORANGE),
    "bat":     ("GHOST DASH",   PURPLE),
    "jelly":   ("DOUBLE JUMP",  TEAL),
    "reaper":  ("SOUL REAP",    PINK),
}

# Soul rewards per enemy kind — basic gives 1, others scaled
SOUL_REWARDS = {
    "normal":  1,
    "spiky":   2,
    "shooter": 3,
    "bat":     2,
    "jelly":   4,
    "reaper":  6,
}

F_BIG = pygame.font.SysFont("monospace", max(30, H//20), bold=True)
F_MED = pygame.font.SysFont("monospace", max(22, H//30), bold=True)
F_SM  = pygame.font.SysFont("monospace", max(14, H//45))
F_XSM = pygame.font.SysFont("monospace", max(11, H//60))
clock = pygame.time.Clock()
pygame.mouse.set_visible(False)

# ── sounds ──────────────────────────────────────────────────────────────────
def make_sound(f0, f1, ms, wave="sine", vol=14000):
    n = int(22050 * ms / 1000)
    buf = array.array('h', [0]*n)
    for i in range(n):
        f = f0 + (f1-f0)*(i/n)
        v = math.sin(2*math.pi*f*i/22050) if wave=="sine" else (1.0 if math.sin(2*math.pi*f*i/22050)>0 else -1.0)
        buf[i] = int(v * vol * (1 - i/n))
    return pygame.mixer.Sound(buffer=buf)

S_JUMP   = make_sound(300, 550, 120)
S_BOUNCE = make_sound(200, 450, 180)
S_DEATH  = make_sound(150,  40, 600, "square")
S_TIME   = make_sound(800, 100, 600)
S_SHIELD = make_sound(400, 700, 200)
S_REAP   = make_sound(100,  60, 800, "square")
S_GHOST  = make_sound(600, 300, 300)
S_FIRE   = make_sound(500, 200, 180, "square")
S_CHARGE = make_sound(300, 900,  80)
S_SPIKE  = make_sound(700, 200, 150, "square")
S_BUY    = make_sound(600, 900, 200)
S_HONK_SYNTH = make_sound(350, 150, 250, "square")

_honk_sounds = []
for fn in ["sfx_goose_honk_b_01.wav","sfx_goose_honk_b_02.wav","sfx_goose_honk_b_03.wav"]:
    try:
        snd = pygame.mixer.Sound(fn)
        _honk_sounds.append(snd)
    except:
        pass
if not _honk_sounds:
    _honk_sounds = [S_HONK_SYNTH]

def play_honk():
    random.choice(_honk_sounds).play()

def make_ac_sound(base_freq, vol=9000):
    n = int(22050 * 0.06)
    buf = array.array('h', [0]*n)
    for i in range(n):
        f = base_freq + random.uniform(-10, 10)
        env = math.sin(math.pi * i / n)
        v = math.sin(2*math.pi*f*i/22050)
        buf[i] = int(v * env * vol)
    return pygame.mixer.Sound(buffer=buf)

_skull_blips = [make_ac_sound(random.randint(80, 160), 9000) for _ in range(20)]
_death_blips = [make_ac_sound(random.randint(220, 380), 7000) for _ in range(20)]

try:
    _skull_img_raw = pygame.image.load("skull_merchant.jpg").convert()
except:
    _skull_img_raw = None

# ── Gibberish text ticker ────────────────────────────────────────────────────
class GibberishTicker:
    def __init__(self, text, font, color, x, y, blip_pool, speed=2):
        self.text = text
        self.font = font
        self.color = color
        self.x = x; self.y = y
        self.blips = blip_pool
        self.speed = speed
        self.pos = 0.0
        self.done = False
        self.timer = 0

    def update(self):
        if self.done: return
        self.timer += 1
        if self.timer >= self.speed:
            self.timer = 0
            old_pos = int(self.pos)
            self.pos += 1
            if int(self.pos) > old_pos and int(self.pos) <= len(self.text):
                c = self.text[int(self.pos)-1]
                if c not in (' ', '\n', '.', '!', '?', ','):
                    random.choice(self.blips).play()
            if self.pos >= len(self.text):
                self.done = True

    def draw(self, surf):
        chars = self.text[:int(self.pos)]
        txt = self.font.render(chars, True, self.color)
        surf.blit(txt, (self.x, self.y))

    def skip(self):
        self.pos = len(self.text)
        self.done = True

# ── draw_flame_shape — reusable cute flame teardrop with face (cigar + eyes on top) ─
def draw_flame_shape(surf, cx, base_y, size, t):
    """Draw a cute teardrop flame with face (eyes on top), cigar, and smoke.
    size=1.0 is cursor size (~26px tall)."""
    flicker_x = math.sin(t * 0.022) * 2 * size
    flicker_tip = math.sin(t * 0.031) * 1.5 * size
    flame_cx = cx + int(flicker_x)
    flame_base_y = base_y
    flame_tip_y  = int(base_y - 26 * size + flicker_tip)

    # Outer flame (orange-red) — teardrop
    fw = int(8 * size)
    outer_pts = []
    for s in range(13):
        ang = math.pi * s / 12
        px = flame_cx + int(fw * math.sin(ang))
        py = flame_base_y - int((flame_base_y - flame_tip_y - fw) * (s/12.0))
        outer_pts.append((px, py))
    outer_pts.append((flame_cx + int(flicker_x*0.4), flame_tip_y))
    if len(outer_pts) >= 3:
        pygame.draw.polygon(surf, (255, 100, 20), outer_pts)

    # Inner flame (yellow)
    fw2 = int(5 * size)
    inner_pts = []
    for s in range(11):
        ang = math.pi * s / 10
        px = flame_cx + int(fw2 * math.sin(ang))
        py = (flame_base_y - int(4*size)) - int(((flame_base_y - int(4*size)) - (flame_tip_y + int(5*size))) * (s/10.0))
        inner_pts.append((px, py))
    inner_pts.append((flame_cx, flame_tip_y + int(5*size)))
    if len(inner_pts) >= 3:
        pygame.draw.polygon(surf, (255, 230, 80), inner_pts)

    # White core
    pygame.draw.circle(surf, (255, 255, 220), (flame_cx, flame_base_y - int(6*size)), max(1, int(2*size)))

    # Face — eyes near top of flame, then mouth, then cigar
    # Eyes are near the TOP of the flame shape (close to tip)
    eye_area_y = flame_tip_y + int(8 * size)  # near tip = top

    if size <= 1.5:
        # Small cursor: eyes near top
        eye_font = pygame.font.SysFont("monospace", max(6, int(8*size)), bold=True)
        left_eye  = eye_font.render("\\", True, (30, 15, 5))
        right_eye = eye_font.render("/",  True, (30, 15, 5))
        surf.blit(left_eye,  (flame_cx - int(7*size), eye_area_y))
        surf.blit(right_eye, (flame_cx + int(2*size), eye_area_y))
        # Mouth below eyes
        mouth_y = eye_area_y + int(6*size)
        owo_font = pygame.font.SysFont("monospace", max(5, int(7*size)))
        owo = owo_font.render("owo", True, (30, 15, 5))
        surf.blit(owo, (flame_cx - owo.get_width()//2, mouth_y))
        # Cigarette from mouth corner
        cig_x = flame_cx + owo.get_width()//2 + 1
        cig_y  = mouth_y + int(4*size)
        pygame.draw.line(surf, (210, 200, 175), (cig_x, cig_y), (cig_x+int(7*size), cig_y-1), 1)
        pygame.draw.circle(surf, (255,80,0), (cig_x+int(7*size), cig_y-1), 1)
        # Smoke puff
        sa = int(70 + 50*math.sin(t*0.025))
        ss = pygame.Surface((5,5), pygame.SRCALPHA)
        pygame.draw.circle(ss, (170,170,170,sa), (2,2), 2)
        surf.blit(ss, (cig_x+int(7*size), cig_y-int(5*size)))
    else:
        # Big death screen flame: eyes near top
        eye_r = max(4, int(8 * size * 0.18))
        eye_off = int(16 * size * 0.4)
        eye_y = eye_area_y + int(4 * size * 0.3)
        # Dark eye sockets
        pygame.draw.circle(surf, (20,10,0), (flame_cx - eye_off, eye_y), eye_r + 2)
        pygame.draw.circle(surf, (20,10,0), (flame_cx + eye_off, eye_y), eye_r + 2)
        # UwU eyes (arcs)
        pygame.draw.arc(surf, WHITE,
                        (flame_cx - eye_off - eye_r, eye_y - eye_r, eye_r*2, eye_r*2),
                        math.pi*0.1, math.pi*0.9, max(2, int(3*size*0.15)))
        pygame.draw.circle(surf, WHITE, (flame_cx - eye_off, eye_y + int(2*size*0.15)), max(1, int(3*size*0.15)))
        pygame.draw.arc(surf, WHITE,
                        (flame_cx + eye_off - eye_r, eye_y - eye_r, eye_r*2, eye_r*2),
                        math.pi*0.1, math.pi*0.9, max(2, int(3*size*0.15)))
        pygame.draw.circle(surf, WHITE, (flame_cx + eye_off, eye_y + int(2*size*0.15)), max(1, int(3*size*0.15)))
        # w mouth below eyes
        mouth_w = int(36 * size * 0.4)
        mouth_y = eye_y + int(18 * size * 0.3)
        mpts = []
        for step in range(21):
            t2 = step/20.0
            bx2 = flame_cx - mouth_w//2 + int(mouth_w*t2)
            by2 = mouth_y + int(8 * size * 0.3 * math.sin(t2*math.pi*2))
            mpts.append((int(bx2), int(by2)))
        if len(mpts) >= 2:
            pygame.draw.lines(surf, (255,200,100), False, mpts, max(2, int(3*size*0.15)))
        # Cigarette
        cig_x = flame_cx + mouth_w//2 + 2
        cig_y  = mouth_y
        cig_len = int(14 * size * 0.3)
        pygame.draw.line(surf, (220,210,180), (cig_x, cig_y), (cig_x+cig_len, cig_y-2), max(2, int(3*size*0.15)))
        pygame.draw.circle(surf, (255,80,0), (cig_x+cig_len, cig_y-2), max(2, int(4*size*0.15)))
        # Smoke
        for si in range(3):
            sa2 = int(120 - si*35)
            sss = pygame.Surface((12,12), pygame.SRCALPHA)
            pygame.draw.circle(sss, (180,180,180,max(0,sa2)), (6,6), 3+si)
            surf.blit(sss, (cig_x+cig_len - 3, cig_y - 4 - si*8))


# ── draw_fire_cursor — cute flame shape ──────────────────────────────────────
def draw_fire_cursor(surf, mx, my):
    t = pygame.time.get_ticks()
    draw_flame_shape(surf, mx, my, size=1.0, t=t)


# ── draw_flame_enemy — fire enemy drawn as flame shape with cigar/eyes ────────
def draw_flame_enemy(surf, cx, cy, t, size=1.8):
    """Draw 'normal' skull enemy as a flame character."""
    draw_flame_shape(surf, cx, cy, size=size, t=t)


class Particle:
    def __init__(self, x, y, vx, vy, color, life, size=4, grav=0.0):
        self.x=float(x); self.y=float(y); self.vx=vx; self.vy=vy
        self.color=color; self.life=float(life); self.max_life=float(life)
        self.size=max(1,int(size)); self.grav=grav
    def update(self, ts=1.0):
        self.x+=self.vx*ts; self.y+=self.vy*ts
        self.vy+=self.grav*ts; self.life-=ts
    def draw(self, surf, is_bw=False):
        if self.life<=0: return
        alpha=int(255*max(0,self.life/self.max_life))
        r,g,b = self.color[0],self.color[1],self.color[2]
        if is_bw: avg=(r+g+b)//3; r=g=b=avg
        s=pygame.Surface((self.size,self.size), pygame.SRCALPHA)
        s.fill((r,g,b,alpha))
        surf.blit(s,(int(self.x)-self.size//2, int(self.y)-self.size//2))

# ── draw_goose ───────────────────────────────────────────────────────────────
def draw_goose(surf, x, y, step_t, honking, dead, airborne, gliding,
               is_bw=False, shield=False, ghost=False):
    c_cream = CREAM if not is_bw else (200,200,200)
    c_beak  = BEAK  if not is_bw else GRAY
    if dead:
        pygame.draw.ellipse(surf, c_cream, (x-30, y-15, 60, 20))
        pygame.draw.circle(surf, c_cream, (x+50, y-5), 8)
        pygame.draw.polygon(surf, c_beak, [(x+55,y-8),(x+70,y-5),(x+55,y-2)])
        return
    tilt = math.sin(step_t*math.pi*2)*5 if not airborne else 0
    pygame.draw.ellipse(surf, c_cream, (x-25, y-35+tilt, 52, 36))
    nx,ny = (x+25,y-25+tilt) if honking else (x+24,y-30+tilt)
    pygame.draw.line(surf, c_cream, (x+20,y-30+tilt),(nx,ny-20), 14)
    pygame.draw.circle(surf, c_cream, (nx,ny-26), 11)
    pygame.draw.circle(surf, BLACK,   (nx+5,ny-28), 2)
    if gliding:
        o = math.sin(pygame.time.get_ticks()/40)*15
        pygame.draw.ellipse(surf, WHITE, (x-45,y-35+o,45,12))
        pygame.draw.ellipse(surf, WHITE, (x+2, y-35+o,45,12))
    if honking:
        pygame.draw.polygon(surf, c_beak, [(nx+8,ny-30),(nx+35,ny-45),(nx+35,ny-20)])
        pygame.draw.polygon(surf, c_beak, [(nx+8,ny-20),(nx+35,ny-5), (nx+35,ny-20)])
    else:
        pygame.draw.polygon(surf, c_beak, [(nx+9,ny-30),(nx+30,ny-26),(nx+9,ny-22)])
    if airborne:
        for dx in [-15,12]:
            pygame.draw.line(surf, c_beak,(x+dx,y-5),(x+dx,y+10),6)
            pygame.draw.line(surf, c_beak,(x+dx,y+10),(x+dx+12,y+10),5)
    else:
        for dx,phase in [(-15,0),(12,math.pi)]:
            sw2=math.sin(step_t*math.pi*2+phase)*18
            kx=x+dx+int(sw2*0.4); ky=y-8; fx=x+dx+int(sw2*0.7); fy=y+2
            pygame.draw.line(surf,c_beak,(x+dx,y-5),(kx,ky),6)
            pygame.draw.line(surf,c_beak,(kx,ky),(fx,fy),6)
            pygame.draw.line(surf,c_beak,(fx,fy),(fx+12,fy),5)
    if shield:
        t=pygame.time.get_ticks()
        pa=int(60+40*math.sin(t*0.008))
        sc=pygame.Surface((130,110),pygame.SRCALPHA)
        pygame.draw.ellipse(sc,(0,220,200,pa),(0,0,130,110))
        pygame.draw.ellipse(sc,(0,255,220,min(255,pa*3)),(0,0,130,110),3)
        surf.blit(sc,(x-65,y-90))

# ── draw_bg with Greek pillar encounter zone ─────────────────────────────────
def draw_bg(surf, cam_x, is_bw=False, flat_zone_cam_x=None):
    surf.fill(DARKBG if not is_bw else (20,20,20))
    t=pygame.time.get_ticks()

    if flat_zone_cam_x is not None:
        zone_screen_x = flat_zone_cam_x - cam_x
        if -W < zone_screen_x < W*2:
            zone_surf = pygame.Surface((W*2, H), pygame.SRCALPHA)
            zone_surf.fill((30, 15, 5, 80))
            surf.blit(zone_surf, (zone_screen_x, 0))
            pillar_col = (70, 55, 40) if not is_bw else (60,60,60)
            pillar_cap_col = (90, 75, 55) if not is_bw else (75,75,75)
            for pi, px_off in enumerate([50, 220, 400, 570, 750, 920]):
                px = int(zone_screen_x + px_off)
                py_top = int(H * 0.25)
                py_bot = int(GROUND_Y - 5)
                pw = 28
                pygame.draw.rect(surf, pillar_col, (px, py_top+20, pw, py_bot-py_top-20))
                for fl in range(5):
                    fx2 = px + 4 + fl*5
                    pygame.draw.line(surf, (50,38,28) if not is_bw else (45,45,45),
                                     (fx2, py_top+24), (fx2, py_bot-4), 1)
                pygame.draw.rect(surf, pillar_cap_col, (px-6, py_top, pw+12, 18), border_radius=3)
                pygame.draw.rect(surf, pillar_cap_col, (px-2, py_top+14, pw+4, 8))
                pygame.draw.rect(surf, pillar_cap_col, (px-4, py_bot-10, pw+8, 10))
            skel_px = int(zone_screen_x + 570 + 14)
            skel_py = int(H * 0.25) - 2
            _draw_tiny_skeleton(surf, skel_px, skel_py, t)

    for layer in range(3):
        scroll=0.04+layer*0.07; spacing=750-layer*150
        cv=25+layer*15 if not is_bw else 40+layer*10
        col=(cv,cv//4,2) if not is_bw else (cv,cv,cv)
        for i in range(W//spacing+4):
            x=int((i*spacing-cam_x*scroll)%(W+spacing))-spacing//2
            pygame.draw.polygon(surf,col,[(x-spacing//2,H),(x,H-220-layer*180),(x+spacing//2,H)])
    pygame.draw.rect(surf,(35,10,5) if not is_bw else (30,30,30),(0,H-40,W,40))
    for i in range(0,W+60,25):
        for color,hm,sm in [(DKRED,35,0.012),(RED,55,0.018),(ORANGE,75,0.022),(AMBER,95,0.028)]:
            o=math.sin(t*sm+i*0.12)*25; h=hm+o
            c=color if not is_bw else GRAY
            pygame.draw.polygon(surf,c,[(i,H-20),(i+12,H-20-h),(i+25,H-20)])

def _draw_tiny_skeleton(surf, cx, top_y, t):
    by = top_y; h = 62
    cloak_col = (15, 5, 25)
    cloak_pts = [
        (cx - 12, by - h + 16),(cx + 12, by - h + 16),
        (cx + 16, by),(cx - 16, by),
    ]
    pygame.draw.polygon(surf, cloak_col, cloak_pts)
    pygame.draw.polygon(surf, (60, 20, 90), cloak_pts, 1)
    for ji in range(5):
        jx = cx - 14 + ji * 7
        jdrop = int(4 + 3 * math.sin(t * 0.01 + ji * 1.1))
        pygame.draw.line(surf, (8, 2, 14), (jx, by - 2), (jx + 2, by + jdrop), 2)
    head_r = 9; head_y = by - h + 8
    pygame.draw.ellipse(surf, (20, 8, 30), (cx - head_r, head_y - head_r, head_r*2, head_r*2 + 4))
    for hx_off, tip_lean in [(-6, -5), (7, 4)]:
        pygame.draw.polygon(surf, (50, 10, 80), [
            (cx + hx_off - 2, head_y - head_r + 3),
            (cx + hx_off + 2, head_y - head_r + 3),
            (cx + hx_off + tip_lean, head_y - head_r - 18),
        ])
    t_blink = int(t * 0.003) % 80
    if t_blink > 4:
        pygame.draw.circle(surf, (180, 255, 80), (cx - 3, head_y - 1), 3)
        pygame.draw.circle(surf, (180, 255, 80), (cx + 4, head_y),     2)
        pygame.draw.circle(surf, (5, 0, 8), (cx - 3, head_y - 1), 1)
        pygame.draw.circle(surf, (5, 0, 8), (cx + 4, head_y),     1)
        glow_s = pygame.Surface((14, 10), pygame.SRCALPHA)
        pygame.draw.ellipse(glow_s, (120, 255, 50, 40), (0,0,14,10))
        surf.blit(glow_s, (cx - 7, head_y - 5))
    for wi, (wx_off, phase) in enumerate([(-13, 0.0), (13, 1.2), (-8, 2.4), (8, 3.6)]):
        seg_y = by - h + 20; px2 = cx + wx_off
        for seg in range(4):
            wave = math.sin(t * 0.008 + phase + seg * 0.7) * (3 + seg)
            nx2 = int(px2 + wave); ny2 = seg_y - seg * 8
            alpha = max(0, 160 - seg * 35)
            ts2 = pygame.Surface((6, 6), pygame.SRCALPHA)
            pygame.draw.circle(ts2, (100, 20, 160, alpha), (3, 3), 2 + (3 - seg) // 2)
            surf.blit(ts2, (nx2 - 3, ny2 - 3))
        px2 = nx2
    shadow_s = pygame.Surface((36, 8), pygame.SRCALPHA)
    pygame.draw.ellipse(shadow_s, (80, 0, 120, 60), (0,0,36,8))
    surf.blit(shadow_s, (cx - 18, by))

# ── draw_soul_icon (blue flame) ───────────────────────────────────────────────
def draw_soul_icon(surf, x, y, size=18):
    t = pygame.time.get_ticks()
    for i, (col, sz) in enumerate([
        ((30,60,180), size),
        ((60,110,240), int(size*0.7)),
        ((140,190,255), int(size*0.4)),
    ]):
        flicker = math.sin(t*0.02 + i*1.5)*2
        s2 = pygame.Surface((sz*2, sz*2), pygame.SRCALPHA)
        alpha = 200 - i*40
        pygame.draw.ellipse(s2, (*col, alpha), (0, 0, sz*2, sz*2))
        surf.blit(s2, (x - sz + int(flicker), y - sz - i*3))

# ── draw_hearts ───────────────────────────────────────────────────────────────
def draw_hearts(surf, hp, max_hp=2, x=None, y=None):
    if x is None: x = 30
    if y is None: y = 30
    heart_size = max(20, H//35)
    spacing = heart_size + 8
    for i in range(max_hp):
        hx = x + i * spacing
        hy = y
        full = hp >= (i + 1)
        half = (not full) and hp > i
        _draw_heart(surf, hx, hy, heart_size, (80,20,20), filled=True)
        if full:
            _draw_heart(surf, hx, hy, heart_size, RED, filled=True)
        elif half:
            clip = pygame.Surface((heart_size, heart_size*2), pygame.SRCALPHA)
            tmp = pygame.Surface((heart_size*2, heart_size*2), pygame.SRCALPHA)
            _draw_heart_surf(tmp, heart_size, heart_size, heart_size, RED)
            clip.blit(tmp, (0, 0), (0, 0, heart_size, heart_size*2))
            surf.blit(clip, (hx, hy))
        _draw_heart(surf, hx, hy, heart_size, (180,30,30), filled=False)

def _draw_heart(surf, x, y, size, color, filled=True):
    s = size; pts = []
    for angle in range(0, 360, 5):
        rad = math.radians(angle)
        hx2 = s*math.sin(rad)**3
        hy2 = -(s*(0.8125*math.cos(rad) - 0.3125*math.cos(2*rad) - 0.125*math.cos(3*rad) - 0.0625*math.cos(4*rad)))
        pts.append((x + int(hx2*0.9) + s//2, y + int(hy2*0.9) + s))
    if len(pts) >= 3:
        if filled: pygame.draw.polygon(surf, color, pts)
        else: pygame.draw.polygon(surf, color, pts, 2)

def _draw_heart_surf(surf, cx, cy, size, color):
    s = size; pts = []
    for angle in range(0, 360, 5):
        rad = math.radians(angle)
        hx2 = s*math.sin(rad)**3
        hy2 = -(s*(0.8125*math.cos(rad) - 0.3125*math.cos(2*rad) - 0.125*math.cos(3*rad) - 0.0625*math.cos(4*rad)))
        pts.append((cx + int(hx2*0.9), cy + int(hy2*0.9)))
    if len(pts) >= 3:
        pygame.draw.polygon(surf, color, pts)

# ── Shockwave ────────────────────────────────────────────────────────────────
class Shockwave:
    def __init__(self,x,y,color=WHITE): self.x=x;self.y=y;self.r=10;self.life=20;self.color=color
    def update(self,ts=1.0): self.r+=14*ts; self.life-=ts
    def draw(self,surf,ox,oy):
        if self.life>0:
            pygame.draw.circle(surf,self.color,(int(self.x+ox),int(self.y+oy)),
                               int(self.r),max(1,int(5*self.life/20)))

class Fireball:
    def __init__(self,x,y):
        self.x=float(x); self.y=float(y)
        self.vx=22.0; self.vy=0.0
        self.alive=True; self.t=0
    def update(self,enemies,ts=1.0):
        self.t+=ts
        self.x+=self.vx*ts; self.y+=self.vy*ts
        if self.x>W+200 or self.x<-200 or self.y>H+200: self.alive=False
    def draw(self,surf,ox,oy):
        if not self.alive: return
        cx=int(self.x+ox); cy=int(self.y+oy)
        pygame.draw.circle(surf,WHITE, (cx,cy),15)
        pygame.draw.circle(surf,ORANGE,(cx,cy),9)
    def hit_rect(self): return pygame.Rect(self.x-15,self.y-15,30,30)

class SpikeProjectile:
    def __init__(self,x,y): self.x=float(x);self.y=float(y);self.vx=32.0;self.alive=True;self.t=0;self.hit_ids=set()
    def update(self,enemies,ts=1.0):
        self.t+=ts; self.x+=self.vx*ts
        if self.x>W+300: self.alive=False
        for e in enemies:
            if e.alive and id(e) not in self.hit_ids and self.hit_rect().colliderect(e.hit_rect()):
                e.alive=False; self.hit_ids.add(id(e))
    def draw(self,surf,ox,oy):
        if not self.alive: return
        cx=int(self.x+ox); cy=int(self.y+oy)
        pygame.draw.polygon(surf,AMBER,[(cx-20,cy-6),(cx+30,cy),(cx-20,cy+6)])
        pygame.draw.polygon(surf,GOLD, [(cx-20,cy-4),(cx+22,cy),(cx-20,cy+4)])
        pygame.draw.circle(surf,WHITE,(cx+30,cy),5)
    def hit_rect(self): return pygame.Rect(self.x-20,self.y-8,50,16)

# ── Player ────────────────────────────────────────────────────────────────────
class Player:
    MAX_HP = 2
    def __init__(self): self.reset()
    def reset(self):
        self.sx=float(TARGET_X); self.y=float(GROUND_Y); self.vy=0.0
        self.on_ground=True; self.dead=False
        self.honking=False; self.honk_t=0; self.cooldown=0
        self.jump_held=False; self.step_t=0.0; self.buffer=0
        self.coyote=0; self.boost_used=False
        self.squash=1.0; self.squash_x=1.0; self.last_vy=0.0
        self.jump_peak_reached=False; self.apex_hang=0
        self.shield=False
        self.ghost=False; self.ghost_t=0
        self.fire_mode=False; self.fire_mode_t=0
        self.double_jump=False; self.double_jump_t=0; self.air_jumps=0
        self.shock_ring=False; self.shock_ring_t=0; self.shock_ring_r=0.0
        self.hp = float(self.MAX_HP)
        self.inv_frames = 0
        self.speed_boost = 1.0

    def jump(self):
        if (self.on_ground or self.coyote>0) and not self.dead:
            self.vy=JUMP_VY; self.on_ground=False; self.coyote=0; self.boost_used=False
            self.air_jumps=0
            self.squash=1.5; self.squash_x=0.7
            self.jump_peak_reached=False; self.apex_hang=0
            S_JUMP.play(); return True
        if self.double_jump and self.double_jump_t>0 and not self.on_ground and self.air_jumps<1 and not self.dead:
            self.vy=JUMP_VY*0.85
            self.air_jumps=1; self.boost_used=False
            self.squash=1.4; self.squash_x=0.75
            self.jump_peak_reached=False; self.apex_hang=0
            S_JUMP.play(); return True
        self.buffer=JUMP_BUFFER; return False

    def honk(self, game):
        if not self.dead and self.cooldown==0:
            self.honking=True; self.honk_t=18; self.cooldown=24
            play_honk(); game.shake=12
            if self.jump_held and not self.on_ground and not self.boost_used:
                self.vy=HONK_BOOST; self.boost_used=True; game.shake=25
                self.squash=1.6; self.squash_x=0.65
                for _ in range(15):
                    game.shocks.append(Shockwave(self.sx,self.y))
                    game.spawn_particle(self.sx,self.y,random.uniform(-4,4),random.uniform(1,5),GOLD,40,random.randint(4,8))
            if self.fire_mode and self.fire_mode_t>0:
                game.fireballs.append(Fireball(self.sx+40,self.y-25))
                S_FIRE.play()
            return True
        return False

    def take_damage(self, game):
        if self.inv_frames > 0: return
        if self.ghost: return
        if self.shield: self.shield=False; S_SHIELD.play(); return
        self.hp -= 1.0
        self.inv_frames = 90
        game.shake = 20
        if self.hp <= 0:
            self.dead = True
            S_DEATH.play()

    def heal(self, amount):
        self.hp = min(self.MAX_HP, self.hp + amount)

    def activate_ability(self, kind, game):
        S_TIME.play(); game.shake=25
        if kind=="normal":
            game.time_stop_phase=1; game.phase_t=40
        elif kind=="shooter":
            self.fire_mode=True; self.fire_mode_t=300
            for _ in range(20): game.spawn_particle(self.sx,self.y,random.uniform(-6,6),random.uniform(-6,0),ORANGE,40,random.randint(4,8))
        elif kind=="bat":
            self.ghost=True; self.ghost_t=180; S_GHOST.play()
            for _ in range(20): game.spawn_particle(self.sx,self.y,random.uniform(-5,5),random.uniform(-5,0),PURPLE,40,6)
        elif kind=="jelly":
            self.double_jump=True; self.double_jump_t=480; self.air_jumps=0
            S_SHIELD.play()
            for _ in range(22):
                game.spawn_particle(self.sx,self.y,random.uniform(-5,5),random.uniform(-5,0),TEAL,50,random.randint(5,9))
            game.shocks.append(Shockwave(self.sx,self.y,TEAL))
        elif kind=="spiky":
            self.shock_ring=True; self.shock_ring_t=240; self.shock_ring_r=0.0
            S_SPIKE.play()
            for _ in range(20): game.spawn_particle(self.sx,self.y,random.uniform(-6,6),random.uniform(-6,0),AMBER,40,random.randint(4,8))
            game.shocks.append(Shockwave(self.sx,self.y,AMBER))
        elif kind=="reaper":
            S_REAP.play()
            for e in game.enemies:
                if e.alive:
                    e.alive=False
                    for _ in range(8): game.spawn_particle(e.x,e.y,random.uniform(-5,5),random.uniform(-5,0),PINK,35,5)
            game.shocks.append(Shockwave(self.sx,self.y,PINK))

    def update(self, plats, speed, ts=1.0):
        if self.dead: return
        self.step_t=(self.step_t+0.012*speed)%1.0
        if self.sx<TARGET_X: self.sx+=1.0*ts
        if self.ghost_t>0:
            self.ghost_t=max(0,self.ghost_t-ts)
            if self.ghost_t==0: self.ghost=False
        if self.fire_mode_t>0:
            self.fire_mode_t=max(0,self.fire_mode_t-ts)
            if self.fire_mode_t==0: self.fire_mode=False
        if self.double_jump_t>0:
            self.double_jump_t=max(0,self.double_jump_t-ts)
            if self.double_jump_t==0: self.double_jump=False; self.air_jumps=0
        if self.shock_ring_t>0:
            self.shock_ring_t=max(0,self.shock_ring_t-ts)
            self.shock_ring_r=100.0+25.0+25.0*math.sin(pygame.time.get_ticks()*0.006)
            if self.shock_ring_t==0: self.shock_ring=False; self.shock_ring_r=0.0
        if self.inv_frames>0:
            self.inv_frames=max(0,self.inv_frames-1)
        if self.speed_boost>1.0:
            self.speed_boost = max(1.0, self.speed_boost - 0.0003*ts)

        is_gliding=self.jump_held and self.vy>0 and not self.on_ground
        if is_gliding:
            g_val=GLIDE_GRAV
        elif self.vy<-1.5:
            g_val=GRAVITY
        elif abs(self.vy)<=1.5 and not self.on_ground:
            if not self.jump_peak_reached: self.jump_peak_reached=True; self.apex_hang=5
            g_val=GRAVITY*0.15 if self.apex_hang>0 else GRAVITY_FALL
            if self.apex_hang>0: self.apex_hang-=1
        else:
            g_val=GRAVITY_FALL

        self.last_vy=self.vy
        self.vy+=g_val*ts
        if not self.jump_held and self.vy<MIN_JUMP_VY: self.vy=MIN_JUMP_VY
        self.y+=self.vy*ts

        if self.on_ground: self.coyote=COYOTE_FRAMES; self.boost_used=False
        else: self.coyote=max(0,self.coyote-1)

        prev_grnd=self.on_ground; self.on_ground=False
        pr=self.hit_rect()
        for p in plats:
            if pr.colliderect(p):
                ot=pr.bottom-p.top; ob=p.bottom-pr.top; ol=pr.right-p.left; orr=p.right-pr.left
                mo=min(ot,ob,ol,orr)
                if mo==ot and self.vy>=0:
                    # Ghost dash: only phase UPWARD (don't let you fall through going down)
                    # Ghost only phases through platforms when you're moving UP (vy < 0)
                    # Since we're in vy>=0 branch here (falling/landing), ghost does NOT phase
                    self.y=p.top; self.vy=0; self.on_ground=True
                    if not prev_grnd:
                        imp=min(abs(self.last_vy)/18.0,1.0)
                        self.squash=1.0-imp*0.42; self.squash_x=1.0+imp*0.35
                elif mo==ob and self.vy<0:
                    # Moving upward — ghost can phase through ceiling platforms
                    if self.ghost:
                        pass  # phase through
                    else:
                        self.y=p.bottom+50; self.vy=max(0.5,self.vy)
                elif mo==ob:
                    self.y=p.bottom+50; self.vy=max(0.5,self.vy)
                elif mo==ol:
                    self.sx-=speed*ts

        if self.on_ground: self.air_jumps=0
        if self.on_ground and self.buffer>0: self.buffer=0; self.jump()
        self.buffer=max(0,self.buffer-1)
        self.honk_t=max(0,self.honk_t-1)
        if self.honk_t==0: self.honking=False
        self.cooldown=max(0,self.cooldown-1)
        self.squash+=(1.0-self.squash)*0.18*(ts if ts>0 else 1)
        self.squash_x+=(1.0-self.squash_x)*0.18*(ts if ts>0 else 1)
        if self.y>H+100: self.dead=True; S_DEATH.play()

    def die(self):
        if not self.dead:
            if self.shield: self.shield=False; S_SHIELD.play(); return
            self.dead=True; S_DEATH.play()

    def hit_rect(self): return pygame.Rect(self.sx-18,self.y-50,36,50)

    def draw(self, surf, ox, oy, is_bw=False):
        gx=int(self.sx+ox); gy=int(self.y+oy)
        do_flash = self.inv_frames > 0 and (self.inv_frames // 6) % 2 == 1
        if self.ghost:
            tmp=pygame.Surface((180,130),pygame.SRCALPHA)
            draw_goose(tmp,90,100,self.step_t,self.honking,self.dead,
                       not self.on_ground,self.jump_held and self.vy>0,is_bw=is_bw,shield=self.shield)
            tmp.set_alpha(155)
            surf.blit(tmp,(gx-90,gy-100))
            sv=pygame.Surface((180,130),pygame.SRCALPHA); sv.fill((100,0,255,30)); surf.blit(sv,(gx-90,gy-100))
        elif abs(self.squash-1.0)>0.01 or abs(self.squash_x-1.0)>0.01:
            tmp=pygame.Surface((180,130),pygame.SRCALPHA)
            draw_goose(tmp,90,100,self.step_t,self.honking,self.dead,
                       not self.on_ground,self.jump_held and self.vy>0,is_bw=is_bw,shield=self.shield)
            if do_flash: tmp.fill((255,255,255,100), special_flags=pygame.BLEND_RGBA_ADD)
            sw=int(180*self.squash_x); sh=int(130*self.squash)
            if sw>0 and sh>0:
                scaled=pygame.transform.scale(tmp,(sw,sh))
                surf.blit(scaled,(gx-sw//2,gy-sh+30))
        else:
            draw_goose(surf,gx,gy,self.step_t,self.honking,self.dead,
                       not self.on_ground,self.jump_held and self.vy>0,is_bw=is_bw,shield=self.shield)
        if self.fire_mode and self.fire_mode_t>0:
            t=pygame.time.get_ticks()
            pa=int(40+30*math.sin(t*0.01))
            aura=pygame.Surface((130,110),pygame.SRCALPHA)
            pygame.draw.ellipse(aura,(255,120,0,pa),(0,0,130,110))
            pygame.draw.ellipse(aura,(255,220,0,pa+20),(10,10,110,90),3)
            surf.blit(aura,(gx-65,gy-90))
        if self.shock_ring and self.shock_ring_r>0:
            t=pygame.time.get_ticks()
            pa=int(160+95*abs(math.sin(t*0.008)))
            r=int(self.shock_ring_r)
            ring_surf=pygame.Surface((r*2+20,r*2+20),pygame.SRCALPHA)
            pygame.draw.circle(ring_surf,(255,240,100,pa//3),(r+10,r+10),r+8,12)
            pygame.draw.circle(ring_surf,(255,240,100,pa),(r+10,r+10),r,5)
            pygame.draw.circle(ring_surf,(255,200,0,pa//2),(r+10,r+10),max(0,r-14),2)
            surf.blit(ring_surf,(gx-r-10,gy-r-10))
        if self.double_jump and self.double_jump_t>0:
            t=pygame.time.get_ticks()
            pa=int(50+40*math.sin(t*0.012))
            aura=pygame.Surface((140,120),pygame.SRCALPHA)
            pygame.draw.ellipse(aura,(0,200,180,pa),(0,0,140,120))
            pygame.draw.ellipse(aura,(0,255,220,min(255,pa*2)),(8,8,124,104),3)
            surf.blit(aura,(gx-70,gy-100))
            if self.air_jumps==0 and not self.on_ground:
                ind=F_SM.render("2x",True,TEAL)
                surf.blit(ind,(gx-ind.get_width()//2, gy-110))

# ── Enemy ────────────────────────────────────────────────────────────────────
class Enemy:
    def __init__(self,x,y,kind):
        self.x=x;self.y=y;self.vy=0.0;self.kind=kind;self.alive=True
        self.pvx=0;self.timer=60;self.t=random.random()*10
        self.wobble=0.0;self.dashing=False;self.dash_target_y=y
        self.shoot_windup=0
    def update(self,speed,plats,projs,player,ts=1.0):
        self.x-=(speed+self.pvx)*ts; self.t+=0.1*ts
        if self.kind=="bat":
            if not self.dashing:
                self.y+=math.sin(self.t)*5*ts
                if self.x-player.sx<650: self.dashing=True; self.dash_target_y=player.y-10
            else: self.x-=8*ts; self.y+=(self.dash_target_y-self.y)*0.07*ts
        elif self.kind=="reaper":
            self.y+=(player.y-40-self.y)*0.02*ts; self.y+=math.sin(self.t)*3*ts
        elif self.kind=="jelly": self.wobble=math.sin(self.t)*10
        else:
            self.vy+=0.8*ts; self.y+=self.vy*ts; on_land=False
            for p in plats:
                if pygame.Rect(self.x-20,self.y-5,40,10).colliderect(p) and self.vy>=0:
                    self.y=p.top; self.vy=0; on_land=True; break
            if not on_land and self.y>H+100: self.alive=False
        self.pvx*=0.9
        if self.kind=="shooter":
            self.timer-=1*ts
            if self.timer<=0 and self.shoot_windup==0:
                self.shoot_windup=40; self.timer=110
            if self.shoot_windup>0:
                self.shoot_windup=max(0,self.shoot_windup-ts)
                if self.shoot_windup==0: projs.append(Projectile(self.x,self.y-40,-13))
    def draw(self,surf,ox,oy,is_bw=False):
        cb=BLACK if not is_bw else (20,20,20)
        cr=RED if not is_bw else GRAY
        cp=PURPLE if not is_bw else (60,60,60)
        cc=CREAM if not is_bw else (180,180,180)
        t = pygame.time.get_ticks()
        if self.kind=="bat":
            o=math.sin(t/60)*15
            pygame.draw.ellipse(surf,cb,(self.x-22+ox,self.y-12+oy,44,24))
            pygame.draw.line(surf,cp,(self.x-20+ox,self.y+oy),(self.x-45+ox,self.y-15+o+oy),5)
            pygame.draw.line(surf,cp,(self.x+20+ox,self.y+oy),(self.x+45+ox,self.y-15+o+oy),5)
            if self.dashing: pygame.draw.circle(surf,cr,(self.x-10+ox,self.y-4+oy),4); pygame.draw.circle(surf,cr,(self.x+10+ox,self.y-4+oy),4)
        elif self.kind=="normal":
            # Draw as cute flame character with cigar and eyes on top
            draw_flame_enemy(surf, int(self.x+ox), int(self.y-10+oy), t, size=1.8)
        elif self.kind=="spiky":
            cd=DKRED if not is_bw else (40,40,40)
            pygame.draw.circle(surf,cd,(self.x+ox,self.y-24+oy),26)
            for i in range(8):
                ang=i*(math.pi/4)+t*0.01
                px,py=math.cos(ang)*40,math.sin(ang)*40
                pygame.draw.line(surf,AMBER if not is_bw else GRAY,(self.x+ox,self.y-24+oy),(self.x+ox+px,self.y-24+oy+py),4)
            pygame.draw.circle(surf,BLACK,(self.x+ox,self.y-24+oy),14)
        elif self.kind=="shooter":
            pygame.draw.circle(surf,WHITE,(self.x+ox,self.y-40+oy),30)
            pygame.draw.circle(surf,cr,(self.x+ox,self.y-40+oy),15)
            pygame.draw.circle(surf,BLACK,(self.x+ox,self.y-40+oy),6)
            if self.shoot_windup>0:
                frac=1.0-(self.shoot_windup/40.0)
                ring_r=int(34+frac*22); alpha=int(80+175*frac)
                ws=pygame.Surface((ring_r*2+10,ring_r*2+10),pygame.SRCALPHA)
                pulse_col=(255,80,80,min(255,alpha))
                pygame.draw.circle(ws,pulse_col,(ring_r+5,ring_r+5),ring_r,max(2,int(4*frac)+2))
                surf.blit(ws,(self.x+ox-ring_r-5,self.y-40+oy-ring_r-5))
        elif self.kind=="jelly":
            pygame.draw.rect(surf,cp,(self.x-40+ox,self.y-160+oy,int(80+self.wobble),160),border_radius=20)
            pygame.draw.circle(surf,WHITE,(int(self.x-15+ox),int(self.y-80+oy)),8)
            pygame.draw.circle(surf,WHITE,(int(self.x+15+ox),int(self.y-80+oy)),8)
            pygame.draw.circle(surf,BLACK,(int(self.x-15+ox),int(self.y-80+oy)),3)
            pygame.draw.circle(surf,BLACK,(int(self.x+15+ox),int(self.y-80+oy)),3)
        elif self.kind=="reaper":
            cr2=(220,220,200) if not is_bw else (150,150,150)
            pygame.draw.rect(surf,cr2,(self.x-50+ox,self.y-60+oy,100,90),border_radius=25)
            pygame.draw.circle(surf,cr,(self.x-25+ox,self.y-20+oy),12); pygame.draw.circle(surf,cr,(self.x+25+ox,self.y-20+oy),12)
            pygame.draw.circle(surf,BLACK,(self.x-25+ox,self.y-20+oy),5); pygame.draw.circle(surf,BLACK,(self.x+25+ox,self.y-20+oy),5)
    def hit_rect(self):
        if self.kind=="jelly":   return pygame.Rect(self.x-40,self.y-160,80,160)
        if self.kind=="reaper":  return pygame.Rect(self.x-50,self.y-60,100,90)
        if self.kind=="shooter": return pygame.Rect(self.x-30,self.y-70,60,60)
        if self.kind=="normal":  return pygame.Rect(self.x-20,self.y-60,40,60)  # flame shape
        return pygame.Rect(self.x-24,self.y-48,48,48)

class Projectile:
    def __init__(self,x,y,vx): self.x=x;self.y=y;self.vx=vx;self.alive=True;self.ref=False
    def update(self,speed,ts=1.0):
        if self.ref: self.x+=24*ts
        else: self.x+=(self.vx-speed)*ts
    def draw(self,surf,ox,oy):
        c=WHITE if self.ref else PURPLE
        pygame.draw.circle(surf,c,(int(self.x+ox),int(self.y+oy)),15)
        pygame.draw.circle(surf,ORANGE,(int(self.x+ox),int(self.y+oy)),9)
    def hit_rect(self): return pygame.Rect(self.x-15,self.y-15,30,30)

class FireWall:
    def __init__(self): self.sx=-W*0.5
    def update(self,speed,ts=1.0): self.sx=-W*0.35
    def draw(self,surf):
        t=pygame.time.get_ticks(); fx=self.sx+W*0.3
        pygame.draw.rect(surf,RED,(0,0,fx,H))
        for i in range(0,H,60):
            o=math.sin(t/100+i)*40
            pygame.draw.polygon(surf,ORANGE,[(fx,i),(fx+60+o,i+30),(fx,i+60)])

# ── World ─────────────────────────────────────────────────────────────────────
class World:
    def __init__(self):
        self.cam_x=0.0;self.plats=[];self.next_x=W;self.last_y=GROUND_Y;self.state="open";self.timer=6
        self.plats.append(pygame.Rect(0,GROUND_Y,W*3,600))
        self.flat_zone_generated = False
        self.flat_zone_world_x = None

    def request_flat_zone(self, at_world_x):
        """Called when a shop is approaching — generate flat ground plateau ahead."""
        if self.flat_zone_generated:
            return
        flat_x = max(self.next_x, at_world_x + int(W * 0.8))
        flat_w = int(W * 1.6)
        flat_y = GROUND_Y
        self.plats.append(pygame.Rect(flat_x, flat_y, flat_w, 600))
        self.next_x = flat_x + flat_w
        self.last_y = flat_y
        self.flat_zone_generated = True
        self.flat_zone_world_x = flat_x

    def update(self,speed,ts=1.0):
        self.cam_x+=speed*ts
        while self.next_x<self.cam_x+W+1200:
            gap=random.randint(50,180);width=random.randint(450,1000)
            py=max(H*0.4,min(GROUND_Y,self.last_y+random.randint(-150,120)))
            self.plats.append(pygame.Rect(self.next_x+gap,py,width,600))
            if width>300 and random.random()<0.6:
                aw=random.randint(200,width-20);ax=self.next_x+gap+random.randint(0,width-aw)
                self.plats.append(pygame.Rect(ax,py-250,aw,40))
            if self.state=="cave": self.plats.append(pygame.Rect(self.next_x+gap,py-450-600,width,600))
            self.last_y=py;self.next_x+=gap+width;self.timer-=1
            if self.timer<=0: self.state="cave" if self.state=="open" else "open";self.timer=random.randint(5,12)
        self.plats=[p for p in self.plats if p.right>self.cam_x]
        if self.flat_zone_generated and self.flat_zone_world_x and \
           self.cam_x > self.flat_zone_world_x + W * 2:
            self.flat_zone_generated = False
            self.flat_zone_world_x = None

    def visible(self): return [pygame.Rect(p.x-self.cam_x,p.y,p.w,p.h) for p in self.plats]

# ── Shop Screen ───────────────────────────────────────────────────────────────
# Prices lowered ~5x from original since soul rewards are ~5x lower now
SHOP_ITEMS = [
    {
        "id": "void_sip",
        "name": "VOID SIP",
        "desc": "+0.5 hearts",
        "detail": "A draught from the void. Restores half a heart.",
        "cost": 4,
        "effect": "half_heart",
        "icon": "chalice",
    },
    {
        "id": "soul_feast",
        "name": "SOUL FEAST",
        "desc": "+1 heart  |  move faster",
        "detail": "Devour a wandering soul. Full heart + speed.",
        "cost": 9,
        "effect": "full_heart_fast",
        "icon": "soul",
    },
    {
        "id": "eye_ward",
        "name": "EYE WARD",
        "desc": "+1 shield",
        "detail": "An all-seeing ward absorbs one hit.",
        "cost": 7,
        "effect": "shield",
        "icon": "eye",
    },
]

SKULL_GREET = [
    "hey goosey, wanna have a good time ?",
    "well well well... look who honked by.",
    "burning bright, little birdy ?",
]
SKULL_BUY = [
    "enjoy the ride, goosey.",
    "smart bird. now go honk.",
    "heh. worth every soul.",
]
# Leave comments: short, snappy, readable
SKULL_LEAVE = [
    "!",
    "WOW !",
    "CHILL !",
    "OH !",
    "HEY !",
]

def _draw_shop_item_icon(surf, icon, cx, cy, size=40):
    t2 = pygame.time.get_ticks()
    if icon == "chalice":
        # Scary chalice — dark with dripping blood
        pygame.draw.polygon(surf, (80,10,10), [
            (cx-size//4, cy-size//3),
            (cx+size//4, cy-size//3),
            (cx+size//3, cy+size//4),
            (cx-size//3, cy+size//4),
        ])
        pygame.draw.rect(surf, (80,10,10), (cx-size//8, cy+size//4, size//4, size//4))
        pygame.draw.rect(surf, (80,10,10), (cx-size//3, cy+size//2-4, size*2//3, 6))
        # Dark blood liquid
        pygame.draw.polygon(surf, (160,0,0), [
            (cx-size//5, cy-size//3+6),
            (cx+size//5, cy-size//3+6),
            (cx+size//3-4, cy+size//4-4),
            (cx-size//3+4, cy+size//4-4),
        ])
        # Drip
        drip_y = cy + size//4 + int(4*math.sin(t2*0.003))
        pygame.draw.circle(surf, (200,0,0), (cx, drip_y), 3)
        pygame.draw.line(surf, (200,0,0), (cx, cy+size//2-4), (cx, drip_y), 2)
        # Skull etched on cup
        pygame.draw.circle(surf, (40,5,5), (cx, cy-size//8), 5)
        pygame.draw.circle(surf, (160,0,0), (cx-2, cy-size//8), 1)
        pygame.draw.circle(surf, (160,0,0), (cx+2, cy-size//8), 1)
    elif icon == "soul":
        # Creepy trapped soul — anguished face
        bob = int(math.sin(t2*0.003)*4)
        pygame.draw.ellipse(surf, (20,40,120), (cx-size//3, cy-size//3+bob, size*2//3, size*2//3))
        # Anguished eyes (X eyes)
        for ex, ey_off in [(-size//8, -size//10), (size//8, -size//10)]:
            ex_c = cx + ex; ey_c = cy + ey_off + bob
            pygame.draw.line(surf, (180,220,255), (ex_c-3, ey_c-3), (ex_c+3, ey_c+3), 2)
            pygame.draw.line(surf, (180,220,255), (ex_c+3, ey_c-3), (ex_c-3, ey_c+3), 2)
        # Screaming mouth
        pygame.draw.ellipse(surf, (5,5,30), (cx-size//8, cy+bob, size//4, size//5))
        # Wispy chains
        for wi in range(3):
            wx = cx - size//4 + wi*(size//4)
            pygame.draw.line(surf, (40,80,200),
                             (wx, cy+size//4+bob),
                             (wx + int(math.sin(t2*0.004+wi)*4), cy+size//2+bob), 2)
    elif icon == "eye":
        # Horrifying all-seeing eye — bloodshot
        pygame.draw.ellipse(surf, (230,200,180), (cx-size//2+4, cy-size//4, size-8, size//2))
        # Red veins
        for vi in range(5):
            vang = math.pi*0.3 + vi*(math.pi*0.5/4)
            vx1 = cx + int(math.cos(vang)*4); vy1 = cy + int(math.sin(vang)*2)
            vx2 = cx + int(math.cos(vang)*(size//2-6)); vy2 = cy + int(math.sin(vang)*(size//4-3))
            pygame.draw.line(surf, (200,30,30), (vx1,vy1), (vx2,vy2), 1)
        pygame.draw.ellipse(surf, (10,80,20), (cx-size//4, cy-size//5, size//2, size//2-2))
        pygame.draw.circle(surf, (5,5,5), (cx, cy), size//8)
        pygame.draw.circle(surf, (255,255,200), (cx+3, cy-3), 3)
        # Lashes like spider legs
        for li in range(6):
            ang = math.pi*0.1 + li*(math.pi*0.8/5)
            lx = cx + int(math.cos(ang)*(size//2-2)); ly = cy - int(math.sin(ang)*(size//5))
            pygame.draw.line(surf, (10,10,10), (lx, ly), (lx+int(math.cos(ang)*8), ly-7), 2)

def _draw_comic_bubble(surf, x, y, w, h, text_lines, font, text_col=(30,20,10)):
    pygame.draw.rect(surf, (255,252,235), (x, y, w, h), border_radius=10)
    pygame.draw.rect(surf, (30,20,10), (x, y, w, h), 3, border_radius=10)
    spike_pts = [
        (x + w//6, y + h),
        (x + w//6 - 18, y + h + 24),
        (x + w//6 + 18, y + h),
    ]
    pygame.draw.polygon(surf, (255,252,235), spike_pts)
    pygame.draw.lines(surf, (30,20,10), False, [spike_pts[0], spike_pts[1], spike_pts[2]], 3)
    for jx in range(x+8, x+w-8, 14):
        jy = y
        pygame.draw.polygon(surf, (255,252,235), [(jx,jy),(jx+5,jy-4),(jx+10,jy)])
    for li, line in enumerate(text_lines):
        lt = font.render(line, True, text_col)
        surf.blit(lt, (x + 10, y + 10 + li * (font.size("A")[1] + 3)))

class ShopScreen:
    def __init__(self, soul_count):
        self.souls = soul_count
        self.state = "greet"
        self.result = None
        self.ticker = None
        self.hovered = -1
        self.message = random.choice(SKULL_GREET)
        self.ticker = GibberishTicker(
            self.message.upper(), F_MED, (30,20,10),
            0, 0, _skull_blips, speed=2
        )
        self.fade_in = 60
        self.skull_img = _skull_img_raw
        self.bought = set()
        self._pending_leave = False
        self._pending_result = None
        # Read timer for leave message (so player can read the comment)
        self._leave_read_timer = 0

    def handle_event(self, ev):
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            mx, my = pygame.mouse.get_pos()
            if self.ticker and not self.ticker.done:
                self.ticker.skip()
                return

            # If waiting to leave, any click confirms after read time
            if self._pending_leave:
                if self._leave_read_timer <= 0:
                    self.state = "done"
                return

            for idx, item in enumerate(SHOP_ITEMS):
                if item["id"] in self.bought:
                    continue
                btn = self._item_rect(idx)
                if btn.collidepoint(mx, my):
                    if self.souls >= item["cost"]:
                        self.souls -= item["cost"]
                        self.bought.add(item["id"])
                        self._show_msg(random.choice(SKULL_BUY))
                        self.result = item["id"]
                    return

            honk_r = self._honk_rect()
            if honk_r.collidepoint(mx, my):
                leave_msg = random.choice(SKULL_LEAVE)
                self._show_msg(leave_msg)
                self._pending_leave = True
                self._leave_read_timer = 120  # ~2 seconds to read
                return

    def _show_msg(self, msg):
        self.message = msg
        self.ticker = GibberishTicker(
            msg.upper(), F_MED, (30,20,10),
            0, 0, _skull_blips, speed=2
        )

    def _item_rect(self, idx):
        sq = int(min(W*0.13, H*0.22))
        margin = int(W * 0.02)
        panel_w = W // 2
        start_y = H//2 - (len(SHOP_ITEMS) * (sq + margin)) // 2
        ix = panel_w//2 - sq//2
        iy = start_y + idx * (sq + margin)
        return pygame.Rect(ix, iy, sq, sq)

    def _honk_rect(self):
        panel_w = W // 2
        bw = int(W * 0.14); bh = int(H * 0.07)
        return pygame.Rect(panel_w//2 - bw//2, int(H * 0.82), bw, bh)

    def update(self):
        if self.fade_in > 0: self.fade_in -= 2
        if self.ticker: self.ticker.update()
        if self._pending_leave and self._leave_read_timer > 0:
            self._leave_read_timer -= 1
        if self.result is not None and self.ticker and self.ticker.done:
            self._pending_result = self.result
            self.result = None
        # Auto-close after leave read time elapsed and ticker done
        if self._pending_leave and self._leave_read_timer <= 0 and self.ticker and self.ticker.done:
            pass  # wait for click

    def is_done(self):
        return self.state == "done"

    def consume_pending_result(self):
        r = getattr(self, '_pending_result', None)
        if r: self._pending_result = None
        return r

    def draw(self, surf):
        t = pygame.time.get_ticks()
        overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, min(220, 255 - self.fade_in * 3)))
        surf.blit(overlay, (0, 0))

        panel_w = W // 2
        left = pygame.Surface((panel_w, H), pygame.SRCALPHA)
        left.fill((5, 0, 8, 245))
        surf.blit(left, (0, 0))

        if self.skull_img:
            # Apply mild scratching (slight darkening + noise) — less than before
            scaled = pygame.transform.smoothscale(self.skull_img, (W - panel_w, H))
            # Mild noise overlay
            noise = pygame.Surface((W - panel_w, H), pygame.SRCALPHA)
            for ni in range(0, H, 6):
                alpha = random.randint(0, 18)
                pygame.draw.line(noise, (0,0,0,alpha), (0,ni), (W-panel_w,ni), 1)
            surf.blit(scaled, (panel_w, 0))
            surf.blit(noise, (panel_w, 0))
        else:
            ph = F_BIG.render("[MERCHANT]", True, PURPLE)
            surf.blit(ph, (panel_w + (W-panel_w)//2 - ph.get_width()//2, H//2))

        pygame.draw.line(surf, (120,0,200), (panel_w, 0), (panel_w, H), 3)

        tb_w = int(panel_w * 0.8); tb_h = int(H * 0.14)
        tb_x = panel_w // 2 - tb_w // 2; tb_y = int(H * 0.06)
        words = self.message.upper().split()
        lines_out = []; line = ""
        for wrd in words:
            test = line + (" " if line else "") + wrd
            if F_SM.size(test)[0] > tb_w - 20:
                lines_out.append(line); line = wrd
            else: line = test
        if line: lines_out.append(line)
        vis = self.message.upper()[:int(self.ticker.pos)] if self.ticker else self.message.upper()
        vis_words = vis.split()
        vis_lines = []; vl = ""
        for vw in vis_words:
            test = vl + (" " if vl else "") + vw
            if F_SM.size(test)[0] > tb_w - 20:
                vis_lines.append(vl); vl = vw
            else: vl = test
        if vl: vis_lines.append(vl)
        _draw_comic_bubble(surf, tb_x, tb_y, tb_w, tb_h, vis_lines, F_SM)

        soul_y = tb_y + tb_h + 32
        draw_soul_icon(surf, panel_w//2 - 60, soul_y + 10, 14)
        st = F_MED.render(f"{self.souls}", True, SOUL_BLUE)
        surf.blit(st, (panel_w//2 - 40, soul_y))
        sl = F_XSM.render("SOULS", True, (100,130,200))
        surf.blit(sl, (panel_w//2 - 40 + st.get_width() + 5, soul_y + 6))

        mx_pos, my_pos = pygame.mouse.get_pos()
        for idx, item in enumerate(SHOP_ITEMS):
            r = self._item_rect(idx)
            already_bought = item["id"] in self.bought
            can_afford = self.souls >= item["cost"] and not already_bought
            hover = r.collidepoint(mx_pos, my_pos)
            if already_bought:
                bg = (20, 15, 20); border = (60,40,60)
            elif hover and can_afford:
                bg = (50, 20, 80); border = (200, 80, 255)
            elif can_afford:
                bg = (25, 10, 40); border = (140, 50, 200)
            else:
                bg = (18, 12, 18); border = (60, 40, 60)
            pygame.draw.rect(surf, bg, r, border_radius=8)
            pygame.draw.rect(surf, border, r, 2, border_radius=8)
            if already_bought:
                xt = F_MED.render("✓", True, (80,60,80))
                surf.blit(xt, (r.centerx - xt.get_width()//2, r.centery - xt.get_height()//2))
            else:
                _draw_shop_item_icon(surf, item["icon"], r.centerx, r.centery - 8, size=r.w//2)
                price_col = GOLD if can_afford else (80,65,30)
                pt = F_XSM.render(f"{item['cost']}☠", True, price_col)
                surf.blit(pt, (r.centerx - pt.get_width()//2, r.bottom - 18))
            if hover and not already_bought:
                tip_w = int(panel_w * 0.55); tip_h = int(H * 0.12)
                tip_x = r.right + 10; tip_y = r.centery - tip_h//2
                tip_x = min(tip_x, panel_w - tip_w - 4)
                pygame.draw.rect(surf, (15,8,25), (tip_x, tip_y, tip_w, tip_h), border_radius=8)
                pygame.draw.rect(surf, border, (tip_x, tip_y, tip_w, tip_h), 2, border_radius=8)
                nt = F_SM.render(item["name"], True, WHITE)
                surf.blit(nt, (tip_x + 8, tip_y + 8))
                dt = F_XSM.render(item["detail"], True, (200,190,160))
                surf.blit(dt, (tip_x + 8, tip_y + 30))
                eff_t = F_XSM.render(item["desc"], True, (100,255,180))
                surf.blit(eff_t, (tip_x + 8, tip_y + 48))

        honk_r = self._honk_rect()
        honk_hover = honk_r.collidepoint(mx_pos, my_pos)
        pygame.draw.rect(surf, (80,20,20) if not honk_hover else (130,30,30), honk_r, border_radius=10)
        pygame.draw.rect(surf, RED, honk_r, 2, border_radius=10)
        ht = F_MED.render("HONK", True, WHITE)
        surf.blit(ht, (honk_r.centerx - ht.get_width()//2, honk_r.centery - ht.get_height()//2))
        leave_t = F_XSM.render("(honk to leave)", True, (180,100,100))
        surf.blit(leave_t, (honk_r.centerx - leave_t.get_width()//2, honk_r.bottom + 5))

        # If pending leave and timer not expired, show "click to leave" hint
        if self._pending_leave and self._leave_read_timer <= 0 and self.ticker and self.ticker.done:
            hint = F_SM.render("[ CLICK TO LEAVE ]", True, RED)
            alpha = int(128 + 127*math.sin(t*0.008))
            hint.set_alpha(alpha)
            surf.blit(hint, (panel_w//2 - hint.get_width()//2, int(H*0.92)))

# ── Death Screen (Balatro style) ──────────────────────────────────────────────
DEATH_QUIPS = [
    "honk harder next time, little goose.",
    "the fire always wins. always.",
    "you almost made it! ...almost.",
    "squashed. sizzled. extinguished.",
    "maybe try not dying next time ?",
    "the skull is disappointed in you.",
]

class DeathScreen:
    def __init__(self, score, best):
        self.score = score
        self.best = best
        self._quip = random.choice(DEATH_QUIPS)
        self.ticker = GibberishTicker(
            self._quip.upper(),
            F_MED, (255, 180, 100),
            0, 0, _death_blips, speed=2
        )
        self.fade = 0
        self.done = False
        self.flame_t = 0

    def update(self):
        self.flame_t += 1
        if self.fade < 255: self.fade = min(255, self.fade + 5)
        self.ticker.update()

    def handle_event(self, ev):
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            if not self.ticker.done:
                self.ticker.skip()
            else:
                self.done = True

    def draw(self, surf):
        t = pygame.time.get_ticks()
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((5, 0, 10, min(220, self.fade)))
        surf.blit(ov, (0, 0))

        # Big fire mascot (same flame shape as cursor, scaled up) in center
        cx = W // 2
        cy = H // 4
        flame_base = cy + 40
        draw_flame_shape(surf, cx, flame_base, size=3.5, t=t)

        # Text box below flame
        tb_w = W // 2
        tb_x = W//2 - tb_w//2
        tb_y = flame_base + 20
        pygame.draw.rect(surf, (20,10,30), (tb_x, tb_y, tb_w, 80), border_radius=14)
        pygame.draw.rect(surf, (180,80,255), (tb_x, tb_y, tb_w, 80), 2, border_radius=14)
        lbl = F_XSM.render("THE ETERNAL FLAME SPEAKS:", True, (180,80,255))
        surf.blit(lbl, (tb_x + 12, tb_y + 8))
        self.ticker.x = tb_x + 12
        self.ticker.y = tb_y + 28
        self.ticker.draw(surf)

        sc_y = tb_y + 110
        sc_t = F_BIG.render(f"{int(self.score)}m", True, ORANGE)
        surf.blit(sc_t, (W//2 - sc_t.get_width()//2, sc_y))
        run_lbl = F_SM.render("RUN DISTANCE", True, (150,150,150))
        surf.blit(run_lbl, (W//2 - run_lbl.get_width()//2, sc_y - 22))

        if self.best:
            bt = F_MED.render(f"BEST: {int(self.best)}m", True, GOLD)
            surf.blit(bt, (W//2 - bt.get_width()//2, sc_y + 50))

        if self.ticker.done:
            ct = F_SM.render("[ CLICK TO CONTINUE ]", True, (130,100,200))
            alpha = int(128 + 127*math.sin(t*0.006))
            ct.set_alpha(alpha)
            surf.blit(ct, (W//2 - ct.get_width()//2, sc_y + 95))

# ── Game ──────────────────────────────────────────────────────────────────────
class Game:
    def __init__(self):
        self.best=0;self.state="menu"
        try:
            self.title_img=pygame.image.load("honk_title.jpg").convert()
            self.title_img=pygame.transform.smoothscale(self.title_img,(W,H))
        except: self.title_img=None
        self._reset()

    def _reset(self):
        self.player=Player();self.world=World();self.fire=FireWall()
        self.enemies=[];self.projs=[];self.shocks=[];self.fireballs=[];self.spike_projs=[]
        self.embers=[]
        self.score=0.0;self.speed=8.0;self.spawn_t=60;self.shake=0;self.combo=0
        self.kill_count=0;self.ability_kind=None;self.ability_ready=False
        self.time_stop_phase=0;self.phase_t=0
        self.ability_flash_t=0;self.ability_flash_kind=None
        self.death_lock=0
        self.souls = 0
        self.next_shop_score = SHOP_INTERVAL
        self.shop_screen = None
        self.death_screen = None
        self.flat_zone_cam_x = None
        # Flat/enemy-free zone tracking
        self._pre_shop_zone = False  # True when in last 300m before shop (no spawning)

    def spawn_particle(self, wx, wy, vx, vy, color, life, size=4, grav=0.0):
        self.embers.append(Particle(wx, wy, vx, vy, color, life, size, grav))

    def _add_combo_score(self):
        """Increment combo, award combo score, charge ability meter, and give bonus souls."""
        self.combo += 1
        self.score += self.combo * 100  # original: combo 1=100, 2=200 etc
        # Each combo kill charges the ability meter by 1
        self.kill_count = min(3, self.kill_count + 1)
        S_CHARGE.play()
        if self.kill_count >= 3:
            self.ability_ready = True
        # Combo gives bonus souls (scales with combo)
        bonus_souls = self.combo  # combo 1=+1, 2=+2, etc
        self.souls += bonus_souls

    def _register_kill(self, kind):
        """Register a kill: charge ability meter (non-combo path) and award base souls."""
        ability_active = (self.player.fire_mode or self.player.ghost or
                          self.player.double_jump or self.player.shock_ring or
                          self.time_stop_phase!=0)
        if not ability_active:
            self.kill_count=min(3, self.kill_count+1)
            self.ability_kind=kind
            self.ability_flash_t=90; self.ability_flash_kind=kind
            S_CHARGE.play()
            if self.kill_count>=3: self.ability_ready=True
        # Award base souls (enemies give less now)
        reward = SOUL_REWARDS.get(kind, 1)
        self.souls += reward

    def _use_ability(self):
        if not self.ability_ready or self.ability_kind is None: return
        if self.ability_kind=="normal" and self.time_stop_phase!=0: return
        self.player.activate_ability(self.ability_kind,self)
        self.ability_ready=False; self.kill_count=0

    def handle_events(self):
        if self.death_lock>0: self.death_lock=max(0,self.death_lock-1)
        for ev in pygame.event.get():
            if ev.type==pygame.QUIT: pygame.quit();sys.exit()
            if ev.type==pygame.KEYDOWN:
                if ev.key==pygame.K_ESCAPE: pygame.quit();sys.exit()
                if ev.key==pygame.K_f: pygame.display.toggle_fullscreen()

            if self.state == "gameover" and self.death_screen:
                self.death_screen.handle_event(ev)
                if self.death_screen.done:
                    self.state = "playing"; self._reset()
                continue

            if self.state == "shop" and self.shop_screen:
                self.shop_screen.handle_event(ev)
                continue

            if ev.type==pygame.MOUSEBUTTONDOWN:
                mx,my=pygame.mouse.get_pos()
                if self.state=="playing":
                    if ev.button==3:
                        self.player.jump_held=True
                        if self.player.jump():
                            for _ in range(8):
                                self.spawn_particle(
                                    self.player.sx+random.uniform(-18,18), self.player.y,
                                    random.uniform(-2.5,2.5), random.uniform(-2,0.5),
                                    (200,110,50), 20, random.randint(3,5), grav=0.05)
                    if ev.button==1 and self.player.honk(self):
                        hz=pygame.Rect(self.player.sx,self.player.y-150,500,220)
                        for e in self.enemies:
                            if hz.colliderect(e.hit_rect()):
                                e.pvx = -90.0 if e.kind=="spiky" else -85.0
                        for p in self.projs:
                            if hz.colliderect(p.hit_rect()): p.ref=True
                    if ev.button==2: self._use_ability()
                elif self.state=="menu":
                    if W//2-140<mx<W//2+140:
                        if H*0.75<my<H*0.82: self.state="playing";self._reset()
                        if H*0.85<my<H*0.92: pygame.quit();sys.exit()
            if ev.type==pygame.MOUSEBUTTONUP and ev.button==3:
                self.player.jump_held=False
                if self.player.vy<MIN_JUMP_VY: self.player.vy=MIN_JUMP_VY

    def _apply_shop_result(self, result):
        if result == "void_sip":
            self.player.heal(0.5); S_BUY.play()
        elif result == "soul_feast":
            self.player.heal(1.0); self.player.speed_boost = 1.35; S_BUY.play()
        elif result == "eye_ward":
            self.player.shield = True; S_BUY.play()

    def update(self):
        if self.state == "shop":
            if self.shop_screen:
                self.shop_screen.update()
                pending = self.shop_screen.consume_pending_result()
                if pending: self._apply_shop_result(pending)
                if self.shop_screen.is_done():
                    play_honk()
                    self.shop_screen = None
                    self.state = "playing"
                    self.next_shop_score = self.score + SHOP_INTERVAL
                    self.flat_zone_cam_x = None
                    self._pre_shop_zone = False
            return

        if self.state != "playing": return

        if self.player.dead:
            self.best=max(self.best,int(self.score))
            self.state="gameover"
            self.death_screen = DeathScreen(self.score, self.best)
            return

        ts=1.0
        if self.time_stop_phase==1:
            ts=0.0; self.phase_t-=1
            if self.phase_t<=0: self.time_stop_phase=2; self.phase_t=15
        elif self.time_stop_phase==2:
            ts=0.0; self.phase_t-=1
            if self.phase_t<=0: self.time_stop_phase=3; self.phase_t=60
        elif self.time_stop_phase==3:
            ts=0.02; self.phase_t-=1
            if self.phase_t<=0: self.time_stop_phase=4; self.phase_t=420
        elif self.time_stop_phase==4:
            ts=0.5; self.phase_t-=1
            if self.phase_t<=0: self.time_stop_phase=0

        self.score+=self.speed*0.05*ts
        base_speed = 8.0+math.log1p(self.score/100)*1.5
        self.speed = base_speed * self.player.speed_boost
        self.shake*=0.85
        cur=self.speed+(3.0 if self.player.sx<TARGET_X else 0)
        vp=self.world.visible()

        # At 300m before shop: flat zone + no enemy spawning (chill space)
        dist_to_shop = self.next_shop_score - self.score
        if dist_to_shop <= 300 and not self._pre_shop_zone:
            self._pre_shop_zone = True
            self.enemies = []  # clear current enemies for chill approach

        # Request flat zone at 800m before shop
        if not self.world.flat_zone_generated and dist_to_shop <= 800:
            self.world.request_flat_zone(self.world.cam_x + W)
            self.flat_zone_cam_x = self.world.flat_zone_world_x

        # Trigger shop
        if self.score >= self.next_shop_score and self.state == "playing":
            self.flat_zone_cam_x = self.world.cam_x
            self.state = "shop"
            self.shop_screen = ShopScreen(self.souls)
            self.souls = 0  # souls spent are tracked in shop; reset for next run segment
            return

        self.player.update(vp,cur,ts=ts if self.time_stop_phase>0 else 1.0)
        self.world.update(cur,ts=ts); self.fire.update(cur,ts=ts)
        if self.player.sx<self.fire.sx+W*0.3: self.player.die()
        # Reset combo on landing
        if self.player.on_ground: self.combo=0

        # Spawn enemies — not in pre-shop chill zone
        if not self._pre_shop_zone:
            self.spawn_t-=1*ts
            if self.spawn_t<=0:
                self.spawn_t=max(25,85-int(self.score/30))
                kind=random.choice(["normal","normal","spiky","shooter","bat","jelly","reaper"])
                sx=W+150; vpf=[p for p in vp if p.right>W]
                sy=random.choice(vpf).top if vpf else GROUND_Y
                if kind in ["bat","reaper"]: sy=self.player.y+random.randint(-180,180)
                elif kind!="jelly": sy-=50
                self.enemies.append(Enemy(sx,sy,kind))

        for e in self.enemies:
            if e.alive and e.kind=="spiky":
                for e2 in self.enemies:
                    if e2!=e and e2.alive and e2.hit_rect().inflate(20,20).colliderect(e.hit_rect()) and e2.kind!="jelly":
                        if abs(e.pvx)>10 or abs(e2.pvx)>10:
                            e2.alive=False;e.alive=False
                            self._register_kill("spiky")
                            if not self.player.on_ground: self._add_combo_score()
                            else: self.score+=100
                            break

        pr=self.player.hit_rect()
        for e in self.enemies:
            e.update(cur,vp,self.projs,self.player,ts=ts);er=e.hit_rect()
            if e.alive and pr.colliderect(er):
                bw=75 if e.kind=="reaper" else 45
                if self.player.vy>=-5 and self.player.y<er.top+bw and e.kind!="spiky":
                    if e.kind=="jelly":
                        self._register_kill("jelly")
                        for _ in range(8): self.spawn_particle(self.player.sx,self.player.y,random.uniform(-3,3),random.uniform(-4,0),TEAL,20)
                    else:
                        e.alive=False;self._register_kill(e.kind)
                    self._add_combo_score()
                    self.player.vy=BOUNCE_VY;self.player.boost_used=False
                    S_BOUNCE.play();self.shake=15
                    for _ in range(12): self.spawn_particle(self.player.sx,self.player.y,random.uniform(-4,4),random.uniform(-4,4),WHITE,25)
                    for e2 in self.enemies:
                        if e2!=e and e2.alive and e2.hit_rect().colliderect(er) and e2.kind not in ("spiky","jelly"):
                            e2.alive=False
                            self._add_combo_score()
                            self._register_kill(e2.kind)
                elif self.player.ghost: pass
                elif e.kind=="jelly":
                    if self.player.sx<e.x: self.player.sx-=cur*ts
                else:
                    self.player.take_damage(self)

        for p in self.projs:
            p.update(cur,ts=ts)
            if p.alive:
                if p.hit_rect().colliderect(self.player.hit_rect()):
                    if not self.player.ghost: self.player.take_damage(self)
                if p.ref:
                    for e in self.enemies:
                        if e.alive and p.hit_rect().colliderect(e.hit_rect()):
                            e.alive=False;p.alive=False;S_BOUNCE.play();self.shake=10;self._register_kill(e.kind)
                            if not self.player.on_ground: self._add_combo_score()
                            else: self.score+=100

        for fb in self.fireballs:
            fb.update(self.enemies,ts=ts)
            if fb.alive:
                for e in self.enemies:
                    if e.alive and fb.hit_rect().colliderect(e.hit_rect()):
                        e.alive=False;fb.alive=False;self.shake=12;self._register_kill(e.kind)
                        if not self.player.on_ground: self._add_combo_score()
                        else: self.score+=100
                        for _ in range(10): self.spawn_particle(e.x,e.y,random.uniform(-5,5),random.uniform(-5,0),ORANGE,30,5)

        if self.player.shock_ring and self.player.shock_ring_r>0:
            r=self.player.shock_ring_r
            for e in self.enemies:
                if e.alive:
                    dx=e.x-self.player.sx; dy=e.y-self.player.y
                    dist=math.hypot(dx,dy)
                    if dist<=r+40:
                        e.alive=False;self.shake=8;self._register_kill(e.kind)
                        if not self.player.on_ground: self._add_combo_score()
                        else: self.score+=100
                        for _ in range(10): self.spawn_particle(e.x,e.y,random.uniform(-4,4),random.uniform(-5,0),AMBER,30,5)

        for p in self.embers: p.update(ts)
        self.embers=[p for p in self.embers if p.life>0]
        for s in self.shocks: s.update(ts=ts)

        self.enemies=[e for e in self.enemies if e.alive and e.x>-250]
        self.projs=[p for p in self.projs if p.alive and -250<p.x<W+250]
        self.fireballs=[fb for fb in self.fireballs if fb.alive]
        self.spike_projs=[sp for sp in self.spike_projs if sp.alive]
        self.shocks=[s for s in self.shocks if s.life>0]
        if self.ability_flash_t>0: self.ability_flash_t-=1

    def draw(self):
        ox=random.uniform(-self.shake,self.shake)
        oy=random.uniform(-self.shake,self.shake)
        is_freeze=(self.time_stop_phase==1)

        draw_bg(screen, self.world.cam_x, is_bw=is_freeze,
                flat_zone_cam_x=self.world.flat_zone_world_x)

        for p in self.embers: p.draw(screen,is_bw=is_freeze)

        for pl in self.world.visible():
            c=(50,20,10) if not is_freeze else (40,40,40)
            pygame.draw.rect(screen,c,(pl.x+ox,pl.y+oy,pl.w,pl.h))
            pygame.draw.rect(screen,AMBER if not is_freeze else GRAY,(pl.x+ox,pl.y+oy,pl.w,pl.h),3)

        for e in self.enemies: e.draw(screen,ox,oy,is_bw=is_freeze)
        for p in self.projs: p.draw(screen,ox,oy)
        for fb in self.fireballs: fb.draw(screen,ox,oy)
        for sp in self.spike_projs: sp.draw(screen,ox,oy)
        self.player.draw(screen,ox,oy,is_bw=is_freeze)
        self.fire.draw(screen)
        for s in self.shocks: s.draw(screen,ox,oy)

        # ── HUD ──
        sc_txt=F_BIG.render(f"{int(self.score)}m",True,WHITE)
        screen.blit(sc_txt,(W//2-sc_txt.get_width()//2,30))
        if self.combo>1:
            ct=F_MED.render(f"COMBO X{self.combo}",True,AMBER)
            screen.blit(ct,(W//2-ct.get_width()//2,85))

        # Hearts (top left)
        draw_hearts(screen, self.player.hp, self.player.MAX_HP, x=30, y=30)

        # Soul counter (top left, below hearts)
        soul_hud_x = 30
        soul_hud_y = 30 + max(20, H//35) + 15
        draw_soul_icon(screen, soul_hud_x + 14, soul_hud_y + 10, 14)
        soul_txt = F_SM.render(f"{self.souls}", True, SOUL_BLUE)
        screen.blit(soul_txt, (soul_hud_x + 32, soul_hud_y))

        # Shop proximity bar
        self._draw_shop_bar()

        self._draw_ability_hud()

        if self.time_stop_phase==2:
            ov=pygame.Surface((W,H),pygame.SRCALPHA);ov.fill((0,255,255,100));screen.blit(ov,(0,0))
        elif self.time_stop_phase>=3:
            ov=pygame.Surface((W,H),pygame.SRCALPHA);ov.fill((0,255,255,30));screen.blit(ov,(0,0))
        if self.player.ghost:
            ov=pygame.Surface((W,H),pygame.SRCALPHA);ov.fill((100,0,200,20));screen.blit(ov,(0,0))

        if self.state == "shop" and self.shop_screen:
            self.shop_screen.draw(screen)

        if self.state == "gameover" and self.death_screen:
            self.death_screen.update()
            self.death_screen.draw(screen)

        if self.state in ("menu",):
            if self.title_img: screen.blit(self.title_img,(0,0))
            ov=pygame.Surface((W,H),pygame.SRCALPHA);ov.fill((0,0,0,150));screen.blit(ov,(0,0))
            for lbl,by,col in [("UNLEASH GOOSE",H*0.75,GREEN),("QUIT",H*0.85,RED)]:
                r=pygame.Rect(W//2-140,by,280,70)
                pygame.draw.rect(screen,DKRED,r,border_radius=10)
                pygame.draw.rect(screen,AMBER,r,3,border_radius=10)
                bt=F_MED.render(lbl,True,WHITE)
                screen.blit(bt,(W//2-bt.get_width()//2,by+15))

        mx,my=pygame.mouse.get_pos()
        draw_fire_cursor(screen,mx,my)
        pygame.display.flip()

    def _draw_shop_bar(self):
        """Small bar near score showing proximity to next skull encounter."""
        bar_w = 100; bar_h = 6
        bar_x = W//2 + F_BIG.size(f"{int(self.score)}m")[0]//2 + 10
        bar_y = 42
        dist_to_shop = self.next_shop_score - self.score
        frac = min(1.0, max(0.0, 1.0 - dist_to_shop / SHOP_INTERVAL))
        pygame.draw.rect(screen, (60,60,60), (bar_x, bar_y, bar_w, bar_h), border_radius=3)
        if frac > 0:
            red_w = int(bar_w * frac)
            pygame.draw.rect(screen, RED, (bar_x, bar_y, red_w, bar_h), border_radius=3)
        skull_x = bar_x + bar_w + 6; skull_y = bar_y + bar_h//2
        pygame.draw.circle(screen, (180,170,150), (skull_x, skull_y), 5)
        pygame.draw.circle(screen, BLACK, (skull_x-2, skull_y), 1)
        pygame.draw.circle(screen, BLACK, (skull_x+2, skull_y), 1)

    def _draw_ability_hud(self):
        bar_w=340;bar_h=28;bx=W//2-bar_w//2;by=175
        # dark backing panel
        panel=pygame.Surface((bar_w+60,bar_h+56),pygame.SRCALPHA)
        panel.fill((0,0,0,130))
        screen.blit(panel,(bx-30,by-22))

        pygame.draw.rect(screen,(40,40,40),(bx-2,by-2,bar_w+4,bar_h+4),border_radius=12)
        pygame.draw.rect(screen,(25,25,25),(bx,by,bar_w,bar_h),border_radius=10)

        if self.ability_kind:
            lbl,col=ABILITY_INFO[self.ability_kind]
        else:
            lbl,col="KILL TO CHARGE",(70,70,70)

        frac=min(1.0,self.kill_count/3.0)
        if frac>0:
            fw=int(bar_w*frac)
            pygame.draw.rect(screen,col,(bx,by,fw,bar_h),border_radius=10)

        if self.ability_ready:
            t=pygame.time.get_ticks()
            pa=int(100+155*abs(math.sin(t*0.006)))
            glow=pygame.Surface((bar_w+40,bar_h+32),pygame.SRCALPHA)
            pygame.draw.rect(glow,(*col,pa),(0,0,bar_w+40,bar_h+32),border_radius=14)
            screen.blit(glow,(bx-20,by-16))
            pygame.draw.rect(screen,col,(bx,by,bar_w,bar_h),border_radius=10)
            pygame.draw.rect(screen,WHITE,(bx,by,bar_w,bar_h),3,border_radius=10)

        for i in range(1,3):
            px=bx+int(bar_w*i/3)
            pygame.draw.line(screen,(0,0,0),(px,by),(px,by+bar_h),2)

        # ability name inside bar (bigger, centered)
        if self.ability_ready:
            status=f"{lbl}  [SCROLL]"
        elif self.ability_kind:
            status=f"{lbl}  {self.kill_count}/3"
        else:
            status="KILL TO CHARGE"
        lt=F_MED.render(status,True,WHITE if self.ability_ready else col)
        screen.blit(lt,(W//2-lt.get_width()//2,by+bar_h+5))

        if self.ability_flash_t>0 and self.ability_flash_kind:
            fl,fc=ABILITY_INFO[self.ability_flash_kind]
            fa=int(255*(self.ability_flash_t/90.0))
            ft=F_MED.render(f">> {fl} <<",True,fc)
            ft.set_alpha(fa)
            screen.blit(ft,(W//2-ft.get_width()//2,by-52))

        # Active ability timer bars
        yy=by+bar_h+52

        if self.time_stop_phase>0:
            total=535.0
            remaining=self.phase_t
            if self.time_stop_phase==4: remaining=self.phase_t
            elif self.time_stop_phase==3: remaining=self.phase_t+420
            elif self.time_stop_phase==2: remaining=self.phase_t+60+420
            elif self.time_stop_phase==1: remaining=self.phase_t+15+60+420
            frac2=min(1.0, remaining/total)
            pygame.draw.rect(screen,(0,50,60),(bx,yy,bar_w,8),border_radius=4)
            pygame.draw.rect(screen,CYAN,(bx,yy,int(bar_w*frac2),8),border_radius=4)
            label="TIME STOP" if self.time_stop_phase<=2 else ("SLOW-MO" if self.time_stop_phase==3 else "SLOWING")
            tt=F_SM.render(label,True,CYAN); screen.blit(tt,(W//2-tt.get_width()//2,yy+10))
            yy+=28

        if self.player.fire_mode and self.player.fire_mode_t>0:
            frac2=self.player.fire_mode_t/300.0
            pygame.draw.rect(screen,(60,20,0),(bx,yy,bar_w,8),border_radius=4)
            pygame.draw.rect(screen,ORANGE,(bx,yy,int(bar_w*frac2),8),border_radius=4)
            ot=F_SM.render("FIRE SHOT ACTIVE",True,ORANGE); screen.blit(ot,(W//2-ot.get_width()//2,yy+10))
            yy+=28
        if self.player.ghost and self.player.ghost_t>0:
            frac2=self.player.ghost_t/180.0
            pygame.draw.rect(screen,(30,0,60),(bx,yy,bar_w,8),border_radius=4)
            pygame.draw.rect(screen,PURPLE,(bx,yy,int(bar_w*frac2),8),border_radius=4)
            gt=F_SM.render("GHOST DASH ACTIVE",True,PURPLE); screen.blit(gt,(W//2-gt.get_width()//2,yy+10))
            yy+=28
        if self.player.shock_ring and self.player.shock_ring_t>0:
            frac2=self.player.shock_ring_t/240.0
            pygame.draw.rect(screen,(50,40,0),(bx,yy,bar_w,8),border_radius=4)
            pygame.draw.rect(screen,AMBER,(bx,yy,int(bar_w*frac2),8),border_radius=4)
            st=F_SM.render("SHOCK RING ACTIVE",True,AMBER); screen.blit(st,(W//2-st.get_width()//2,yy+10))
            yy+=28
        if self.player.double_jump and self.player.double_jump_t>0:
            frac2=self.player.double_jump_t/480.0
            pygame.draw.rect(screen,(0,50,45),(bx,yy,bar_w,8),border_radius=4)
            pygame.draw.rect(screen,TEAL,(bx,yy,int(bar_w*frac2),8),border_radius=4)
            dj_used="(USED)" if self.player.air_jumps>0 else "(READY)"
            dt=F_SM.render(f"DOUBLE JUMP {dj_used}",True,TEAL); screen.blit(dt,(W//2-dt.get_width()//2,yy+10))
            yy+=28

if __name__=="__main__":
    g=Game()
    while True: g.handle_events();g.update();g.draw();clock.tick(FPS)