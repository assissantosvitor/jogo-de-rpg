"""
╔══════════════════════════════════════════════════════════════╗
║          MOOMOO RPG  –  Versão Python/Pygame                 ║
║  Requisitos : Python 3.8+  |  pip install pygame             ║
║  Executar   : python moomoo_rpg.py                           ║
╠══════════════════════════════════════════════════════════════╣
║  CONTROLES                                                   ║
║  WASD / Setas ── mover                                       ║
║  Mouse        ── mirar                                       ║
║  Click Esq.   ── atacar                                      ║
║  1 / 2 / 3    ── Espada / Machado / Magia                    ║
║  F  ou  E     ── domesticar animal próximo                   ║
║  R            ── renascer após morte                         ║
║  ESC          ── pausar / sair                               ║
╚══════════════════════════════════════════════════════════════╝
"""
 
import pygame
import random
import math
import sys
from dataclasses import dataclass, field
from typing import List, Optional, Tuple
from enum import Enum, auto
 
SW, SH        = 1100, 780
FPS           = 60
TITLE         = "MooMoo RPG"
 
TILE          = 52
WORLD_TILES   = 90
WORLD_PX      = WORLD_TILES * TILE
 
MAX_TAMED     = 5
MAX_PARTICLES = 600
 
C = {
    "bg":          (34, 48, 34),
    "white":       (255, 255, 255),
    "black":       (0,   0,   0),
    "gold":        (212, 175, 55),
    "red":         (220,  40,  40),
    "green":       (60,  200,  80),
    "blue":        (50,  130, 230),
    "purple":      (160,  60, 220),
    "orange":      (230, 130,  40),
    "gray":        (140, 140, 140),
    "dark":        (18,   18,  24),
    "panel":       (22,   28,  22),
    "hud_bg":      (14,   20,  14),
    "grass1":      (76,  128,  56),
    "grass2":      (56,  105,  42),
    "desert":      (195, 165,  95),
    "forest":      (38,   96,  48),
    "water":       (40,   80, 140),
}
 
# ══════════════════════════════════════════════════════════════
#  UTILITÁRIOS
# ══════════════════════════════════════════════════════════════
def clamp(v, lo, hi): return max(lo, min(hi, v))
def dist2d(ax, ay, bx, by): return math.sqrt((ax-bx)**2 + (ay-by)**2)
def lerp(a, b, t): return a + (b-a) * t
def angle_to(ax, ay, bx, by): return math.atan2(by-ay, bx-ax)
 
def draw_text(surf, font, text, x, y, color=None, shadow=True, center=False):
    color = color or C["white"]
    r = font.render(text, True, color)
    if center: x -= r.get_width() // 2
    if shadow:
        s = font.render(text, True, C["black"])
        surf.blit(s, (x+1, y+1))
    surf.blit(r, (x, y))
    return r.get_width()
 
