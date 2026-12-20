# main.py
# Christmas on the Plasma Stick 2040 W
# MicroPython / original Pimoroni plasma API
#
# Five 30-second scenes on a 7 x 7 serpentine array.
# LED 49 is upper left, LED 46 is top middle, LED 1 is lower right.
# LED 0 (nearest the controller) is unused and stays off.
#
# Short BOOT/SEL press: next scene.
# Long BOOT/SEL press: restart from scene 1.

import time, math, random
import plasma

# ---------------------- Config ----------------------
NUM_LEDS = 50
FPS = 60
COLOR_ORDER = plasma.COLOR_ORDER_RGB
BASE_BRIGHT = 0.28
SCENE_MS = 30000

LONGPRESS_MS = 700
BUTTON_GPIO = None

SIZE = 7
TAU = 2.0 * math.pi
BLACK = (0, 0, 0)
RED = (255, 15, 36)
GREEN = (12, 235, 78)
GOLD = (255, 192, 44)
WHITE = (255, 246, 205)
ICE = (155, 215, 255)

# ---------------------- Strip -----------------------
# Same hardware initialization as the proven Halloween program.
led_strip = plasma.WS2812(NUM_LEDS, color_order=COLOR_ORDER)
led_strip.start()

# ---------------------- Utils -----------------------
def clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else hi if x > hi else x

def ease(t):
    t = clamp(t)
    return t*t*t*(t*(t*6 - 15) + 10)

def _now_ms():
    return time.ticks_ms()

def led_index(x, y):
    # Reversed serpentine: the last physical LED is upper left.
    # Keep LED 0 spare at the bottom, near the controller.
    return NUM_LEDS - 1 - (y * SIZE + (SIZE - 1 - x if y % 2 else x))

def wave(t, period, phase=0.0):
    return 0.5 + 0.5 * math.sin(TAU * t / period + phase)

def mix(a, b, w):
    w = clamp(w)
    return (a[0] + (b[0]-a[0])*w,
            a[1] + (b[1]-a[1])*w,
            a[2] + (b[2]-a[2])*w)

def put(frame, x, y, colour, brightness=1.0):
    if 0 <= x < SIZE and 0 <= y < SIZE:
        # A single master ceiling applies even to white stars.
        b = clamp(BASE_BRIGHT) * clamp(brightness)
        frame[led_index(x, y)] = (
            int(clamp(colour[0] * b, 0, 255)),
            int(clamp(colour[1] * b, 0, 255)),
            int(clamp(colour[2] * b, 0, 255)))

def clear(frame):
    for i in range(NUM_LEDS):
        frame[i] = BLACK

def show(frame):
    # Same set_rgb method and 0..255 integer arguments as Halloween.
    # Every LED is written once per frame, including unused LED 0.
    for i in range(NUM_LEDS):
        r, g, b = frame[i]
        led_strip.set_rgb(i, r, g, b)

def shimmer(t, x, y, period=2200):
    # Independent slow pulse plus a brief, smooth brightness twinkle.
    p = x * 1.71 + y * 2.39
    twinkle = wave(t, period * 0.77, p * 1.6) ** 12
    return clamp(0.55 + 0.28 * wave(t, period, p) + 0.17 * twinkle)

# ---------------------- Button ----------------------
# Retain the original BOOT/SEL compatibility fallbacks.
def _noop_bootsel():
    return False

read_bootsel = _noop_bootsel
_bootsel_available = False

try:
    from machine import bootsel_button as _bootsel_button
    def read_bootsel():
        try:
            return bool(_bootsel_button())
        except:
            return False
    _bootsel_available = True
except Exception:
    try:
        from rp2 import bootsel_button as _rp2_bootsel_button
        def read_bootsel():
            try:
                return bool(_rp2_bootsel_button())
            except:
                return False
        _bootsel_available = True
    except Exception:
        pass

try:
    from machine import Pin
except Exception:
    Pin = None

_btn_pin = None
if BUTTON_GPIO is not None and Pin is not None:
    try:
        _btn_pin = Pin(BUTTON_GPIO, Pin.IN, Pin.PULL_UP)
    except Exception:
        _btn_pin = None

def _read_button_fallback():
    if _btn_pin is None:
        return False
    try:
        return _btn_pin.value() == 0
    except Exception:
        return False

def read_button():
    return read_bootsel() if _bootsel_available else _read_button_fallback()

def _poll_button(now_ms, state):
    pressed = read_button()
    if pressed and not state["down"]:
        state["down"] = True
        state["t0"] = now_ms
    elif not pressed and state["down"]:
        dt = time.ticks_diff(now_ms, state["t0"])
        state["down"] = False
        return "long" if dt >= LONGPRESS_MS else "short"
    return None

