# fruit_cutter.py
# Realistic-ish Fruit Cutter (2.5D) using Pygame
#
# Requirements: pygame
# Place optional assets (transparent fruit PNGs and sounds) in ./assets/

import pygame
import random
import math
import os
from collections import deque

# --------------------- Config ---------------------
WIDTH, HEIGHT = 1280, 720
FPS = 60

ASSET_DIR = "assets"
FRUIT_IMAGES = ["apple.png", "banana.png", "orange.png", "watermelon.png"]
BACKGROUND_IMAGE = "background.jpg"
SOUND_SLICE = "slice.wav"
SOUND_POP = "pop.wav"

GRAVITY = 700.0  # px/s^2
FRUIT_MIN_SPEED_Y = -900
FRUIT_MAX_SPEED_Y = -1200
FRUIT_MIN_SPEED_X = -250
FRUIT_MAX_SPEED_X = 250

SPAWN_INTERVAL = 0.9  # seconds (will vary)
MAX_LIVES = 3

# Visual configs
SHADOW_OFFSET_Y = 12
SHADOW_SCALE = 0.6

# --------------------------------------------------

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Fruit Cutter — 2.5D Realistic Demo")
clock = pygame.time.Clock()
font = pygame.font.SysFont("Arial", 28, bold=True)
big_font = pygame.font.SysFont("Arial", 64, bold=True)

# Load assets safely
def load_image(name):
    path = os.path.join(ASSET_DIR, name)
    if os.path.exists(path):
        return pygame.image.load(path).convert_alpha()
    return None

def load_sound(name):
    path = os.path.join(ASSET_DIR, name)
    if os.path.exists(path):
        return pygame.mixer.Sound(path)
    return None

fruit_sprites = [load_image(n) for n in FRUIT_IMAGES]
background_img = load_image(BACKGROUND_IMAGE)
slice_sound = load_sound(SOUND_SLICE)
pop_sound = load_sound(SOUND_POP)

# ---------------- Utility ----------------
def clamp(v, a, b):
    return max(a, min(b, v))

def vec_len(v):
    return math.hypot(v[0], v[1])

# Particle for juice/pieces
class Particle:
    def __init__(self, x, y, color):
        angle = random.uniform(0, 2*math.pi)
        speed = random.uniform(100, 500)
        self.vel = [math.cos(angle)*speed, math.sin(angle)*speed]
        self.pos = [x, y]
        self.radius = random.randint(3, 7)
        self.life = random.uniform(0.5, 1.2)
        self.color = color
        self.age = 0

    def update(self, dt):
        self.age += dt
        self.vel[1] += GRAVITY * dt * 0.2
        self.pos[0] += self.vel[0] * dt
        self.pos[1] += self.vel[1] * dt
        self.radius = max(0, self.radius - dt * 4)

    def draw(self, surf):
        if self.radius > 0:
            alpha = int(255 * max(0, 1 - self.age/self.life))
            s = pygame.Surface((self.radius*2, self.radius*2), pygame.SRCALPHA)
            pygame.draw.circle(s, (*self.color, alpha), (int(self.radius), int(self.radius)), int(self.radius))
            surf.blit(s, (self.pos[0]-self.radius, self.pos[1]-self.radius))

