import pygame
import sys
import random
from enum import Enum, auto
from dataclasses import dataclass

# --- Constants ---
WIDTH, HEIGHT = 320, 180
SCALE = 4
FPS = 60
GRAVITY = 0.5
JUMP_POWER = -9
PLAYER_SPEED = 3

# Colors
BLACK = (12, 9, 10)
WHITE = (230, 227, 218)
BLOOD_RED = (142, 34, 39)
GOLD = (212, 175, 55)
DARK_PURPLE = (48, 25, 52)
STONE_GRAY = (89, 86, 82)
GREEN = (60, 200, 80)
BUFF_BLUE = (80, 120, 255)
BUFF_RED = (255, 80, 80)
BUFF_YELLOW = (255, 220, 80)

class GameState(Enum):
    MENU = auto()
    PLAYING = auto()
    DIALOGUE = auto()
    LEVEL_TRANSITION = auto()
    GAME_OVER = auto()
    STORE = auto()

@dataclass
class Weapon:
    name: str
    damage: int
    cooldown: int
    range: int
    current_cooldown: int = 0

@dataclass
class Magic:
    name: str
    cost: int
    effect: str
    cooldown: int
    current_cooldown: int = 0

class Particle:
    def __init__(self, x, y, color, velocity, life):
        self.x = x
        self.y = y
        self.color = color
        self.vx, self.vy = velocity
        self.life = life
        self.max_life = life
    
    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.life -= 1
    
    def draw(self, surface):
        alpha = int(255 * (self.life / self.max_life))
        color = (*self.color[:3], alpha)
        pygame.draw.circle(surface, color, (int(self.x), int(self.y)), 2)

class NPC:
    def __init__(self, x, y, dialogue):
        self.rect = pygame.Rect(x, y, 16, 24)
        self.dialogue = dialogue
        self.current_line = 0
    
    def draw(self, surface):
        pygame.draw.rect(surface, GOLD, self.rect)

class HealthPack:
    def __init__(self, x, y):
        self.rect = pygame.Rect(x, y, 12, 12)
        self.active = True

    def draw(self, surface):
        if self.active:
            pygame.draw.rect(surface, GREEN, self.rect)
            pygame.draw.rect(surface, WHITE, self.rect, 2)
            pygame.draw.line(surface, WHITE, (self.rect.centerx, self.rect.y+3), (self.rect.centerx, self.rect.bottom-3), 2)
            pygame.draw.line(surface, WHITE, (self.rect.x+3, self.rect.centery), (self.rect.right-3, self.rect.centery), 2)

class BuffStore:
    def __init__(self, x, y):
        self.rect = pygame.Rect(x, y, 24, 24)
        self.dialogue = [
            "Welcome to the Buff Store!",
            "1: Damage Up (L)",
            "2: Defense Up (K)",
            "3: Speed Up (J)",
            "Press key to buy, E to exit."
        ]
        self.active = True

    def draw(self, surface):
        pygame.draw.rect(surface, BUFF_BLUE, self.rect)
        pygame.draw.rect(surface, GOLD, self.rect, 2)
        pygame.draw.circle(surface, BUFF_YELLOW, self.rect.center, 8)
        pygame.draw.line(surface, BUFF_RED, (self.rect.x+6, self.rect.centery), (self.rect.right-6, self.rect.centery), 2)