# ---------------------- Scene 1 ---------------------
# Conway's Christmas glider and its ribbon.
# Calculate real B3/S23 generations, not a hand-written movement path.
GLIDER_STEP_MS = 800
RIBBON_START_MS = 13800
RIBBON_STEP_MS = 220

BOW = (
    (0, 0), (1, 0), (3, 0), (4, 0),
    (0, 1), (2, 1), (4, 1),
    (1, 2), (3, 2), (1, 3), (3, 3)
)

def life_step(live):
    neighbours = {}
    for x, y in live:
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dx or dy:
                    p = (x + dx, y + dy)
                    neighbours[p] = neighbours.get(p, 0) + 1
    result = set()
    for p in neighbours:
        n = neighbours[p]
        if n == 3 or (n == 2 and p in live):
            result.add(p)
    return result

def make_glider():
    live = set(((1, 0), (2, 1), (0, 2), (1, 2), (2, 2)))
    frames = []
    for g in range(17):
        # Same top-to-bottom cell ordering as our original video.
        frames.append(tuple(sorted(live, key=lambda p: (p[1], p[0]))))
        live = life_step(live)
    return frames

GLIDER = make_glider()

class Glider:
    def render(self, t, frame):
        gen = min(16, t // GLIDER_STEP_MS)
        for i, (x, y) in enumerate(GLIDER[gen]):
            colour = RED if (i + gen // 4) % 2 == 0 else GREEN
            # Shimmer changes brightness, never cell occupancy.
            pulse = 0.12 * math.exp(-(t % GLIDER_STEP_MS) / 140.0)
            put(frame, x, y, colour,
                clamp(shimmer(t, x, y, 1800) + pulse))

        # The completed glider freezes; the decorative bow appears.
        # It is not a Life seed in this scene.
        for i, (x, y) in enumerate(BOW):
            appear = ease((t - RIBBON_START_MS - i*RIBBON_STEP_MS) / 480.0)
            if appear > 0:
                colour = GOLD if (x, y) == (2, 1) else RED
                put(frame, x, y, colour,
                    appear * shimmer(t, x, y, 2600))

# ---------------------- Scene 2 ---------------------
# Enchanted tree: top star, growing green branches, travelling
# golden reflections and randomly appearing ornaments.
TREE = (
    (3, 1),
    (2, 2), (3, 2), (4, 2),
    (2, 3), (3, 3), (4, 3),
    (1, 4), (2, 4), (3, 4), (4, 4), (5, 4),
    (0, 5), (1, 5), (2, 5), (3, 5), (4, 5), (5, 5), (6, 5)
)
ORNAMENT_COLOURS = (RED, GOLD, RED, GOLD, ICE, WHITE)

class Tree:
    def __init__(self):
        # Each ornament has a private lifetime and fade envelope.
        self.ornaments = []
        for i in range(4):
            self.new_ornament(i * 600 + 2100)

    def new_ornament(self, start):
        available = []
        for p in TREE:
            used = False
            for o in self.ornaments:
                if o[0] == p:
                    used = True
                    break
            if not used:
                available.append(p)
        p = available[random.randint(0, len(available)-1)]
        colour = ORNAMENT_COLOURS[random.randint(0, len(ORNAMENT_COLOURS)-1)]
        self.ornaments.append(
            [p, start, random.randint(2100, 4400), colour])

    def render(self, t, frame):
        # Replace completed ornaments, with an independent dark interval.
        for i in range(len(self.ornaments)-1, -1, -1):
            o = self.ornaments[i]
            if t >= o[1] + o[2]:
                self.ornaments.pop(i)
                self.new_ornament(t + random.randint(100, 900))

        star_b = 0.70 + 0.25 * wave(t, 1800)
        if t > SCENE_MS - 2500:
            star_b = max(star_b, ease((t - SCENE_MS + 2500) / 900.0))
        put(frame, 3, 0, WHITE, ease(t / 400.0) * star_b)

        # A narrow golden reflection passes diagonally every few seconds.
        sweep = ((t - 3500) % 5400) / 5400.0 * 16.0 - 2.0
        finale = (t - (SCENE_MS - 1900)) / 1900.0 * 8.0
        for x, y in TREE:
            growth = ease((t - 350 - y * 260) / 520.0)
            green = mix((4, 110, 26), (24, 255, 90),
                        wave(t, 3400, x * 0.8 + y * 0.6))
            b = shimmer(t, x, y, 3000)
            colour = green

            for p, start, life, ornament in self.ornaments:
                if p == (x, y):
                    age = t - start
                    if 0 <= age < life:
                        w = min(ease(age / 550.0),
                                ease((life-age) / 650.0))
                        colour = mix(green, ornament, w)
                        b = max(b, w * shimmer(t, x, y, 1100))
                    break

            glint = clamp(1.0 - abs(x + y - sweep) / 1.4)
            if 0 <= finale <= 8:
                glint = max(glint, clamp(1.0 - abs(y - finale) / 1.2))
            colour = mix(colour, GOLD, glint * 0.55)
            put(frame, x, y, colour, growth * clamp(b + 0.25 * glint))

        put(frame, 3, 6, (220, 115, 28),
            0.65 * ease((t - 2050) / 500.0))

# ---------------------- Scene 3 ---------------------
# Snowflakes fall under individual clocks and drift sideways.
# Snow piles up in each column; a travelling gust clears the piles.
class Snow:
    def __init__(self):
        self.heights = [0] * SIZE
        self.flakes = []
        self.next_spawn = 0
        self.sweep_start = None
        self.last_sweep = 0
        self.last_update = -100

    def update(self, t):
        if self.sweep_start is not None:
            # Wind sweeps left to right. No new snow during the gust.
            elapsed = t - self.sweep_start
            for x in range(SIZE):
                if elapsed >= 160 * x:
                    self.heights[x] = 0
            if elapsed >= 1350:
                self.sweep_start = None
                self.last_sweep = t
                self.next_spawn = t + 250
            return

        if sum(self.heights) >= 16 or t - self.last_sweep >= 14500:
            self.sweep_start = t
            self.flakes = []
            return

        if t >= self.next_spawn and len(self.flakes) < 9:
            x = random.randint(0, SIZE-1)
            speed = random.randint(250, 620)
            phase = random.random() * TAU
            self.flakes.append([x, 0, t + speed, speed, phase])
            self.next_spawn = t + random.randint(230, 490)

        for i in range(len(self.flakes)-1, -1, -1):
            f = self.flakes[i]
            if t < f[2]:
                continue
            x, y = f[0], f[1]
            # Wind can move a flake sideways, never outside the grid.
            if random.random() < 0.35:
                nx = x + random.randint(-1, 1)
                if 0 <= nx < SIZE:
                    if y + 1 < SIZE - self.heights[nx]:
                        x = nx
            if y + 1 >= SIZE - self.heights[x]:
                # Cap piles at four rows; excess falls off the display.
                if self.heights[x] < 4:
                    self.heights[x] += 1
                self.flakes.pop(i)
            else:
                f[0], f[1] = x, y + 1
                f[2] = t + f[3] + random.randint(-50, 80)

    def render(self, t, frame):
        if t - self.last_update >= 45:
            self.update(t)
            self.last_update = t

        for x in range(SIZE):
            for y in range(SIZE - self.heights[x], SIZE):
                b = 0.30 + 0.24 * wave(t, 3800, x + y * 0.7)
                put(frame, x, y, ICE, b)

        for x, y, due, speed, phase in self.flakes:
            colour = mix(ICE, (255, 255, 255), wave(t, 2700, phase))
            b = 0.47 + 0.47 * wave(t, 1550, phase)
            put(frame, x, y, colour, b)

        if self.sweep_start is not None:
            front = (t - self.sweep_start) / 160.0
            for x in range(SIZE):
                b = clamp(1.0 - abs(x-front)/1.6)
                if b > 0:
                    put(frame, x, 6, (185, 230, 255), 0.8 * b)
                    put(frame, x, 5, ICE, 0.30 * b)

# ---------------------- Scene 4 ---------------------
# Christmas candle. Smooth noise, flame sway and occasional
# breezes make the flame organic rather than a fixed animation.
class Candle:
    def __init__(self):
        self.noise_from = 0.8
        self.noise_to = 0.8
        self.noise_start = 0
        self.noise_duration = 170
        self.breezes = (random.randint(8000, 14000),
                        random.randint(21000, 26000))

    def render(self, t, frame):
        if t >= self.noise_start + self.noise_duration:
            self.noise_from = self.noise_to
            self.noise_to = 0.64 + random.random() * 0.36
            self.noise_start = t
            self.noise_duration = random.randint(90, 210)

        f = ease((t-self.noise_start) / self.noise_duration)
        flutter = self.noise_from + (self.noise_to-self.noise_from) * f
        breeze = 0.0
        for start in self.breezes:
            progress = (t - start) / 1500.0
            if 0 <= progress <= 1:
                breeze = max(breeze, math.sin(math.pi*progress)**2)

        flame = (0.68 + 0.32 * flutter) * (1.0 - 0.79*breeze)
        sway = clamp(0.60 * math.sin(TAU*t/2300.0) +
                     0.24 * math.sin(TAU*t/770.0) +
                     0.65 * breeze, -1, 1)
        awaken = ease(t / 850.0)

        for y in (3, 4, 5):
            for x in (2, 3, 4):
                b = (0.45 + 0.25 * flame) * (1.0 - 0.18*abs(x-3))
                put(frame, x, y, RED, awaken*b)
        for x in range(1, 6):
            put(frame, x, 6, GREEN,
                awaken*(0.39 + 0.21*flame) * shimmer(t, x, 6, 3000))

        # Core, amber shoulder and a bright tip that sways left/right.
        put(frame, 3, 2, GOLD, awaken*flame)
        put(frame, 3, 1, WHITE, awaken*flame)
        put(frame, 2, 1, (255, 88, 8),
            awaken*flame*max(0.0, -sway)*0.8)
        put(frame, 4, 1, (255, 88, 8),
            awaken*flame*max(0.0, sway)*0.8)

        tip = awaken*flame*(1.0 - breeze*0.5)
        put(frame, 3, 0, (255, 222, 120), tip*(1.0-abs(sway)))
        put(frame, 2, 0, GOLD, tip*max(0.0, -sway))
        put(frame, 4, 0, GOLD, tip*max(0.0, sway))

# ---------------------- Scene 5 ---------------------
# Wreath with two-way growth, moving red/gold decorations and
# opposing waves of brightness, with a stationary bow.
RING = (
    (3, 0), (4, 0), (5, 1), (6, 2),
    (6, 3), (6, 4), (5, 5), (4, 6),
    (3, 6), (2, 6), (1, 5), (0, 4),
    (0, 3), (0, 2), (1, 1), (2, 0)
)
WREATH_BOW = ((2, 5), (3, 5), (4, 5), (2, 6), (4, 6))

def ring_distance(a, b, length):
    d = abs((a-b) % length)
    return min(d, length-d)

class Wreath:
    def render(self, t, frame):
        n = len(RING)
        # Smoothly varying circular motion; the direction reverses.
        phase = 7.5 * math.sin(TAU*t/14500.0)
        wave_a = t / 380.0
        wave_b = -t / 460.0 + 6.0

        for i, (x, y) in enumerate(RING):
            growth = ease((t - min(i, n-i)*210) / 650.0)
            red = clamp(1.0 - ring_distance(i, phase, n) / 1.5)
            gold = clamp(1.0 - ring_distance(i, phase+7.0, n) / 1.5)
            colour = mix(GREEN, RED, red)
            colour = mix(colour, GOLD, gold)
            a = clamp(1.0 - ring_distance(i, wave_a, n) / 2.2)
            b = clamp(1.0 - ring_distance(i, wave_b, n) / 2.2)
            strength = clamp(0.48 + 0.25*shimmer(t, x, y) +
                             0.30*max(a, b) + 0.12*a*b)
            put(frame, x, y, colour, growth*strength)

        # The bow covers the lower wreath; leave its tails distinct.
        bow_in = ease((t - 1850) / 650.0)
        if bow_in > 0:
            for x, y in WREATH_BOW:
                c = GOLD if (x, y) == (3, 5) else RED
                put(frame, x, y, c, bow_in*shimmer(t, x, y, 1700))
            # Dark gap between the two ribbon tails.
            frame[led_index(3, 6)] = BLACK

# ---------------------- Runtime ----------------------
SCENES = (Glider, Tree, Snow, Candle, Wreath)
SCENE_NAMES = ("Christmas Glider", "Enchanted Tree",
               "Christmas Snowfall", "Christmas Candle",
               "Christmas Wreath")

def run():
    state = {"down": False, "t0": None}
    frame = [BLACK] * NUM_LEDS
    scene_index = 0
    scene = SCENES[scene_index]()
    scene_start = _now_ms()

    print("[Christmas] 7x7 array; five scenes. LEDs:", NUM_LEDS)
    print("[Christmas]", SCENE_NAMES[scene_index])

    while True:
        now = _now_ms()
        elapsed = time.ticks_diff(now, scene_start)
        ev = _poll_button(now, state)
        if ev == "long" or ev == "short" or elapsed >= SCENE_MS:
            scene_index = 0 if ev == "long" else (scene_index + 1) % len(SCENES)
            scene = SCENES[scene_index]()
            scene_start = now
            elapsed = 0
            print("[Christmas]", SCENE_NAMES[scene_index])

        clear(frame)
        scene.render(elapsed, frame)
        show(frame)

        # Preserve the original FPS pacing and wrap-safe tick arithmetic.
        if FPS > 0:
            elapsed = time.ticks_diff(_now_ms(), now)
            delay = max(0, int(1000/FPS) - elapsed)
            if delay:
                time.sleep_ms(delay)

# ---------------------- Main -------------------------
if __name__ == "__main__":
    try:
        run()
    except KeyboardInterrupt:
        for i in range(NUM_LEDS):
            led_strip.set_rgb(i, 0, 0, 0)
        print("\n[Christmas] stopped; LEDs off.")
