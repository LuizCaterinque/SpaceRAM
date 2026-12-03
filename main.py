#!/usr/bin/env python3
"""
SPACE RAM - jogo de nave em Pygame (precisa de pygame 2.x)

Como rodar:
    pip install pygame
    python main.py

Controles:
    WASD / Setas ........ mover a nave
    Botao esquerdo ...... laser (segure para atirar)
    Barra de espaco ..... missil especial (so da dano em boss, compre nos upgrades)
    ESC / P ............. pausar (la tem Loja, Configuracoes e Menu)

Obs.: em Pygame puro nao existe screen.clear() (isso e do Pygame Zero).
Aqui a tela e limpa com screen.fill() e redesenhada a cada frame.
"""
import io
import json
import math
import os
import random
import sys

import pygame

BASE = os.path.dirname(os.path.abspath(__file__))
SAVE_PATH = os.path.join(BASE, "save.json")


def A(*parts):
    return os.path.join(BASE, "assets", *parts)


# --- confere se a pasta assets esta ao lado do main.py ---
_NEEDED = ["kenvector_future.ttf", "ui/botao.png", "ram/ram_ataque.png",
           "ram/ram_ataque_vertical.png", "bg/darkPurple.png", "ships/playerShip1_blue.png"]
_missing = [n for n in _NEEDED if not os.path.exists(A(*n.split("/")))]
if _missing:
    print("ERRO: nao achei estes arquivos dentro de:", os.path.join(BASE, "assets"))
    for n in _missing:
        print("  -", n)
    print("Extraia o ZIP inteiro e deixe main.py ao lado da pasta 'assets'.")
    sys.exit(1)

W, H = 900, 720
FPS = 60
TOTAL_ROUNDS = 15
SHOP_EVERY_ROUND = False  # True: a loja abre sozinha depois de TODA rodada. False: so depois dos bosses;
                          # no resto do jogo voce abre a loja pelo botao LOJA, pela tecla L ou pelo ESC
SPECIAL_KILLS_EACH = 5    # nave especial: derrotar N de cada tipo de inimigo...
SPECIAL_BOSS_KILLS = 2    # ...e N bosses (contando todos os jogos)
VERSION = "v15 (infinito mais dificil)"
DIFF_SOFT_START = 30      # ate essa rodada a dificuldade sobe normal; depois sobe bem devagar
DIFF_SLOPE = 0.2          # (0.2 = so 1 "rodada de dificuldade" a cada 5 rodadas depois da 30)
INF_LVL = 10 ** 9            # nivel maximo "infinito" (vida e dano)
MISSION_KILLS = 50       # missao de CADA nave: inimigos derrotados USANDO ela
MISSION_BOSSES = 3       # ...e bosses derrotados USANDO ela (cumpriu = skin da nave)
INF_BOSS_HP_BASE = 1.5    # modo infinito: vida do boss = boss 3 x (BASE + STEP por boss infinito)
INF_BOSS_HP_STEP = 0.45
FLEET_PER_PAGE = 8       # naves por pagina na loja (mais naves = mais paginas)
BOOST_TIME = 15.0         # duracao (segundos) do bonus de dano que cai dos inimigos

pygame.mixer.pre_init(44100, -16, 2, 512)
pygame.init()
screen = pygame.display.set_mode((W, H))
pygame.display.set_caption("Space RAM - " + VERSION)
clock = pygame.time.Clock()

FONT_PATH = A("kenvector_future.ttf")
pygame.font.init()


def make_font(size):
    """Carrega a fonte do jogo lendo o arquivo como bytes (evita problema com
    acentos/espacos no caminho). Se falhar, usa a fonte padrao do pygame."""
    try:
        with open(FONT_PATH, "rb") as f:
            data = f.read()
        return pygame.font.Font(io.BytesIO(data), size)
    except Exception as ex:
        print("Aviso: a fonte do jogo nao carregou (%s). Usando fonte padrao." % ex)
        return pygame.font.Font(None, int(size * 1.3))


F_BIG = make_font(58)
F_MED = make_font(28)
F_SMALL = make_font(18)
F_TINY = make_font(14)


# ----------------------------------------------------------------------------
# utilidades
# ----------------------------------------------------------------------------
def clamp(v, a, b):
    return max(a, min(b, v))


def draw_text(surf, text, font, color, x, y, anchor="center", shadow=True):
    img = font.render(text, True, color)
    r = img.get_rect()
    setattr(r, anchor, (int(x), int(y)))
    if shadow:
        surf.blit(font.render(text, True, (0, 0, 0)), r.move(2, 2))
    surf.blit(img, r)
    return r


def blit_c(surf, img, x, y):
    surf.blit(img, img.get_rect(center=(int(x), int(y))))


def load(*path, scale=None, size=None):
    s = pygame.image.load(A(*path)).convert_alpha()
    if size:
        s = pygame.transform.smoothscale(s, size)
    elif scale:
        s = pygame.transform.rotozoom(s, 0, scale)
    return s


# ----------------------------------------------------------------------------
# sprites procedurais (placa de video, processador, placa-mae, missil)
# ----------------------------------------------------------------------------
def make_gpu():
    s = pygame.Surface((120, 64), pygame.SRCALPHA)
    pygame.draw.rect(s, (35, 35, 48), (0, 0, 120, 52), border_radius=8)
    pygame.draw.rect(s, (130, 70, 210), (0, 0, 120, 52), 3, border_radius=8)
    for cx in (32, 88):
        pygame.draw.circle(s, (15, 15, 22), (cx, 26), 20)
        pygame.draw.circle(s, (0, 220, 255), (cx, 26), 20, 2)
        for k in range(6):
            a = k * math.pi / 3
            pygame.draw.line(s, (0, 220, 255), (cx, 26),
                             (cx + math.cos(a) * 17, 26 + math.sin(a) * 17), 2)
        pygame.draw.circle(s, (255, 200, 0), (cx, 26), 4)
    pygame.draw.rect(s, (230, 190, 50), (10, 52, 100, 10))
    for i in range(12):
        pygame.draw.line(s, (120, 90, 10), (14 + i * 8, 53), (14 + i * 8, 61), 1)
    return s


def make_cpu():
    s = pygame.Surface((64, 64), pygame.SRCALPHA)
    for i in range(8):
        p = 8 + i * 7
        for rect in ((p, 0, 4, 6), (p, 58, 4, 6), (0, p, 6, 4), (58, p, 6, 4)):
            pygame.draw.rect(s, (230, 190, 50), rect)
    pygame.draw.rect(s, (170, 175, 190), (6, 6, 52, 52), border_radius=5)
    pygame.draw.rect(s, (70, 75, 90), (14, 14, 36, 36), border_radius=3)
    pygame.draw.rect(s, (255, 80, 80), (14, 14, 36, 36), 2, border_radius=3)
    pygame.draw.polygon(s, (255, 230, 0),
                        [(26, 32), (34, 20), (34, 30), (40, 30), (30, 46), (30, 36)])
    return s


def make_mobo():
    s = pygame.Surface((120, 120), pygame.SRCALPHA)
    pygame.draw.rect(s, (18, 110, 60), (0, 0, 120, 120), border_radius=8)
    pygame.draw.rect(s, (8, 60, 30), (0, 0, 120, 120), 3, border_radius=8)
    for i in range(6):
        pygame.draw.lines(s, (120, 220, 150), False,
                          [(10, 100 - i * 8), (40, 100 - i * 8), (50, 90 - i * 8)], 1)
    pygame.draw.rect(s, (200, 200, 210), (20, 20, 38, 38))
    pygame.draw.rect(s, (60, 60, 70), (26, 26, 26, 26))
    for i in range(3):
        pygame.draw.rect(s, (25, 25, 30), (72 + i * 14, 12, 9, 70))
    for cx, cy in ((30, 90), (50, 102), (88, 100), (104, 92), (66, 66)):
        pygame.draw.circle(s, (200, 180, 40), (cx, cy), 6)
        pygame.draw.circle(s, (60, 50, 0), (cx, cy), 6, 1)
    return s


def make_missile():
    s = pygame.Surface((16, 40), pygame.SRCALPHA)
    pygame.draw.polygon(s, (255, 90, 40), [(5, 30), (11, 30), (8, 40)])
    pygame.draw.rect(s, (225, 225, 235), (4, 10, 8, 22), border_radius=2)
    pygame.draw.polygon(s, (230, 40, 40), [(4, 10), (12, 10), (8, 0)])
    pygame.draw.polygon(s, (80, 120, 255), [(4, 26), (0, 35), (4, 32)])
    pygame.draw.polygon(s, (80, 120, 255), [(12, 26), (16, 35), (12, 32)])
    return s


# ----------------------------------------------------------------------------
# carregamento de assets
# ----------------------------------------------------------------------------
BG = {n: load("bg", n + ".png") for n in ("darkPurple", "blue", "purple", "black")}
BG_ORDER = ["darkPurple", "blue", "purple"]

BTN_IMG = load("ui", "botao.png")

RAM_H = load("ram", "ram_ataque.png")
RAM_V = load("ram", "ram_ataque_vertical.png")
RAM_V_SMALL = pygame.transform.rotozoom(RAM_V, 0, 0.8)

SHIPS = [
    dict(name="Orion", skin_name="Rubi", file="playerShip1_blue", laser="laserBlue01", hp=100, dmg=10,
         speed=360, cd=0.22, shots=1, info="Equilibrada", req=("free",), req_lines=[]),
    dict(name="Verdant", skin_name="Gelo", file="playerShip3_green", laser="laserGreen01", hp=80, dmg=8,
         speed=470, cd=0.15, shots=1, info="Rápida e frágil", req=("boss", 5),
         req_lines=["Derrote o", "Boss 1"]),
    dict(name="Titã", skin_name="Limão", file="playerShip2_orange", laser="laserRed01", hp=170, dmg=11,
         speed=270, cd=0.28, shots=1, info="Tanque lento", req=("boss", 10),
         req_lines=["Derrote o", "Boss 2"]),
    dict(name="Canhão", skin_name="Oceano", file="playerShip2_red", laser="laserRed01", hp=90, dmg=26,
         speed=320, cd=0.42, shots=1, info="Tiro pesado", req=("boss", 15),
         req_lines=["Derrote o", "Boss 3"]),
    dict(name="Nova", skin_name="Ouro", file="playerShip3_red", laser="laserGreen01", hp=140, dmg=14,
         speed=420, cd=0.17, shots=2, info="Tiro duplo", req=("special",),
         req_lines=["5 de cada", "inimigo e 2", "bosses"]),
    dict(name="Aurora", skin_name="Rosa Neon", file="playerShip1_green", laser="laserGreen01", hp=120, dmg=15,
         speed=400, cd=0.20, shots=1, info="Infinita 1", req=("inf", 1),
         req_lines=["Boss infinito", "numero 1"]),
    dict(name="Helios", skin_name="Esmeralda", file="playerShip1_orange", laser="laserRed01", hp=110, dmg=20,
         speed=380, cd=0.26, shots=2, info="Infinita 2", req=("inf", 2),
         req_lines=["Boss infinito", "numero 2"]),
    dict(name="Eclipse", skin_name="Lavanda", file="playerShip2_blue", laser="laserBlue01", hp=150, dmg=18,
         speed=450, cd=0.15, shots=2, info="Infinita 3", req=("inf", 3),
         req_lines=["Boss infinito", "numero 3"]),
]

