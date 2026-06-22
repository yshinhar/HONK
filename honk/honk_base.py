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
  bat            →  GHOST DASH   (3s phase through platforms + invincibility)
  jelly          →  DOUBLE JUMP  (8s of double jump — RMB again in mid-air!)
  reaper         →  SOUL REAP    (instantly kill all on-screen enemies)
"""

import pygame, sys, math, random, array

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

# ability_kind -> (name, color)
ABILITY_INFO = {
    "normal":  ("TIME STOP",    CYAN),
    "spiky":   ("SHOCK RING",   AMBER),
    "shooter": ("FIRE SHOT",    ORANGE),
    "bat":     ("GHOST DASH",   PURPLE),
    "jelly":   ("DOUBLE JUMP",  TEAL),
    "reaper":  ("SOUL REAP",    PINK),
}

F_BIG = pygame.font.SysFont("monospace", max(30, H//20), bold=True)
F_MED = pygame.font.SysFont("monospace", max(22, H//30), bold=True)
F_SM  = pygame.font.SysFont("monospace", max(14, H//45))
clock = pygame.time.Clock()
pygame.mouse.set_visible(False)  # hide default cursor; we draw a fire cursor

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
S_HONK   = make_sound(350, 150, 250, "square")
S_BOUNCE = make_sound(200, 450, 180)
S_DEATH  = make_sound(150,  40, 600, "square")
S_TIME   = make_sound(800, 100, 600)
S_SHIELD = make_sound(400, 700, 200)
S_REAP   = make_sound(100,  60, 800, "square")
S_GHOST  = make_sound(600, 300, 300)
S_FIRE   = make_sound(500, 200, 180, "square")
S_CHARGE = make_sound(300, 900,  80)
S_SPIKE  = make_sound(700, 200, 150, "square")

# ── draw_fire_cursor ──────────────────────────────────────────────────────────
def draw_fire_cursor(surf, mx, my):
    t=pygame.time.get_ticks()
    # flame layers from base up
    for i, (r2, col, sz) in enumerate([
        (14, (255,60,0),  16),
        (10, (255,140,0), 12),
        ( 6, (255,220,50), 8),
        ( 3, (255,255,200),4),
    ]):
        flicker=math.sin(t*0.018+i*1.3)*3
        cx=int(mx+flicker); cy=int(my-i*5)
        s=pygame.Surface((sz*2,sz*2),pygame.SRCALPHA)
        alpha=max(0,min(255,200-i*30))
        pygame.draw.ellipse(s,(*col,alpha),(0,0,sz*2,sz*2))
        surf.blit(s,(cx-sz,cy-sz))
    # small hotspot dot
    pygame.draw.circle(surf,WHITE,(mx,my),2)


# BUG FIX: particles are stored in SCREEN-SPACE (already include shake offset
# at spawn time).  They are drawn at their stored position — no further offset.
# Previously they were stored in world-space but drawn without the camera
# transform, causing them to "stick" to screen coords permanently.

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

# ── draw_bg ──────────────────────────────────────────────────────────────────
def draw_bg(surf, cam_x, is_bw=False):
    surf.fill(DARKBG if not is_bw else (20,20,20))
    t=pygame.time.get_ticks()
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

# ── Shockwave ────────────────────────────────────────────────────────────────
class Shockwave:
    def __init__(self,x,y,color=WHITE): self.x=x;self.y=y;self.r=10;self.life=20;self.color=color
    def update(self,ts=1.0): self.r+=14*ts; self.life-=ts
    def draw(self,surf,ox,oy):
        if self.life>0:
            pygame.draw.circle(surf,self.color,(int(self.x+ox),int(self.y+oy)),
                               int(self.r),max(1,int(5*self.life/20)))

# ── Fireball (player ability) — straight shot, looks like eyeball's projectile ──
class Fireball:
    def __init__(self,x,y):
        self.x=float(x); self.y=float(y)
        self.vx=22.0; self.vy=0.0  # straight horizontal, faster than enemy proj
        self.alive=True; self.t=0
    def update(self,enemies,ts=1.0):
        self.t+=ts
        self.x+=self.vx*ts; self.y+=self.vy*ts
        if self.x>W+200 or self.x<-200 or self.y>H+200: self.alive=False
    def draw(self,surf,ox,oy):
        if not self.alive: return
        cx=int(self.x+ox); cy=int(self.y+oy)
        # Identical to enemy Projectile draw — white outer, ORANGE inner
        pygame.draw.circle(surf,WHITE, (cx,cy),15)
        pygame.draw.circle(surf,ORANGE,(cx,cy),9)
    def hit_rect(self): return pygame.Rect(self.x-15,self.y-15,30,30)

# ── SpikeProjectile (spike ability) ──────────────────────────────────────────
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
        # draw a spike/arrow shape
        pygame.draw.polygon(surf,AMBER,[(cx-20,cy-6),(cx+30,cy),(cx-20,cy+6)])
        pygame.draw.polygon(surf,GOLD, [(cx-20,cy-4),(cx+22,cy),(cx-20,cy+4)])
        pygame.draw.circle(surf,WHITE,(cx+30,cy),5)
    def hit_rect(self): return pygame.Rect(self.x-20,self.y-8,50,16)
class Player:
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
        self.double_jump=False; self.double_jump_t=0; self.air_jumps=0  # jelly ability
        self.shock_ring=False; self.shock_ring_t=0; self.shock_ring_r=0.0

    def jump(self):
        if (self.on_ground or self.coyote>0) and not self.dead:
            self.vy=JUMP_VY; self.on_ground=False; self.coyote=0; self.boost_used=False
            self.air_jumps=0  # reset air jump count on grounded jump
            self.squash=1.5; self.squash_x=0.7
            self.jump_peak_reached=False; self.apex_hang=0
            S_JUMP.play(); return True
        # Double jump: allowed once in air if jelly ability active
        if self.double_jump and self.double_jump_t>0 and not self.on_ground and self.air_jumps<1 and not self.dead:
            self.vy=JUMP_VY*0.85  # slightly weaker double jump
            self.air_jumps=1; self.boost_used=False
            self.squash=1.4; self.squash_x=0.75
            self.jump_peak_reached=False; self.apex_hang=0
            S_JUMP.play(); return True
        self.buffer=JUMP_BUFFER; return False

    def honk(self, game):
        if not self.dead and self.cooldown==0:
            self.honking=True; self.honk_t=18; self.cooldown=24
            S_HONK.play(); game.shake=12
            if self.jump_held and not self.on_ground and not self.boost_used:
                self.vy=HONK_BOOST; self.boost_used=True; game.shake=25
                self.squash=1.6; self.squash_x=0.65
                for _ in range(15):
                    game.shocks.append(Shockwave(self.sx,self.y))
                    # spawn particles in screen-space (apply ox/oy=0 here; shake added at spawn)
                    game.spawn_particle(self.sx,self.y,random.uniform(-4,4),random.uniform(1,5),GOLD,40,random.randint(4,8))
            if self.fire_mode and self.fire_mode_t>0:
                game.fireballs.append(Fireball(self.sx+40,self.y-25))
                S_FIRE.play()
            return True
        return False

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
            # Double jump for 8 seconds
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
            # ring pulses between 100 and 150
            self.shock_ring_r=100.0+25.0+25.0*math.sin(pygame.time.get_ticks()*0.006)
            if self.shock_ring_t==0: self.shock_ring=False; self.shock_ring_r=0.0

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
                    # Ghost: phase through a platform only if there's solid ground below it
                    # (i.e. it is NOT the lowest/last platform the player would fall through into the void)
                    if self.ghost:
                        has_floor_below = any(
                            other.y > p.y + 10 and
                            other.x < p.x + p.w and other.x + other.w > p.x  # roughly x-overlaps
                            for other in plats if other is not p
                        )
                        if has_floor_below:
                            pass  # phase through — there's ground below to catch us
                        else:
                            self.y=p.top; self.vy=0; self.on_ground=True
                            if not prev_grnd:
                                imp=min(abs(self.last_vy)/18.0,1.0)
                                self.squash=1.0-imp*0.42; self.squash_x=1.0+imp*0.35
                    else:
                        self.y=p.top; self.vy=0; self.on_ground=True
                        if not prev_grnd:
                            imp=min(abs(self.last_vy)/18.0,1.0)
                            self.squash=1.0-imp*0.42; self.squash_x=1.0+imp*0.35
                elif mo==ob:
                    if not (self.ghost and any(other.y > p.y+10 for other in plats if other is not p)):
                        self.y=p.bottom+50; self.vy=max(0.5,self.vy)
                elif mo==ol:
                    if not (self.ghost and any(other.y > p.y+10 for other in plats if other is not p)):
                        self.sx-=speed*ts

        # Reset air jump counter when grounded
        if self.on_ground: self.air_jumps=0
        if self.on_ground and self.buffer>0: self.buffer=0; self.jump()
        self.buffer=max(0,self.buffer-1)
        self.honk_t=max(0,self.honk_t-1)
        if self.honk_t==0: self.honking=False
        self.cooldown=max(0,self.cooldown-1)
        self.squash+=(1.0-self.squash)*0.18*(ts if ts>0 else 1)
        self.squash_x+=(1.0-self.squash_x)*0.18*(ts if ts>0 else 1)
        if self.y>H+100: self.die()

    def die(self):
        if not self.dead:
            if self.shield: self.shield=False; S_SHIELD.play(); return
            self.dead=True; S_DEATH.play()

    def hit_rect(self): return pygame.Rect(self.sx-18,self.y-50,36,50)

    def draw(self, surf, ox, oy, is_bw=False):
        gx=int(self.sx+ox); gy=int(self.y+oy)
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
            # outer glow
            pygame.draw.circle(ring_surf,(255,240,100,pa//3),(r+10,r+10),r+8,12)
            # main ring
            pygame.draw.circle(ring_surf,(255,240,100,pa),(r+10,r+10),r,5)
            # inner ring
            pygame.draw.circle(ring_surf,(255,200,0,pa//2),(r+10,r+10),max(0,r-14),2)
            surf.blit(ring_surf,(gx-r-10,gy-r-10))
        if self.double_jump and self.double_jump_t>0:
            t=pygame.time.get_ticks()
            pa=int(50+40*math.sin(t*0.012))
            aura=pygame.Surface((140,120),pygame.SRCALPHA)
            pygame.draw.ellipse(aura,(0,200,180,pa),(0,0,140,120))
            pygame.draw.ellipse(aura,(0,255,220,min(255,pa*2)),(8,8,124,104),3)
            surf.blit(aura,(gx-70,gy-100))
            # show a small "2x" indicator if air jump available
            if self.air_jumps==0 and not self.on_ground:
                ind=F_SM.render("2x",True,TEAL)
                surf.blit(ind,(gx-ind.get_width()//2, gy-110))

# ── Enemy ────────────────────────────────────────────────────────────────────
class Enemy:
    def __init__(self,x,y,kind):
        self.x=x;self.y=y;self.vy=0.0;self.kind=kind;self.alive=True
        self.pvx=0;self.timer=60;self.t=random.random()*10
        self.wobble=0.0;self.dashing=False;self.dash_target_y=y
        self.shoot_windup=0  # frames of windup telegraph before firing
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
                self.shoot_windup=40  # telegraph for ~0.67s before firing
                self.timer=110
            if self.shoot_windup>0:
                self.shoot_windup=max(0,self.shoot_windup-ts)
                if self.shoot_windup==0: projs.append(Projectile(self.x,self.y-40,-13))
    def draw(self,surf,ox,oy,is_bw=False):
        cb=BLACK if not is_bw else (20,20,20)
        cr=RED if not is_bw else GRAY
        cp=PURPLE if not is_bw else (60,60,60)
        cc=CREAM if not is_bw else (180,180,180)
        if self.kind=="bat":
            o=math.sin(pygame.time.get_ticks()/60)*15
            pygame.draw.ellipse(surf,cb,(self.x-22+ox,self.y-12+oy,44,24))
            pygame.draw.line(surf,cp,(self.x-20+ox,self.y+oy),(self.x-45+ox,self.y-15+o+oy),5)
            pygame.draw.line(surf,cp,(self.x+20+ox,self.y+oy),(self.x+45+ox,self.y-15+o+oy),5)
            if self.dashing: pygame.draw.circle(surf,cr,(self.x-10+ox,self.y-4+oy),4); pygame.draw.circle(surf,cr,(self.x+10+ox,self.y-4+oy),4)
        elif self.kind=="normal":
            pygame.draw.rect(surf,cc,(self.x-24+ox,self.y-44+oy,48,40),border_radius=12)
            pygame.draw.circle(surf,BLACK,(self.x-10+ox,self.y-25+oy),6); pygame.draw.circle(surf,BLACK,(self.x+10+ox,self.y-25+oy),6)
            pygame.draw.rect(surf,cc,(self.x-15+ox,self.y-10+oy,30,12),border_radius=4)
        elif self.kind=="spiky":
            cd=DKRED if not is_bw else (40,40,40)
            pygame.draw.circle(surf,cd,(self.x+ox,self.y-24+oy),26)
            for i in range(8):
                ang=i*(math.pi/4)+pygame.time.get_ticks()*0.01
                px,py=math.cos(ang)*40,math.sin(ang)*40
                pygame.draw.line(surf,AMBER if not is_bw else GRAY,(self.x+ox,self.y-24+oy),(self.x+ox+px,self.y-24+oy+py),4)
            pygame.draw.circle(surf,BLACK,(self.x+ox,self.y-24+oy),14)
        elif self.kind=="shooter":
            pygame.draw.circle(surf,WHITE,(self.x+ox,self.y-40+oy),30)
            pygame.draw.circle(surf,cr,(self.x+ox,self.y-40+oy),15)
            pygame.draw.circle(surf,BLACK,(self.x+ox,self.y-40+oy),6)
            if self.shoot_windup>0:
                # pulsing warning ring: grows from 0 to max as windup counts down
                frac=1.0-(self.shoot_windup/40.0)  # 0→1 as shot approaches
                ring_r=int(34+frac*22)
                alpha=int(80+175*frac)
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
        return pygame.Rect(self.x-24,self.y-48,48,48)

# ── Projectile ───────────────────────────────────────────────────────────────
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

# ── FireWall ─────────────────────────────────────────────────────────────────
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
    def visible(self): return [pygame.Rect(p.x-self.cam_x,p.y,p.w,p.h) for p in self.plats]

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
        self.death_lock=0  # frames to ignore clicks after dying

    # ── particle helper: spawns at SCREEN position (sx+ox, sy+oy) ──
    def spawn_particle(self, wx, wy, vx, vy, color, life, size=4, grav=0.0):
        """wx,wy are world/screen coords — no camera correction needed since
        particles live in screen space and draw() just uses their stored x,y."""
        self.embers.append(Particle(wx, wy, vx, vy, color, life, size, grav))

    def _add_combo_score(self):
        """Increment combo and award combo meters. Also charges ability bar by 1."""
        self.combo += 1
        self.score += self.combo * 100  # combo 1=100pts, 2=200pts, 3=300pts ...
        # Each combo kill also charges the ability meter
        if self.kill_count < 3 and self.combo >= 2:
            self.kill_count += 1
            S_CHARGE.play()
            if self.kill_count >= 3:
                self.ability_ready = True

    def _register_kill(self, kind):
        ability_active = (self.player.fire_mode or self.player.ghost or
                          self.player.double_jump or self.player.shock_ring or
                          self.time_stop_phase!=0)
        if ability_active: return
        self.kill_count=min(3, self.kill_count+1)
        self.ability_kind=kind
        self.ability_flash_t=90; self.ability_flash_kind=kind
        S_CHARGE.play()
        if self.kill_count>=3: self.ability_ready=True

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
                elif self.state=="gameover":
                    if self.death_lock<=0: self.state="playing";self._reset()
            if ev.type==pygame.MOUSEBUTTONUP and ev.button==3:
                self.player.jump_held=False
                if self.player.vy<MIN_JUMP_VY: self.player.vy=MIN_JUMP_VY

    def update(self):
        if self.state!="playing": return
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
        self.speed=8.0+math.log1p(self.score/100)*1.5
        self.shake*=0.85
        cur=self.speed+(3.0 if self.player.sx<TARGET_X else 0)
        vp=self.world.visible()

        self.player.update(vp,cur,ts=ts if self.time_stop_phase>0 else 1.0)
        self.world.update(cur,ts=ts); self.fire.update(cur,ts=ts)
        if self.player.sx<self.fire.sx+W*0.3: self.player.die()
        if self.player.on_ground: self.combo=0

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
                        # Kill if spike was pushed into enemy OR enemy was pushed into spike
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
                else: self.player.die();self.shake=30

        for p in self.projs:
            p.update(cur,ts=ts)
            if p.alive:
                if p.hit_rect().colliderect(self.player.hit_rect()):
                    if not self.player.ghost: self.player.die();self.shake=20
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

        # Shock ring kills enemies within radius
        if self.player.shock_ring and self.player.shock_ring_r>0:
            r=self.player.shock_ring_r
            for e in self.enemies:
                if e.alive:
                    dx=e.x-self.player.sx; dy=e.y-self.player.y
                    dist=math.hypot(dx,dy)
                    # kill anything touching or inside the ring boundary (±40px tolerance)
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
        if self.player.dead: self.state="gameover";self.best=max(self.best,int(self.score));self.death_lock=30

    def draw(self):
        ox=random.uniform(-self.shake,self.shake)
        oy=random.uniform(-self.shake,self.shake)
        is_freeze=(self.time_stop_phase==1)

        draw_bg(screen,self.world.cam_x,is_bw=is_freeze)

        # Particles: stored in screen-space coords, no extra offset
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

        self._draw_ability_hud()

        if self.time_stop_phase==2:
            ov=pygame.Surface((W,H),pygame.SRCALPHA);ov.fill((0,255,255,100));screen.blit(ov,(0,0))
        elif self.time_stop_phase>=3:
            ov=pygame.Surface((W,H),pygame.SRCALPHA);ov.fill((0,255,255,30));screen.blit(ov,(0,0))
        if self.player.ghost:
            ov=pygame.Surface((W,H),pygame.SRCALPHA);ov.fill((100,0,200,20));screen.blit(ov,(0,0))

        if self.state in ("menu","gameover"):
            if self.state=="menu" and self.title_img: screen.blit(self.title_img,(0,0))
            ov=pygame.Surface((W,H),pygame.SRCALPHA);ov.fill((0,0,0,150));screen.blit(ov,(0,0))
            if self.state=="menu":
                for lbl,by,col in [("UNLEASH GOOSE",H*0.75,GREEN),("QUIT",H*0.85,RED)]:
                    r=pygame.Rect(W//2-140,by,280,70)
                    pygame.draw.rect(screen,DKRED,r,border_radius=10)
                    pygame.draw.rect(screen,AMBER,r,3,border_radius=10)
                    bt=F_MED.render(lbl,True,WHITE)
                    screen.blit(bt,(W//2-bt.get_width()//2,by+15))
            else:
                t2=F_BIG.render("GOOSE EXTINGUISHED",True,RED)
                screen.blit(t2,(W//2-t2.get_width()//2,H//2-40))
                if self.best:
                    bt=F_MED.render(f"BEST: {self.best}m",True,GOLD)
                    screen.blit(bt,(W//2-bt.get_width()//2,H//2+40))

        mx,my=pygame.mouse.get_pos()
        draw_fire_cursor(screen,mx,my)
        pygame.display.flip()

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

        # Time stop — show countdown while any phase is running
        if self.time_stop_phase>0:
            # total: 40+15+60+420 frames at 60fps
            total=535.0
            remaining=self.phase_t
            if self.time_stop_phase==4: remaining=self.phase_t        # slightly slowed
            elif self.time_stop_phase==3: remaining=self.phase_t+420  # slow-mo + slightly slowed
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
