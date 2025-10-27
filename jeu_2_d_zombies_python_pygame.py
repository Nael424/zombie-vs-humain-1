# Jeu 2D Zombies vs Humain — Prototype pédagogique
# Auteur: ChatGPT pour Nael
# Dépendance: pygame (pip install pygame)
# Fonctionnalités demandées:
# - Écran d'accueil avec: Play, Boutique, Club, Skins, Amis, Route des trophées, Admin Panel
# - Écran de connexion (Identifiant, Pseudo, Mot de passe) avant d'accéder au menu
# - 20 zombies par partie, qui apparaissent automatiquement
# - Quand tous les zombies sont éliminés: retour automatique à l'écran d'accueil
# - Admin Panel accessible uniquement à identifiant "naelbg42" ET pseudo "Nael424"
# - Contrôles simples (ZQSD/Flèches pour bouger, Souris pour viser, clic pour tirer)

import pygame
import sys
import random
import math
from dataclasses import dataclass

pygame.init()

# --- Config ---
W, H = 960, 540
FPS = 60
TITLE = "Zombies vs Humain — Nael"
ZOMBIES_PER_GAME = 20
PLAYER_SPEED = 4.0
BULLET_SPEED = 9.0
ZOMBIE_SPEED = 1.5
SPAWN_MARGIN = 60
FONT = pygame.font.SysFont("arial", 22)
FONT_BIG = pygame.font.SysFont("arial", 36, bold=True)

screen = pygame.display.set_mode((W, H))
pygame.display.set_caption(TITLE)
clock = pygame.time.Clock()

# --- Utils ---
WHITE = (245, 245, 245)
BLACK = (15, 15, 15)
GRAY = (70, 70, 70)
DGRAY = (40, 40, 40)
GREEN = (50, 200, 90)
RED = (220, 70, 70)
BLUE = (80, 160, 255)
YELLOW = (250, 210, 80)
PURPLE = (180, 100, 255)
CYAN = (90, 220, 220)

@dataclass
class Button:
    rect: pygame.Rect
    label: str

    def draw(self, surf, enabled=True):
        color = BLUE if enabled else DGRAY
        pygame.draw.rect(surf, color, self.rect, border_radius=12)
        pygame.draw.rect(surf, BLACK, self.rect, 2, border_radius=12)
        txt = FONT.render(self.label, True, BLACK if enabled else GRAY)
        surf.blit(txt, txt.get_rect(center=self.rect.center))

    def is_hover(self):
        return self.rect.collidepoint(pygame.mouse.get_pos())

    def clicked(self, ev):
        return ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and self.is_hover()