SHIP_IMG = []
SHIP_DMG = []
SHIP_MENU = []
for _s in SHIPS:
    SHIP_IMG.append(load("ships", _s["file"] + ".png", scale=0.75))
    SHIP_MENU.append(load("ships", _s["file"] + ".png", scale=0.9))
    num = _s["file"][len("playerShip")]
    SHIP_DMG.append([load("ships", "playerShip%s_damage%d.png" % (num, i), scale=0.75)
                     for i in (1, 2, 3)])

# skin de cada nave (assets/skins/<arquivo da nave>.png). Nave sem arquivo = sem skin.
SHIP_SKIN = []
SKIN_MENU = []
for _s in SHIPS:
    if os.path.exists(A("skins", _s["file"] + ".png")):
        SHIP_SKIN.append(load("skins", _s["file"] + ".png", scale=0.75))
        SKIN_MENU.append(load("skins", _s["file"] + ".png", scale=0.9))
    else:
        SHIP_SKIN.append(None)
        SKIN_MENU.append(None)


def ship_img(i, skin=False, menu=False):
    """Sprite da nave i (com ou sem skin); menu=True devolve o tamanho de vitrine."""
    if skin and SHIP_SKIN[i] is not None:
        return SKIN_MENU[i] if menu else SHIP_SKIN[i]
    return SHIP_MENU[i] if menu else SHIP_IMG[i]


_BIG = {}


def big_ship(i, skin):
    if (i, skin) not in _BIG:
        _BIG[(i, skin)] = pygame.transform.rotozoom(ship_img(i, skin, menu=True), 0, 2.2)
    return _BIG[(i, skin)]

LASER_IMG = {n: load("lasers", n + ".png") for n in ("laserBlue01", "laserGreen01", "laserRed01")}
ORB_IMG = load("lasers", "laserRed08.png", scale=0.55)
SHIELD_IMG = load("fx", "shield1.png", scale=0.85)
ITEM_IMG = {"hp": load("items", "pill_green.png", scale=1.3),
            "dmg": load("items", "bolt_gold.png", scale=1.1)}
MISSILE_IMG = make_missile()

STAR_IMGS = []
for _n in ("star1", "star2", "star3"):
    for _sc in (0.3, 0.5):
        STAR_IMGS.append(load("fx", _n + ".png", scale=_sc))

ETYPES = {
    "nave": dict(label="Nave", hp=20, pts=10),
    "ram": dict(label="Memória RAM", hp=34, pts=15),
    "gpu": dict(label="Placa de vídeo", hp=55, pts=25),
    "cpu": dict(label="Processador", hp=42, pts=20),
    "mobo": dict(label="Placa-mãe", hp=110, pts=45),
}
IMG = {
    "nave": [load("enemies", n + ".png", scale=0.6)
             for n in ("enemyBlack1", "enemyBlue2", "enemyGreen3", "enemyRed4")],
    "ram": [RAM_V_SMALL],
    "gpu": [make_gpu()],
    "cpu": [make_cpu()],
    "mobo": [make_mobo()],
}

BOSSES = {
    5: dict(name="Rei dos Cupons", ufo="boss1_skin", scale=1.0, hp=900, pts=300, speed=0.55,
            fan=(3, 1.7), rain=(4, 4.2), sweep=(0, 0), summon=0),
    10: dict(name="Barão do Desconto", ufo="boss2_skin", scale=1.1, hp=2000, pts=600, speed=0.7,
             fan=(5, 1.5), rain=(5, 3.8), sweep=(1, 5.5), summon=0),
    15: dict(name="Imperador da RAM", ufo="boss3_skin", scale=1.2, hp=3600, pts=1000, speed=0.85,
             fan=(7, 1.3), rain=(7, 3.2), sweep=(1, 4.2), summon=9),
}
BOSS_IMG = {n: load("enemies", d["ufo"] + ".png", scale=d["scale"]) for n, d in BOSSES.items()}


