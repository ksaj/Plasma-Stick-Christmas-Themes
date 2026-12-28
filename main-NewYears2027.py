# New Year's 2027 on the Plasma Stick 2040 W
# ksaj / Karsten Johansson
# Public Domain / Unlicense
#
# Original Pimoroni MicroPython plasma API.
# 50 LEDs: 49 in a reversed 7 x 7 serpentine, LED 0 always off.
# Six 30-second scenes. Runs indefinitely; no clock or Wi-Fi required.
# Optional BOOT/SEL: short press advances, long press restarts scene 1.

import math
import random
import time
import plasma

# ---------------- Configuration ----------------
NUM_LEDS = 50
SIZE = 7
FPS = 60                     # Target rate; animation uses elapsed time.
BASE_BRIGHT = 0.35           # Master RGB channel ceiling, as in Christmas.
SCENE_MS = 30000
FADE_MS = 420                # Gentle transition at scene boundaries.
COLOR_ORDER = plasma.COLOR_ORDER_RGB
LONGPRESS_MS = 700
BUTTON_GPIO = None           # Optional active-low external button.
YEAR = "2027"

TAU = 2.0 * math.pi
GOLD = (255, 188, 60)
AMBER = (255, 100, 12)
WHITE = (255, 244, 220)
PLATINUM = (222, 240, 255)
BLUE = (35, 95, 255)
CYAN = (20, 220, 255)
VIOLET = (151, 49, 255)
PINK = (255, 35, 155)
RED = (255, 42, 65)
PALETTE = (GOLD, CYAN, PINK, BLUE, WHITE, VIOLET)

# Same initialization as the Christmas and Halloween projects.
led_strip = plasma.WS2812(NUM_LEDS, color_order=COLOR_ORDER)
led_strip.start()

# ---------------- Graphics engine ----------------
# Use fractional coordinates, bilinear weighting, and additive RGB.
# A source can lie between LEDs. Its light is distributed over at most
# four neighbours; there are still only 49 physical image pixels.
# The accumulation buffer is Q8 RGB (8 fractional bits).
Q = 256
FULL = 255 * Q

def clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else hi if x > hi else x

def smooth(x):
    x = clamp(x)
    return x*x*(3.0 - 2.0*x)

def wave(theta):
    return 0.5 + 0.5 * math.sin(theta)

def mix(a, b, w):
    return (int(a[0]+(b[0]-a[0])*w),
            int(a[1]+(b[1]-a[1])*w),
            int(a[2]+(b[2]-a[2])*w))

def led_index(x, y):
    return NUM_LEDS - 1 - (y*SIZE + (SIZE-1-x if y%2 else x))

# Logical row-major coordinates, physical strip index.
LED_MAP = tuple(led_index(x, y) for y in range(SIZE) for x in range(SIZE))