def draw_bar(surf, x, y, w, h, val, maxval, fg, bg=(30,30,30), border=(70,70,70)):
    pygame.draw.rect(surf, bg, (x, y, w, h), border_radius=h//2)
    fill = max(0, int(w * clamp(val/max(maxval,1), 0, 1)))
    if fill > 0:
        pygame.draw.rect(surf, fg, (x, y, fill, h), border_radius=h//2)
    pygame.draw.rect(surf, border, (x, y, w, h), 1, border_radius=h//2)
 
def noise2d(x, y):
    def h(a, b):
        v = math.sin(a * 127.1 + b * 311.7) * 43758.5453
        return v - math.floor(v)
    X, Y = int(math.floor(x)), int(math.floor(y))
    fx, fy = x - X, y - Y
    s = lambda t: t*t*(3-2*t)
    return lerp(lerp(h(X,Y), h(X+1,Y), s(fx)),
                lerp(h(X,Y+1), h(X+1,Y+1), s(fx)), s(fy))
 
# ══════════════════════════════════════════════════════════════
#  POWER-UPS POR NÍVEL
# ══════════════════════════════════════════════════════════════
LEVEL_REWARDS = {
    2:  {"type": "weapon", "key": "spear",   "msg": "DESBLOQUEADO: Lança! (tecla 4)"},
    3:  {"type": "powerup","stat": "speed",   "val": 30,  "msg": "POWER UP: +30 velocidade!"},
    4:  {"type": "weapon", "key": "bow",      "msg": "DESBLOQUEADO: Arco! (tecla 5)"},
    5:  {"type": "powerup","stat": "maxhp",   "val": 30,  "msg": "POWER UP: +30 HP máximo!"},
    6:  {"type": "weapon", "key": "thunder",  "msg": "DESBLOQUEADO: Raio! (tecla 6)"},
    7:  {"type": "powerup","stat": "damage",  "val": 0.25,"msg": "POWER UP: +25% de dano!"},
    8:  {"type": "weapon", "key": "flail",    "msg": "DESBLOQUEADO: Mangual! (tecla 7)"},
    9:  {"type": "powerup","stat": "speed",   "val": 25,  "msg": "POWER UP: +25 velocidade!"},
    10: {"type": "weapon", "key": "darkblade","msg": "DESBLOQUEADO: Espada Sombria! (tecla 8)"},
}
 
# ══════════════════════════════════════════════════════════════
#  CACHE DE TILES
# ══════════════════════════════════════════════════════════════
_tile_cache: dict = {}
 
class BiomeType(Enum):
    GRASS  = auto()
    FOREST = auto()
    DESERT = auto()
    WATER  = auto()
 
def get_biome(tx: int, ty: int) -> BiomeType:
    n = noise2d(tx * 0.035, ty * 0.035)
    if n > 0.62:  return BiomeType.FOREST
    if n < 0.22:  return BiomeType.WATER
    if n < 0.35:  return BiomeType.DESERT
    return BiomeType.GRASS
 
def make_tile(tx: int, ty: int) -> pygame.Surface:
    key = (tx, ty)
    if key in _tile_cache: return _tile_cache[key]
    surf = pygame.Surface((TILE, TILE))
    biome = get_biome(tx, ty)
    bases = {
        BiomeType.GRASS:  ((76, 128, 56), (56, 105, 42)),
        BiomeType.FOREST: ((38,  96, 48), (25,  72, 35)),
        BiomeType.DESERT: ((195,165, 95), (165,135, 65)),
        BiomeType.WATER:  ((40,  80,140), (30,  60,120)),
    }
    base, dark = bases[biome]
    surf.fill(base)
    rng = random.Random(tx * 73856093 ^ ty * 19349663)
    for _ in range(10):
        px = rng.randint(0, TILE-3); py = rng.randint(0, TILE-3)
        col = tuple(clamp(base[i] + rng.randint(-14, 14), 0, 255) for i in range(3))
        surf.set_at((px, py), col)
    for _ in range(rng.randint(1, 3)):
        w = rng.randint(3, 10); h2 = rng.randint(2, 6)
        bx = rng.randint(0, TILE-w); by = rng.randint(0, TILE-h2)
        pygame.draw.rect(surf, dark, (bx, by, w, h2))
    if len(_tile_cache) > 2000:
        for _ in range(200): _tile_cache.pop(next(iter(_tile_cache)), None)
    _tile_cache[key] = surf
    return surf
 
# ══════════════════════════════════════════════════════════════
#  PARTÍCULA — melhorada com tipo
# ══════════════════════════════════════════════════════════════
class Particle:
    __slots__ = ("x","y","vx","vy","life","maxl","r","col","gravity","kind")
 
    def __init__(self, x, y, col, speed=3.0, life=35, r=3, gravity=0.06, kind="dot"):
        a = random.uniform(0, math.tau)
        s = random.uniform(0.5, speed)
        self.x = x; self.y = y
        self.vx = math.cos(a)*s; self.vy = math.sin(a)*s
        self.life = life; self.maxl = life
        self.r = r; self.col = col; self.gravity = gravity
        self.kind = kind
 
    def update(self):
        self.x += self.vx; self.y += self.vy
        self.vy += self.gravity
        self.vx *= 0.97; self.life -= 1
 
    def draw(self, surf, cam_x, cam_y):
        if self.life <= 0: return
        alpha = max(0, int(255 * (self.life / self.maxl)))
        r = max(1, int(self.r * (self.life / self.maxl) + 1))
        sx = int(self.x - cam_x); sy = int(self.y - cam_y)
        s = pygame.Surface((r*2+2, r*2+2), pygame.SRCALPHA)
        if self.kind == "star":
            for i in range(4):
                a = i * math.pi / 2
                x1 = r+1 + int(math.cos(a)*r); y1 = r+1 + int(math.sin(a)*r)
                pygame.draw.line(s, (*self.col, alpha), (r+1,r+1), (x1,y1), 2)
        elif self.kind == "ring":
            pygame.draw.circle(s, (*self.col, alpha), (r+1, r+1), r, 2)
        else:
            pygame.draw.circle(s, (*self.col, alpha), (r+1, r+1), r)
        surf.blit(s, (sx-r-1, sy-r-1))
 
# ══════════════════════════════════════════════════════════════
#  NÚMERO DE DANO
# ══════════════════════════════════════════════════════════════
class DamageNumber:
    def __init__(self, x, y, text, col=(255, 80, 80), scale=1.0):
        self.x = x; self.y = y
        self.text = text; self.col = col
        self.vy = -2.5; self.life = 60; self.scale = scale
 
    def update(self):
        self.y += self.vy; self.vy *= 0.93; self.life -= 1
 
    def draw(self, surf, font, cam_x, cam_y):
        if self.life <= 0: return
        alpha = clamp(int(255 * self.life / 60), 0, 255)
        r = font.render(self.text, True, self.col)
        r.set_alpha(alpha)
        sx = int(self.x - cam_x) - r.get_width()//2
        sy = int(self.y - cam_y)
        surf.blit(r, (sx, sy))
 
# ══════════════════════════════════════════════════════════════
#  ARMAS — expandidas
# ══════════════════════════════════════════════════════════════
@dataclass
class WeaponConfig:
    name:        str
    key:         int
    dmg_min:     int
    dmg_max:     int
    range_px:    int
    arc_rad:     float
    cooldown:    int
    color:       Tuple = field(default=(192,192,192))
    part_col:    Tuple = field(default=(200,200,200))
    special:     bool  = field(default=False)
    proj_speed:  int   = field(default=0)
    unlock_level:int   = field(default=1)
    icon:        str   = field(default="⚔")
 
WEAPONS = {
    "sword":     WeaponConfig("Espada",        1, 6,  14, 65,  1.4, 18, (220,220,220),(200,200,200), unlock_level=1, icon="⚔"),
    "axe":       WeaponConfig("Machado",       2, 12, 24, 58,  1.0, 30, (180,120, 60),(160,100, 50), unlock_level=1, icon="🪓"),
    "magic":     WeaponConfig("Magia",         3, 20, 40, 300, 6.3, 80, (140, 60,240),(180,100,255), special=True, proj_speed=8, unlock_level=1, icon="✨"),
    "spear":     WeaponConfig("Lança",         4, 10, 20, 110, 0.5, 22, (180,200,255),(150,180,255), unlock_level=2, icon="🗡"),
    "bow":       WeaponConfig("Arco",          5, 14, 28, 400, 6.3, 45, (160,120, 60),(140,100, 50), special=True, proj_speed=12, unlock_level=4, icon="🏹"),
    "thunder":   WeaponConfig("Raio",          6, 35, 60, 350, 6.3, 90, ( 80,160,255),(120,200,255), special=True, proj_speed=14, unlock_level=6, icon="⚡"),
    "flail":     WeaponConfig("Mangual",       7, 18, 35, 80,  6.3, 25, (200,150, 50),(180,130, 40), unlock_level=8, icon="🔗"),
    "darkblade": WeaponConfig("Espada Sombria",8, 30, 55, 75,  1.8, 20, (150, 50,230),(180, 80,255), unlock_level=10, icon="🌑"),
}
 
class Projectile:
    def __init__(self, x, y, angle, config: WeaponConfig, owner_type="player"):
        self.x = x; self.y = y
        self.vx = math.cos(angle) * config.proj_speed
        self.vy = math.sin(angle) * config.proj_speed
        self.dmg_min = config.dmg_min; self.dmg_max = config.dmg_max
        self.col = config.color; self.r = 8
        self.life = 100; self.owner_type = owner_type
        self.alive = True; self.wkey = ""
        self.trail: List[Tuple] = []
 
    def update(self):
        self.trail.append((self.x, self.y))
        if len(self.trail) > 8: self.trail.pop(0)
        self.x += self.vx; self.y += self.vy
        self.life -= 1
        if self.life <= 0: self.alive = False
 
    def draw(self, surf, cam_x, cam_y):
        if not self.alive: return
        # trilha
        for i, (tx, ty) in enumerate(self.trail):
            alpha = int(180 * i / len(self.trail))
            tr = max(1, self.r - (len(self.trail)-i))
            ts = pygame.Surface((tr*2+2, tr*2+2), pygame.SRCALPHA)
            pygame.draw.circle(ts, (*self.col, alpha), (tr+1,tr+1), tr)
            surf.blit(ts, (int(tx-cam_x)-tr-1, int(ty-cam_y)-tr-1))
        sx = int(self.x - cam_x); sy = int(self.y - cam_y)
        glow = pygame.Surface((self.r*4, self.r*4), pygame.SRCALPHA)
        pygame.draw.circle(glow, (*self.col, 80), (self.r*2, self.r*2), self.r*2)
        surf.blit(glow, (sx - self.r*2, sy - self.r*2))
        pygame.draw.circle(surf, self.col, (sx, sy), self.r)
        pygame.draw.circle(surf, C["white"], (sx, sy), self.r, 2)
 
# ══════════════════════════════════════════════════════════════
#  CÂMERA
# ══════════════════════════════════════════════════════════════
class Camera:
    def __init__(self):
        self.x = 0.0; self.y = 0.0
        self._tx = 0.0; self._ty = 0.0; self.shake = 0
 
    def follow(self, tx, ty, dt):
        self._tx = tx - SW // 2; self._ty = ty - SH // 2
        self.x = lerp(self.x, self._tx, min(1.0, 8.0 * dt))
        self.y = lerp(self.y, self._ty, min(1.0, 8.0 * dt))
        self.x = clamp(self.x, 0, WORLD_PX - SW)
        self.y = clamp(self.y, 0, WORLD_PX - SH)
 
    def add_shake(self, amount): self.shake = max(self.shake, amount)
 
    @property
    def offset(self):
        ox = oy = 0
        if self.shake > 0:
            ox = random.randint(-self.shake, self.shake)
            oy = random.randint(-self.shake, self.shake)
            self.shake -= 1
        return self.x + ox, self.y + oy
 
# ══════════════════════════════════════════════════════════════
#  OBJETO DE CENÁRIO — visualmente aprimorado
# ══════════════════════════════════════════════════════════════
class SceneryObject:
    def __init__(self, x, y, kind="tree"):
        self.x = x; self.y = y; self.kind = kind
        self.alive = True; self.respawn_ticks = -1
        rng = random.Random(int(x * 1000 + y))
 
        if kind == "tree":
            self.r = rng.randint(20, 28)
            self.hp = self.maxhp = 4
            base_g = rng.randint(110, 155)
            self.col1 = (rng.randint(28,50), base_g, rng.randint(35,60))
            self.col2 = (max(0,self.col1[0]-15), max(0,self.col1[1]-28), max(0,self.col1[2]-12))
            self.trunk = (rng.randint(100,145), rng.randint(65,95), rng.randint(30,55))
            self.canopy_pts = [(rng.uniform(-1,1)*self.r*0.3, rng.uniform(-1,1)*self.r*0.3) for _ in range(6)]
        elif kind == "rock":
            self.r = rng.randint(14, 22)
            self.hp = self.maxhp = 6
            base = rng.randint(100, 170)
            self.col1 = (base, base, base)
            self.col2 = (max(0,base-35),)*3
            pts = []
            for i in range(8):
                a = i * math.tau / 8 + rng.uniform(-0.3, 0.3)
                rv = self.r * rng.uniform(0.7, 1.0)
                pts.append((math.cos(a)*rv, math.sin(a)*rv))
            self.pts = pts
        elif kind == "bush":
            self.r = rng.randint(9, 14)
            self.hp = self.maxhp = 2
            self.col1 = (rng.randint(45,80), rng.randint(140,190), rng.randint(50,90))
 
    def draw(self, surf, cam_x, cam_y):
        if not self.alive: return
        sx = int(self.x - cam_x); sy = int(self.y - cam_y)
        if sx < -80 or sx > SW+80 or sy < -80 or sy > SH+80: return
 
        # sombra suave
        shd = pygame.Surface((self.r*3, 8), pygame.SRCALPHA)
        pygame.draw.ellipse(shd, (0,0,0,50), (0,0,self.r*3,8))
        surf.blit(shd, (sx - self.r - self.r//2, sy + self.r - 4))
 
        if self.kind == "tree":
            # tronco com gradiente visual
            tw = 8; th = 18
            pygame.draw.rect(surf, tuple(max(0,c-20) for c in self.trunk), (sx-tw//2+1, sy-2+1, tw, th))
            pygame.draw.rect(surf, self.trunk, (sx-tw//2, sy-2, tw, th))
            # copa principal em camadas
            pygame.draw.circle(surf, tuple(max(0,c-20) for c in self.col2), (sx+2, sy-4), self.r)
            pygame.draw.circle(surf, self.col2, (sx, sy-6), self.r)
            pygame.draw.circle(surf, self.col1, (sx-4, sy-10), int(self.r*0.83))
            # sub-copas para volume
            for i, (ox, oy) in enumerate(self.canopy_pts[:4]):
                pygame.draw.circle(surf, tuple(min(255,c+20) for c in self.col1),
                                   (sx+int(ox), sy-8+int(oy)), int(self.r*0.45))
            pygame.draw.circle(surf, (min(255,self.col1[0]+30), min(255,self.col1[1]+40), min(255,self.col1[2]+20)),
                               (sx+4, sy-14), int(self.r*0.4))
 
        elif self.kind == "rock":
            pts_abs = [(sx+px, sy+py+3) for px,py in self.pts]
            pygame.draw.polygon(surf, self.col2, pts_abs)
            pts_top = [(sx+px, sy+py) for px,py in self.pts]
            pygame.draw.polygon(surf, self.col1, pts_top)
            # brilho no topo
            pygame.draw.circle(surf, tuple(min(255,c+40) for c in self.col1),
                               (sx - self.r//3, sy - self.r//3), self.r//3)
 
        elif self.kind == "bush":
            pygame.draw.circle(surf, tuple(max(0,c-15) for c in self.col1), (sx+2, sy+2), self.r)
            pygame.draw.circle(surf, self.col1, (sx, sy), self.r)
            lighter = tuple(min(255,c+35) for c in self.col1)
            pygame.draw.circle(surf, lighter, (sx-3, sy-4), int(self.r*0.6))
            pygame.draw.circle(surf, lighter, (sx+4, sy-2), int(self.r*0.5))
 
        if self.hp < self.maxhp and self.hp > 0:
            bw = 40
            draw_bar(surf, sx-bw//2, sy-self.r-16, bw, 5, self.hp, self.maxhp, C["green"])
 
    def update(self):
        if not self.alive:
            if self.respawn_ticks > 0: self.respawn_ticks -= 1
            elif self.respawn_ticks == 0:
                self.alive = True; self.hp = self.maxhp; self.respawn_ticks = -1
 
# ══════════════════════════════════════════════════════════════
#  ANIMAL — com comportamento agressivo contra level baixo
# ══════════════════════════════════════════════════════════════
ANIMAL_KINDS = {
    "sheep": dict(col=(240,240,235),col2=(200,200,195),r=14,hp=30,atk=0,spd=70,xp=5,gold=8,
                  name="Ovelha",tame_hp_pct=0.5,resource=("wool",2),min_level_fear=0,aggro_level=99),
    "deer":  dict(col=(180,130, 80),col2=(140, 95,50),r=13,hp=25,atk=5,spd=140,xp=8,gold=12,
                  name="Cervo",tame_hp_pct=0.4,resource=("hide",1),min_level_fear=0,aggro_level=99),
    "wolf":  dict(col=(160,160,165),col2=(110,110,115),r=15,hp=40,atk=8,spd=130,xp=20,gold=18,
                  name="Lobo",tame_hp_pct=0.3,resource=None,min_level_fear=0,aggro_level=4),
    "bear":  dict(col=(140,100, 60),col2=(100, 70,35),r=20,hp=80,atk=15,spd=90,xp=40,gold=35,
                  name="Urso",tame_hp_pct=0.25,resource=None,min_level_fear=0,aggro_level=6),
    "fox":   dict(col=(210,110, 40),col2=(180, 80,20),r=11,hp=20,atk=4,spd=155,xp=10,gold=10,
                  name="Raposa",tame_hp_pct=0.45,resource=("pelt",1),min_level_fear=0,aggro_level=3),
}
 
class Animal:
    TAME_RANGE = 55
 
    def __init__(self, x, y, kind="sheep"):
        cfg = ANIMAL_KINDS[kind]
        self.x = x; self.y = y; self.kind = kind
        self.col = cfg["col"]; self.col2 = cfg["col2"]
        self.r = cfg["r"]; self.name = cfg["name"]
        self.hp = cfg["hp"]; self.maxhp = cfg["hp"]
        self.atk = cfg["atk"]; self.spd = cfg["spd"]
        self.xp = cfg["xp"]; self.gold = cfg["gold"]
        self.tame_hp_pct = cfg["tame_hp_pct"]
        self.resource = cfg["resource"]
        self.aggro_level = cfg["aggro_level"]
        self.alive = True; self.tamed = False; self.owner = None
        self.vx = 0.0; self.vy = 0.0; self.angle = 0.0
        self.atk_timer = 0; self.inv_timer = 0
        self.state = "roam"
        self._roam_x = x; self._roam_y = y
        self._wander(); self.frame = 0
 
    def _wander(self):
        a = random.uniform(0, math.tau); d = random.uniform(60, 220)
        self._roam_x = self.x + math.cos(a)*d; self._roam_y = self.y + math.sin(a)*d
 
    def can_tame(self): return self.hp <= self.maxhp * self.tame_hp_pct
 
    def tame(self, owner):
        self.tamed = True; self.owner = owner
        self.hp = self.maxhp; self.state = "follow"
 
    def update(self, player_x, player_y, enemies, dt, player_level=1):
        if not self.alive: return
        self.frame += 1
        px, py = player_x, player_y
        dp = dist2d(self.x, self.y, px, py)
 
        if self.tamed:
            if dp > 80:
                self.state = "follow"
                self.angle = angle_to(self.x, self.y, px, py)
                spd = self.spd * 1.15 * dt
                self.x += math.cos(self.angle)*spd; self.y += math.sin(self.angle)*spd
            else: self.state = "idle"
            if self.atk > 0 and self.atk_timer <= 0:
                for e in enemies:
                    if not e.alive: continue
                    de = dist2d(self.x, self.y, e.x, e.y)
                    if de < 140:
                        self.angle = angle_to(self.x, self.y, e.x, e.y)
                        spd = self.spd * dt
                        self.x += math.cos(self.angle)*spd; self.y += math.sin(self.angle)*spd
                        if de < self.r + e.r + 8:
                            e.hp -= self.atk; self.atk_timer = 45
                        break
        else:
            # NOVO: animais agressivos atacam jogadores de level baixo
            is_aggressive = (self.atk > 0 and player_level < self.aggro_level)
            if is_aggressive and dp < 280:
                self.state = "attack_player"
            elif not is_aggressive and dp < 200:
                self.state = "flee"
            elif self.state not in ("roam",):
                self.state = "roam"
 
            if self.state == "attack_player":
                self.angle = angle_to(self.x, self.y, px, py)
                spd = self.spd * 1.1 * dt
                self.x += math.cos(self.angle)*spd; self.y += math.sin(self.angle)*spd
            elif self.state == "flee":
                self.angle = angle_to(self.x, self.y, px, py) + math.pi
                spd = self.spd * dt
                self.x += math.cos(self.angle)*spd; self.y += math.sin(self.angle)*spd
            else:
                rdx = self._roam_x - self.x; rdy = self._roam_y - self.y
                rd = math.sqrt(rdx*rdx + rdy*rdy)
                if rd < 12: self._wander()
                else:
                    self.angle = math.atan2(rdy, rdx)
                    spd = self.spd * 0.4 * dt
                    self.x += rdx/rd*spd; self.y += rdy/rd*spd
 
        self.x = clamp(self.x, 30, WORLD_PX-30); self.y = clamp(self.y, 30, WORLD_PX-30)
        if self.atk_timer > 0: self.atk_timer -= 1
        if self.inv_timer > 0: self.inv_timer -= 1
 
    def draw(self, surf, cam_x, cam_y, font_sm, player_level=1):
        if not self.alive: return
        sx = int(self.x - cam_x); sy = int(self.y - cam_y)
        if sx < -50 or sx > SW+50 or sy < -50 or sy > SH+50: return
 
        # indicador de perigo (animais que atacam por level)
        is_aggressive = (self.atk > 0 and not self.tamed and player_level < self.aggro_level)
        if is_aggressive:
            # anel vermelho pulsante
            pulse = int(math.sin(pygame.time.get_ticks()*0.005)*4)
            danger_surf = pygame.Surface((self.r*2+16+pulse, self.r*2+16+pulse), pygame.SRCALPHA)
            pygame.draw.circle(danger_surf, (255,50,50,80),
                               (self.r+8+pulse//2, self.r+8+pulse//2), self.r+7+pulse//2, 3)
            surf.blit(danger_surf, (sx-self.r-8-pulse//2, sy-self.r-8-pulse//2))
 
        shd = pygame.Surface((self.r*2, 6), pygame.SRCALPHA)
        pygame.draw.ellipse(shd, (0,0,0,55), (0,0,self.r*2,6))
        surf.blit(shd, (sx-self.r, sy+self.r-3))
 
        pygame.draw.circle(surf, self.col2, (sx,sy), self.r)
        pygame.draw.circle(surf, self.col,  (sx,sy-2), int(self.r*0.88))
 
        if self.kind == "sheep":
            for i in range(5):
                a = i * math.tau/5
                wx = sx + int(math.cos(a)*self.r*0.65)
                wy = sy + int(math.sin(a)*self.r*0.65) - 2
                pygame.draw.circle(surf, (245,245,240), (wx,wy), int(self.r*0.47))
        elif self.kind == "bear":
            pygame.draw.circle(surf, self.col2, (sx-self.r+3, sy-self.r+3), 7)
            pygame.draw.circle(surf, self.col2, (sx+self.r-3, sy-self.r+3), 7)
            pygame.draw.circle(surf, tuple(min(255,c+15) for c in self.col),(sx-self.r+3, sy-self.r+3),5)
            pygame.draw.circle(surf, tuple(min(255,c+15) for c in self.col),(sx+self.r-3, sy-self.r+3),5)
        elif self.kind == "wolf":
            pygame.draw.ellipse(surf, self.col2, (sx-6, sy, 12, 8))
            pygame.draw.polygon(surf, self.col,[(sx-6,sy-self.r),(sx-10,sy-self.r-10),(sx-2,sy-self.r)])
            pygame.draw.polygon(surf, self.col,[(sx+6,sy-self.r),(sx+10,sy-self.r-10),(sx+2,sy-self.r)])
        elif self.kind == "fox":
            pygame.draw.polygon(surf, self.col,[(sx-8,sy-self.r),(sx-14,sy-self.r-12),(sx-2,sy-self.r)])
            pygame.draw.polygon(surf, self.col,[(sx+8,sy-self.r),(sx+14,sy-self.r-12),(sx+2,sy-self.r)])
            pygame.draw.polygon(surf, (240,240,240),[(sx-8,sy-self.r),(sx-11,sy-self.r-7),(sx-3,sy-self.r)])
            pygame.draw.polygon(surf, (240,240,240),[(sx+8,sy-self.r),(sx+11,sy-self.r-7),(sx+3,sy-self.r)])
        elif self.kind == "deer":
            pygame.draw.line(surf, self.col2, (sx-6, sy-self.r), (sx-10, sy-self.r-12), 2)
            pygame.draw.line(surf, self.col2, (sx-10,sy-self.r-12),(sx-14,sy-self.r-8), 2)
            pygame.draw.line(surf, self.col2, (sx+6, sy-self.r), (sx+10, sy-self.r-12), 2)
            pygame.draw.line(surf, self.col2, (sx+10,sy-self.r-12),(sx+14,sy-self.r-8), 2)
 
        eo = int(self.r*0.28)
        pygame.draw.circle(surf, C["white"], (sx-eo, sy-eo//2), int(self.r*0.22))
        pygame.draw.circle(surf, C["white"], (sx+eo, sy-eo//2), int(self.r*0.22))
        ex = int(math.cos(self.angle)*2)
        pygame.draw.circle(surf, C["black"], (sx-eo+ex, sy-eo//2), int(self.r*0.12))
        pygame.draw.circle(surf, C["black"], (sx+eo+ex, sy-eo//2), int(self.r*0.12))
 
        if self.tamed:
            pygame.draw.circle(surf, C["gold"], (sx,sy), self.r+3, 2)
 
        name_col = C["gold"] if self.tamed else (C["red"] if is_aggressive else C["white"])
        name_surf = font_sm.render(self.name, True, name_col)
        surf.blit(name_surf, (sx - name_surf.get_width()//2, sy - self.r - 20))
        draw_bar(surf, sx-20, sy-self.r-10, 40, 5,
                 self.hp, self.maxhp, (80,210,80) if self.tamed else (200,80,80))
 
        if not self.tamed and self.can_tame():
            badge = font_sm.render("F►domesticar", True, (80,255,120))
            surf.blit(badge, (sx - badge.get_width()//2, sy - self.r - 34))
        elif is_aggressive:
            warn = font_sm.render("⚠ PERIGOSO", True, (255, 80, 80))
            surf.blit(warn, (sx - warn.get_width()//2, sy - self.r - 34))
 
# ══════════════════════════════════════════════════════════════
#  INIMIGO — visualmente melhorado
# ══════════════════════════════════════════════════════════════
ENEMY_KINDS = {
    "goblin":   dict(col=(220,50,50),  col2=(160,20,20),  hp=22, atk=6,  spd=100,r=13,xp=15,gold=10,name="Goblin"),
    "orc":      dict(col=(60,170,70),  col2=(35,120,40),  hp=55, atk=15, spd=60, r=18,xp=40,gold=28,name="Orc"),
    "spider":   dict(col=(155,40,200), col2=(90,10,140),  hp=16, atk=10, spd=125,r=11,xp=12,gold=8, name="Aranha"),
    "skeleton": dict(col=(230,230,210),col2=(180,180,160),hp=30, atk=8,  spd=80, r=14,xp=20,gold=14,name="Esqueleto"),
    "boss":     dict(col=(180,20,200), col2=(100,0,120),  hp=280,atk=25, spd=65, r=28,xp=200,gold=200,name="★CHEFE★"),
}
 
class Enemy:
    def __init__(self, x, y, kind="goblin"):
        cfg = ENEMY_KINDS[kind]
        self.x = x; self.y = y; self.kind = kind
        self.col = cfg["col"]; self.col2 = cfg["col2"]
        self.r = cfg["r"]; self.name = cfg["name"]
        self.hp = cfg["hp"]; self.maxhp = cfg["hp"]
        self.atk = cfg["atk"]; self.spd = cfg["spd"]
        self.xp = cfg["xp"]; self.gold = cfg["gold"]
        self.alive = True; self.vx = 0.0; self.vy = 0.0
        self.angle = 0.0; self.atk_timer = 0; self.inv_timer = 0
        self.state = "roam"; self._roam_x = x; self._roam_y = y
        self._wander(); self.frame = 0
 
    def _wander(self):
        a = random.uniform(0, math.tau); d = random.uniform(80, 250)
        self._roam_x = clamp(self.x + math.cos(a)*d, 50, WORLD_PX-50)
        self._roam_y = clamp(self.y + math.sin(a)*d, 50, WORLD_PX-50)
 
    def update(self, player, dt):
        if not self.alive: return
        self.frame += 1
        dp = dist2d(self.x, self.y, player.x, player.y)
        self.angle = angle_to(self.x, self.y, player.x, player.y)
        self.state = "chase" if dp < 300 else "roam"
        if self.state == "chase":
            spd = self.spd * dt
            self.x += math.cos(self.angle)*spd; self.y += math.sin(self.angle)*spd
        else:
            rdx = self._roam_x - self.x; rdy = self._roam_y - self.y
            rd = math.sqrt(rdx*rdx + rdy*rdy)
            if rd < 10: self._wander()
            else:
                spd = self.spd * 0.45 * dt
                self.x += rdx/rd*spd; self.y += rdy/rd*spd
        self.x = clamp(self.x,30,WORLD_PX-30); self.y = clamp(self.y,30,WORLD_PX-30)
        if self.atk_timer > 0: self.atk_timer -= 1
        if self.inv_timer > 0: self.inv_timer -= 1
 
    def draw(self, surf, cam_x, cam_y, font_sm):
        if not self.alive: return
        sx = int(self.x - cam_x); sy = int(self.y - cam_y)
        if sx < -60 or sx > SW+60 or sy < -60 or sy > SH+60: return
 
        shd = pygame.Surface((self.r*2+4, 8), pygame.SRCALPHA)
        pygame.draw.ellipse(shd, (0,0,0,65), (0,0,self.r*2+4,8))
        surf.blit(shd, (sx-self.r-2, sy+self.r-4))
 
        # corpo com borda para profundidade
        pygame.draw.circle(surf, tuple(max(0,c-40) for c in self.col2),(sx+2,sy+2),self.r)
        pygame.draw.circle(surf, self.col2, (sx,sy), self.r)
        pygame.draw.circle(surf, self.col,  (sx,sy-2), int(self.r*0.87))
 
        if self.kind == "boss":
            t = pygame.time.get_ticks()
            pulse = int(math.sin(t*0.004)*5)
            pygame.draw.circle(surf, (220,0,220), (sx,sy), self.r+6+pulse, 2)
            pygame.draw.circle(surf, (255,100,255), (sx,sy), self.r+3, 1)
 
        if self.kind == "goblin":
            pygame.draw.polygon(surf, self.col, [(sx-5,sy-self.r),(sx-8,sy-self.r-9),(sx-1,sy-self.r)])
            pygame.draw.polygon(surf, self.col, [(sx+5,sy-self.r),(sx+8,sy-self.r-9),(sx+1,sy-self.r)])
        elif self.kind == "spider":
            for i in range(4):
                a1 = -math.pi/4 + i*math.pi/6; a2 = math.pi/4 + i*math.pi/6
                pygame.draw.line(surf,self.col,(sx,sy),(sx+int(math.cos(a1)*self.r*1.5),sy+int(math.sin(a1)*self.r*1.5)),2)
                pygame.draw.line(surf,self.col,(sx,sy),(sx+int(math.cos(-a1)*self.r*1.5),sy+int(math.sin(-a1)*self.r*1.5)),2)
        elif self.kind == "skeleton":
            for i in range(-2,3):
                pygame.draw.line(surf,(210,210,190),(sx-self.r+3,sy+i*4),(sx+self.r-3,sy+i*4),1)
        elif self.kind == "orc":
            pygame.draw.circle(surf, tuple(max(0,c-20) for c in self.col),(sx-6,sy+self.r-3),5)
            pygame.draw.circle(surf, tuple(max(0,c-20) for c in self.col),(sx+6,sy+self.r-3),5)
 
        eo = int(self.r*0.3)
        pygame.draw.circle(surf, C["white"], (sx-eo,sy-eo//2), int(self.r*0.24))
        pygame.draw.circle(surf, C["white"], (sx+eo,sy-eo//2), int(self.r*0.24))
        ex = int(math.cos(self.angle)*2)
        pygame.draw.circle(surf, C["black"], (sx-eo+ex,sy-eo//2), int(self.r*0.12))
        pygame.draw.circle(surf, C["black"], (sx+eo+ex,sy-eo//2), int(self.r*0.12))
 
        bw = self.r*2+8
        draw_bar(surf, sx-bw//2, sy-self.r-15, bw, 7, self.hp, self.maxhp, C["red"])
        if self.kind == "boss":
            ns = font_sm.render(self.name, True, (255,100,255))
            surf.blit(ns, (sx-ns.get_width()//2, sy-self.r-30))
 
# ══════════════════════════════════════════════════════════════
#  JOGADOR — visualmente melhorado + power-ups
# ══════════════════════════════════════════════════════════════
class Player:
    def __init__(self, x=None, y=None):
        self.x = float(x or WORLD_PX//2); self.y = float(y or WORLD_PX//2)
        self.r = 19; self.speed = 215
        self.hp = 100; self.maxhp = 100
        self.xp = 0; self.level = 1
        self.gold = 50; self.wood = 0; self.gems = 0
        self.weapon_key = "sword"
        self.unlocked_weapons = {"sword", "axe", "magic"}
        self.cooldowns = {k: 0 for k in WEAPONS}
        self.inv_timer = 0; self.dmg_flash = 0
        self.kills: dict = {}; self.resources: dict = {}
        self.hat_col = (50, 50, 190); self.shirt_col = (70, 70, 220)
        self.skin_col = (255, 218, 178); self.angle = 0.0; self.atk_anim = 0
        # power-up stats
        self.damage_bonus = 1.0   # multiplicador de dano
 
    @property
    def weapon(self): return WEAPONS[self.weapon_key]
 
    def xp_needed(self): return self.level * 30
 
    def try_level_up(self):
        rewards = []
        while self.xp >= self.xp_needed():
            self.xp -= self.xp_needed()
            self.level += 1
            self.maxhp += 15; self.hp = self.maxhp
            # aplica recompensa de nível
            if self.level in LEVEL_REWARDS:
                r = LEVEL_REWARDS[self.level]
                if r["type"] == "weapon":
                    self.unlocked_weapons.add(r["key"])
                    rewards.append(r["msg"])
                elif r["type"] == "powerup":
                    if r["stat"] == "speed":   self.speed += r["val"]
                    elif r["stat"] == "maxhp": self.maxhp += r["val"]; self.hp = self.maxhp
                    elif r["stat"] == "damage":self.damage_bonus += r["val"]
                    rewards.append(r["msg"])
            else:
                rewards.append(f"NÍVEL {self.level}! HP máx +15!")
        return rewards
 
    def update_movement(self, keys, dt, obstacles):
        mvx = mvy = 0
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:  mvx -= 1
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]: mvx += 1
        if keys[pygame.K_w] or keys[pygame.K_UP]:    mvy -= 1
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:  mvy += 1
        if mvx and mvy: mvx *= 0.7071; mvy *= 0.7071
        spd = self.speed * dt
        nx = self.x + mvx * spd; ny = self.y + mvy * spd
        for obj in obstacles:
            if not obj.alive: continue
            dx = nx-obj.x; dy = ny-obj.y
            d = math.sqrt(dx*dx+dy*dy); mn = self.r+obj.r
            if d < mn and d > 0.001:
                nx += dx/d*(mn-d); ny += dy/d*(mn-d)
        self.x = clamp(nx, self.r, WORLD_PX-self.r)
        self.y = clamp(ny, self.r, WORLD_PX-self.r)
        if self.inv_timer  > 0: self.inv_timer  -= 1
        if self.dmg_flash  > 0: self.dmg_flash  -= 1
        if self.atk_anim   > 0: self.atk_anim   -= 1
        for k in self.cooldowns:
            if self.cooldowns[k] > 0: self.cooldowns[k] -= 1
 
    def take_damage(self, amount):
        if self.inv_timer > 0: return
        self.hp -= amount; self.inv_timer = 55; self.dmg_flash = 12
 
    def draw(self, surf, cam_x, cam_y):
        sx = int(self.x - cam_x); sy = int(self.y - cam_y)
        shd = pygame.Surface((self.r*2+4, 8), pygame.SRCALPHA)
        pygame.draw.ellipse(shd, (0,0,0,75), (0,0,self.r*2+4,8))
        surf.blit(shd, (sx-self.r-2, sy+self.r-4))
 
        if self.dmg_flash > 0:
            fl = pygame.Surface((self.r*3, self.r*3), pygame.SRCALPHA)
            pygame.draw.circle(fl, (255,40,40,130), (self.r+5,self.r+5), self.r+4)
            surf.blit(fl, (sx-self.r-5, sy-self.r-5))
 
        # corpo com profundidade
        pygame.draw.circle(surf, tuple(max(0,c-40) for c in self.shirt_col),(sx+2,sy+2),self.r)
        pygame.draw.circle(surf, tuple(max(0,c-30) for c in self.shirt_col),(sx,sy),self.r)
        pygame.draw.circle(surf, self.shirt_col, (sx,sy-2), int(self.r*0.88))
        # destaque no topo
        pygame.draw.circle(surf, tuple(min(255,c+25) for c in self.shirt_col),(sx-4,sy-6),int(self.r*0.4))
 
        # cabeça
        pygame.draw.circle(surf, tuple(max(0,c-15) for c in self.skin_col),(sx+1,sy-self.r+4),int(self.r*0.62))
        pygame.draw.circle(surf, self.skin_col, (sx,sy-self.r+2), int(self.r*0.6))
 
        # chapéu
        hw = int(self.r*1.35); hh = int(self.r*0.52)
        pygame.draw.rect(surf, tuple(max(0,c-30) for c in self.hat_col),(sx-hw//2+1,sy-self.r-1,hw,hh))
        pygame.draw.rect(surf, self.hat_col, (sx-hw//2, sy-self.r-2, hw, hh))
        pygame.draw.rect(surf, tuple(min(255,c+20) for c in self.hat_col),(sx-hw//2+3,sy-self.r-7,hw-6,6))
 
        # aura de level alto
        if self.level >= 5:
            t = pygame.time.get_ticks()
            aura_alpha = 60 + int(math.sin(t*0.004)*30)
            aura_col = (100,100,255) if self.level < 8 else (200,80,255)
            aura = pygame.Surface((self.r*3, self.r*3), pygame.SRCALPHA)
            pygame.draw.circle(aura, (*aura_col, aura_alpha),(self.r+5,self.r+5),self.r+4,3)
            surf.blit(aura, (sx-self.r-5, sy-self.r-5))
 
        # olhos
        eo = int(self.r*0.25); base_ey = sy - self.r + 6
        ex = int(math.cos(self.angle)*3); ey_off = int(math.sin(self.angle)*3)
        for sign in (-1, 1):
            pygame.draw.circle(surf, C["white"], (sx+sign*5, base_ey), 4)
            pygame.draw.circle(surf, (30,30,120), (sx+sign*5+ex, base_ey+ey_off), 2)
 
        self._draw_weapon(surf, sx, sy)
 
        if self.atk_anim > 0:
            w = self.weapon
            asurf = pygame.Surface((SW, SH), pygame.SRCALPHA)
            pygame.draw.arc(asurf, (*w.color, 55),
                (SW//2-w.range_px, SH//2-w.range_px, w.range_px*2, w.range_px*2),
                self.angle - w.arc_rad/2, self.angle + w.arc_rad/2,
                max(2, self.atk_anim*3))
            surf.blit(asurf, (-int(self.x-cam_x-SW//2), -int(self.y-cam_y-SH//2)))
 
    def _draw_weapon(self, surf, sx, sy):
        w = self.weapon; tip = self.r + 8
        tx = sx + int(math.cos(self.angle)*tip); ty = sy + int(math.sin(self.angle)*tip)
        t = pygame.time.get_ticks()
 
        if self.weapon_key == "sword":
            end = (tx+int(math.cos(self.angle)*26), ty+int(math.sin(self.angle)*26))
            pygame.draw.line(surf, (120,120,140), (tx+1,ty+1), (end[0]+1,end[1]+1), 4)
            pygame.draw.line(surf, w.color, (tx,ty), end, 4)
            pygame.draw.circle(surf, (255,255,255), end, 3)
            pa = self.angle + math.pi/2
            gx = sx+int(math.cos(self.angle)*self.r); gy = sy+int(math.sin(self.angle)*self.r)
            pygame.draw.line(surf, (160,100,40),(gx+int(math.cos(pa)*10),gy+int(math.sin(pa)*10)),(gx-int(math.cos(pa)*10),gy-int(math.sin(pa)*10)),3)
        elif self.weapon_key == "axe":
            end = (tx+int(math.cos(self.angle)*20), ty+int(math.sin(self.angle)*20))
            pygame.draw.line(surf, (100,70,40), (tx+1,ty+1), (end[0]+1,end[1]+1), 6)
            pygame.draw.line(surf, (150,100,60), (tx,ty), end, 5)
            pygame.draw.circle(surf, (80,130,150), end, 12)
            pygame.draw.circle(surf, (100,155,180), end, 8)
        elif self.weapon_key == "magic":
            alpha = 80 + int(math.sin(t*0.01)*40)
            pulse = pygame.Surface((22,22), pygame.SRCALPHA)
            pygame.draw.circle(pulse, (*w.color, alpha), (11,11), 11)
            surf.blit(pulse, (tx-11,ty-11))
            pygame.draw.circle(surf, w.color, (tx,ty), 9)
            pygame.draw.circle(surf, (220,180,255),(tx,ty),5)
        elif self.weapon_key == "spear":
            end = (tx+int(math.cos(self.angle)*40), ty+int(math.sin(self.angle)*40))
            pygame.draw.line(surf, (130,130,100),(tx,ty),end,3)
            tip2 = (end[0]+int(math.cos(self.angle)*12), end[1]+int(math.sin(self.angle)*12))
            pygame.draw.line(surf, (200,210,255),(end[0]-1,end[1]-1),(tip2[0]-1,tip2[1]-1),5)
            pygame.draw.line(surf, w.color, end, tip2, 4)
        elif self.weapon_key == "bow":
            pa = self.angle + math.pi/2
            b1 = (tx+int(math.cos(pa)*14), ty+int(math.sin(pa)*14))
            b2 = (tx-int(math.cos(pa)*14), ty-int(math.sin(pa)*14))
            pygame.draw.arc(surf, (130,100,50), (tx-16,ty-16,32,32), self.angle-1.2, self.angle+1.2, 3)
            pygame.draw.line(surf,(220,220,200),b1,b2,1)
        elif self.weapon_key == "thunder":
            for i in range(3):
                a_off = random.uniform(-0.2,0.2)
                end_t = (tx+int(math.cos(self.angle+a_off)*30), ty+int(math.sin(self.angle+a_off)*30))
                pygame.draw.line(surf,(60,120,255),(tx,ty),end_t,2)
            pygame.draw.circle(surf,(100,180,255),(tx,ty),8)
            glow = pygame.Surface((22,22),pygame.SRCALPHA)
            pygame.draw.circle(glow,(80,160,255,100),(11,11),11)
            surf.blit(glow,(tx-11,ty-11))
        elif self.weapon_key == "flail":
            chain_end = (tx+int(math.cos(self.angle+math.sin(t*0.01)*0.5)*28),
                         ty+int(math.sin(self.angle+math.sin(t*0.01)*0.5)*28))
            pygame.draw.line(surf,(120,100,60),(tx,ty),chain_end,2)
            pygame.draw.circle(surf,(160,130,50),chain_end,11)
            pygame.draw.circle(surf,(200,170,70),chain_end,8)
        elif self.weapon_key == "darkblade":
            end = (tx+int(math.cos(self.angle)*30), ty+int(math.sin(self.angle)*30))
            pygame.draw.line(surf,(40,10,60),(tx+1,ty+1),(end[0]+1,end[1]+1),5)
            pygame.draw.line(surf,w.color,(tx,ty),end,4)
            glow = pygame.Surface((20,20),pygame.SRCALPHA)
            alpha2 = 70+int(math.sin(t*0.008)*30)
            pygame.draw.circle(glow,(*w.color,alpha2),(10,10),10)
            surf.blit(glow,(end[0]-10,end[1]-10))
 
# ══════════════════════════════════════════════════════════════
#  HUD — melhorado
# ══════════════════════════════════════════════════════════════
class HUD:
    def draw(self, surf, player: Player, tamed: List[Animal], font, font_sm, font_lg):
        hud_bg = pygame.Surface((SW, 68), pygame.SRCALPHA)
        hud_bg.fill((10,16,10,220))
        surf.blit(hud_bg, (0,0))
 
        # HP com gradiente de cor
        hp_pct = player.hp / max(player.maxhp, 1)
        hp_col = (int(lerp(210,80,hp_pct)),int(lerp(30,200,hp_pct)),30)
        draw_text(surf, font_sm, "HP", 12, 7, C["red"])
        draw_bar(surf, 10, 24, 200, 15, player.hp, player.maxhp, hp_col, (30,10,10),(80,30,30))
        draw_text(surf, font_sm, f"{max(0,player.hp)}/{player.maxhp}", 14, 26, (255,200,200))
 
        draw_bar(surf, 10, 44, 200, 8, player.xp, player.xp_needed(), (40,120,230),(15,20,40),(30,50,80))
        draw_text(surf, font_sm, f"Nv.{player.level}  XP {player.xp}/{player.xp_needed()}", 12, 43, (140,190,255))
 
        resources = [("Ouro", player.gold, C["gold"]), ("Madeir", player.wood, (160,110,60)), ("Gemas", player.gems, (100,180,255))]
        rx = 230
        for label, val, col in resources:
            pygame.draw.rect(surf, (20,25,20), (rx-4, 8, 84, 22), border_radius=4)
            draw_text(surf, font_sm, f"{label}:{val}", rx, 10, col)
            rx += 92
 
        # Power-up indicators
        if player.damage_bonus > 1.0:
            draw_text(surf, font_sm, f"DMG x{player.damage_bonus:.2f}", 510, 10, (255,140,60))
        if player.speed > 215:
            draw_text(surf, font_sm, f"VEL +{player.speed-215:.0f}", 510, 28, (80,255,180))
 
        # Hotbar armas
        unlocked_list = [k for k in WEAPONS if k in player.unlocked_weapons]
        slot_w = 56; gap = 6
        total_w = len(unlocked_list)*slot_w + (len(unlocked_list)-1)*gap
        hx = SW//2 - total_w//2; hy = SH - slot_w - 10
        pygame.draw.rect(surf, (15,20,15), (hx-10,hy-8,total_w+20,slot_w+16), border_radius=12)
        pygame.draw.rect(surf, (40,50,40), (hx-10,hy-8,total_w+20,slot_w+16), 1, border_radius=12)
 
        for i, wk in enumerate(unlocked_list):
            wcfg = WEAPONS[wk]
            sx2 = hx + i*(slot_w+gap); active = player.weapon_key == wk
            bg = (55,60,95) if active else (25,30,35)
            pygame.draw.rect(surf, bg, (sx2,hy,slot_w,slot_w), border_radius=8)
            border_col = C["gold"] if active else (50,60,50)
            pygame.draw.rect(surf, border_col, (sx2,hy,slot_w,slot_w), 2, border_radius=8)
            draw_text(surf, font, wcfg.icon, sx2+slot_w//2-9, hy+slot_w//2-11, wcfg.color)
            draw_text(surf, font_sm, wcfg.name[:6], sx2+slot_w//2-font_sm.size(wcfg.name[:6])[0]//2, hy+slot_w-14, C["white"], shadow=False)
            draw_text(surf, font_sm, str(wcfg.key), sx2+3, hy+2, (150,160,150), shadow=False)
            cd = player.cooldowns[wk]
            if cd > 0:
                frac = cd / wcfg.cooldown
                ol = pygame.Surface((slot_w, slot_w), pygame.SRCALPHA)
                ol.fill((0,0,0,int(175*frac))); surf.blit(ol, (sx2,hy))
                draw_text(surf, font_sm, f"{cd/FPS:.1f}s", sx2+slot_w//2-12, hy+slot_w//2-7, (255,200,100))
 
        # Animais domesticados
        ay_start = SH - 70; ax_start = SW - 12
        for i, an in enumerate(tamed):
            ax = ax_start - (i+1)*54
            pygame.draw.circle(surf, an.col2, (ax+20,ay_start+20), 18)
            pygame.draw.circle(surf, an.col,  (ax+20,ay_start+18), 15)
            pygame.draw.circle(surf, C["gold"],(ax+20,ay_start+20), 18, 2)
            draw_text(surf, font_sm, an.name[:6], ax+20-font_sm.size(an.name[:6])[0]//2, ay_start+39, (200,255,160), shadow=False)
            draw_bar(surf, ax+2, ay_start+53, 36, 4, an.hp, an.maxhp, C["green"])
 
        draw_text(surf, font_sm, f"ANIMAIS {len(tamed)}/{MAX_TAMED}", SW-105, SH-86, C["gold"])
 
# ══════════════════════════════════════════════════════════════
#  MAPA
# ══════════════════════════════════════════════════════════════
class WorldMap:
    def __init__(self, seed=42):
        self.rng = random.Random(seed); self.scenery: List[SceneryObject] = []
        self._generate()
 
    def _generate(self):
        center = WORLD_PX//2
        counts = {"tree": 320, "rock": 140, "bush": 90}
        for kind, n in counts.items():
            for _ in range(n):
                for _attempt in range(8):
                    x = self.rng.randint(80,WORLD_PX-80); y = self.rng.randint(80,WORLD_PX-80)
                    if dist2d(x,y,center,center) < 150: continue
                    ok = all(dist2d(x,y,o.x,o.y) >= o.r*2+10 for o in self.scenery)
                    if ok: self.scenery.append(SceneryObject(x,y,kind)); break
 
    def update(self):
        for obj in self.scenery: obj.update()
 
    def draw(self, surf, cam_x, cam_y):
        tx0 = int(cam_x//TILE)-1; ty0 = int(cam_y//TILE)-1
        tx1 = tx0+SW//TILE+3;     ty1 = ty0+SH//TILE+3
        for ty in range(ty0,ty1):
            for tx in range(tx0,tx1):
                surf.blit(make_tile(tx,ty),(tx*TILE-cam_x,ty*TILE-cam_y))
        pygame.draw.rect(surf,(200,50,50),(int(-cam_x),int(-cam_y),WORLD_PX,WORLD_PX),6)
        visible = [o for o in self.scenery if o.alive and -80<o.x-cam_x<SW+80 and -80<o.y-cam_y<SH+80]
        visible.sort(key=lambda o: o.y)
        for obj in visible: obj.draw(surf,cam_x,cam_y)
 
    def solid_objects(self): return [o for o in self.scenery if o.kind != "bush"]
 
# ══════════════════════════════════════════════════════════════
#  MINIMAP
# ══════════════════════════════════════════════════════════════
class Minimap:
    W = 120; H = 120
 
    def draw(self, surf, player, enemies, animals, tamed_list, scenery):
        x = SW-self.W-8; y = 68
        mm = pygame.Surface((self.W, self.H))
        mm.fill((10,18,10))
        sx = self.W/WORLD_PX; sy = self.H/WORLD_PX
        for o in scenery:
            if not o.alive: continue
            col = (30,100,30) if o.kind=="tree" else (120,120,120)
            mm.set_at((clamp(int(o.x*sx),0,self.W-1),clamp(int(o.y*sy),0,self.H-1)),col)
        for an in animals:
            if not an.alive: continue
            col = C["gold"] if an.tamed else (180,130,60)
            px2 = clamp(int(an.x*sx),0,self.W-1); py2 = clamp(int(an.y*sy),0,self.H-1)
            pygame.draw.rect(mm,col,(px2-1,py2-1,3,3))
        for e in enemies:
            if not e.alive: continue
            ex2 = clamp(int(e.x*sx),0,self.W-1); ey2 = clamp(int(e.y*sy),0,self.H-1)
            pygame.draw.rect(mm,C["red"],(ex2-1,ey2-1,3,3))
        ppx = clamp(int(player.x*sx),0,self.W-1); ppy = clamp(int(player.y*sy),0,self.H-1)
        pygame.draw.rect(mm,(80,180,255),(ppx-2,ppy-2,5,5))
        pygame.draw.rect(mm,(140,160,140),(0,0,self.W,self.H),1)
        surf.blit(mm,(x,y))
 
# ══════════════════════════════════════════════════════════════
#  SISTEMA DE MENSAGENS
# ══════════════════════════════════════════════════════════════
class MessageSystem:
    def __init__(self):
        self._queue: List[Tuple] = []
 
    def show(self, text, duration=150, col=None):
        col = col or C["gold"]
        self._queue.append([text, duration, col])
 
    def update(self):
        for msg in self._queue[:]:
            msg[1] -= 1
            if msg[1] <= 0: self._queue.remove(msg)
 
    def draw(self, surf, font):
        base_y = SH - 130
        for i, (text, timer, col) in enumerate(self._queue[-3:]):
            alpha = min(255, timer * 8)
            ms = font.render(text, True, col)
            ms.set_alpha(alpha)
            bg = pygame.Surface((ms.get_width()+20, ms.get_height()+12), pygame.SRCALPHA)
            bg.fill((0,0,0,130))
            bx = SW//2 - ms.get_width()//2 - 10
            by = base_y - i * 38
            surf.blit(bg, (bx, by))
            surf.blit(ms, (bx+10, by+6))
 
# ══════════════════════════════════════════════════════════════
#  LEVEL UP OVERLAY
# ══════════════════════════════════════════════════════════════
class LevelUpOverlay:
    def __init__(self):
        self.active = False; self.timer = 0; self.level = 1; self.rewards = []
 
    def show(self, level, rewards):
        self.active = True; self.timer = 200; self.level = level; self.rewards = rewards
 
    def update(self):
        if self.timer > 0: self.timer -= 1
        else: self.active = False
 
    def draw(self, surf, font, font_sm, font_lg):
        if not self.active: return
        alpha = min(220, self.timer * 3) if self.timer < 80 else 220
        t = pygame.time.get_ticks()
        scale = 1.0 + math.sin(t*0.008)*0.03 if self.timer > 60 else 1.0
 
        ov = pygame.Surface((SW, SH), pygame.SRCALPHA)
        ov.fill((0,0,0,int(alpha*0.4)))
        surf.blit(ov,(0,0))
 
        panel_w, panel_h = 440, 200 + len(self.rewards)*32
        px = SW//2 - panel_w//2; py = SH//2 - panel_h//2
        panel = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        panel.fill((20,30,20,210))
        pygame.draw.rect(panel, C["gold"], (0,0,panel_w,panel_h), 3, border_radius=16)
        surf.blit(panel, (px,py))
 
        # título pulsante
        pulse_col = (255, int(200+math.sin(t*0.01)*50), 50)
        draw_text(surf, font_lg, f"NÍVEL {self.level}!", SW//2, py+18, pulse_col, center=True)
        draw_text(surf, font, "RECOMPENSAS:", SW//2, py+72, (200,200,100), center=True)
 
        for i, rwd in enumerate(self.rewards):
            col = (80,255,160) if "DESBL" in rwd or "Power" in rwd else (220,220,180)
            draw_text(surf, font_sm, rwd, SW//2, py+100+i*32, col, center=True)
 
        draw_text(surf, font_sm, "Continue jogando...", SW//2, py+panel_h-28, (120,140,120), center=True)
 
# ══════════════════════════════════════════════════════════════
#  JOGO PRINCIPAL
# ══════════════════════════════════════════════════════════════
class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption(TITLE)
        self.screen = pygame.display.set_mode((SW, SH))
        self.clock  = pygame.time.Clock()
        self.font_lg = pygame.font.SysFont("Consolas", 42, bold=True)
        self.font    = pygame.font.SysFont("Consolas", 22, bold=True)
        self.font_sm = pygame.font.SysFont("Consolas", 15, bold=True)
        self.camera   = Camera()
        self.world    = WorldMap()
        self.hud      = HUD()
        self.minimap  = Minimap()
        self.messages = MessageSystem()
        self.lvl_overlay = LevelUpOverlay()
        self.player   = Player()
        self.enemies: List[Enemy]    = []
        self.animals: List[Animal]   = []
        self.projectiles: List[Projectile] = []
        self.particles: List[Particle] = []
        self.dmg_nums: List[DamageNumber] = []
        self.paused = False; self.dead = False; self.running = True
        self._spawn_initial()
        self.messages.show("WASD=mover | Click=atacar | F=domesticar | 1-8=arma", 240)
 
    def _spawn_initial(self):
        self._spawn_enemies(18, include_boss=True)
        self._spawn_animals(25)
 
    def _spawn_enemies(self, n, include_boss=False):
        kinds = ["goblin","orc","spider","skeleton"]; weights = [50,20,25,5]
        for _ in range(n):
            a = random.uniform(0,math.tau); d = random.uniform(350,WORLD_PX*0.42)
            x = clamp(WORLD_PX//2+math.cos(a)*d,80,WORLD_PX-80)
            y = clamp(WORLD_PX//2+math.sin(a)*d,80,WORLD_PX-80)
            self.enemies.append(Enemy(x,y,random.choices(kinds,weights)[0]))
        if include_boss: self.enemies.append(Enemy(WORLD_PX-250,WORLD_PX-250,"boss"))
 
    def _spawn_animals(self, n):
        kinds = list(ANIMAL_KINDS.keys()); weights = [30,25,20,15,10]
        for _ in range(n):
            a = random.uniform(0,math.tau); d = random.uniform(200,WORLD_PX*0.45)
            x = clamp(WORLD_PX//2+math.cos(a)*d,80,WORLD_PX-80)
            y = clamp(WORLD_PX//2+math.sin(a)*d,80,WORLD_PX-80)
            self.animals.append(Animal(x,y,random.choices(kinds,weights)[0]))
 
    @property
    def tamed_animals(self): return [a for a in self.animals if a.tamed and a.alive]
 
    def do_attack(self, mx, my):
        w = self.player.weapon
        if self.player.cooldowns[self.player.weapon_key] > 0: return
        self.player.cooldowns[self.player.weapon_key] = w.cooldown
        self.player.atk_anim = 10
 
        if w.special and w.proj_speed > 0:
            a = angle_to(self.player.x, self.player.y,
                         self.player.x+(mx-SW//2), self.player.y+(my-SH//2))
            proj = Projectile(self.player.x, self.player.y, a, w)
            proj.wkey = self.player.weapon_key
            self.projectiles.append(proj)
            self._spawn_parts(self.player.x, self.player.y, w.part_col, 8, 2.5, 22, kind="ring")
            return
 
        hit = False
        for e in self.enemies:
            if not e.alive: continue
            d = dist2d(self.player.x, self.player.y, e.x, e.y)
            if d <= w.range_px + e.r:
                ang_diff = abs(math.atan2(e.y-self.player.y, e.x-self.player.x) - self.player.angle)
                in_arc = math.tau - w.arc_rad < 6.4 or min(ang_diff, math.tau-ang_diff) < w.arc_rad/2
                if in_arc:
                    base_dmg = random.randint(w.dmg_min, w.dmg_max)
                    dmg = int(base_dmg * self.player.damage_bonus)
                    e.hp -= dmg; e.inv_timer = 15; hit = True
                    self.dmg_nums.append(DamageNumber(e.x, e.y-20, f"-{dmg}", (255,90,90)))
                    self._spawn_parts(e.x, e.y, w.part_col, 10)
                    self.camera.add_shake(3)
                    if e.hp <= 0:
                        e.alive = False
                        self.player.xp += e.xp; self.player.gold += e.gold
                        self.player.kills[e.kind] = self.player.kills.get(e.kind,0)+1
                        self._spawn_parts(e.x, e.y, C["gold"], 18, 4, 55, kind="star")
                        self.messages.show(f"{e.name} derrotado! +{e.gold} ouro +{e.xp}XP", col=(220,200,80))
 
        if self.player.weapon_key in ("axe","sword","spear","flail","darkblade"):
            for obj in self.world.scenery:
                if not obj.alive or obj.kind=="bush": continue
                d = dist2d(self.player.x, self.player.y, obj.x, obj.y)
                if d <= w.range_px + obj.r:
                    obj.hp -= 1; hit = True
                    self._spawn_parts(obj.x,obj.y,(139,100,60) if obj.kind=="tree" else (160,160,160),5,2)
                    if obj.hp <= 0:
                        obj.alive = False; obj.respawn_ticks = FPS*20
                        if obj.kind == "tree":
                            gained = random.randint(2,5); self.player.wood += gained
                            self.messages.show(f"Arvore cortada! +{gained} madeira", col=(160,110,60))
                        elif obj.kind == "rock":
                            gained = random.randint(1,3); self.player.gems += gained
                            self.messages.show(f"Rocha destruida! +{gained} gemas", col=(100,180,255))
 
        if not hit:
            self._spawn_parts(self.player.x+math.cos(self.player.angle)*40,
                              self.player.y+math.sin(self.player.angle)*40,
                              C["white"], 4, 1.5, 18)
 
    def try_tame_nearest(self):
        if len(self.tamed_animals) >= MAX_TAMED:
            self.messages.show(f"Maximo de {MAX_TAMED} animais atingido!"); return
        best = None; best_d = Animal.TAME_RANGE
        for an in self.animals:
            if an.tamed or not an.alive: continue
            d = dist2d(self.player.x, self.player.y, an.x, an.y)
            if d < best_d and an.can_tame(): best = an; best_d = d
        if best:
            best.tame(self.player)
            self._spawn_parts(best.x, best.y, C["gold"], 18, 4, 55, kind="star")
            self.messages.show(f"{best.name} domesticado!", col=(80,255,160))
        else:
            self.messages.show("Nenhum animal domesticavel proximo. (reduza o HP primeiro!)")
 
    def _spawn_parts(self, x, y, col, n=8, spd=3, life=35, r=3, kind="dot"):
        for _ in range(min(n, MAX_PARTICLES - len(self.particles))):
            self.particles.append(Particle(x,y,col,spd,life,r,kind=kind))
 
    def update(self, dt):
        if self.paused or self.dead: return
        keys = pygame.key.get_pressed()
        obstacles = self.world.solid_objects()
        self.player.update_movement(keys, dt, obstacles)
        mx, my = pygame.mouse.get_pos()
        self.player.angle = math.atan2(my-SH//2, mx-SW//2)
        self.camera.follow(self.player.x, self.player.y, dt)
        self.lvl_overlay.update()
 
        # level up
        rewards = self.player.try_level_up()
        if rewards:
            all_msgs = [f"NIVEL {self.player.level}! HP max +15!"] + rewards
            self.lvl_overlay.show(self.player.level, all_msgs)
            self._spawn_parts(self.player.x, self.player.y, C["gold"], 30, 5, 70, kind="star")
            self.camera.add_shake(6)
            if self.player.level % 4 == 0: self._spawn_enemies(5)
 
        for e in self.enemies:
            e.update(self.player, dt)
            if not e.alive: continue
            d = dist2d(self.player.x, self.player.y, e.x, e.y)
            if d < self.player.r+e.r+5 and e.atk_timer <= 0:
                self.player.take_damage(e.atk); e.atk_timer = 45; self.camera.add_shake(5)
                self.dmg_nums.append(DamageNumber(self.player.x, self.player.y-30, f"-{e.atk}",(255,50,50)))
                if self.player.hp <= 0: self.dead = True; return
 
        if sum(1 for e in self.enemies if e.alive) < 8: self._spawn_enemies(4)
 
        alive_enemies_list = [e for e in self.enemies if e.alive]
        for an in self.animals:
            an.update(self.player.x, self.player.y, alive_enemies_list, dt, self.player.level)
            if not an.alive: continue
            d = dist2d(self.player.x, self.player.y, an.x, an.y)
            if not an.tamed and an.atk > 0 and d < self.player.r+an.r+4 and an.state == "attack_player":
                if an.atk_timer <= 0:
                    self.player.take_damage(an.atk)
                    an.atk_timer = 55
                    self.dmg_nums.append(DamageNumber(self.player.x, self.player.y-30, f"-{an.atk}",(255,120,50)))
                    self.camera.add_shake(3)
                    if self.player.hp <= 0: self.dead = True; return
 
        if sum(1 for a in self.animals if a.alive) < 10: self._spawn_animals(5)
 
        for proj in self.projectiles[:]:
            proj.update()
            if not proj.alive:
                if proj in self.projectiles: self.projectiles.remove(proj)
                continue
            for e in self.enemies:
                if not e.alive: continue
                if dist2d(proj.x, proj.y, e.x, e.y) < proj.r + e.r:
                    base_dmg = random.randint(proj.dmg_min, proj.dmg_max)
                    dmg = int(base_dmg * self.player.damage_bonus)
                    e.hp -= dmg
                    self._spawn_parts(e.x, e.y, proj.col, 12)
                    self.dmg_nums.append(DamageNumber(e.x, e.y-20, f"-{dmg}", (200,100,255)))
                    self.camera.add_shake(4)
                    if e.hp <= 0:
                        e.alive = False
                        self.player.xp += e.xp; self.player.gold += e.gold
                        self.player.kills[e.kind] = self.player.kills.get(e.kind,0)+1
                        self._spawn_parts(e.x, e.y, C["gold"], 18, 5, 55, kind="star")
                        self.messages.show(f"{e.name} derrotado! +{e.gold} ouro +{e.xp}XP", col=(220,200,80))
                    proj.alive = False; break
            if proj.x < 0 or proj.x > WORLD_PX or proj.y < 0 or proj.y > WORLD_PX: proj.alive = False
            if not proj.alive and proj in self.projectiles: self.projectiles.remove(proj)
 
        for p in self.particles[:]:
            p.update()
            if p.life <= 0: self.particles.remove(p)
        for n in self.dmg_nums[:]:
            n.update()
            if n.life <= 0: self.dmg_nums.remove(n)
 
        self.world.update(); self.messages.update()
 
    def render(self):
        cam_x, cam_y = self.camera.offset
        self.world.draw(self.screen, cam_x, cam_y)
 
        all_sprites = []
        for an in self.animals:
            if an.alive: all_sprites.append((an.y, "animal", an))
        for e in self.enemies:
            if e.alive: all_sprites.append((e.y, "enemy", e))
        all_sprites.append((self.player.y, "player", self.player))
        all_sprites.sort(key=lambda s: s[0])
 
        for _, kind, obj in all_sprites:
            if kind == "animal":
                obj.draw(self.screen, cam_x, cam_y, self.font_sm, self.player.level)
            elif kind == "enemy":
                obj.draw(self.screen, cam_x, cam_y, self.font_sm)
            elif kind == "player" and not self.dead:
                obj.draw(self.screen, cam_x, cam_y)
 
        for proj in self.projectiles: proj.draw(self.screen, cam_x, cam_y)
        for p in self.particles: p.draw(self.screen, cam_x, cam_y)
        for n in self.dmg_nums: n.draw(self.screen, self.font, cam_x, cam_y)
 
        self.hud.draw(self.screen, self.player, self.tamed_animals, self.font, self.font_sm, self.font_lg)
        self.minimap.draw(self.screen, self.player, self.enemies, self.animals, self.tamed_animals, self.world.scenery)
        self.messages.draw(self.screen, self.font_sm)
        self.lvl_overlay.draw(self.screen, self.font, self.font_sm, self.font_lg)
 
        if self.dead: self._draw_death_screen()
        elif self.paused: self._draw_pause_screen()
 
        pygame.display.flip()
 
    def _draw_death_screen(self):
        ov = pygame.Surface((SW,SH),pygame.SRCALPHA)
        ov.fill((0,0,0,200)); self.screen.blit(ov,(0,0))
        draw_text(self.screen, self.font_lg, "VOCE MORREU", SW//2-165, SH//2-100, C["red"])
        stats = [f"Nivel {self.player.level}", f"Abates: {sum(self.player.kills.values())}",
                 f"Ouro: {self.player.gold}", f"Velocidade: {self.player.speed:.0f}",
                 f"Bonus de dano: x{self.player.damage_bonus:.2f}", "",
                 "Pressione R para renascer", "Pressione ESC para sair"]
        for i, line in enumerate(stats):
            draw_text(self.screen, self.font, line, SW//2, SH//2-20+i*32, C["white"], center=True)
 
    def _draw_pause_screen(self):
        ov = pygame.Surface((SW,SH),pygame.SRCALPHA)
        ov.fill((0,0,0,170)); self.screen.blit(ov,(0,0))
        draw_text(self.screen, self.font_lg, "PAUSADO", SW//2, SH//2-130, C["white"], center=True)
        lines = [f"Nivel: {self.player.level}", f"HP: {self.player.hp}/{self.player.maxhp}",
                 f"Ouro: {self.player.gold}  Madeira: {self.player.wood}  Gemas: {self.player.gems}",
                 f"Animais domesticados: {len(self.tamed_animals)}/{MAX_TAMED}",
                 f"Velocidade: {self.player.speed:.0f}  DanoX: {self.player.damage_bonus:.2f}",
                 f"Armas desbloqueadas: {len(self.player.unlocked_weapons)}",
                 "", "ESC/P - continuar", "Q - sair"]
        for i, line in enumerate(lines):
            draw_text(self.screen, self.font, line, SW//2, SH//2-60+i*30, (200,220,200), center=True)
 
    def handle_events(self):
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT: self.running = False
            elif ev.type == pygame.KEYDOWN:
                if ev.key in (pygame.K_ESCAPE, pygame.K_p):
                    if not self.dead: self.paused = not self.paused
                if ev.key == pygame.K_q and self.paused: self.running = False
                if ev.key == pygame.K_r and self.dead:
                    self.player.hp = self.player.maxhp // 2
                    self.player.x = float(WORLD_PX//2); self.player.y = float(WORLD_PX//2)
                    self.player.gold = max(0, int(self.player.gold*0.8))
                    self.dead = False
                    self.messages.show("Voce renasceu! (perdeu 20% do ouro)")
                # troca de arma por tecla — só desbloqueadas
                wmap = {"1":"sword","2":"axe","3":"magic","4":"spear","5":"bow","6":"thunder","7":"flail","8":"darkblade"}
                if ev.unicode in wmap and not self.paused and not self.dead:
                    wk = wmap[ev.unicode]
                    if wk in self.player.unlocked_weapons:
                        self.player.weapon_key = wk
                    else:
                        self.messages.show(f"Arma bloqueada! Precise de mais nivel.", col=(255,80,80))
                if ev.key in (pygame.K_f, pygame.K_e) and not self.paused and not self.dead:
                    self.try_tame_nearest()
            elif ev.type == pygame.MOUSEBUTTONDOWN:
                if ev.button == 1 and not self.paused and not self.dead:
                    self.do_attack(*ev.pos)
            elif ev.type == pygame.MOUSEWHEEL:
                unlocked = [k for k in WEAPONS if k in self.player.unlocked_weapons]
                if unlocked:
                    idx = unlocked.index(self.player.weapon_key) if self.player.weapon_key in unlocked else 0
                    self.player.weapon_key = unlocked[(idx - ev.y) % len(unlocked)]
 
    def run(self):
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0
            self.handle_events()
            self.update(dt)
            self.render()
        pygame.quit()
        sys.exit()
 
if __name__ == "__main__":
    game = Game()
    game.run()
 