def boss_key(rnd):
    """Rodada 5/10/15 -> boss 5/10/15. No modo infinito os bosses se repetem (20->5, 25->10...)."""
    return 5 * (((rnd // 5) - 1) % 3 + 1)


# ----------------------------------------------------------------------------
# som
# ----------------------------------------------------------------------------
def diff_round(n):
    """Rodada 'efetiva' usada na dificuldade: cresce normal ate DIFF_SOFT_START e depois bem devagar,
    assim o modo infinito nunca vira impossivel (e a recompensa em pontos acompanha)."""
    return n if n <= DIFF_SOFT_START else DIFF_SOFT_START + (n - DIFF_SOFT_START) * DIFF_SLOPE


class Sound:
    def __init__(self, volume=0.5, music=0.5):
        self.s = {}
        self.vol = volume
        self.mvol = music
        self.music = None
        try:
            pygame.mixer.init()
            for n in ("laser1", "laser2", "zap", "shieldUp", "shieldDown", "lose", "twoTone"):
                snd = pygame.mixer.Sound(A("sfx", "sfx_%s.ogg" % n))
                snd.set_volume(self.vol * 0.6)
                self.s[n] = snd
        except Exception:
            self.s = {}
        try:
            self.music = pygame.mixer.Sound(A("sfx", "music.wav"))
            self.music.set_volume(self.mvol * 0.5)
            self.music.play(-1)          # toca em loop
        except Exception:
            self.music = None

    def set_music(self, v):
        self.mvol = clamp(v, 0.0, 1.0)
        if self.music:
            self.music.set_volume(self.mvol * 0.5)

    def set_volume(self, v):
        self.vol = clamp(v, 0.0, 1.0)
        for snd in self.s.values():
            snd.set_volume(self.vol * 0.6)

    def play(self, name):
        snd = self.s.get(name)
        if snd:
            snd.play()


# ----------------------------------------------------------------------------
# botao (usa a imagem amarela enviada)
# ----------------------------------------------------------------------------
class Button:
    cache = {}

    def __init__(self, rect):
        self.rect = pygame.Rect(rect)

    def base(self):
        key = tuple(self.rect.size)
        if key not in Button.cache:
            Button.cache[key] = pygame.transform.smoothscale(BTN_IMG, key)
        return Button.cache[key]

    def hit(self, e):
        return (e.type == pygame.MOUSEBUTTONDOWN and e.button == 1
                and self.rect.collidepoint(e.pos))

    def draw(self, surf, lines, enabled=True):
        img = self.base().copy()
        if enabled and self.rect.collidepoint(pygame.mouse.get_pos()):
            img.fill((35, 35, 35), special_flags=pygame.BLEND_RGB_ADD)
        if not enabled:
            img.fill((110, 110, 110), special_flags=pygame.BLEND_RGB_SUB)
        surf.blit(img, self.rect)
        col = (85, 50, 0) if enabled else (60, 45, 20)
        heights = [f.get_height() for _, f in lines]
        total = sum(heights) + 4 * (len(lines) - 1)
        y = self.rect.centery - total // 2
        for (text, font), hgt in zip(lines, heights):
            draw_text(surf, text, font, col, self.rect.centerx, y + hgt // 2, shadow=False)
            y += hgt + 4


# ----------------------------------------------------------------------------
# entidades
# ----------------------------------------------------------------------------
class Bullet:
    def __init__(self, x, y, vx, vy, dmg, img, friendly, hb=None):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.dmg, self.img, self.friendly = dmg, img, friendly
        self.dead = False
        hb = hb or img.get_size()
        self.rect = pygame.Rect(0, 0, hb[0], hb[1])
        self.rect.center = (int(x), int(y))

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.rect.center = (int(self.x), int(self.y))
        if self.x < -60 or self.x > W + 60 or self.y < -80 or self.y > H + 80:
            self.dead = True

    def draw(self, surf):
        blit_c(surf, self.img, self.x, self.y)


class Missile:
    def __init__(self, x, y, dmg):
        self.x, self.y = x, y
        self.vx, self.vy = 0.0, -1.0
        self.speed = 380.0
        self.dmg = dmg
        self.life = 5.0
        self.dead = False
        self.rect = pygame.Rect(0, 0, 18, 18)

    def update(self, dt, g):
        self.life -= dt
        tgt = g.boss
        if tgt is not None and not tgt.dead:
            dx, dy = tgt.x - self.x, tgt.y - self.y
            d = math.hypot(dx, dy) or 1.0
            k = min(1.0, 5.0 * dt)
            self.vx = self.vx * (1 - k) + dx / d * k
            self.vy = self.vy * (1 - k) + dy / d * k
            n = math.hypot(self.vx, self.vy) or 1.0
            self.vx /= n
            self.vy /= n
        self.speed = min(760.0, self.speed + 500 * dt)
        self.x += self.vx * self.speed * dt
        self.y += self.vy * self.speed * dt
        self.rect.center = (int(self.x), int(self.y))
        g.trail(self.x - self.vx * 14, self.y - self.vy * 14)
        if self.life <= 0 or self.x < -60 or self.x > W + 60 or self.y < -80 or self.y > H + 80:
            self.dead = True

    def draw(self, surf):
        ang = -math.degrees(math.atan2(self.vx, -self.vy))
        blit_c(surf, pygame.transform.rotate(MISSILE_IMG, ang), self.x, self.y)


class Item:
    def __init__(self, kind, x, y):
        self.kind, self.x, self.y = kind, x, y
        self.t = 0.0
        self.dead = False
        self.img = ITEM_IMG[kind]
        self.rect = pygame.Rect(0, 0, 30, 30)

    def update(self, dt):
        self.t += dt
        self.y += 110 * dt
        self.rect.center = (int(self.x), int(self.y))
        if self.y > H + 40:
            self.dead = True

    def draw(self, surf):
        r = 18 + int(3 * math.sin(self.t * 6))
        col = (80, 255, 120) if self.kind == "hp" else (255, 220, 60)
        pygame.draw.circle(surf, col, (int(self.x), int(self.y)), r, 2)
        blit_c(surf, self.img, self.x, self.y)


class RamHazard:
    """RAM lancada pelos bosses: avisa (telegrafa) e depois atravessa a tela."""

    def __init__(self, kind, pos, direction=1):
        self.kind = kind
        self.warn = 0.9 if kind == "v" else 1.0
        self.dead = False
        self.dir = direction
        if kind == "v":
            self.img = RAM_V
            self.x, self.y = pos, -self.img.get_height() / 2
        else:
            self.img = RAM_H
            self.y = pos
            self.x = -self.img.get_width() / 2 if direction > 0 else W + self.img.get_width() / 2
        self.hit = self.img.get_rect().inflate(-10, -10)
        self.hit.center = (int(self.x), int(self.y))

    def update(self, dt):
        if self.warn > 0:
            self.warn -= dt
            return
        if self.kind == "v":
            self.y += 560 * dt
            if self.y > H + 100:
                self.dead = True
        else:
            self.x += self.dir * 680 * dt
            if self.x < -150 or self.x > W + 150:
                self.dead = True
        self.hit.center = (int(self.x), int(self.y))

    def draw(self, surf):
        if self.warn > 0:
            blink = 70 + int(60 * (math.sin(self.warn * 25) + 1) / 2)
            if self.kind == "v":
                ov = pygame.Surface((self.img.get_width(), H), pygame.SRCALPHA)
                ov.fill((255, 40, 40, blink))
                surf.blit(ov, (int(self.x - self.img.get_width() / 2), 0))
                draw_text(surf, "!", F_MED, (255, 255, 255), self.x, 40)
            else:
                ov = pygame.Surface((W, self.img.get_height()), pygame.SRCALPHA)
                ov.fill((255, 40, 40, blink))
                surf.blit(ov, (0, int(self.y - self.img.get_height() / 2)))
                ex = 30 if self.dir > 0 else W - 30
                draw_text(surf, "!", F_MED, (255, 255, 255), ex, self.y)
        else:
            blit_c(surf, self.img, self.x, self.y)


class Enemy:
    def __init__(self, kind, rnd, x, y=-70):
        d = ETYPES[kind]
        self.kind, self.rnd = kind, rnd
        self.img = random.choice(IMG[kind])
        self.w, self.h = self.img.get_size()
        self.max_hp = d["hp"] * (1 + 0.07 * (rnd - 1))
        self.hp = self.max_hp
        self.pts = d["pts"]
        self.x, self.y, self.base_x = x, y, x
        self.t = random.uniform(0, 6.28)
        self.home_y = random.uniform(90, 250)
        self.dir = random.choice((-1, 1))
        self.shoot_t = random.uniform(1.0, 2.2)
        self.flash = 0.0
        self.dead = False
        self.hit = pygame.Rect(0, 0, int(self.w * 0.8), int(self.h * 0.8))
        self.hit.center = (int(x), int(y))

    def update(self, dt, g):
        self.t += dt
        self.flash = max(0.0, self.flash - dt)
        f = 1 + 0.03 * self.rnd
        k = self.kind
        self.shoot_t -= dt
        px, py = g.player.x, g.player.y
        if k == "nave":
            self.y += (150 * f if self.y < self.home_y else 40) * dt
            self.x = clamp(self.base_x + math.sin(self.t * 1.6) * 80, 40, W - 40)
            if self.shoot_t <= 0 and self.y > 0:
                self.shoot_t = max(0.9, 2.2 - 0.06 * self.rnd) + random.random() * 0.6
                g.enemy_shot(self.x, self.y + self.h / 2, math.pi / 2, 320, 10)
        elif k == "ram":
            self.y += (240 + 7 * self.rnd) * dt
        elif k == "gpu":
            if self.y < 110:
                self.y += 120 * dt
            else:
                self.y += 9 * dt
                self.x += self.dir * (120 + 3 * self.rnd) * dt
                if self.x < 70 or self.x > W - 70:
                    self.dir *= -1
                    self.x = clamp(self.x, 70, W - 70)
            if self.shoot_t <= 0 and self.y > 0:
                self.shoot_t = max(1.4, 2.6 - 0.06 * self.rnd)
                base = math.atan2(py - self.y, px - self.x)
                for off in (-0.22, 0.0, 0.22):
                    g.enemy_shot(self.x, self.y + 20, base + off, 280, 9)
        elif k == "cpu":
            self.y += (100 + 2 * self.rnd) * dt
            self.x = clamp(self.base_x + math.sin(self.t * 2.4) * 120, 40, W - 40)
            if self.shoot_t <= 0 and self.y > 0:
                self.shoot_t = max(1.0, 1.9 - 0.05 * self.rnd)
                g.enemy_shot(self.x, self.y + 20, math.atan2(py - self.y, px - self.x), 340, 10)
        elif k == "mobo":
            if self.y < 130:
                self.y += 60 * dt
            else:
                self.x = clamp(self.base_x + math.sin(self.t * 0.8) * 140, 70, W - 70)
            if self.shoot_t <= 0 and self.y > 0:
                self.shoot_t = max(2.2, 3.4 - 0.08 * self.rnd)
                for i in range(8):
                    g.enemy_shot(self.x, self.y, self.t + i * math.pi / 4, 220, 9)
        self.hit.center = (int(self.x), int(self.y))
        if self.y > H + 100:
            self.dead = True

    def draw(self, surf):
        img = self.img
        if self.flash > 0:
            img = img.copy()
            img.fill((90, 90, 90), special_flags=pygame.BLEND_RGB_ADD)
        blit_c(surf, img, self.x, self.y)
        if self.hp < self.max_hp:
            bw = 44
            x0, y0 = int(self.x - bw / 2), int(self.y - self.h / 2 - 8)
            pygame.draw.rect(surf, (70, 0, 0), (x0, y0, bw, 5))
            pygame.draw.rect(surf, (0, 220, 60), (x0, y0, int(bw * max(0, self.hp) / self.max_hp), 5))


class Boss:
    def __init__(self, rnd):
        self.key = boss_key(rnd)
        d = BOSSES[self.key]
        self.inf = max(0, (rnd - TOTAL_ROUNDS) // 5)   # quantos bosses do modo infinito ja vieram
        hp = d["hp"] if rnd <= TOTAL_ROUNDS else int(
            BOSSES[15]["hp"] * (INF_BOSS_HP_BASE + INF_BOSS_HP_STEP * (rnd - TOTAL_ROUNDS) / 5.0))
        self.rnd = rnd
        self.name = d["name"]
        self.img = BOSS_IMG[self.key]
        self.w, self.h = self.img.get_size()
        self.max_hp = hp
        self.hp = self.max_hp
        self.pts = int(d["pts"] * hp / d["hp"])
        self.sp = d["speed"]
        self.x, self.y = W / 2, -self.h
        self.t = 0.0
        self.flash = 0.0
        self.dead = False
        self.entered = False
        self.fan_n = d["fan"][0]
        self.rain_n = d["rain"][0]
        self.cds = {"fan": d["fan"][1], "rain": d["rain"][1],
                    "sweep": d["sweep"][1], "summon": float(d["summon"])}
        if self.inf:                                   # boss do modo infinito: mais perigoso
            extra = min(4, (self.inf + 1) // 2)        # mais tiros no leque e mais RAMs na chuva
            fast = max(0.6, 1 - 0.05 * self.inf)       # ataques mais rapidos
            self.fan_n += extra
            self.rain_n += extra
            self.sp *= 1 + 0.03 * min(self.inf, 10)    # anda mais rapido
            if self.cds["sweep"] <= 0:
                self.cds["sweep"] = 6.0                # todo boss passa a varrer a tela com RAM
            if self.cds["summon"] <= 0:
                self.cds["summon"] = 11.0              # e a chamar reforcos
            for key in ("fan", "rain", "sweep"):
                self.cds[key] *= fast
        self.timers = {k: (v * 0.6 + 0.8 if v > 0 else 0) for k, v in self.cds.items()}
        self.hit = pygame.Rect(0, 0, int(self.w * 0.7), int(self.h * 0.6))
        self.hit.center = (int(self.x), int(self.y))

    def update(self, dt, g):
        self.t += dt
        self.flash = max(0.0, self.flash - dt)
        if not self.entered:
            self.y += 120 * dt
            if self.y >= 180:
                self.y = 180
                self.entered = True
        else:
            self.x = W / 2 + math.sin(self.t * self.sp) * (W / 2 - self.w / 2 - 20)
            self.y = 180 + math.sin(self.t * 1.3) * 18
            rage = 0.7 if self.hp < self.max_hp * 0.5 else 1.0
            if self.inf and self.hp < self.max_hp * 0.25:
                rage = 0.55                            # ultima fase do boss infinito
            for k, cd in self.cds.items():
                if cd <= 0:
                    continue
                self.timers[k] -= dt
                if self.timers[k] <= 0:
                    self.timers[k] = cd * rage
                    g.boss_attack(self, k)
        self.hit.center = (int(self.x), int(self.y))

    def draw(self, surf):
        img = self.img
        if self.flash > 0:
            img = img.copy()
            img.fill((90, 90, 90), special_flags=pygame.BLEND_RGB_ADD)
        blit_c(surf, img, self.x, self.y)


class Player:
    def __init__(self, idx, skin=False):
        self.set_ship(idx, skin)
        self.x, self.y = W / 2, H - 100
        self.hp_lvl = self.dmg_lvl = self.sp_lvl = 0
        self.hp = self.max_hp
        self.fire_t = 0.0
        self.inv = 0.0
        self.boost = 0.0
        self.sp_cd = 0.0
        self.alive = True
        self.hit = pygame.Rect(0, 0, int(self.w * 0.5), int(self.h * 0.55))

    def set_ship(self, idx, skin=False):
        """Define (ou troca) a nave e a aparencia, sem mexer em vida, upgrades ou posicao."""
        self.idx = idx
        self.d = SHIPS[idx]
        self.img = ship_img(idx, skin)
        self.dmg_imgs = SHIP_DMG[idx]
        self.w, self.h = self.img.get_size()
        self.hit = pygame.Rect(0, 0, int(self.w * 0.5), int(self.h * 0.55))

    @property
    def max_hp(self):
        return self.d["hp"] + 30 * self.hp_lvl

    @property
    def damage(self):
        return self.d["dmg"] * (1 + 0.2 * self.dmg_lvl) * (1.6 if self.boost > 0 else 1.0)

    @property
    def special_dmg(self):
        return 150 + 100 * (self.sp_lvl - 1)

    @property
    def special_cooldown(self):
        return max(3.0, 8.0 - self.sp_lvl)

    def update(self, dt, keys, firing, g):
        dx = (1 if (keys[pygame.K_d] or keys[pygame.K_RIGHT]) else 0) - \
             (1 if (keys[pygame.K_a] or keys[pygame.K_LEFT]) else 0)
        dy = (1 if (keys[pygame.K_s] or keys[pygame.K_DOWN]) else 0) - \
             (1 if (keys[pygame.K_w] or keys[pygame.K_UP]) else 0)
        if dx and dy:
            dx *= 0.7071
            dy *= 0.7071
        sp = self.d["speed"]
        self.x = clamp(self.x + dx * sp * dt, self.w / 2, W - self.w / 2)
        self.y = clamp(self.y + dy * sp * dt, 80, H - self.h / 2 - 6)
        self.hit.center = (int(self.x), int(self.y))
        self.fire_t -= dt
        self.inv = max(0.0, self.inv - dt)
        self.boost = max(0.0, self.boost - g.real_dt)   # tempo REAL (nao depende de lag)
        self.sp_cd = max(0.0, self.sp_cd - dt)
        if firing and self.fire_t <= 0:
            self.fire_t = self.d["cd"]
            g.player_shoot()

    def draw(self, surf):
        fl = random.randint(8, 18)
        ty = self.y + self.h * 0.32
        pygame.draw.polygon(surf, (255, 140, 30), [(self.x - 9, ty), (self.x + 9, ty), (self.x, ty + fl)])
        pygame.draw.polygon(surf, (255, 240, 120), [(self.x - 4, ty), (self.x + 4, ty), (self.x, ty + fl * 0.55)])
        blit_c(surf, self.img, self.x, self.y)
        ratio = self.hp / self.max_hp
        stage = 3 if ratio < 0.2 else 2 if ratio < 0.4 else 1 if ratio < 0.66 else 0
        if stage:
            blit_c(surf, self.dmg_imgs[stage - 1], self.x, self.y)
        if self.inv > 0:
            blit_c(surf, SHIELD_IMG, self.x, self.y)


# ----------------------------------------------------------------------------
# jogo
# ----------------------------------------------------------------------------
class Game:
    def __init__(self):
        self.world = pygame.Surface((W, H))
        self.save = self.load_save()
        self.snd = Sound(self.save["volume"], self.save["music"])
        self.state = "load"
        self.load_t = 0.0
        self.name_buf = ""
        self.sel = 0
        self.bg_off = 0.0
        self.bg_name = BG_ORDER[0]
        self.stars = [[random.uniform(0, W), random.uniform(0, H), random.uniform(30, 120),
                       random.choice(STAR_IMGS)] for _ in range(55)]
        self.shake = 0.0
        self.notices = []
        self.player = Player(0)
        self.reset_lists()
        self.round = 1
        self.infinite = False
        self.points = self.score = 0
        self.banner = None
        self.after = None
        self.hint_t = 0.0
        self.queue = []
        self.boss = None
        self.cleared = False
        self.dying = 0.0
        self.real_dt = 0.016
        self.shop_next = True
        self.settings_back = "menu"
        self.confirm_lock = 0.0
        self.dragging = 0
        self.spawn_t = self.minion_t = self.clear_t = 0.0

        # menu
        self.sel = self.save["selected"]
        self.btn_continue = Button((40, 585, 260, 80))
        self.btn_new = Button((320, 585, 260, 80))
        self.btn_cfg = Button((600, 585, 260, 80))
        self.btn_name = Button((W - 220, 8, 206, 56))
        self.btn_name_ok = Button((W // 2 - 110, 440, 220, 72))
        # upgrade
        self.btn_cont = Button((W // 2 - 260, 585, 240, 72))
        self.btn_menu = Button((W // 2 + 20, 585, 240, 72))
        self.btn_up = [Button((W // 2 - 190, 215 + i * 105, 380, 88)) for i in range(3)]
        # gameover / vitoria
        self.btn_a = Button((W // 2 - 260, 440, 240, 72))
        self.btn_b = Button((W // 2 + 20, 440, 240, 72))
        # pausa
        self.btn_pause = [Button((W // 2 - 140, 215 + i * 80, 280, 70)) for i in range(5)]
        # configuracoes
        self.btn_shop = Button((W - 150, 12, 136, 46))
        self.slider = pygame.Rect(W // 2 - 200, 185, 400, 28)
        self.slider2 = pygame.Rect(W // 2 - 200, 295, 400, 28)
        self.btn_back = Button((W // 2 - 140, 440, 280, 72))
        # loja de naves
        self.fleet_back = "menu"
        self.fleet_page = 0
        self.fleet_msg = None
        self.btn_fleet = Button((W // 2 - 200, 488, 400, 76))
        self.fleet_sel = [Button((self.fleet_rect(k).x + 20, self.fleet_rect(k).y + 214, 165, 42))
                          for k in range(FLEET_PER_PAGE)]
        self.fleet_skin = [Button((self.fleet_rect(k).x + 20, self.fleet_rect(k).y + 184, 165, 26))
                           for k in range(FLEET_PER_PAGE)]
        self.btn_fleet_back = Button((W // 2 - 140, 645, 280, 58))
        self.btn_prev = Button((30, 645, 130, 58))
        self.btn_next = Button((W - 160, 645, 130, 58))

    # ------------------------------------------------------------------
    # save / progresso das naves
    # ------------------------------------------------------------------
    def load_save(self):
        data = {"unlocked": [0], "kills": {k: 0 for k in ETYPES}, "boss_kills": 0,
                "bosses_beaten": [], "inf_bosses": 0, "volume": 0.5, "music": 0.5, "cheat": False, "run": None, "name": None,
                "ships": {}, "selected": 0}
        try:
            with open(SAVE_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            for k, v in loaded.get("kills", {}).items():
                if k in ETYPES:
                    data["kills"][k] = int(v)
            data["boss_kills"] = int(loaded.get("boss_kills", 0))
            old = [int(i) for i in loaded.get("unlocked", [])]
            beaten = set(int(b) for b in loaded.get("bosses_beaten", []))
            if "bosses_beaten" not in loaded:      # save antigo: deduz pelos desbloqueios
                for i, b in ((1, 5), (2, 10), (3, 15)):
                    if i in old:
                        beaten.add(b)
            data["bosses_beaten"] = sorted(beaten)
            data["inf_bosses"] = int(loaded.get("inf_bosses", 0))
            data["volume"] = clamp(float(loaded.get("volume", 0.5)), 0.0, 1.0)
            data["music"] = clamp(float(loaded.get("music", 0.5)), 0.0, 1.0)
            if isinstance(loaded.get("name"), str) and loaded["name"].strip():
                data["name"] = loaded["name"].strip()[:12]
            data["cheat"] = bool(loaded.get("cheat", False))
            ships = loaded.get("ships", {})
            if isinstance(ships, dict):
                for k, v in ships.items():
                    if isinstance(v, dict):
                        data["ships"][str(k)] = {"kills": int(v.get("kills", 0)), "bosses": int(v.get("bosses", 0)),
                                                 "skin": bool(v.get("skin", False)),
                                                 "skin_on": bool(v.get("skin_on", False))}
            data["selected"] = int(loaded.get("selected", 0))
            data["unlocked"] = sorted(set([0] + [i for i in old if 0 <= i < len(SHIPS)]))
            run = loaded.get("run")
            if isinstance(run, dict) and 0 <= int(run.get("idx", -1)) < len(SHIPS):
                data["run"] = run
        except Exception:
            pass
        for i in range(len(SHIPS)):          # toda nave (inclusive as futuras) tem seu proprio progresso
            data["ships"].setdefault(str(i), {"kills": 0, "bosses": 0, "skin": False, "skin_on": False})
        self.save = data
        if not data["cheat"]:
            data["unlocked"] = [i for i in range(len(SHIPS)) if self.req_met(i)]
        if not (0 <= data["selected"] < len(SHIPS)) or data["selected"] not in data["unlocked"]:
            data["selected"] = 0
        return data

    def save_game(self):
        try:
            with open(SAVE_PATH, "w", encoding="utf-8") as f:
                json.dump(self.save, f)
        except Exception:
            pass

    def req_met(self, i):
        r = SHIPS[i]["req"]
        k = r[0]
        sv = self.save
        if k == "free":
            return True
        if k == "boss":
            return r[1] in sv["bosses_beaten"]
        if k == "special":
            return (all(sv["kills"].get(t, 0) >= SPECIAL_KILLS_EACH for t in ETYPES)
                    and sv["boss_kills"] >= SPECIAL_BOSS_KILLS)
        if k == "inf":
            return sv["inf_bosses"] >= r[1]
        return False

    def progress_lines(self, i):
        r = SHIPS[i]["req"]
        k = r[0]
        sv = self.save
        if k == "free":
            return [("Disponível desde o início", True)]
        if k == "boss":
            return [("Derrote o Boss %d" % (r[1] // 5), r[1] in sv["bosses_beaten"])]
        if k == "special":
            lines = []
            for t, info in ETYPES.items():
                n = sv["kills"].get(t, 0)
                lines.append(("%s %d/%d" % (info["label"], min(n, SPECIAL_KILLS_EACH), SPECIAL_KILLS_EACH),
                              n >= SPECIAL_KILLS_EACH))
            n = sv["boss_kills"]
            lines.append(("Bosses %d/%d" % (min(n, SPECIAL_BOSS_KILLS), SPECIAL_BOSS_KILLS),
                          n >= SPECIAL_BOSS_KILLS))
            return lines
        n = sv["inf_bosses"]
        return [("Bosses infinitos %d/%d" % (min(n, r[1]), r[1]), n >= r[1])]

    def check_unlocks(self):
        for i in range(len(SHIPS)):
            if i not in self.save["unlocked"] and self.req_met(i):
                self.unlock(i)

    def unlocked(self, i):
        return i in self.save["unlocked"]

    def unlock(self, i):
        if i not in self.save["unlocked"]:
            self.save["unlocked"].append(i)
            self.save["unlocked"].sort()
            self.notices.append(["Nave desbloqueada: %s!" % SHIPS[i]["name"], 4.0])
            self.snd.play("twoTone")
            self.save_game()

    def unlock_all(self):
        self.save["cheat"] = True
        self.save["unlocked"] = list(range(len(SHIPS)))
        self.notices.append(["Todas as naves desbloqueadas", 3.0])
        self.save_game()

    def lock_all(self):
        self.save["cheat"] = False
        self.save["unlocked"] = [0]
        self.save["kills"] = {k: 0 for k in ETYPES}
        self.save["boss_kills"] = 0
        self.save["bosses_beaten"] = []
        self.save["inf_bosses"] = 0
        self.sel = 0
        self.notices.append(["Naves bloqueadas de novo", 3.0])
        self.save_game()

    # ------------------------------------------------------------------
    # jogo salvo (continuar de onde parou)
    # ------------------------------------------------------------------
    def resume_round(self):
        return self.round + 1 if (self.state == "upgrade" and self.shop_next) else self.round

    def save_run(self, resume_round=None):
        p = self.player
        self.save["run"] = dict(idx=p.idx, round=resume_round or self.round, points=self.points,
                                score=self.score, hp_lvl=p.hp_lvl, dmg_lvl=p.dmg_lvl,
                                sp_lvl=p.sp_lvl, hp=p.hp, infinite=self.infinite)
        self.save_game()

    def clear_run(self):
        self.save["run"] = None
        self.save_game()

    def continue_run(self, idx=None):
        """Continua o jogo salvo (rodada, pontos e upgrades) com a nave escolhida (idx)."""
        r = self.save["run"]
        if not r:
            return
        old_idx = int(r["idx"])
        idx = old_idx if idx is None or not self.unlocked(idx) else idx
        hp_lvl, dmg_lvl, sp_lvl = int(r["hp_lvl"]), int(r["dmg_lvl"]), int(r["sp_lvl"])
        old_max = SHIPS[old_idx]["hp"] + 30 * hp_lvl
        ratio = clamp(float(r.get("hp", old_max)) / old_max, 0.05, 1.0)   # mantem a % de vida
        self.player = self.make_player(idx)
        p = self.player
        p.hp_lvl, p.dmg_lvl, p.sp_lvl = hp_lvl, dmg_lvl, sp_lvl
        p.hp = max(1.0, ratio * p.max_hp)
        self.points, self.score = int(r["points"]), int(r["score"])
        self.infinite = bool(r.get("infinite", False))
        self.reset_lists()
        self.after = None
        self.dying = 0.0
        self.state = "play"
        self.start_round(int(r["round"]))

    def reset_lists(self):
        self.enemies, self.bullets, self.hazards = [], [], []
        self.items, self.missiles = [], []
        self.parts, self.rings, self.popups = [], [], []

    # ------------------------------------------------------------------
    # fluxo
    # ------------------------------------------------------------------
    def start_run(self, idx):
        self.player = self.make_player(idx)
        self.reset_lists()
        self.points = self.score = 0
        self.infinite = False
        self.after = None
        self.dying = 0.0
        self.state = "play"
        self.start_round(1)

    def start_round(self, n):
        self.round = n
        self.bg_name = BG_ORDER[((n - 1) // 5) % 3]
        self.enemies, self.bullets, self.hazards, self.items = [], [], [], []
        self.missiles = []
        self.cleared = False
        self.after = None
        self.boss = None
        self.queue = []
        self.spawn_t = 2.0
        self.minion_t = 7.0
        if n % 5 == 0:
            self.boss = Boss(n)
            self.banner = ["BOSS", self.boss.name, 2.6, (255, 90, 90)]
        else:
            self.queue = self.build_queue(n)
            sub = "infinito" if self.infinite else "de %d" % TOTAL_ROUNDS
            self.banner = ["RODADA %d" % n, sub, 2.2, (255, 255, 255)]
        self.snd.play("shieldUp")
        self.save_run(n)

    def build_queue(self, n):
        pool, weights = ["nave", "ram"], [5, 3]
        if n >= 2:
            pool.append("gpu"); weights.append(2)
        if n >= 3:
            pool.append("cpu"); weights.append(2)
        if n >= 4:
            pool.append("mobo"); weights.append(1 if n < 9 else 2)
        return random.choices(pool, weights, k=min(40, 7 + 2 * n))

    def enter_shop(self):
        """Abre a loja depois de uma rodada/boss; 'Proxima rodada' continua o jogo."""
        self.shop_next = True
        self.state = "upgrade"
        self.save_run(self.round + 1)

    def spawn_enemy(self, kind, x=None, y=-70):
        if x is None:
            x = random.uniform(70, W - 70)
        self.enemies.append(Enemy(kind, diff_round(self.round), x, y))

    def enemy_shot(self, x, y, ang, speed, dmg):
        self.bullets.append(Bullet(x, y, math.cos(ang) * speed, math.sin(ang) * speed,
                                   dmg, ORB_IMG, False, hb=(12, 12)))

    def player_shoot(self):
        p = self.player
        offs = (0,) if p.d["shots"] == 1 else (-14, 14)
        for ox in offs:
            self.bullets.append(Bullet(p.x + ox, p.y - p.h / 2, 0, -720, p.damage,
                                       LASER_IMG[p.d["laser"]], True))
        self.snd.play("laser1")

    def fire_special(self):
        p = self.player
        if self.state != "play" or not p.alive:
            return
        if p.sp_lvl == 0:
            self.hint("Compre o míssil na loja")
            return
        if self.boss is None or self.boss.dead:
            self.hint("O míssil só funciona contra bosses")
            return
        if p.sp_cd > 0:
            return
        offs = (0,) if p.sp_lvl < 3 else (-18, 18)
        for ox in offs:
            self.missiles.append(Missile(p.x + ox, p.y - p.h / 2, p.special_dmg))
        p.sp_cd = p.special_cooldown
        self.snd.play("laser2")

    def hint(self, text):
        if self.hint_t <= 0:
            self.hint_t = 1.5
            self.popup(text, self.player.x, self.player.y - 60, (255, 220, 120))

    def boss_attack(self, boss, kind):
        p = self.player
        if kind == "fan":
            n = boss.fan_n
            base = math.atan2(p.y - boss.y, p.x - boss.x)
            span = math.radians(60)
            for i in range(n):
                a = base + (i - (n - 1) / 2) * (span / max(1, n - 1))
                self.enemy_shot(boss.x, boss.y + boss.h * 0.3, a, 300, 12)
        elif kind == "rain":
            xs = [p.x] + [random.uniform(40, W - 40) for _ in range(boss.rain_n - 1)]
            for x in xs:
                self.hazards.append(RamHazard("v", x))
        elif kind == "sweep":
            side = random.choice((-1, 1))
            y = clamp(p.y + random.uniform(-40, 40), 100, H - 40)
            self.hazards.append(RamHazard("h", y, side))
        elif kind == "summon":
            for ox in (-100, 100):
                self.spawn_enemy(random.choice(("gpu", "cpu")), clamp(boss.x + ox, 60, W - 60), boss.y)

    # --- efeitos ---
    def explosion(self, x, y, size=1.0):
        n = int(18 * size) if size >= 0.5 else 5
        for _ in range(n):
            a = random.uniform(0, math.tau)
            sp = random.uniform(60, 260) * math.sqrt(size)
            life = random.uniform(0.35, 0.8)
            col = random.choice(((255, 220, 60), (255, 140, 30), (255, 70, 40), (255, 255, 255)))
            self.parts.append([x, y, math.cos(a) * sp, math.sin(a) * sp, life, life,
                               random.uniform(2, 6) * math.sqrt(size), col])
        if size >= 0.5:
            self.rings.append([x, y, 40 * size, 0.35, 0.35])

    def trail(self, x, y):
        self.parts.append([x, y, random.uniform(-20, 20), random.uniform(-20, 20),
                           0.3, 0.3, 3, (255, 160, 40)])

    def popup(self, text, x, y, color=(255, 255, 255)):
        self.popups.append([text, x, y, 1.1, color])

    # --- dano / mortes ---
    def hurt(self, d):
        p = self.player
        if p.inv > 0 or not p.alive:
            return
        d = int(round(d * (1 + 0.025 * (diff_round(self.round) - 1))))   # inimigos batem mais forte com a rodada
        p.hp -= d
        p.inv = 1.0
        self.shake = 0.25
        self.snd.play("zap")
        if p.hp <= 0:
            p.hp = 0
            p.alive = False
            self.dying = 1.6
            self.explosion(p.x, p.y, 2.0)
            self.snd.play("lose")

    def kill_enemy(self, e, reward=True):
        e.dead = True
        self.explosion(e.x, e.y, 0.7 if e.kind in ("nave", "ram") else 1.0)
        self.snd.play("shieldDown")
        if not reward:
            return
        pts = int(e.pts * (1 + 0.05 * (e.rnd - 1)))     # mais pontos nas rodadas dificeis
        self.points += pts
        self.score += pts
        self.popup("+%d" % pts, e.x, e.y - 10, (255, 230, 90))
        self.credit_ship("kills")            # so a nave em uso recebe a eliminacao
        self.save["kills"][e.kind] = self.save["kills"].get(e.kind, 0) + 1
        self.check_unlocks()
        r = random.random()
        if r < 0.08:
            self.items.append(Item("hp", e.x, e.y))
        elif r < 0.15:
            self.items.append(Item("dmg", e.x, e.y))

    def damage_boss(self, dmg):
        b = self.boss
        if b is None or b.dead:
            return
        b.hp -= dmg
        b.flash = 0.06
        if b.hp <= 0:
            self.boss_defeated()

    def boss_defeated(self):
        b = self.boss
        b.dead = True
        for _ in range(7):
            self.explosion(b.x + random.uniform(-70, 70), b.y + random.uniform(-50, 50), 1.8)
        self.shake = 0.8
        self.points += b.pts
        self.score += b.pts
        self.popup("+%d" % b.pts, b.x, b.y, (255, 230, 90))
        self.credit_ship("bosses")           # so a nave em uso recebe o boss
        for e in self.enemies:
            self.kill_enemy(e, reward=False)
        self.enemies = []
        self.hazards = []
        self.bullets = [x for x in self.bullets if x.friendly]
        # progresso das naves
        self.save["boss_kills"] += 1
        if self.round <= TOTAL_ROUNDS:
            if b.key not in self.save["bosses_beaten"]:
                self.save["bosses_beaten"].append(b.key)
                self.save["bosses_beaten"].sort()
        else:
            self.save["inf_bosses"] += 1
        self.check_unlocks()
        p = self.player
        p.hp = min(p.max_hp, p.hp + p.max_hp * 0.4)
        self.banner = ["BOSS DERROTADO!", "Cupons recuperados", 2.4, (120, 255, 140)]
        self.boss = None
        final = self.round >= TOTAL_ROUNDS and not self.infinite
        self.after = ["victory" if final else "upgrade", 2.4]
        self.save_game()

    # ------------------------------------------------------------------
    # eventos
    # ------------------------------------------------------------------
    def handle_event(self, e):
        if e.type == pygame.QUIT:
            self.quit()
        st = self.state
        if st == "menu":
            self.event_menu(e)
        elif st == "name":
            self.event_name(e)
        elif st == "play":
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_SPACE:
                    self.fire_special()
                elif e.key in (pygame.K_ESCAPE, pygame.K_p):
                    self.state = "pause"
                elif e.key == pygame.K_l:
                    self.open_shop()
            elif self.btn_shop.hit(e):
                self.open_shop()
        elif st == "pause":
            self.event_pause(e)
        elif st == "upgrade":
            self.event_upgrade(e)
        elif st == "settings":
            self.event_settings(e)
        elif st == "fleet":
            self.event_fleet(e)
        elif st == "gameover":
            if self.btn_a.hit(e):
                self.start_run(self.player.idx)
            elif self.btn_b.hit(e):
                self.to_menu()
        elif st == "victory":
            if self.btn_a.hit(e):          # rodadas infinitas
                self.infinite = True
                self.notices.append(["Modo infinito: bosses voltam mais fortes!", 3.5])
                self.player.hp = self.player.max_hp
                self.enter_shop()
            elif self.btn_b.hit(e):
                self.to_menu()

    def open_shop(self):
        """Abre a loja no meio do jogo (o jogo fica parado ate voltar)."""
        if self.state == "play" and self.player.alive:
            self.shop_next = False
            self.state = "upgrade"

    def can_buy_something(self):
        return any(lvl < mx and self.points >= cost for _, _, lvl, mx, cost in self.upgrade_list())

    def event_pause(self, e):
        if e.type == pygame.KEYDOWN and e.key in (pygame.K_ESCAPE, pygame.K_p):
            self.state = "play"
        elif self.btn_pause[0].hit(e):
            self.state = "play"
        elif self.btn_pause[1].hit(e):
            self.shop_next = False
            self.state = "upgrade"
        elif self.btn_pause[2].hit(e):
            self.open_fleet("pause")
        elif self.btn_pause[3].hit(e):
            self.open_settings("pause")
        elif self.btn_pause[4].hit(e):
            self.to_menu()

    def ask_name(self):
        n = self.save.get("name")
        self.name_buf = n if n and n != "Player" else ""
        self.state = "name"

    def confirm_name(self):
        self.save["name"] = (self.name_buf.strip() or "Player")[:12]
        self.save_game()
        self.state = "menu"

    def event_name(self, e):
        if e.type == pygame.KEYDOWN:
            if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.confirm_name()
            elif e.key == pygame.K_BACKSPACE:
                self.name_buf = self.name_buf[:-1]
            elif e.unicode and e.unicode.isprintable() and len(self.name_buf) < 12:
                self.name_buf += e.unicode
        elif self.btn_name_ok.hit(e):
            self.confirm_name()

    def to_menu(self):
        if self.state in ("pause", "upgrade") and self.player.alive:
            self.save_run(self.resume_round())
        else:
            self.clear_run()
        self.state = "menu"
        self.bg_name = BG_ORDER[0]
        self.reset_lists()
        self.save_game()

    # ------------------------------------------------------------------
    # loja de naves + missoes individuais por nave
    # ------------------------------------------------------------------
    def ship_stats(self, i):
        """Progresso INDIVIDUAL da nave i (inimigos, bosses, skin)."""
        return self.save["ships"][str(i)]

    def skin_on(self, i):
        st = self.ship_stats(i)
        return bool(st["skin"] and st["skin_on"] and SHIP_SKIN[i] is not None)

    def make_player(self, idx):
        return Player(idx, self.skin_on(idx))

    def select_ship(self, i):
        if not self.unlocked(i):
            return False
        self.sel = i
        self.save["selected"] = i
        self.save_game()
        return True

    def credit_ship(self, key):
        """Conta a eliminacao SOMENTE para a nave que esta sendo usada."""
        i = self.player.idx
        self.ship_stats(i)[key] += 1
        self.check_mission(i)

    def check_mission(self, i):
        st = self.ship_stats(i)
        if st["skin"] or st["kills"] < MISSION_KILLS or st["bosses"] < MISSION_BOSSES:
            return
        st["skin"] = True                    # missao cumprida: SOMENTE esta nave ganha a skin
        st["skin_on"] = True
        if self.player.idx == i:
            self.player.set_ship(i, self.skin_on(i))
        self.notices.append(["Skin desbloqueada: %s %s!" % (SHIPS[i]["name"], SHIPS[i].get("skin_name", "")), 4.0])
        self.snd.play("twoTone")
        self.save_game()

    def switch_ship(self, i):
        """Troca a nave no meio da partida SEM reiniciar fase, pontos, upgrades ou progresso."""
        p = self.player
        if not self.unlocked(i) or i == p.idx:
            return
        ratio = p.hp / float(p.max_hp)
        p.set_ship(i, self.skin_on(i))
        p.hp = max(1.0, ratio * p.max_hp)    # mantem a % de vida
        p.fire_t = 0.0
        self.select_ship(i)
        self.save_run(self.round)

    def toggle_skin(self, i):
        st = self.ship_stats(i)
        st["skin_on"] = not st["skin_on"]
        if self.fleet_back == "pause" and self.player.idx == i:
            self.player.set_ship(i, self.skin_on(i))
        self.save_game()

    def fleet_rect(self, slot):
        return pygame.Rect(19 + (slot % 4) * 219, 80 + (slot // 4) * 278, 205, 268)

    def fleet_ids(self):
        a = self.fleet_page * FLEET_PER_PAGE
        return list(range(a, min(len(SHIPS), a + FLEET_PER_PAGE)))

    def open_fleet(self, back):
        self.fleet_back = back
        self.fleet_page = 0
        self.fleet_msg = None
        self.state = "fleet"

    def close_fleet(self):
        self.save_game()
        self.state = self.fleet_back

    def choose_ship(self, i):
        if self.fleet_back == "pause":
            self.switch_ship(i)
        else:
            self.select_ship(i)
        self.fleet_msg = ["Nave selecionada: %s" % SHIPS[i]["name"], 2.5]

    def event_fleet(self, e):
        if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            self.close_fleet()
            return
        if self.btn_fleet_back.hit(e):
            self.close_fleet()
            return
        pages = (len(SHIPS) + FLEET_PER_PAGE - 1) // FLEET_PER_PAGE
        if pages > 1:
            if self.btn_prev.hit(e):
                self.fleet_page = (self.fleet_page - 1) % pages
                return
            if self.btn_next.hit(e):
                self.fleet_page = (self.fleet_page + 1) % pages
                return
        for slot, i in enumerate(self.fleet_ids()):
            if self.fleet_sel[slot].hit(e) and self.unlocked(i):
                self.choose_ship(i)
            elif self.fleet_skin[slot].hit(e) and self.ship_stats(i)["skin"] and SHIP_SKIN[i] is not None:
                self.toggle_skin(i)

    def cycle_ship(self, step):
        n = len(SHIPS)
        for k in range(1, n + 1):
            j = (self.sel + step * k) % n
            if self.unlocked(j):
                self.select_ship(j)
                return

    def event_menu(self, e):
        if e.type == pygame.KEYDOWN:
            if e.key in (pygame.K_LEFT, pygame.K_a):
                self.cycle_ship(-1)
            elif e.key in (pygame.K_RIGHT, pygame.K_d):
                self.cycle_ship(1)
            elif e.key in (pygame.K_RETURN, pygame.K_SPACE) and self.unlocked(self.sel):
                self.start_run(self.sel)
            elif e.key == pygame.K_ESCAPE:
                self.quit()
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.btn_fleet.hit(e):
                self.open_fleet("menu")
            elif self.btn_new.hit(e) and self.unlocked(self.sel):
                self.start_run(self.sel)
            elif self.btn_continue.hit(e) and self.save["run"] and self.unlocked(self.sel):
                self.continue_run(self.sel)
            elif self.btn_cfg.hit(e):
                self.open_settings("menu")
            elif self.btn_name.hit(e):
                self.ask_name()

    # --- loja ---
    @staticmethod
    def upgrade_cost(lvl):
        return int(120 + 80 * lvl + 4 * lvl * lvl)

    def upgrade_list(self):
        p = self.player
        lst = [("hp", "Vida +30", p.hp_lvl, INF_LVL, self.upgrade_cost(p.hp_lvl)),
               ("dmg", "Dano +20%", p.dmg_lvl, INF_LVL, self.upgrade_cost(p.dmg_lvl))]
        if p.sp_lvl == 0:
            lst.append(("sp", "Comprar míssil especial", 0, 8, 350))
        else:
            lst.append(("sp", "Melhorar míssil", p.sp_lvl, 8, 250 + 150 * p.sp_lvl))
        return lst

    def event_upgrade(self, e):
        p = self.player
        for btn, (key, _, lvl, mx, cost) in zip(self.btn_up, self.upgrade_list()):
            if btn.hit(e) and lvl < mx and self.points >= cost:
                self.points -= cost
                if key == "hp":
                    p.hp_lvl += 1
                    p.hp = p.max_hp
                elif key == "dmg":
                    p.dmg_lvl += 1
                else:
                    p.sp_lvl += 1
                self.snd.play("twoTone")
                self.save_run(self.resume_round())
        if self.btn_cont.hit(e):
            self.state = "play"
            if self.shop_next:
                self.start_round(self.round + 1)
        elif self.btn_menu.hit(e):
            self.to_menu()

    # --- configuracoes ---
    def open_settings(self, back):
        self.settings_back = back
        self.confirm_lock = 0.0
        self.dragging = 0
        self.state = "settings"

    def close_settings(self):
        self.confirm_lock = 0.0
        self.save_game()
        self.state = self.settings_back

    def set_volume(self, v):
        v = clamp(v, 0.0, 1.0)
        self.save["volume"] = v
        self.snd.set_volume(v)

    def set_music(self, v):
        v = clamp(v, 0.0, 1.0)
        self.save["music"] = v
        self.snd.set_music(v)

    def slider_set(self, mx, which=1):
        r = self.slider if which == 1 else self.slider2
        v = (mx - r.x) / float(r.w)
        if which == 1:
            self.set_volume(v)
        else:
            self.set_music(v)

    def event_settings(self, e):
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                self.close_settings()
            elif e.key == pygame.K_LEFT:
                self.set_volume(self.save["volume"] - 0.05)
            elif e.key == pygame.K_RIGHT:
                self.set_volume(self.save["volume"] + 0.05)
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.slider.inflate(24, 26).collidepoint(e.pos):
                self.dragging = 1
                self.slider_set(e.pos[0], 1)
            elif self.slider2.inflate(24, 26).collidepoint(e.pos):
                self.dragging = 2
                self.slider_set(e.pos[0], 2)
            elif self.btn_back.hit(e):
                self.close_settings()
        elif e.type == pygame.MOUSEMOTION and self.dragging:
            self.slider_set(e.pos[0], self.dragging)
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1 and self.dragging:
            if self.dragging == 1:
                self.snd.play("laser1")
            self.dragging = 0
            self.save_game()

    def quit(self):
        if self.state in ("play", "pause", "upgrade", "settings", "fleet") and self.player.alive and self.after is None:
            self.save_run(self.resume_round())
        else:
            self.save_game()
        pygame.quit()
        sys.exit()

    # ------------------------------------------------------------------
    # update
    # ------------------------------------------------------------------
    def update(self, dt):
        # tempo real do frame (sem o limite de 0.05 do dt) para o bonus durar 15s de verdade
        try:
            real = clock.get_time() / 1000.0
        except Exception:
            real = 0.0
        self.real_dt = min(real, 0.5) if real > 0 else dt
        self.bg_off += 40 * dt
        for s in self.stars:
            s[1] += s[2] * dt
            if s[1] > H + 10:
                s[0], s[1] = random.uniform(0, W), -10
        self.shake = max(0.0, self.shake - dt)
        self.hint_t = max(0.0, self.hint_t - dt)
        self.confirm_lock = max(0.0, self.confirm_lock - dt)
        if self.fleet_msg:
            self.fleet_msg[1] -= dt
            if self.fleet_msg[1] <= 0:
                self.fleet_msg = None
        for n in self.notices:
            n[1] -= dt
        self.notices = [n for n in self.notices if n[1] > 0]
        if self.state == "load":
            self.load_t += dt
            if self.load_t > 3.2:
                if self.save.get("name"):
                    self.state = "menu"
                else:
                    self.ask_name()
        if self.state == "play":
            self.update_play(dt)

    def update_fx(self, dt):
        for q in self.parts:
            q[0] += q[2] * dt
            q[1] += q[3] * dt
            q[2] *= max(0.0, 1 - 2.5 * dt)
            q[3] *= max(0.0, 1 - 2.5 * dt)
            q[4] -= dt
        self.parts = [q for q in self.parts if q[4] > 0]
        for r in self.rings:
            r[3] -= dt
        self.rings = [r for r in self.rings if r[3] > 0]
        for pu in self.popups:
            pu[2] -= 30 * dt
            pu[3] -= dt
        self.popups = [pu for pu in self.popups if pu[3] > 0]

    def update_play(self, dt):
        p = self.player
        keys = pygame.key.get_pressed()
        firing = pygame.mouse.get_pressed()[0] and not self.btn_shop.rect.collidepoint(pygame.mouse.get_pos())
        if p.alive:
            p.update(dt, keys, firing, self)
        else:
            self.dying -= dt
            if self.dying <= 0:
                self.clear_run()
                self.state = "gameover"
                return
        if self.banner:
            self.banner[2] -= dt
            if self.banner[2] <= 0:
                self.banner = None

        # surgimento de inimigos
        if self.boss is None and not self.cleared and not self.after:
            self.spawn_t -= dt
            if self.queue and self.spawn_t <= 0:
                self.spawn_enemy(self.queue.pop())
                self.spawn_t = max(0.35, 1.25 - 0.05 * self.round)
        elif self.boss is not None and self.boss.entered:
            self.minion_t -= dt
            if self.minion_t <= 0 and len(self.enemies) < 3:
                kinds = ["nave", "ram", "gpu", "cpu", "mobo"][:2 + self.round // 5]
                self.spawn_enemy(random.choice(kinds))
                self.minion_t = 7.0

        for e in self.enemies:
            e.update(dt, self)
        if self.boss is not None:
            self.boss.update(dt, self)
        for b in self.bullets:
            b.update(dt)
        for h in self.hazards:
            h.update(dt)
        for it in self.items:
            it.update(dt)
        for m in self.missiles:
            m.update(dt, self)
        self.collisions()
        self.update_fx(dt)

        self.enemies = [e for e in self.enemies if not e.dead]
        self.bullets = [b for b in self.bullets if not b.dead]
        self.hazards = [h for h in self.hazards if not h.dead]
        self.items = [i for i in self.items if not i.dead]
        self.missiles = [m for m in self.missiles if not m.dead]

        # fim de rodada normal
        if (self.round % 5 != 0 and not self.queue and not self.enemies and not self.cleared
                and not self.after and self.spawn_t <= 0 and p.alive):
            self.cleared = True
            self.clear_t = 2.0
            bonus = 20 + 5 * self.round
            self.points += bonus
            self.score += bonus
            self.banner = ["RODADA COMPLETA", "bônus +%d" % bonus, 2.0, (120, 255, 140)]
        if self.cleared:
            self.clear_t -= dt
            if self.clear_t <= 0:
                self.cleared = False
                p.hp = min(p.max_hp, p.hp + p.max_hp * 0.15)
                if SHOP_EVERY_ROUND:
                    self.enter_shop()
                else:
                    self.start_round(self.round + 1)

        if self.after:
            self.after[1] -= dt
            if self.after[1] <= 0:
                kind = self.after[0]
                self.after = None
                if kind == "victory":
                    self.clear_run()
                    self.state = "victory"
                else:
                    self.enter_shop()

    def collisions(self):
        p = self.player
        boss = self.boss
        for b in self.bullets:
            if not b.friendly or b.dead:
                continue
            if boss is not None and not boss.dead and boss.y > 40 and b.rect.colliderect(boss.hit):
                b.dead = True
                self.explosion(b.x, b.y, 0.2)
                self.damage_boss(b.dmg)
                boss = self.boss
                continue
            for e in self.enemies:
                if not e.dead and b.rect.colliderect(e.hit):
                    b.dead = True
                    e.hp -= b.dmg
                    e.flash = 0.08
                    self.explosion(b.x, b.y, 0.2)
                    if e.hp <= 0:
                        self.kill_enemy(e)
                    break
        for m in self.missiles:
            if boss is not None and not boss.dead and m.rect.colliderect(boss.hit):
                m.dead = True
                self.explosion(m.x, m.y, 1.3)
                self.shake = max(self.shake, 0.2)
                self.damage_boss(m.dmg)
                boss = self.boss
        if not p.alive:
            return
        for b in self.bullets:
            if not b.friendly and not b.dead and b.rect.colliderect(p.hit):
                b.dead = True
                self.hurt(b.dmg)
        for e in self.enemies:
            if not e.dead and e.hit.colliderect(p.hit):
                if p.inv <= 0:
                    self.hurt(18)
                    self.kill_enemy(e)
        if boss is not None and not boss.dead and boss.hit.colliderect(p.hit):
            self.hurt(25)
        for h in self.hazards:
            if h.warn <= 0 and h.hit.colliderect(p.hit):
                self.hurt(25)
        for it in self.items:
            if not it.dead and it.rect.colliderect(p.hit):
                it.dead = True
                self.snd.play("twoTone")
                if it.kind == "hp":
                    p.hp = min(p.max_hp, p.hp + p.max_hp * 0.25)
                    self.popup("+VIDA", p.x, p.y - 40, (120, 255, 140))
                else:
                    p.boost = BOOST_TIME
                    self.popup("+DANO", p.x, p.y - 40, (255, 220, 60))

    # ------------------------------------------------------------------
    # desenho
    # ------------------------------------------------------------------
    def draw(self):
        w = self.world
        self.draw_bg(w)
        st = self.state
        if st in ("load", "name"):
            self.draw_load(w)
            if st == "name":
                self.draw_name(w)
        elif st == "menu":
            self.draw_menu(w)
        elif st == "fleet":
            if self.fleet_back == "pause":
                self.draw_play(w)
                self.dim(w, 215)
            else:
                self.dim(w, 130)
            self.draw_fleet(w)
        elif st == "settings":
            if self.settings_back == "pause":
                self.draw_play(w)
            else:
                self.draw_menu(w)
            self.dim(w, 200)
            self.draw_settings(w)
        else:
            self.draw_play(w)
            if st == "pause":
                self.dim(w)
                draw_text(w, "PAUSADO", F_BIG, (255, 255, 255), W // 2, 150)
                labels = ["Continuar", "Loja de upgrades", "ESCOLHER NAVE", "Configurações", "Voltar ao Menu"]
                for btn, lab in zip(self.btn_pause, labels):
                    btn.draw(w, [(lab, F_SMALL)])
            elif st == "upgrade":
                self.draw_upgrade(w)
            elif st == "gameover":
                self.dim(w)
                draw_text(w, "FIM DE JOGO", F_BIG, (255, 90, 90), W // 2, 190)
                extra = " (infinito)" if self.infinite else ""
                draw_text(w, "Você chegou à rodada %d%s" % (self.round, extra),
                          F_SMALL, (255, 255, 255), W // 2, 290)
                draw_text(w, "%s: %d pts" % (self.save.get("name") or "Player", self.score), F_SMALL,
                          (255, 230, 90), W // 2, 335)
                self.btn_a.draw(w, [("Jogar de novo", F_SMALL)])
                self.btn_b.draw(w, [("Voltar ao Menu", F_SMALL)])
            elif st == "victory":
                self.dim(w)
                draw_text(w, "VOCÊ VENCEU!", F_BIG, (120, 255, 140), W // 2, 170)
                draw_text(w, "Os cupons foram recuperados!", F_SMALL, (255, 255, 255), W // 2, 270)
                draw_text(w, "Promoção conquistada: hora de comprar RAM", F_SMALL,
                          (255, 255, 255), W // 2, 310)
                draw_text(w, "%s: %d pts" % (self.save.get("name") or "Player", self.score), F_SMALL,
                          (255, 230, 90), W // 2, 370)
                self.btn_a.draw(w, [("Rodadas infinitas", F_SMALL), ("novas naves", F_TINY)])
                self.btn_b.draw(w, [("Voltar ao Menu", F_SMALL)])
        if st != "fleet":
            self.draw_notices(w)
        amp = int(10 * min(1.0, self.shake * 3))
        ox = random.randint(-amp, amp) if amp else 0
        oy = random.randint(-amp, amp) if amp else 0
        screen.fill((0, 0, 0))
        screen.blit(w, (ox, oy))

    def dim(self, surf, alpha=150):
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((0, 0, 0, alpha))
        surf.blit(ov, (0, 0))

    def draw_bg(self, surf):
        bg = BG[self.bg_name]
        bw, bh = bg.get_size()
        off = int(self.bg_off) % bh
        for x in range(0, W, bw):
            for y in range(-bh, H, bh):
                surf.blit(bg, (x, y + off))
        for s in self.stars:
            blit_c(surf, s[3], s[0], s[1])

    def draw_notices(self, surf):
        for i, (text, life) in enumerate(self.notices):
            draw_text(surf, text, F_SMALL, (255, 230, 90), W // 2, 110 + i * 30)

    def draw_play(self, surf):
        for h in self.hazards:
            h.draw(surf)
        for it in self.items:
            it.draw(surf)
        for e in self.enemies:
            e.draw(surf)
        if self.boss is not None:
            self.boss.draw(surf)
        if self.player.alive:
            self.player.draw(surf)
        for b in self.bullets:
            b.draw(surf)
        for m in self.missiles:
            m.draw(surf)
        for q in self.parts:
            r = int(q[6] * q[4] / q[5])
            if r >= 1:
                pygame.draw.circle(surf, q[7], (int(q[0]), int(q[1])), r)
        for r in self.rings:
            frac = 1 - r[3] / r[4]
            pygame.draw.circle(surf, (255, 200, 100), (int(r[0]), int(r[1])),
                               int(6 + (r[2] - 6) * frac), 3)
        for text, x, y, life, col in self.popups:
            draw_text(surf, text, F_TINY, col, x, y)
        self.draw_hud(surf)
        if self.banner and self.state == "play":
            title, sub, life, col = self.banner
            alpha = int(255 * min(1.0, life / 0.5))
            t1 = F_BIG.render(title, True, col)
            t2 = F_MED.render(sub, True, (255, 255, 255))
            t1.set_alpha(alpha)
            t2.set_alpha(alpha)
            blit_c(surf, t1, W // 2, 250)
            blit_c(surf, t2, W // 2, 315)

    def draw_hud(self, surf):
        p = self.player
        pygame.draw.rect(surf, (40, 40, 40), (14, 14, 220, 20), border_radius=4)
        ratio = clamp(p.hp / p.max_hp, 0, 1)
        col = (int(255 * (1 - ratio) + 40 * ratio), int(70 + 170 * ratio), 60)
        if ratio > 0:
            pygame.draw.rect(surf, col, (14, 14, int(220 * ratio), 20), border_radius=4)
        pygame.draw.rect(surf, (255, 255, 255), (14, 14, 220, 20), 2, border_radius=4)
        draw_text(surf, "HP %d/%d" % (p.hp, p.max_hp), F_TINY, (255, 255, 255), 124, 24)
        rtxt = ("Rodada %d  INFINITO" % self.round if self.infinite
                else "Rodada %d/%d" % (self.round, TOTAL_ROUNDS))
        draw_text(surf, rtxt, F_SMALL, (255, 255, 255), 14, 46, anchor="topleft")
        draw_text(surf, "Pontos %d" % self.points, F_SMALL, (255, 230, 90), 14, 72, anchor="topleft")
        draw_text(surf, "ESC: pausa e config   L: loja", F_TINY, (170, 170, 190), W - 14, H - 14,
                  anchor="bottomright")
        self.btn_shop.draw(surf, [("LOJA!" if self.can_buy_something() else "LOJA", F_SMALL)])
        if p.boost > 0:
            draw_text(surf, "DANO x1.6  %ds" % math.ceil(p.boost), F_TINY, (255, 220, 60),
                      14, 100, anchor="topleft")
            pygame.draw.rect(surf, (60, 50, 0), (14, 120, 150, 8))
            pygame.draw.rect(surf, (255, 220, 60), (14, 120, int(150 * clamp(p.boost / BOOST_TIME, 0, 1)), 8))
        if p.sp_lvl == 0:
            draw_text(surf, "Míssil: compre na loja", F_TINY, (170, 170, 190),
                      14, H - 14, anchor="bottomleft")
        else:
            state = "PRONTO" if p.sp_cd <= 0 else "%.1fs" % p.sp_cd
            draw_text(surf, "ESPAÇO: Míssil Nv%d  %s" % (p.sp_lvl, state), F_TINY,
                      (120, 255, 140) if p.sp_cd <= 0 else (255, 200, 120),
                      14, H - 14, anchor="bottomleft")
        b = self.boss
        if b is not None:
            bx, bw = 250, 400
            draw_text(surf, b.name, F_TINY, (255, 200, 200), W // 2, 14)
            pygame.draw.rect(surf, (60, 0, 0), (bx, 28, bw, 16), border_radius=4)
            pygame.draw.rect(surf, (230, 40, 40), (bx, 28, int(bw * clamp(b.hp / b.max_hp, 0, 1)), 16),
                             border_radius=4)
            pygame.draw.rect(surf, (255, 255, 255), (bx, 28, bw, 16), 2, border_radius=4)

    def draw_upgrade(self, surf):
        self.dim(surf, 175)
        p = self.player
        draw_text(surf, "LOJA DE UPGRADES", F_BIG, (255, 230, 90), W // 2, 70)
        draw_text(surf, "Pontos: %d" % self.points, F_MED, (255, 255, 255), W // 2, 135)
        draw_text(surf, "Clique nos botões amarelos para comprar", F_TINY, (200, 200, 230), W // 2, 160)
        sp_txt = "Míssil: dano %d" % p.special_dmg if p.sp_lvl else "Míssil: não comprado"
        draw_text(surf, "Vida máx %d   Dano %.1f   %s" % (p.max_hp, p.damage, sp_txt), F_TINY,
                  (200, 200, 230), W // 2, 188)
        for btn, (key, title, lvl, mx, cost) in zip(self.btn_up, self.upgrade_list()):
            if lvl >= mx:
                btn.draw(surf, [(title, F_SMALL), ("NÍVEL MÁXIMO", F_TINY)], enabled=False)
            else:
                can = self.points >= cost
                nv = "Nv %d" % lvl if mx >= INF_LVL else "Nv %d/%d" % (lvl, mx)
                btn.draw(surf, [(title, F_SMALL),
                                ("Custo %d   %s" % (cost, nv), F_TINY)], enabled=can)
        self.btn_cont.draw(surf, [("Próxima rodada" if self.shop_next else "Voltar ao jogo", F_SMALL)])
        self.btn_menu.draw(surf, [("Voltar ao Menu", F_SMALL)])

    def draw_load(self, surf):
        """Tela de carregamento: as naves vao aparecendo em volta do titulo."""
        t = self.load_t
        self.dim(surf, 110)
        for i in range(len(SHIPS)):
            a = clamp((t - 0.3 - i * 0.28) / 0.55, 0.0, 1.0)
            if a <= 0:
                continue
            ang = i / len(SHIPS) * math.tau - math.pi / 2
            k = 1 - a
            x = W / 2 + math.cos(ang) * (330 + k * 400)
            y = H / 2 + math.sin(ang) * (240 + k * 300) + math.sin(t * 2 + i) * 7
            img = SHIP_MENU[i].copy()
            img.set_alpha(int(255 * a))
            blit_c(surf, img, x, y)
        for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3)):
            draw_text(surf, "SPACE RAM", F_BIG, (255, 140, 0), W // 2 + dx, H // 2 + dy, shadow=False)
        draw_text(surf, "SPACE RAM", F_BIG, (255, 230, 90), W // 2, H // 2)
        prog = clamp(t / 3.2, 0.0, 1.0)
        draw_text(surf, "Carregando...", F_TINY, (200, 200, 230), W // 2, H - 125)
        pygame.draw.rect(surf, (40, 40, 70), (W // 2 - 150, H - 100, 300, 16), border_radius=6)
        pygame.draw.rect(surf, (255, 210, 0), (W // 2 - 150, H - 100, int(300 * prog), 16), border_radius=6)
        pygame.draw.rect(surf, (255, 255, 255), (W // 2 - 150, H - 100, 300, 16), 2, border_radius=6)

    def draw_name(self, surf):
        self.dim(surf, 175)
        draw_text(surf, "Qual é o seu nome?", F_MED, (255, 230, 90), W // 2, 290)
        box = pygame.Rect(W // 2 - 200, 340, 400, 64)
        pygame.draw.rect(surf, (20, 20, 55), box, border_radius=10)
        pygame.draw.rect(surf, (255, 210, 0), box, 3, border_radius=10)
        if self.name_buf:
            cur = "_" if (pygame.time.get_ticks() // 500) % 2 == 0 else " "
            draw_text(surf, self.name_buf + cur, F_MED, (255, 255, 255), box.centerx, box.centery)
        else:
            draw_text(surf, "Digite seu nome", F_SMALL, (130, 130, 170), box.centerx, box.centery)
        self.btn_name_ok.draw(surf, [("Jogar", F_MED)])
        draw_text(surf, "Escreva e aperte Enter", F_TINY, (200, 200, 230), W // 2, 540)

    def draw_settings(self, surf):
        draw_text(surf, "CONFIGURAÇÕES", F_BIG, (255, 230, 90), W // 2, 75)
        for lab, key, sl, ly in (("Efeitos", "volume", self.slider, 145), ("Música", "music", self.slider2, 255)):
            vol = self.save[key]
            draw_text(surf, "%s: %d%%" % (lab, int(round(vol * 100))), F_MED, (255, 255, 255), W // 2, ly)
            pygame.draw.rect(surf, (50, 50, 80), sl, border_radius=8)
            pygame.draw.rect(surf, (255, 210, 0), (sl.x, sl.y, int(sl.w * vol), sl.h), border_radius=8)
            pygame.draw.rect(surf, (255, 255, 255), sl, 2, border_radius=8)
            pygame.draw.circle(surf, (255, 255, 255), (int(sl.x + sl.w * vol), sl.centery), 15)
            pygame.draw.circle(surf, (255, 150, 0), (int(sl.x + sl.w * vol), sl.centery), 15, 3)
        draw_text(surf, "Arraste as barras para ajustar (0% = mudo)", F_TINY, (200, 200, 230), W // 2, 350)
        self.btn_back.draw(surf, [("Voltar", F_SMALL)])

    def draw_fleet(self, surf):
        draw_text(surf, "ESCOLHER NAVE", F_MED, (255, 230, 90), W // 2, 30)
        if self.fleet_msg:
            draw_text(surf, self.fleet_msg[0], F_TINY, (120, 255, 140), W // 2, 62)
        else:
            draw_text(surf, "Missão de cada nave: %d inimigos + %d bosses USANDO ELA = skin" % (MISSION_KILLS, MISSION_BOSSES),
                      F_TINY, (200, 200, 230), W // 2, 62)
        cur = self.player.idx if self.fleet_back == "pause" else self.sel
        for slot, i in enumerate(self.fleet_ids()):
            r = self.fleet_rect(slot)
            sh, st, unl = SHIPS[i], self.ship_stats(i), self.unlocked(i)
            pygame.draw.rect(surf, (20, 20, 55), r, border_radius=12)
            pygame.draw.rect(surf, (255, 210, 0) if i == cur else ((90, 90, 160) if unl else (80, 50, 90)), r,
                             4 if i == cur else 2, border_radius=12)
            img = ship_img(i, self.skin_on(i), menu=True)
            if not unl:
                img = img.copy()
                img.set_alpha(90)
            blit_c(surf, img, r.centerx, r.y + 42)
            draw_text(surf, sh["name"], F_SMALL, (255, 255, 255), r.centerx, r.y + 88)
            draw_text(surf, "DESBLOQUEADA" if unl else "BLOQUEADA", F_TINY,
                      (120, 255, 140) if unl else (255, 90, 90), r.centerx, r.y + 110)
            for lab, val, goal, y in (("Inimigos", st["kills"], MISSION_KILLS, 130), ("Bosses", st["bosses"], MISSION_BOSSES, 158)):
                done = val >= goal
                draw_text(surf, "%s %d/%d" % (lab, min(val, goal), goal), F_TINY,
                          (120, 255, 140) if done else (230, 230, 255), r.x + 20, r.y + y, anchor="midleft")
                pygame.draw.rect(surf, (40, 40, 70), (r.x + 20, r.y + y + 9, 165, 8), border_radius=4)
                pygame.draw.rect(surf, (120, 255, 140) if done else (90, 200, 255),
                                 (r.x + 20, r.y + y + 9, int(165 * clamp(val / float(goal), 0.0, 1.0)), 8), border_radius=4)
            if st["skin"] and SHIP_SKIN[i] is not None:
                self.fleet_skin[slot].draw(surf, [("SKIN LIGADA" if st["skin_on"] else "SKIN DESLIG.", F_TINY)])
            elif st["skin"]:
                draw_text(surf, "Skin completa", F_TINY, (120, 255, 140), r.centerx, r.y + 197)
            else:
                draw_text(surf, "Skin: bloqueada", F_TINY, (150, 150, 185), r.centerx, r.y + 197)
            if unl:
                if i == cur:
                    self.fleet_sel[slot].draw(surf, [("EM USO", F_TINY)], enabled=False)
                else:
                    self.fleet_sel[slot].draw(surf, [("SELECIONAR", F_TINY)])
            else:
                for j, line in enumerate(sh["req_lines"]):
                    draw_text(surf, line, F_TINY, (255, 215, 120), r.centerx, r.y + 224 + j * 16)
        self.btn_fleet_back.draw(surf, [("Voltar", F_SMALL)])
        pages = (len(SHIPS) + FLEET_PER_PAGE - 1) // FLEET_PER_PAGE
        if pages > 1:
            self.btn_prev.draw(surf, [("<", F_SMALL)])
            self.btn_next.draw(surf, [(">", F_SMALL)])
            draw_text(surf, "Página %d/%d" % (self.fleet_page + 1, pages), F_TINY, (200, 200, 230), W // 2, 632)

    def draw_menu(self, surf):
        draw_text(surf, "SPACE RAM", F_BIG, (255, 230, 90), W // 2, 48)
        draw_text(surf, "Derrote os 3 bosses e recupere os cupons de RAM", F_TINY,
                  (230, 230, 255), W // 2, 94)
        i = self.sel
        d, st = SHIPS[i], self.ship_stats(i)
        pygame.draw.circle(surf, (40, 30, 90), (230, 290), 150)
        pygame.draw.circle(surf, (255, 210, 0), (230, 290), 150, 3)
        blit_c(surf, big_ship(i, self.skin_on(i)), 230, 290)
        draw_text(surf, d["name"], F_MED, (255, 255, 255), 450, 140, anchor="topleft")
        draw_text(surf, d["info"], F_SMALL, (190, 190, 230), 450, 182, anchor="topleft")
        rows = [("Vida", d["hp"] / 170), ("Dano", d["dmg"] * d["shots"] / 26),
                ("Velocidade", d["speed"] / 470), ("Cadência", (1 / d["cd"]) / (1 / 0.15))]
        for j, (lab, val) in enumerate(rows):
            y = 225 + j * 26
            draw_text(surf, lab, F_TINY, (210, 210, 240), 450, y, anchor="topleft")
            pygame.draw.rect(surf, (40, 40, 70), (600, y, 230, 14), border_radius=4)
            pygame.draw.rect(surf, (90, 200, 255), (600, y, int(230 * clamp(val, 0.05, 1)), 14), border_radius=4)
        draw_text(surf, "Missão desta nave", F_TINY, (255, 230, 90), 450, 338, anchor="topleft")
        for k, (lab, val, goal) in enumerate((("Inimigos", st["kills"], MISSION_KILLS), ("Bosses", st["bosses"], MISSION_BOSSES))):
            y = 362 + k * 34
            done = val >= goal
            draw_text(surf, "%s %d/%d" % (lab, min(val, goal), goal), F_TINY,
                      (120, 255, 140) if done else (230, 230, 255), 450, y, anchor="topleft")
            pygame.draw.rect(surf, (40, 40, 70), (450, y + 18, 380, 8), border_radius=4)
            pygame.draw.rect(surf, (120, 255, 140) if done else (90, 200, 255),
                             (450, y + 18, int(380 * clamp(val / float(goal), 0.0, 1.0)), 8), border_radius=4)
        skin_txt = "Skin %s: %s" % (d.get("skin_name", ""), "LIBERADA" if st["skin"] else "bloqueada")
        draw_text(surf, skin_txt, F_TINY, (120, 255, 140) if st["skin"] else (150, 150, 185), 450, 432, anchor="topleft")
        self.btn_fleet.draw(surf, [("ESCOLHER NAVE", F_MED)])

        run = self.save["run"]
        if run and self.unlocked(self.sel):
            self.btn_continue.draw(surf, [("CONTINUAR", F_SMALL),
                                          ("Rodada %d  %s" % (run["round"], SHIPS[self.sel]["name"]), F_TINY)])
        elif run:
            self.btn_continue.draw(surf, [("CONTINUAR", F_SMALL), ("nave bloqueada", F_TINY)], enabled=False)
        else:
            self.btn_continue.draw(surf, [("CONTINUAR", F_SMALL), ("sem jogo salvo", F_TINY)], enabled=False)
        self.btn_new.draw(surf, [("NOVO JOGO", F_MED)], enabled=self.unlocked(self.sel))
        self.btn_cfg.draw(surf, [("Configurações", F_SMALL)])
        self.btn_name.draw(surf, [(self.save.get("name") or "Player", F_SMALL), ("trocar nome", F_TINY)])
        draw_text(surf, "WASD/Setas mover   Mouse esq. laser   Espaço míssil (bosses)", F_TINY,
                  (200, 200, 230), W // 2, 695)
        draw_text(surf, VERSION, F_TINY, (120, 120, 160), W - 10, H - 6, anchor="bottomright")

    def run(self):
        while True:
            dt = min(clock.tick(FPS) / 1000.0, 0.05)
            for e in pygame.event.get():
                self.handle_event(e)
            self.update(dt)
            self.draw()
            pygame.display.flip()


if __name__ == "__main__":
    Game().run()