class Enemy:
    def __init__(self, x, y, enemy_type, is_boss=False):
        self.is_boss = is_boss
        self.type = enemy_type
        self.rect = pygame.Rect(x, y, 16 if not is_boss else 32, 16 if not is_boss else 32)
        self.velocity_x = 0
        self.direction = 1
        self.particles = []
        self.vulnerable_to = None

        # --- Enemy type setup ---
        if enemy_type == "zombie":
            self.color = (80, 180, 80)
            self.speed = 1
            self.max_health = 20 if not is_boss else 80
            self.vulnerable_to = None
        elif enemy_type == "ice":
            self.color = (120, 200, 255)
            self.speed = 1
            self.max_health = 25 if not is_boss else 90
            self.vulnerable_to = "fire"
        elif enemy_type == "water":
            self.color = (80, 120, 255)
            self.speed = 1
            self.max_health = 25 if not is_boss else 90
            self.vulnerable_to = "poison"
        elif enemy_type == "fire":
            self.color = (255, 80, 40)
            self.speed = 1
            self.max_health = 25 if not is_boss else 90
            self.vulnerable_to = "wind"
        elif enemy_type == "lightning":
            self.color = (220, 220, 80)
            self.speed = 1.2
            self.max_health = 25 if not is_boss else 90
            self.vulnerable_to = "ice"

        self.health = self.max_health

    def update(self, platforms):
        self.velocity_x = self.speed * self.direction
        future_x = self.rect.x + self.velocity_x
        if future_x <= 0 or future_x >= WIDTH - self.rect.width:
            self.direction *= -1
        self.rect.x += self.velocity_x
        self.rect.y += 1
        for platform in platforms:
            if self.rect.colliderect(platform):
                self.rect.bottom = platform.top
        for particle in self.particles[:]:
            particle.update()
            if particle.life <= 0:
                self.particles.remove(particle)

    def take_damage(self, amount):
        if self.is_boss:
            amount = max(1, int(amount // 1.5))
        self.health -= amount
        for _ in range(5):
            self.particles.append(Particle(
                self.rect.centerx, self.rect.centery,
                BLOOD_RED,
                (random.uniform(-2, 2), random.uniform(-2, 2)),
                life=15
            ))
        return self.health <= 0

    def take_magic(self, spell):
        bonus = 0
        if self.vulnerable_to == spell.effect:
            bonus = 10 if not self.is_boss else 20
        if spell.effect == "fire":
            self.health -= 15 + bonus
            self.particles.append(Particle(self.rect.centerx, self.rect.centery, (255, 100, 0), (0, -2), 20))
        elif spell.effect == "poison":
            self.health -= 10 + bonus
            self.particles.append(Particle(self.rect.centerx, self.rect.centery, (100, 255, 100), (0, -2), 20))
        elif spell.effect == "wind":
            self.rect.x += 20 * (-1 if self.rect.centerx < WIDTH//2 else 1)
            self.health -= 8 + bonus
            self.particles.append(Particle(self.rect.centerx, self.rect.centery, (180, 220, 255), (0, -2), 20))
        elif spell.effect == "ice":
            self.health -= 12 + bonus
            self.speed = 0.2
            self.particles.append(Particle(self.rect.centerx, self.rect.centery, (100, 200, 255), (0, -2), 20))
        return self.health <= 0

    def draw(self, surface):
        if self.is_boss:
            pygame.draw.rect(surface, self.color, self.rect)
            pygame.draw.rect(surface, GOLD, self.rect, 4)
            crown_rect = pygame.Rect(self.rect.x + self.rect.width//4, self.rect.y - 10, self.rect.width//2, 10)
            pygame.draw.ellipse(surface, GOLD, crown_rect)
            for i in range(3):
                glow_rect = self.rect.inflate(12 + i*8, 12 + i*8)
                pygame.draw.ellipse(surface, (40, 0, 40, 40), glow_rect, 2)
        else:
            if self.type == "zombie":
                pygame.draw.rect(surface, self.color, self.rect)
                pygame.draw.rect(surface, (40, 80, 40), self.rect.inflate(-6, -6))
                pygame.draw.line(surface, BLOOD_RED, self.rect.topleft, self.rect.bottomright, 2)
            elif self.type == "ice":
                pygame.draw.ellipse(surface, self.color, self.rect)
                pygame.draw.ellipse(surface, WHITE, self.rect.inflate(-6, -6))
                pygame.draw.line(surface, (180, 220, 255), self.rect.midtop, self.rect.midbottom, 2)
            elif self.type == "water":
                pygame.draw.ellipse(surface, self.color, self.rect)
                pygame.draw.rect(surface, (0, 80, 255), self.rect.inflate(-8, -8))
                pygame.draw.arc(surface, WHITE, self.rect, 0, 3.14, 2)
            elif self.type == "fire":
                pygame.draw.rect(surface, self.color, self.rect)
                pygame.draw.polygon(surface, (255, 200, 0), [
                    (self.rect.centerx, self.rect.y),
                    (self.rect.x, self.rect.bottom),
                    (self.rect.right, self.rect.bottom)
                ])
                pygame.draw.line(surface, (255, 100, 0), self.rect.midtop, self.rect.midbottom, 2)
            elif self.type == "lightning":
                pygame.draw.rect(surface, self.color, self.rect)
                pygame.draw.line(surface, WHITE, (self.rect.centerx, self.rect.y), (self.rect.centerx, self.rect.bottom), 2)
                pygame.draw.line(surface, GOLD, (self.rect.x, self.rect.centery), (self.rect.right, self.rect.centery), 2)
        health_width = int(self.rect.width * (self.health / self.max_health))
        pygame.draw.rect(surface, BLOOD_RED, (self.rect.x, self.rect.y - 5, health_width, 3 if self.is_boss else 2))
        for particle in self.particles:
            particle.draw(surface)

class Player(pygame.sprite.Sprite):
    def __init__(self):
        super().__init__()
        self.image = pygame.Surface((16, 24), pygame.SRCALPHA)
        self._draw_sprite()
        self.rect = self.image.get_rect(center=(50, 50))
        self.speed = PLAYER_SPEED
        self.velocity_y = 0
        self.health = 100
        self.max_health = 100
        self.facing_right = True
        self.on_ground = False
        self.particles = []
        self.weapons = [
            Weapon("Sword", 10, 20, 30),
            Weapon("Axe", 15, 30, 25)
        ]
        self.current_weapon = 0
        self.magic = [
            Magic("Fire", 10, "fire", 60),
            Magic("Poison", 12, "poison", 60),
            Magic("Wind", 8, "wind", 60),
            Magic("Ice", 15, "ice", 60)
        ]
        self.keys = 0
        self.secrets_found = 0
        self.invincible = 0
        self.buff_damage = 1
        self.buff_defense = 1
        self.buff_speed = 1
        self.attack_direction = 1  # 1 = right, -1 = left

    def _draw_sprite(self):
        self.image.fill((0, 0, 0, 0))
        pygame.draw.polygon(self.image, STONE_GRAY, [(8,0), (4,8), (12,8)])
        pygame.draw.rect(self.image, STONE_GRAY, (6, 2, 4, 6))
        pygame.draw.rect(self.image, (60, 50, 40), (7, 6, 2, 2))
        pygame.draw.rect(self.image, BLOOD_RED, (7, 7, 1, 1))
        pygame.draw.rect(self.image, BLOOD_RED, (8, 7, 1, 1))
        pygame.draw.rect(self.image, DARK_PURPLE, (3, 8, 10, 12))
        pygame.draw.polygon(self.image, (30, 10, 40), [(8,20), (3,24), (13,24)])
        pygame.draw.rect(self.image, GOLD, (2, 10, 3, 6))
        pygame.draw.rect(self.image, GOLD, (11, 10, 3, 6))
        pygame.draw.rect(self.image, STONE_GRAY, (6, 20, 2, 4))
        pygame.draw.rect(self.image, STONE_GRAY, (8, 20, 2, 4))
        pygame.draw.rect(self.image, GOLD, (6, 18, 4, 2))

    def update(self, platforms):
        keys = pygame.key.get_pressed()
        for weapon in self.weapons:
            if weapon.current_cooldown > 0:
                weapon.current_cooldown -= 1
        for spell in self.magic:
            if spell.current_cooldown > 0:
                spell.current_cooldown -= 1
        if self.invincible > 0:
            self.invincible -= 1
        speed = self.speed * self.buff_speed
        if keys[pygame.K_a]:
            self.rect.x -= speed
            self.facing_right = False
            self.attack_direction = -1
        if keys[pygame.K_d]:
            self.rect.x += speed
            self.facing_right = True
            self.attack_direction = 1
        if keys[pygame.K_w] and self.on_ground:
            self.velocity_y = JUMP_POWER
            self.on_ground = False
            for _ in range(5):
                self.particles.append(Particle(
                    self.rect.centerx, self.rect.bottom,
                    STONE_GRAY,
                    (random.uniform(-1, 1), random.uniform(-2, 0)),
                    life=20
                ))
        self.velocity_y += GRAVITY
        self.rect.y += self.velocity_y
        self.on_ground = False
        for platform in platforms:
            if self.rect.colliderect(platform):
                if self.velocity_y > 0:
                    self.rect.bottom = platform.top
                    self.velocity_y = 0
                    self.on_ground = True
                    if abs(self.velocity_y) > 5:
                        for _ in range(10):
                            self.particles.append(Particle(
                                self.rect.centerx, self.rect.bottom,
                                WHITE,
                                (random.uniform(-2, 2), random.uniform(0, 1)),
                                life=15
                            ))
        self.rect.x = max(0, min(WIDTH - self.rect.width, self.rect.x))
        if self.rect.bottom > HEIGHT:
            self.rect.bottom = HEIGHT
            self.velocity_y = 0
            self.on_ground = True
        for particle in self.particles[:]:
            particle.update()
            if particle.life <= 0:
                self.particles.remove(particle)

    def attack(self, enemies):
        weapon = self.weapons[self.current_weapon]
        if weapon.current_cooldown <= 0:
            weapon.current_cooldown = weapon.cooldown
            direction = self.attack_direction
            # Sword hitbox: left or right of player
            if direction == 1:
                attack_rect = pygame.Rect(
                    self.rect.right, self.rect.centery - 5,
                    weapon.range, 10
                )
            else:
                attack_rect = pygame.Rect(
                    self.rect.left - weapon.range, self.rect.centery - 5,
                    weapon.range, 10
                )
            for _ in range(8):
                self.particles.append(Particle(
                    attack_rect.centerx, attack_rect.centery,
                    GOLD,
                    (random.uniform(-1, 1) * direction, random.uniform(-1, 1)),
                    life=10
                ))
            for enemy in enemies:
                if attack_rect.colliderect(enemy.rect):
                    enemy.take_damage(int(weapon.damage * self.buff_damage))
            return weapon
        return None

    def cast_magic(self, index, enemies):
        if index < len(self.magic) and self.magic[index].current_cooldown <= 0:
            spell = self.magic[index]
            spell.current_cooldown = spell.cooldown
            color_map = {"Fire": (255, 100, 0), "Poison": (100, 255, 100), "Wind": (180, 220, 255), "Ice": (100, 200, 255)}
            direction = self.attack_direction
            # Magic particles: spawn left or right of player
            if direction == 1:
                spawn_x = self.rect.right + 10
            else:
                spawn_x = self.rect.left - 10
            for _ in range(20):
                self.particles.append(Particle(
                    spawn_x, self.rect.centery,
                    color_map[spell.name],
                    (random.uniform(2, 4) * direction, random.uniform(-4, 4)),
                    life=random.randint(15, 30)
                ))
            for enemy in enemies:
                # Only hit enemies in the direction of attack
                if direction == 1 and enemy.rect.centerx > self.rect.centerx and abs(self.rect.centerx - enemy.rect.centerx) < 60:
                    enemy.take_magic(spell)
                elif direction == -1 and enemy.rect.centerx < self.rect.centerx and abs(self.rect.centerx - enemy.rect.centerx) < 60:
                    enemy.take_magic(spell)
            return spell
        return None

    def take_damage(self, amount):
        if self.invincible <= 0:
            reduced = int(amount / self.buff_defense)
            self.health -= reduced
            self.invincible = 30
            for _ in range(10):
                self.particles.append(Particle(
                    self.rect.centerx, self.rect.centery,
                    BLOOD_RED,
                    (random.uniform(-3, 3), random.uniform(-3, 3)),
                    life=15
                ))
            return self.health <= 0
        return False

    def heal(self, amount):
        self.health = min(self.max_health, self.health + amount)
        for _ in range(10):
            self.particles.append(Particle(
                self.rect.centerx, self.rect.centery,
                GREEN,
                (random.uniform(-2, 2), random.uniform(-2, 2)),
                life=20
            ))

    def draw(self, surface):
        surface.blit(self.image, self.rect)
        for particle in self.particles:
            particle.draw(surface)
        weapon = self.weapons[self.current_weapon]
        direction = self.attack_direction
        # Sword hitbox preview
        if weapon.current_cooldown > weapon.cooldown - 10:
            if direction == 1:
                attack_rect = pygame.Rect(
                    self.rect.right, self.rect.centery - 5,
                    weapon.range, 10
                )
            else:
                attack_rect = pygame.Rect(
                    self.rect.left - weapon.range, self.rect.centery - 5,
                    weapon.range, 10
                )
            pygame.draw.rect(surface, (255, 255, 0, 100), attack_rect)

class Level:
    def __init__(self, number, is_secret=False):
        self.number = number
        self.is_secret = is_secret
        self.platforms = []
        self.enemies = []
        self.triggers = []
        self.npcs = []
        self.healthpacks = []
        self.store = None
        self.background = BLACK
        self._generate_level()

    def _generate_level(self):
        # Special shop level between 4 and 5
        if self.number == 999:
            self.background = (40, 40, 80)
            self.platforms.append(pygame.Rect(0, HEIGHT-20, WIDTH, 20))
            self.platforms.append(pygame.Rect(WIDTH//2-40, HEIGHT//2, 80, 10))
            self.store = BuffStore(WIDTH//2-12, HEIGHT//2-24)
            self.npcs.append(NPC(WIDTH//2+40, HEIGHT//2-24, ["Welcome to the shop!", "Buy buffs before the boss!"]))
            return

        cycle_types = ["zombie", "ice", "water", "fire", "lightning"]
        cycle_bgs = [(30,30,30), (100,150,200), (60,100,180), (120,40,20), (180,180,80)]
        cycle = ((self.number - 1) // 5) % 5
        enemy_type = cycle_types[cycle]
        self.background = cycle_bgs[cycle]

        self.platforms.append(pygame.Rect(0, HEIGHT-20, WIDTH, 20))
        for i in range(min(5, self.number)):
            self.platforms.append(pygame.Rect(50 + i*40, 120 - i*15, 40, 10))

        if self.number % 5 == 0:
            self.enemies.append(Enemy(WIDTH//2-16, HEIGHT//2-16, enemy_type, is_boss=True))
        else:
            for i in range(min(self.number, 5)):
                x = 60 + i*40
                y = 80 + (i%2)*30
                self.enemies.append(Enemy(x, y, enemy_type))

        if self.number % 5 != 0 and self.number > 1:
            for _ in range(random.randint(1, 2)):
                x = random.randint(30, WIDTH-30)
                y = random.randint(40, HEIGHT-40)
                self.healthpacks.append(HealthPack(x, y))

        if self.number % 5 == 4:
            self.store = BuffStore(WIDTH//2-12, HEIGHT//2-24)

        if self.number == 1:
            self.npcs.append(NPC(200, 130, ["Press WASD to move", "W to jump"]))
        elif self.is_secret:
            self.background = DARK_PURPLE
            for i in range(5):
                self.platforms.append(pygame.Rect(30 + i*60, 80 + (i%2)*40, 40, 8))
            self.npcs.append(NPC(200, 60, ["You found a secret!", "There are 4 more..."]))

    def update(self):
        for enemy in self.enemies:
            enemy.update(self.platforms)

    def draw(self, surface):
        bg = pygame.Surface((WIDTH, HEIGHT))
        for i in range(HEIGHT):
            shade = max(0, min(255, self.background[0] - i//2))
            pygame.draw.line(bg, (shade, shade//2, shade//3), (0, i), (WIDTH, i))
        surface.blit(bg, (0, 0))
        pygame.draw.rect(surface, (20, 10, 30), (0, HEIGHT-40, WIDTH, 20))
        pygame.draw.ellipse(surface, (40, 20, 40), (WIDTH//4, HEIGHT-60, WIDTH//2, 30))
        for i in range(3):
            fog = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            pygame.draw.ellipse(fog, (80, 80, 120, 30), (random.randint(0, WIDTH-80), HEIGHT-60+i*10, 80, 20))
            surface.blit(fog, (0, 0))
        for platform in self.platforms:
            pygame.draw.rect(surface, STONE_GRAY, platform)
        for enemy in self.enemies:
            enemy.draw(surface)
        for npc in self.npcs:
            npc.draw(surface)
        for hp in self.healthpacks:
            hp.draw(surface)
        if self.store:
            self.store.draw(surface)

class CronoGame:
    def __init__(self):
        pygame.init()
        self.display = pygame.display.set_mode((WIDTH * SCALE, HEIGHT * SCALE))
        pygame.display.set_caption("Crono: Expanded Edition")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("Courier", 16)
        self.big_font = pygame.font.SysFont("Courier", 32)
        self.state = GameState.MENU
        self.player = Player()
        self.current_level = 1
        self.max_level = 50
        self.level = Level(self.current_level)
        self.secret_levels = [101, 102, 103, 104, 105]
        self.dialogue_lines = []
        self.current_dialogue_line = 0
        self.store_message = ""
        self.shop_visited = False

    def load_level(self, number, is_secret=False):
        self.level = Level(number, is_secret)
        self.player.rect.midbottom = (50, HEIGHT-20)
        self.store_message = ""

    def check_secrets(self):
        if random.random() < 0.05 and self.player.secrets_found < 5:
            secret_num = self.secret_levels[self.player.secrets_found]
            self.load_level(secret_num, is_secret=True)
            self.player.secrets_found += 1
            return True
        return False

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.KEYDOWN:
                if self.state == GameState.MENU:
                    self.state = GameState.PLAYING
                    self.load_level(1)
                elif self.state == GameState.PLAYING:
                    if event.key == pygame.K_ESCAPE:
                        self.state = GameState.MENU
                    elif event.key == pygame.K_l:
                        self.player.attack(self.level.enemies)
                    elif event.key == pygame.K_UP:
                        self.player.attack_direction = 1
                        self.player.cast_magic(0, self.level.enemies)
                    elif event.key == pygame.K_DOWN:
                        self.player.attack_direction = 1
                        self.player.cast_magic(1, self.level.enemies)
                    elif event.key == pygame.K_LEFT:
                        self.player.attack_direction = -1
                        self.player.cast_magic(2, self.level.enemies)
                    elif event.key == pygame.K_RIGHT:
                        self.player.attack_direction = 1
                        self.player.cast_magic(3, self.level.enemies)
                    elif event.key == pygame.K_a:
                        self.player.attack_direction = -1
                    elif event.key == pygame.K_d:
                        self.player.attack_direction = 1
                    elif event.key == pygame.K_e:
                        for npc in self.level.npcs:
                            if abs(self.player.rect.centerx - npc.rect.centerx) < 30:
                                self.dialogue_lines = npc.dialogue
                                self.current_dialogue_line = 0
                                self.state = GameState.DIALOGUE
                        if self.level.store and self.level.store.rect.colliderect(self.player.rect):
                            self.state = GameState.STORE
                            self.store_message = ""
                elif self.state == GameState.DIALOGUE:
                    if event.key == pygame.K_e:
                        self.current_dialogue_line += 1
                        if self.current_dialogue_line >= len(self.dialogue_lines):
                            self.state = GameState.PLAYING
                elif self.state == GameState.STORE:
                    if event.key == pygame.K_l:
                        self.player.buff_damage = 1.5
                        self.store_message = "Damage Up!"
                    elif event.key == pygame.K_k:
                        self.player.buff_defense = 2
                        self.store_message = "Defense Up!"
                    elif event.key == pygame.K_j:
                        self.player.buff_speed = 1.5
                        self.store_message = "Speed Up!"
                    elif event.key == pygame.K_e:
                        self.state = GameState.PLAYING
                        self.store_message = ""
                elif self.state == GameState.GAME_OVER:
                    self.state = GameState.MENU
                    self.player = Player()
                    self.current_level = 1
                    self.shop_visited = False
                    self.load_level(1)
        return True

    def update(self):
        if self.state == GameState.PLAYING:
            self.player.update(self.level.platforms)
            self.level.update()
            self.level.enemies = [e for e in self.level.enemies if e.health > 0]
            for hp in self.level.healthpacks:
                if hp.active and self.player.rect.colliderect(hp.rect):
                    self.player.heal(30)
                    hp.active = False
            if self.level.store and self.level.store.rect.colliderect(self.player.rect):
                pass
            for enemy in self.level.enemies[:]:
                if self.player.rect.colliderect(enemy.rect) and self.player.invincible <= 0:
                    if self.player.take_damage(10):
                        self.state = GameState.GAME_OVER
            # --- Level progression logic ---
            if len(self.level.enemies) == 0:
                # After level 4, go to shop before level 5
                if self.current_level == 4 and not self.shop_visited:
                    self.shop_visited = True
                    self.load_level(999)
                elif self.level.number == 999:
                    self.current_level += 1  # Go to level 5 after shop
                    self.load_level(self.current_level)
                elif self.current_level < self.max_level:
                    self.current_level += 1
                    self.load_level(self.current_level)

    def draw(self):
        screen = pygame.Surface((WIDTH, HEIGHT))
        if self.state == GameState.MENU:
            screen.fill(BLACK)
            title = self.big_font.render("CRONO", True, GOLD)
            prompt = self.font.render("Press any key to begin", True, WHITE)
            screen.blit(title, (WIDTH//2 - title.get_width()//2, 50))
            screen.blit(prompt, (WIDTH//2 - prompt.get_width()//2, 100))
        elif self.state == GameState.PLAYING:
            self.level.draw(screen)
            self.player.draw(screen)
            health_text = self.font.render(f"Health: {self.player.health}/{self.player.max_health}", True, WHITE)
            screen.blit(health_text, (10, 10))
            weapon = self.player.weapons[self.player.current_weapon]
            weapon_text = self.font.render(f"Weapon: {weapon.name} ({weapon.current_cooldown}/{weapon.cooldown})", True, WHITE)
            screen.blit(weapon_text, (10, 30))
            level_text = self.font.render(f"Level: {self.current_level}", True, WHITE)
            screen.blit(level_text, (WIDTH - level_text.get_width() - 10, 10))
            buff_text = self.font.render(
                f"Buffs: DMG x{self.player.buff_damage} DEF x{self.player.buff_defense} SPD x{self.player.buff_speed}",
                True, BUFF_YELLOW)
            screen.blit(buff_text, (10, 50))
        elif self.state == GameState.DIALOGUE:
            self.level.draw(screen)
            self.player.draw(screen)
            pygame.draw.rect(screen, DARK_PURPLE, (20, HEIGHT-60, WIDTH-40, 50))
            pygame.draw.rect(screen, GOLD, (20, HEIGHT-60, WIDTH-40, 50), 2)
            if self.current_dialogue_line < len(self.dialogue_lines):
                lines = self.dialogue_lines[self.current_dialogue_line].split('\n')
                for i, line in enumerate(lines):
                    text = self.font.render(line, True, WHITE)
                    screen.blit(text, (30, HEIGHT-50 + i*15))
            prompt = self.font.render("Press E to continue", True, GOLD)
            screen.blit(prompt, (WIDTH//2 - prompt.get_width()//2, HEIGHT-20))
        elif self.state == GameState.STORE:
            self.level.draw(screen)
            self.player.draw(screen)
            pygame.draw.rect(screen, BUFF_BLUE, (20, HEIGHT-70, WIDTH-40, 60))
            pygame.draw.rect(screen, GOLD, (20, HEIGHT-70, WIDTH-40, 60), 2)
            for i, line in enumerate(self.level.store.dialogue):
                text = self.font.render(line, True, WHITE)
                screen.blit(text, (30, HEIGHT-65 + i*15))
            if self.store_message:
                msg = self.font.render(self.store_message, True, BUFF_YELLOW)
                screen.blit(msg, (WIDTH//2 - msg.get_width()//2, HEIGHT-15))
        elif self.state == GameState.GAME_OVER:
            screen.fill(BLACK)
            title = self.big_font.render("GAME OVER", True, BLOOD_RED)
            score = self.font.render(f"Reached Level: {self.current_level}", True, WHITE)
            secrets = self.font.render(f"Secrets Found: {self.player.secrets_found}/5", True, GOLD)
            prompt = self.font.render("Press any key to return to menu", True, WHITE)
            screen.blit(title, (WIDTH//2 - title.get_width()//2, 50))
            screen.blit(score, (WIDTH//2 - score.get_width()//2, 100))
            screen.blit(secrets, (WIDTH//2 - secrets.get_width()//2, 120))
            screen.blit(prompt, (WIDTH//2 - prompt.get_width()//2, 150))
        scaled = pygame.transform.scale(screen, (WIDTH * SCALE, HEIGHT * SCALE))
        self.display.blit(scaled, (0, 0))
        pygame.display.flip()

    def run(self):
        running = True
        while running:
            running = self.handle_events()
            self.update()
            self.draw()
            self.clock.tick(FPS)

if __name__ == "__main__":
    try:
        game = CronoGame()
        game.run()
    except Exception as e:
        print(f"Game crashed with error: {e}")
        pygame.quit()
        sys.exit(1)
    finally:
        pygame.quit()
        sys.exit()