class InputBox:
    def __init__(self, x, y, w, h, placeholder=""):
        self.rect = pygame.Rect(x, y, w, h)
        self.active = False
        self.text = ""
        self.placeholder = placeholder
        self.password = False

    def handle_event(self, ev):
        if ev.type == pygame.MOUSEBUTTONDOWN:
            self.active = self.rect.collidepoint(ev.pos)
        if ev.type == pygame.KEYDOWN and self.active:
            if ev.key == pygame.K_RETURN:
                self.active = False
            elif ev.key == pygame.K_BACKSPACE:
                self.text = self.text[:-1]
            else:
                if len(self.text) < 24 and 32 <= ev.key <= 126:
                    self.text += ev.unicode

    def draw(self, surf):
        pygame.draw.rect(surf, WHITE, self.rect, border_radius=10)
        pygame.draw.rect(surf, BLACK, self.rect, 2, border_radius=10)
        display = ("*" * len(self.text)) if self.password else (self.text or self.placeholder)
        color = BLACK if self.text else GRAY
        txt = FONT.render(display, True, color)
        surf.blit(txt, (self.rect.x + 10, self.rect.y + (self.rect.height - txt.get_height()) // 2))

# --- Game Entities ---
class Player:
    def __init__(self):
        self.x, self.y = W // 2, H // 2
        self.r = 14
        self.color = GREEN
        self.alive = True

    def update(self, keys):
        dx = dy = 0
        if keys[pygame.K_LEFT] or keys[pygame.K_q]:
            dx -= PLAYER_SPEED
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            dx += PLAYER_SPEED
        if keys[pygame.K_UP] or keys[pygame.K_z]:
            dy -= PLAYER_SPEED
        if keys[pygame.K_DOWN] or keys[pygame.K_s]:
            dy += PLAYER_SPEED
        self.x = max(self.r, min(W - self.r, self.x + dx))
        self.y = max(self.r, min(H - self.r, self.y + dy))

    def draw(self, surf):
        pygame.draw.circle(surf, self.color, (int(self.x), int(self.y)), self.r)
        # direction line towards mouse
        mx, my = pygame.mouse.get_pos()
        ang = math.atan2(my - self.y, mx - self.x)
        endx = self.x + math.cos(ang) * (self.r + 10)
        endy = self.y + math.sin(ang) * (self.r + 10)
        pygame.draw.line(surf, BLACK, (self.x, self.y), (endx, endy), 3)

class Bullet:
    def __init__(self, x, y, tx, ty):
        ang = math.atan2(ty - y, tx - x)
        self.x, self.y = x, y
        self.vx = math.cos(ang) * BULLET_SPEED
        self.vy = math.sin(ang) * BULLET_SPEED
        self.r = 4

    def update(self):
        self.x += self.vx
        self.y += self.vy
        return 0 <= self.x <= W and 0 <= self.y <= H

    def draw(self, surf):
        pygame.draw.circle(surf, YELLOW, (int(self.x), int(self.y)), self.r)

class Zombie:
    def __init__(self, x, y):
        self.x, self.y = x, y
        self.r = 14
        self.color = RED

    def update(self, player):
        ang = math.atan2(player.y - self.y, player.x - self.x)
        self.x += math.cos(ang) * ZOMBIE_SPEED
        self.y += math.sin(ang) * ZOMBIE_SPEED

    def draw(self, surf):
        pygame.draw.circle(surf, self.color, (int(self.x), int(self.y)), self.r)

    def hit_by(self, bullet: Bullet):
        return (self.x - bullet.x) ** 2 + (self.y - bullet.y) ** 2 <= (self.r + bullet.r) ** 2

# --- Game State Machine ---
LOGIN, MENU, PLAY, SHOP, CLUB, SKINS, FRIENDS, TROPHIES, ADMIN = range(9)

state = LOGIN

# Login inputs
box_id = InputBox(W//2 - 160, H//2 - 90, 320, 42, "Identifiant")
box_pseudo = InputBox(W//2 - 160, H//2 - 30, 320, 42, "Pseudo")
box_pwd = InputBox(W//2 - 160, H//2 + 30, 320, 42, "Mot de passe")
box_pwd.password = True
btn_login = Button(pygame.Rect(W//2 - 80, H//2 + 90, 160, 44), "Se connecter")

current_user = {"identifiant": None, "pseudo": None}

# Menu buttons
btn_play = Button(pygame.Rect(60, 120, 220, 54), "▶ Play")
btn_shop = Button(pygame.Rect(W-280, 60, 220, 54), "🏪 Boutique")
btn_club = Button(pygame.Rect(60, 220, 220, 54), "🏰 Club")
btn_skins = Button(pygame.Rect(W-280, 140, 220, 54), "🎨 Skins")
btn_friends = Button(pygame.Rect(60, 320, 220, 54), "👥 Amis")
btn_trophies = Button(pygame.Rect(W-280, 420, 220, 54), "🏆 Trophées")
btn_admin = Button(pygame.Rect(W//2 - 110, H - 90, 220, 54), "⚙ Admin Panel")

# Gameplay vars
player = Player()
bullets = []
zombies = []
remaining = 0


def reset_game():
    global player, bullets, zombies, remaining
    player = Player()
    bullets = []
    zombies = []
    # Spawn 20 zombies sur les bords
    for _ in range(ZOMBIES_PER_GAME):
        side = random.choice(["top", "bottom", "left", "right"])
        if side == "top":
            x = random.randint(SPAWN_MARGIN, W - SPAWN_MARGIN)
            y = -SPAWN_MARGIN
        elif side == "bottom":
            x = random.randint(SPAWN_MARGIN, W - SPAWN_MARGIN)
            y = H + SPAWN_MARGIN
        elif side == "left":
            x = -SPAWN_MARGIN
            y = random.randint(SPAWN_MARGIN, H - SPAWN_MARGIN)
        else:
            x = W + SPAWN_MARGIN
            y = random.randint(SPAWN_MARGIN, H - SPAWN_MARGIN)
        zombies.append(Zombie(x, y))
    remaining = len(zombies)


def draw_header(title):
    pygame.draw.rect(screen, DGRAY, (0, 0, W, 56))
    t = FONT_BIG.render(title, True, WHITE)
    screen.blit(t, (20, 10))


def draw_footer(msg="Echap: retour"):
    pygame.draw.rect(screen, DGRAY, (0, H-32, W, 32))
    t = FONT.render(msg, True, WHITE)
    screen.blit(t, (20, H-26))


def is_admin():
    return current_user["identifiant"] == "naelbg42" and current_user["pseudo"] == "Nael424"


running = True
while running:
    dt = clock.tick(FPS) / 1000.0

    for ev in pygame.event.get():
        if ev.type == pygame.QUIT:
            running = False
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
            if state == PLAY:
                state = MENU
            elif state != LOGIN:
                state = MENU
        
        if state == LOGIN:
            box_id.handle_event(ev)
            box_pseudo.handle_event(ev)
            box_pwd.handle_event(ev)
            if btn_login.clicked(ev) or (ev.type == pygame.KEYDOWN and ev.key == pygame.K_RETURN):
                if box_id.text and box_pseudo.text and box_pwd.text:
                    current_user["identifiant"] = box_id.text
                    current_user["pseudo"] = box_pseudo.text
                    state = MENU
                else:
                    # feedback sonore simple
                    pygame.mixer.Sound.play(pygame.mixer.Sound(file=None)) if False else None
        elif state == MENU:
            if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                if btn_play.is_hover():
                    reset_game()
                    state = PLAY
                elif btn_shop.is_hover():
                    state = SHOP
                elif btn_club.is_hover():
                    state = CLUB
                elif btn_skins.is_hover():
                    state = SKINS
                elif btn_friends.is_hover():
                    state = FRIENDS
                elif btn_trophies.is_hover():
                    state = TROPHIES
                elif btn_admin.is_hover():
                    state = ADMIN
        elif state == PLAY:
            if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                # tirer vers la souris
                bullets.append(Bullet(player.x, player.y, *pygame.mouse.get_pos()))

    # --- Update ---
    keys = pygame.key.get_pressed()
    if state == PLAY:
        player.update(keys)
        # bullets
        bullets = [b for b in bullets if b.update()]
        # zombies
        for z in zombies:
            z.update(player)
        # collisions
        dead = []
        for z in zombies:
            for b in bullets:
                if z.hit_by(b):
                    dead.append(z)
                    if b in bullets:
                        bullets.remove(b)
                    break
        if dead:
            for z in dead:
                if z in zombies:
                    zombies.remove(z)
            remaining = len(zombies)
        # fin de partie
        if remaining == 0:
            state = MENU

    # --- Draw ---
    screen.fill((28, 30, 34))

    if state == LOGIN:
        draw_header("Connexion au jeu")
        t1 = FONT.render("Entre tes identifiants pour accéder au menu principal.", True, WHITE)
        screen.blit(t1, (W//2 - t1.get_width()//2, H//2 - 140))
        box_id.draw(screen)
        box_pseudo.draw(screen)
        box_pwd.draw(screen)
        btn_login.draw(screen, enabled=True)
        draw_footer("Conseil: utilise un pseudo amusant !")

    elif state == MENU:
        draw_header("Écran d'accueil — Zombies vs Humain")
        subtitle = FONT.render(f"Connecté en tant que {current_user['pseudo'] or '?'} (id: {current_user['identifiant'] or '?'})", True, WHITE)
        screen.blit(subtitle, (20, 60))

        # décor simple
        pygame.draw.circle(screen, PURPLE, (W//2, H//2), 120, 6)
        pygame.draw.circle(screen, CYAN, (W//2, H//2), 200, 6)

        # boutons
        btn_play.draw(screen)
        btn_shop.draw(screen)
        btn_club.draw(screen)
        btn_skins.draw(screen)
        btn_friends.draw(screen)
        btn_trophies.draw(screen)
        btn_admin.draw(screen, enabled=True)
        draw_footer("Clique sur un bouton. Echap: quitter/retour")

    elif state == PLAY:
        draw_header("Partie — Élimine tous les zombies !")
        # terrain
        pygame.draw.rect(screen, (35, 90, 50), (20, 76, W-40, H-120), border_radius=12)
        # entities
        for z in zombies:
            z.draw(screen)
        for b in bullets:
            b.draw(screen)
        player.draw(screen)
        # HUD
        hud = FONT.render(f"Zombies restants: {remaining}", True, WHITE)
        screen.blit(hud, (W-260, 14))
        tip = FONT.render("ZQSD/Flèches pour bouger • Clic pour tirer • Echap: Menu", True, WHITE)
        screen.blit(tip, (20, H-28))

    elif state in (SHOP, CLUB, SKINS, FRIENDS, TROPHIES):
        titles = {SHOP: "Boutique", CLUB: "Club", SKINS: "Skins", FRIENDS: "Amis", TROPHIES: "Route des trophées"}
        draw_header(titles[state])
        info = FONT.render("Section en cours de construction (prototype). Appuie sur Echap pour revenir.", True, WHITE)
        screen.blit(info, (W//2 - info.get_width()//2, H//2))
        draw_footer()

    elif state == ADMIN:
        draw_header("Admin Panel")
        if is_admin():
            lines = [
                "Bienvenue, administrateur.",
                "Identifiant autorisé: naelbg42",
                "Pseudo requis: Nael424",
                "Options (non fonctionnelles dans ce prototype):",
                " - Donner des skins",
                " - Ajuster la difficulté",
                " - Voir les statistiques",
            ]
            for i, l in enumerate(lines):
                t = FONT.render(l, True, WHITE)
                screen.blit(t, (40, 100 + i*30))
        else:
            t = FONT.render("Accès refusé. Cet espace est réservé à Nael424 (id: naelbg42).", True, RED)
            screen.blit(t, (40, 100))
        draw_footer("Echap: retour au menu")

    pygame.display.flip()

pygame.quit()
sys.exit()