class Frame:
    def __init__(self):
        self.data = [0] * (SIZE*SIZE*3)

    def clear(self):
        data = self.data
        for i in range(len(data)):
            data[i] = 0

    def pixel(self, x, y, c, w):
        # w is a Q8 intensity, 0..256. Clip at the 7 x 7 boundary.
        if w <= 0 or x < 0 or x >= SIZE or y < 0 or y >= SIZE:
            return
        i = (y*SIZE+x)*3
        d = self.data
        d[i] += c[0]*w
        d[i+1] += c[1]*w
        d[i+2] += c[2]*w

    def point(self, x, y, c, strength=1.0):
        # Bilinear subpixel splat. Floor is important for negative x/y,
        # so an object can enter or exit the display smoothly.
        if strength <= 0 or x <= -1 or x >= SIZE or y <= -1 or y >= SIZE:
            return
        ix = int(math.floor(x))
        iy = int(math.floor(y))
        fx = int((x-ix)*Q + 0.5)
        fy = int((y-iy)*Q + 0.5)
        s = int(clamp(strength)*Q + 0.5)

        # Preserve total intensity (apart from rounding / edge clipping).
        a = (s*(Q-fx)*(Q-fy)+32768) >> 16
        b = (s*fx*(Q-fy)+32768) >> 16
        c1 = (s*(Q-fx)*fy+32768) >> 16
        d = (s*fx*fy+32768) >> 16
        self.pixel(ix,   iy,   c, a)
        self.pixel(ix+1, iy,   c, b)
        self.pixel(ix,   iy+1, c, c1)
        self.pixel(ix+1, iy+1, c, d)

    def show(self, fade=1.0):
        # Normalize overlapping sources when their peak exceeds full
        # intensity. This preserves hue and enforces the master ceiling.
        ceiling = int(255*clamp(BASE_BRIGHT)*clamp(fade)+0.000001)
        if ceiling <= 0:
            for n in range(NUM_LEDS):
                led_strip.set_rgb(n, 0, 0, 0)
            return
        data = self.data
        for i, n in enumerate(LED_MAP):
            j = i*3
            r, g, b = data[j], data[j+1], data[j+2]
            peak = max(FULL, r, g, b)
            led_strip.set_rgb(n, (r*ceiling+peak//2)//peak,
                              (g*ceiling+peak//2)//peak,
                              (b*ceiling+peak//2)//peak)
        # The spare LED never participates in an effect.
        led_strip.set_rgb(0, 0, 0, 0)

# ---------------- Optional button ----------------
# Original compatibility fallbacks. No button or RTC is required.
def _noop_bootsel():
    return False

read_bootsel = _noop_bootsel
_bootsel_available = False

try:
    from machine import bootsel_button as _bootsel_button
    def read_bootsel():
        try:
            return bool(_bootsel_button())
        except Exception:
            return False
    _bootsel_available = True
except Exception:
    try:
        from rp2 import bootsel_button as _rp2_bootsel_button
        def read_bootsel():
            try:
                return bool(_rp2_bootsel_button())
            except Exception:
                return False
        _bootsel_available = True
    except Exception:
        pass

_btn_pin = None
if BUTTON_GPIO is not None:
    try:
        from machine import Pin
        _btn_pin = Pin(BUTTON_GPIO, Pin.IN, Pin.PULL_UP)
    except Exception:
        pass

def read_button():
    if _bootsel_available:
        return read_bootsel()
    if _btn_pin is not None:
        try:
            return _btn_pin.value() == 0
        except Exception:
            pass
    return False

def poll_button(now, state):
    down = read_button()
    if down and not state[0]:
        state[0], state[1] = True, now
    elif not down and state[0]:
        state[0] = False
        return "long" if time.ticks_diff(now, state[1]) >= LONGPRESS_MS else "short"
    return None

def rand(lo, hi):
    return lo+(hi-lo)*random.random()

# ---------------- Scene 1: Midnight Fireworks ----------------
class Fireworks:
    def __init__(self):
        self.events = []
        # Staggered launches. At most two nearby bursts overlap.
        start = 0.08
        n = 0
        while start < SCENE_MS/1000.0 - 2.5:
            origin = rand(0.45, 5.55)
            cx = rand(1.9, 4.1)
            cy = rand(1.6, 2.65)
            lift = rand(0.72, 1.10)
            primary = PALETTE[n % len(PALETTE)]
            extra = PALETTE[(n+2) % len(PALETTE)]
            sparks = []
            offset = rand(0, TAU)
            count = 10
            for j in range(count):
                th = offset+TAU*j/count+rand(-0.11, 0.11)
                v = rand(2.3, 3.6)
                sparks.append((v*math.cos(th), v*math.sin(th),
                               rand(1.30, 1.90), primary if j%3 else extra))
            self.events.append((start, origin, cx, cy, lift, sparks))
            n += 1
            start += rand(2.55, 3.65)

    def render(self, t_ms, f):
        t = t_ms * 0.001
        for start, origin, cx, cy, lift, sparks in self.events:
            age = t-start
            if age < 0 or age > lift+1.95:
                continue
            if age < lift:
                # Ascending rocket with a curving golden tail.
                for k in range(5, -1, -1):
                    a = age-k*0.047
                    if a < 0:
                        continue
                    u = a/lift
                    x = origin+(cx-origin)*smooth(u)
                    y = 6.7+(cy-6.7)*(0.55*u+0.45*u*u)
                    f.point(x, y, WHITE if k == 0 else GOLD,
                            0.95 if k == 0 else 0.56*(1.0-k/6.0)**2)
            else:
                a = age-lift
                f.point(cx, cy, WHITE, 0.96*clamp(1.0-a/0.22)**2)
                # Drag and gravity are shared by the particles at a
                # given age, so calculate the three trail samples once.
                trail = []
                for k in (2, 1, 0):
                    z = a-k*0.075
                    if z >= 0:
                        trail.append(((1.0-math.exp(-1.15*z))/1.15,
                                      0.70*z*z, 1.0 if k == 0 else 0.28/k,
                                      k == 0))
                birth = smooth(a/0.13)
                for vx, vy, life, colour in sparks:
                    if a >= life:
                        continue
                    envelope = birth*(1.0-a/life)**1.1
                    for travel, gravity, weight, head in trail:
                        f.point(cx+vx*travel, cy+vy*travel+gravity,
                                colour if head else GOLD, envelope*weight)

# ---------------- Scene 2: Champagne ----------------
class Champagne:
    def __init__(self):
        self.bubbles = []
        for j in range(9):
            # A spread of phases keeps the bubbles independent.
            self.bubbles.append((rand(0.3, 5.7), rand(0.85, 2.05),
                                 rand(0, 1), rand(0, TAU),
                                 rand(0.10, 0.43), rand(0.48, 0.92)))

    def render(self, t_ms, f):
        t = t_ms * 0.001
        # Shimmering foam at the top, dimmer than the rising bubbles.
        for x in range(7):
            a = 0.14+0.21*wave(t*2.8+x*1.7)
            f.point(x, 0.12+0.12*math.sin(t*1.2+x), GOLD, a)
            f.point(x+0.20, 0, WHITE, 0.12*wave(t*4.2+x*2.4)**4)

        for x0, speed, phase, angle, sway, strength in self.bubbles:
            # Continuous rising motion, with birth/death outside the grid.
            life = 8.2/speed
            u = (t/life+phase) % 1.0
            y = 7.0-8.2*u
            x = x0+sway*math.sin(t*2.2+angle)
            fade = smooth(u/0.12)*smooth((1-u)/0.13)
            b = strength*fade*(0.72+0.28*wave(t*2.0+angle))
            f.point(x, y+0.47, AMBER, b*0.21)
            f.point(x, y, GOLD, b)
            f.point(x+0.09, y-0.16, WHITE, b*0.48)

# ---------------- Scene 3: Galactic Vortex ----------------
class Vortex:
    def __init__(self):
        # Precompute the geometry of a pair of logarithmic-like arms.
        self.arm = []
        for j in range(17):
            u = j/16.0
            r = 0.30+2.84*u
            th = 4.85*u
            self.arm.append((r*math.cos(th), r*math.sin(th), u))

    def render(self, t_ms, f):
        t = t_ms * 0.001
        # Rotation stays smooth even as its direction slowly reverses.
        angle = 2.8*math.sin(t*0.34)+0.18*t
        ca, sa = math.cos(angle), math.sin(angle)
        breath = 0.92+0.10*math.sin(t*1.0)
        for x, y, u in self.arm:
            px = (x*ca-y*sa)*breath
            py = (x*sa+y*ca)*breath
            highlight = wave(t*3.4-u*9.0)
            strength = (0.21+0.31*highlight**3)*(0.65+0.35*u)
            f.point(3.0+px, 3.0+py, CYAN, strength)
            f.point(3.0-px, 3.0-py, VIOLET, strength)
        f.point(3, 3, PLATINUM, 0.46+0.29*wave(t*2.8))

# ---------------- Scene 4: Neon Infinity ----------------
class Infinity:
    def __init__(self):
        # Precomputed figure-eight path. Interpolate between table
        # samples, then render the two comets with fading trails.
        self.path = []
        self.n = 128
        self.tail = []
        for k in range(16, -1, -1):
            u = k/16.0
            self.tail.append((0.455*u,
                              0.80 if k == 0 else 0.42*(1.0-u)**1.65,
                              k == 0))
        for j in range(self.n):
            q = TAU*j/self.n
            self.path.append((2.70*math.sin(q), 1.78*math.sin(2*q)))

    def sample(self, phase):
        v = (phase % 1.0)*self.n
        j = int(v)
        w = v-j
        a = self.path[j]
        b = self.path[(j+1)%self.n]
        return a[0]+(b[0]-a[0])*w, a[1]+(b[1]-a[1])*w

    def render(self, t_ms, f):
        t = t_ms * 0.001
        phase = t/5.0
        tilt = 0.21*math.sin(t*0.38)
        ca, sa = math.cos(tilt), math.sin(tilt)
        for shift, colour in ((0.0, CYAN), (0.5, PINK)):
            for delay, brightness, head in self.tail:
                x, y = self.sample(phase+shift-delay)
                px = 3.0+x*ca-y*sa
                py = 3.0+x*sa+y*ca
                f.point(px, py, colour, brightness)
                if head:
                    f.point(px, py, PLATINUM, 0.36)

# ---------------- Scene 5: Golden Celebration ----------------
class Celebration:
    def __init__(self):
        self.circle = tuple((math.cos(TAU*j/22), math.sin(TAU*j/22))
                            for j in range(22))
        self.sparkles = ((0.2, 0.3, CYAN), (0.64, 0.71, PINK),
                         (0.91, 0.48, WHITE), (0.48, 0.94, GOLD))

    def render(self, t_ms, f):
        t = t_ms * 0.001
        # Two rings continuously expand, fade, and reappear.
        for offset, colour in ((0.0, GOLD), (0.53, PLATINUM)):
            age = (t/3.9+offset) % 1.0
            r = 0.22+3.15*age
            envelope = smooth(age/0.18)*smooth((1.0-age)/0.24)
            cx = 3.0+0.77*math.sin(t*0.63+offset*TAU)
            cy = 3.0+0.68*math.cos(t*0.49+offset*TAU)
            for j, (dx, dy) in enumerate(self.circle):
                # A travelling highlight runs around each expanding ring.
                bright = 0.17+0.30*wave(t*2.9-j*TAU/22)**4
                f.point(cx+r*dx, cy+r*dy, colour, envelope*bright)
        # Sparse, soft confetti highlights. No hard flashing.
        for phase, angle, colour in self.sparkles:
            a = (t/2.8+phase) % 1.0
            th = angle*TAU+t*0.60
            r = 0.75+2.45*a
            b = math.sin(math.pi*a)**3 * 0.54
            f.point(3+r*math.cos(th), 3+r*math.sin(th), colour, b)

# ---------------- Scene 6: Continuous 2027 marquee ----------------
# A 5 x 7 typeface, one blank column between digits, plus a blank
# interval between complete years. All glyphs are on one tape; the
# viewport moves smoothly across that tape without per-digit pauses.
FONT = {
    "0": ("01110","10001","10001","10001","10001","10001","01110"),
    "1": ("00100","01100","00100","00100","00100","00100","01110"),
    "2": ("01110","10001","00001","00010","00100","01000","11111"),
    "3": ("11110","00001","00001","01110","00001","00001","11110"),
    "4": ("00010","00110","01010","10010","11111","00010","00010"),
    "5": ("11111","10000","10000","11110","00001","00001","11110"),
    "6": ("01110","10000","10000","11110","10001","10001","01110"),
    "7": ("11111","00001","00010","00010","00100","00100","00100"),
    "8": ("01110","10001","10001","01110","10001","10001","01110"),
    "9": ("01110","10001","10001","01111","00001","00001","01110"),
}

def make_tape(year):
    columns = []
    for i, ch in enumerate(year):
        glyph = FONT[ch]
        for x in range(5):
            bits = 0
            for y in range(7):
                if glyph[y][x] == "1":
                    bits |= 1 << y
            columns.append(bits)
        if i != len(year)-1:
            columns.append(0)
    columns.extend([0]*SIZE)
    return tuple(columns)

class Marquee:
    def __init__(self):
        self.tape = make_tape(YEAR)
        self.n = len(self.tape)
        # Exactly three full scrolls in the scene duration by default.
        # 2027 makes 30 columns, so this is 3 pixels per second at 30 s.
        self.speed = self.n*3.0/(SCENE_MS*0.001)

    def render(self, t_ms, f):
        t = t_ms * 0.001
        start = t*self.speed-SIZE
        base = int(math.floor(start))
        shift = int((start-base)*Q+0.5)

        # Sample the two neighbouring columns for every visible column.
        # This is subpixel horizontal scrolling; the glyphs stay upright.
        for x in range(SIZE):
            for delta, weight in ((0, Q-shift), (1, shift)):
                if weight == 0:
                    continue
                col = (base+x+delta) % self.n
                bits = self.tape[col]
                if bits == 0:
                    continue
                for y in range(SIZE):
                    if not (bits & (1<<y)):
                        continue
                    w = wave(0.24*col+0.22*y-0.55*t+0.5)
                    # Gold-to-blue through platinum, retaining legibility.
                    if w < 0.5:
                        colour = mix(BLUE, PLATINUM, w*2)
                    else:
                        colour = mix(PLATINUM, GOLD, (w-0.5)*2)
                    f.pixel(x, y, colour, weight)

# ---------------- Runtime ----------------
SCENES = (Fireworks, Champagne, Vortex, Infinity, Celebration, Marquee)
SCENE_NAMES = ("Midnight Fireworks", "Champagne", "Galactic Vortex",
               "Neon Infinity", "Golden Celebration", "2027 Marquee")

def scene_fade(elapsed):
    if FADE_MS <= 0:
        return 1.0
    return min(smooth(elapsed/FADE_MS),
               smooth((SCENE_MS-elapsed)/FADE_MS))

def next_scene_index(index, event, elapsed):
    if event == "long":
        return 0
    if event == "short" or elapsed >= SCENE_MS:
        return (index+1) % len(SCENES)
    return index

def run():
    frame = Frame()
    button_state = [False, 0]
    index = 0
    scene = SCENES[index]()
    start = time.ticks_ms()
    period = max(1, int(1000/FPS)) if FPS > 0 else 0
    print("[New Year] 7x7 array; six scenes. LEDs:", NUM_LEDS)
    print("[New Year]", SCENE_NAMES[index])

    while True:
        now = time.ticks_ms()
        elapsed = time.ticks_diff(now, start)
        event = poll_button(now, button_state)
        if event is not None or elapsed >= SCENE_MS:
            index = next_scene_index(index, event, elapsed)
            scene = SCENES[index]()
            start = time.ticks_ms()
            elapsed = 0
            print("[New Year]", SCENE_NAMES[index])
        frame.clear()
        scene.render(elapsed, frame)
        frame.show(scene_fade(elapsed))

        if period:
            spent = time.ticks_diff(time.ticks_ms(), now)
            if spent < period:
                time.sleep_ms(period-spent)

if __name__ == "__main__":
    try:
        run()
    except KeyboardInterrupt:
        for n in range(NUM_LEDS):
            led_strip.set_rgb(n, 0, 0, 0)
        print("\n[New Year] stopped; LEDs off.")