# Fruit actor
class Fruit:
    def __init__(self, spawn_time):
        self.spawn_time = spawn_time
        self.type_idx = random.randrange(len(fruit_sprites))
        self.image = fruit_sprites[self.type_idx]
        # Set size scale
        self.base_size = random.uniform(0.7, 1.2)
        # Position at bottom, random x
        self.pos = [random.uniform(150, WIDTH-150), HEIGHT + 50]
        self.vel = [random.uniform(FRUIT_MIN_SPEED_X, FRUIT_MAX_SPEED_X),
                    random.uniform(FRUIT_MIN_SPEED_Y, FRUIT_MAX_SPEED_Y)]
        self.angle = random.uniform(-40, 40)
        self.rot_speed = random.uniform(-150, 150)  # degrees per second
        self.sliced = False
        self.slice_time = None
        self.spawned = True
        self.shadow_scale = SHADOW_SCALE * self.base_size
        # pick color for particles
        self.color = (random.randint(150, 255), random.randint(80, 220), random.randint(60, 255))

    def rect(self):
        size = self.current_size()
        return pygame.Rect(self.pos[0]-size/2, self.pos[1]-size/2, size, size)

    def current_size(self):
        # 2.5D effect: size scales a bit with Y (closer when higher on screen)
        # higher Y -> closer to bottom -> slightly larger; invert for visual
        scale_y = 1 + (HEIGHT - self.pos[1]) / (HEIGHT*5)
        return int(100 * self.base_size * scale_y)

    def update(self, dt):
        if self.sliced:
            return
        # apply physics
        self.vel[1] += GRAVITY * dt
        self.pos[0] += self.vel[0] * dt
        self.pos[1] += self.vel[1] * dt
        self.angle += self.rot_speed * dt

    def draw_shadow(self, surf):
        size = self.current_size()
        shadow_w = int(size * self.shadow_scale)
        shadow_h = int(size * self.shadow_scale * 0.5)
        shadow_surf = pygame.Surface((shadow_w, shadow_h), pygame.SRCALPHA)
        alpha = int(120 * clamp(1 - (self.pos[1] / HEIGHT), 0.2, 1.0))
        pygame.draw.ellipse(shadow_surf, (0,0,0,alpha), (0,0,shadow_w,shadow_h))
        surf.blit(shadow_surf, (self.pos[0] - shadow_w/2, HEIGHT - SHADOW_OFFSET_Y - shadow_h/2))

    def draw(self, surf):
        size = self.current_size()
        if self.image:
            img = pygame.transform.smoothscale(self.image, (size, size))
            img = pygame.transform.rotate(img, self.angle)
            rect = img.get_rect(center=(int(self.pos[0]), int(self.pos[1])))
            surf.blit(img, rect.topleft)
        else:
            # fallback: draw shaded circle to simulate 3D
            r = size//2
            cx, cy = int(self.pos[0]), int(self.pos[1])
            for i in range(6, 0, -1):
                shade = tuple(max(0, int(c*(i/6))) for c in self.color)
                pygame.draw.circle(surf, shade, (cx - i//2, cy - i//2), int(r * (i/6)))
            pygame.draw.circle(surf, (255,255,255,40), (cx- r//4, cy - r//4), int(r/6))

    def is_offscreen(self):
        return self.pos[1] - self.current_size() > HEIGHT + 200 or self.pos[0] < -200 or self.pos[0] > WIDTH + 200

# Trail/Swipe detection
class SwipeTrail:
    def __init__(self):
        self.points = deque(maxlen=30)
        self.active = False

    def start(self, pos):
        self.active = True
        self.points.clear()
        self.points.append((pos, pygame.time.get_ticks()))

    def add_point(self, pos):
        if self.active:
            self.points.append((pos, pygame.time.get_ticks()))

    def end(self):
        self.active = False

    def draw(self, surf):
        if len(self.points) < 2: return
        pts = [p for p,t in self.points]
        s = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        for i in range(1, len(pts)):
            p1 = pts[i-1]; p2 = pts[i]
            age = (pygame.time.get_ticks() - self.points[i][1]) / 400.0
            alpha = int(200 * max(0, 1-age))
            width = int(18 * (1 - i/len(pts))) + 2
            pygame.draw.line(s, (255,255,255,alpha), p1, p2, width)
        surf.blit(s, (0,0))

    def get_segments(self):
        pts = [p for p,t in self.points]
        segs = []
        for i in range(1, len(pts)):
            segs.append((pts[i-1], pts[i]))
        return segs

# Game manager
class FruitCutterGame:
    def __init__(self):
        self.fruits = []
        self.particles = []
        self.trail = SwipeTrail()
        self.score = 0
        self.lives = MAX_LIVES
        self.spawn_timer = 0.0
        self.spawn_interval = SPAWN_INTERVAL
        self.last_spawn_time = 0.0
        self.combo = 0
        self.combo_timer = 0.0
        self.game_over = False
        self.paused = False

    def spawn_fruit(self):
        self.fruits.append(Fruit(pygame.time.get_ticks()/1000.0))
        # randomize next spawn time
        self.spawn_interval = random.uniform(0.6, 1.3)

    def update(self, dt):
        if self.game_over or self.paused:
            return
        # spawn logic
        self.spawn_timer += dt
        if self.spawn_timer >= self.spawn_interval:
            self.spawn_timer = 0.0
            self.spawn_fruit()

        # update fruits
        for f in list(self.fruits):
            f.update(dt)
            # if off screen and not sliced, lose life
            if f.is_offscreen():
                if not f.sliced and f.pos[1] > HEIGHT+50:
                    self.lives -= 1
                    self.combo = 0
                    if pop_sound: pop_sound.play()
                self.fruits.remove(f)
                if self.lives <= 0:
                    self.game_over = True

        # update particles
        for p in list(self.particles):
            p.update(dt)
            if p.age > p.life or p.radius <= 0:
                self.particles.remove(p)

        # combo timer
        if self.combo > 0:
            self.combo_timer -= dt
            if self.combo_timer <= 0:
                self.combo = 0

        # check swipe collisions if active
        if self.trail.active:
            self.check_swipe_hits()

    def draw(self, surf):
        # background
        if background_img:
            bg = pygame.transform.smoothscale(background_img, (WIDTH, HEIGHT))
            surf.blit(bg, (0,0))
        else:
            surf.fill((25, 25, 30))

        # shadows under fruits
        for f in self.fruits:
            f.draw_shadow(surf)

        # fruits
        for f in self.fruits:
            f.draw(surf)

        # particles (behind UI)
        for p in self.particles:
            p.draw(surf)

        # swipe trail (over fruits)
        self.trail.draw(surf)

        # UI
        score_s = font.render(f"Score: {self.score}", True, (255,255,255))
        lives_s = font.render(f"Lives: {self.lives}", True, (255,255,255))
        combo_s = font.render(f"Combo: x{self.combo}" if self.combo>0 else "", True, (255,220,60))
        surf.blit(score_s, (20,20))
        surf.blit(lives_s, (20, 50))
        if self.combo>0:
            surf.blit(combo_s, (20, 80))

        if self.game_over:
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0,0,0,170))
            surf.blit(overlay, (0,0))
            t = big_font.render("GAME OVER", True, (255,80,80))
            s = font.render(f"Final Score: {self.score}", True, (255,255,255))
            surf.blit(t, t.get_rect(center=(WIDTH//2, HEIGHT//2 - 40)))
            surf.blit(s, s.get_rect(center=(WIDTH//2, HEIGHT//2 + 30)))

    def check_swipe_hits(self):
        segs = self.trail.get_segments()
        if not segs: return

        for f in list(self.fruits):
            if f.sliced: continue
            rect = f.rect()
            # approximate check: if any segment intersects fruit circle
            for a,b in segs:
                if segment_circle_intersect(a,b,(f.pos[0], f.pos[1]), f.current_size()*0.45):
                    # slice it
                    f.sliced = True
                    f.slice_time = pygame.time.get_ticks()/1000.0
                    # scoring
                    self.combo += 1
                    self.combo_timer = 1.2  # seconds to keep combo
                    points = 10 * self.combo
                    self.score += points
                    # create particles
                    for _ in range(14 + int(6*self.combo)):
                        self.particles.append(Particle(f.pos[0] + random.uniform(-10,10), f.pos[1] + random.uniform(-10,10), f.color))
                    if slice_sound: slice_sound.play()
                    # remove fruit
                    if f in self.fruits:
                        self.fruits.remove(f)
                    break

# Geometry helper: segment-circle intersection
def segment_circle_intersect(a, b, center, radius):
    (x1,y1), (x2,y2) = a, b
    (cx,cy) = center
    # Translate
    x1 -= cx; y1 -= cy; x2 -= cx; y2 -= cy
    dx = x2 - x1; dy = y2 - y1
    a_coef = dx*dx + dy*dy
    b_coef = 2*(x1*dx + y1*dy)
    c_coef = x1*x1 + y1*y1 - radius*radius
    if a_coef == 0:
        return (x1*x1 + y1*y1) <= radius*radius
    disc = b_coef*b_coef - 4*a_coef*c_coef
    if disc < 0:
        return False
    t1 = (-b_coef - math.sqrt(disc)) / (2*a_coef)
    t2 = (-b_coef + math.sqrt(disc)) / (2*a_coef)
    if (0 <= t1 <= 1) or (0 <= t2 <= 1):
        return True
    return False

# ---------------- Main Loop ----------------
def main():
    running = True
    game = FruitCutterGame()
    mouse_down = False
    last_mouse_pos = None
    while running:
        dt = clock.tick(FPS) / 1000.0

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    mouse_down = True
                    pos = pygame.mouse.get_pos()
                    game.trail.start(pos)
                    last_mouse_pos = pos

            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1:
                    mouse_down = False
                    game.trail.end()

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                if event.key == pygame.K_p:
                    game.paused = not game.paused
                if event.key == pygame.K_r and game.game_over:
                    # reset
                    game = FruitCutterGame()

        if mouse_down:
            pos = pygame.mouse.get_pos()
            game.trail.add_point(pos)

        # update
        game.update(dt)

        # draw
        game.draw(screen)
        pygame.display.flip()

    pygame.quit()

if __name__ == "__main__":
    main()
