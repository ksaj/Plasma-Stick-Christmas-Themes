# New Year's 2027 on the Plasma Stick 2040 W - version 1.5
# ksaj / Karsten Johansson
# Public Domain / Unlicense
#
# Original Pimoroni MicroPython plasma API.
# 50 LEDs: 49 in a reversed 7 x 7 serpentine, LED 0 always off.
# Coordinates are mirrored horizontally for viewing from outside.
# Five 30-second scenes. Runs indefinitely; no clock or Wi-Fi required.
# Optional BOOT/SEL: short press advances, long press restarts scene 1.

import math
import random
import time
import plasma

# ---------------- Configuration ----------------
NUM_LEDS = 50
SIZE = 7
FPS = 60                     # Target rate; animation uses elapsed time.
BASE_BRIGHT = 0.35           # Master RGB channel ceiling, matching the installed display.
SCENE_MS = 30000
FADE_MS = 420                # Gentle transition at scene boundaries.
COLOR_ORDER = plasma.COLOR_ORDER_RGB
LONGPRESS_MS = 700
BUTTON_GPIO = None           # Optional active-low external button.
YEAR = "2027"
MIRROR_X = True              # True when viewed from outside the window.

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
    if MIRROR_X:
        x = SIZE-1-x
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
        start = 0.12
        n = 0
        while start < SCENE_MS/1000.0 - 3.6:
            origin = rand(0.65, 5.35)
            cx = rand(1.8, 4.2)
            # Most launches travel almost to the top of the matrix.
            cy = rand(0.75, 1.65) if n % 4 != 3 else rand(1.65, 2.10)
            lift = rand(0.84, 1.14)
            primary = PALETTE[n % len(PALETTE)]
            extra = PALETTE[(n+2) % len(PALETTE)]
            sparks = []
            offset = rand(0, TAU)
            count = 16
            for j in range(count):
                th = offset+TAU*j/count+rand(-0.07, 0.07)
                v = rand(3.8, 5.1)
                # A broad crown, with slightly longer horizontal reach.
                vx = 1.10*v*math.cos(th)
                vy = v*math.sin(th)
                sparks.append((vx, vy, rand(1.65, 2.30),
                               extra if j%4 == 0 else primary))
            # Smaller, slower inner starburst provides a second layer.
            for j in range(6):
                th = offset+TAU*(j+0.5)/6
                v = rand(1.7, 2.5)
                sparks.append((v*math.cos(th), v*math.sin(th),
                               rand(1.25, 1.75), GOLD if n%2 else WHITE))
            self.events.append((start, origin, cx, cy, lift, sparks))
            n += 1
            # Brief black intervals, plus occasional overlapping fireworks.
            start += rand(1.9, 2.25) if n%3 == 0 else rand(3.15, 3.65)

    def render(self, t_ms, f):
        t = t_ms * 0.001
        for start, origin, cx, cy, lift, sparks in self.events:
            age = t-start
            if age < 0 or age > lift+2.35:
                continue
            if age < lift:
                # A white-hot tip and bright golden rising trail.
                for k in range(6, -1, -1):
                    a = age-k*0.050
                    if a < 0:
                        continue
                    u = a/lift
                    x = origin+(cx-origin)*smooth(u)
                    y = 6.35+(cy-6.35)*(0.80*u+0.20*u*u)
                    f.point(x, y, WHITE if k == 0 else GOLD,
                            1.0 if k == 0 else 0.76*(1.0-k/7.0))
            else:
                a = age-lift
                # Short bright flash, followed by a spreading crown.
                flash = clamp(1.0-a/0.23)**1.3
                f.point(cx, cy, WHITE, flash)
                for dx, dy in ((1,0),(-1,0),(0,1),(0,-1)):
                    f.point(cx+dx*0.85, cy+dy*0.85, WHITE, flash*0.55)
                # Persistent bright sparks, then cooling and falling embers.
                travel = (1.0-math.exp(-0.95*a))/0.95
                gravity = 1.05*a*a
                birth = 0.65+0.35*smooth(a/0.15)
                cooling = smooth((a-0.75)/1.15)
                z = max(0.0, a-0.16)
                old = (1.0-math.exp(-0.95*z))/0.95
                old_gravity = 1.05*z*z
                for vx, vy, life, colour in sparks:
                    if a >= life:
                        continue
                    envelope = birth*smooth((life-a)/(life*0.69))
                    x = cx+vx*travel
                    y = cy+vy*travel+gravity
                    c = mix(colour, AMBER, cooling*0.72)
                    f.point(x, y, c, envelope)
                    if a > 0.26:
                        f.point(cx+vx*old, cy+vy*old+old_gravity,
                                GOLD, envelope*0.26)

# ---------------- Scene 3: Golden Fountain ----------------
class Fountain:
    def __init__(self):
        # Symmetric streams, each following the same graceful arc.
        self.phases = (0.0, 0.18, 0.36, 0.54, 0.72, 0.90)

    def render(self, t_ms, f):
        t = t_ms*0.001
        # Approved six-second breathing motion. Both dimensions change
        # together while the nozzle and the particle timing stay fixed.
        breath = 0.5-0.5*math.cos(t*TAU/6.0)
        height = 3.45+1.60*breath
        width = 2.15+0.85*breath
        for phase in self.phases:
            u = (t/3.0+phase) % 1.0
            # Narrow at the nozzle, then divide into two descending arcs.
            spread = width*u*u
            y = 6.25-height*4.0*u*(1.0-u)
            strength = (0.76+0.24*wave(TAU*u))*smooth((1.0-u)/0.15)
            colour = mix(WHITE, GOLD, smooth(u/0.25))
            colour = mix(colour, AMBER, smooth((u-0.53)/0.47)*0.68)
            for side in (-1, 1):
                f.point(3.0+side*spread, y, colour, strength)
                # Short, warm trails behind each moving spark.
                v = u-0.045
                if v >= 0:
                    f.point(3.0+side*width*v*v,
                            6.25-height*4.0*v*(1.0-v),
                            GOLD, strength*0.34)
        # Steady source, rather than a scattered or flashing background.
        f.point(3, 6, GOLD, 0.42+0.18*wave(t*4.0))

# ---------------- Scene 4: Galactic Vortex ----------------
class Vortex:
    def __init__(self):
        # Two open, opposed spiral arms, directly sampled on the 7x7 grid.
        # No stack of overlapping bilinear points at the central pixel.
        self.cells = []
        for y in range(SIZE):
            for x in range(SIZE):
                dx, dy = x-3.0, y-3.0
                r = math.sqrt(dx*dx+dy*dy)
                if r < 0.8 or r > 3.70:
                    continue
                # A broad open spiral, with the outer tips trailing the spin.
                theta = math.atan2(dy, dx)+0.62*(r-1.0)
                radial = smooth((r-0.65)/0.65)*smooth((3.85-r)/0.70)
                self.cells.append((x, y, r, theta, radial,
                                   r/math.sqrt(1.0+(0.62*r)**2)))

    def render(self, t_ms, f):
        t = t_ms*0.001
        # Smooth continuous spin with gentle variation in speed.
        angle = 0.82*t+0.23*math.sin(t*0.70)
        for x, y, r, theta, radial, distance_scale in self.cells:
            # Relative angle to the closest arm. The distance profile
            # stays narrow at the rim and leaves distinct dark gaps.
            a = theta-angle
            side = math.cos(a)
            dist = distance_scale*math.sqrt(max(0.0, 1.0-side*side))
            width = 0.88 if r >= 1.6 else 0.66
            b = radial*smooth(1.0-dist/width)
            if b <= 0:
                continue
            # Keep the two arms distinguishable throughout the rotation.
            colour = mix(BLUE, CYAN, 0.30+0.60*radial) if side >= 0 else mix(BLUE, VIOLET, 0.48)
            shimmer = 0.78+0.22*wave(t*2.1-r*1.7)
            f.pixel(x, y, colour, int(Q*b*shimmer+0.5))
        # A restrained, separate centre instead of a saturated blob.
        f.pixel(3, 3, PLATINUM, int(Q*(0.32+0.12*wave(t*2.2))))

# ---------------- Shared year typeface ----------------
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

# ---------------- Scene 2: Continuous 2027 marquee ----------------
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

# ---------------- Scene 5: 2027 Zoom ----------------
# Every full year has a coordinated, different palette.
ZOOM_PALETTES = (
    (GOLD, AMBER, PLATINUM, WHITE),
    (BLUE, CYAN, (70,255,210), (200,235,255)),
    (PINK, VIOLET, (45,110,255), (150,255,30)),
    ((255,35,70), (30,255,110), (35,100,255), (190,65,255)),
)

class Zoom:
    CYCLE_MS = 10000
    DIGIT_MS = 2350
    YEAR_MS = 9400
    palette_offset = 0

    def __init__(self):
        self.offset = Zoom.palette_offset
        # Continue the palette rotation the next time this scene runs.
        Zoom.palette_offset = (self.offset+(SCENE_MS+self.CYCLE_MS-1)//self.CYCLE_MS) % len(ZOOM_PALETTES)
        self.points = []
        for ch in YEAR:
            glyph = FONT[ch]
            self.points.append(tuple((x-2, y-3)
                                     for y in range(7) for x in range(5)
                                     if glyph[y][x] == "1"))
        self.mask = [0]*(SIZE*SIZE)

    def palette(self, cycle):
        return ZOOM_PALETTES[(self.offset+cycle)%len(ZOOM_PALETTES)]

    def put(self, x, y, w):
        if w > 0 and 0 <= x < SIZE and 0 <= y < SIZE:
            i = y*SIZE+x
            if w > self.mask[i]:
                self.mask[i] = w

    def render(self, t_ms, f):
        cycle = t_ms//self.CYCLE_MS
        ms = t_ms%self.CYCLE_MS
        palette = self.palette(cycle)
        if ms >= self.YEAR_MS:
            # One momentary fade only after the final 7 has contracted.
            gap = ms-self.YEAR_MS
            if gap < 250:
                f.point(3, 3, palette[3], 1.0-smooth(gap/250.0))
            elif gap >= 350:
                f.point(3, 3, self.palette(cycle+1)[0], smooth((gap-350)/250.0))
            return

        digit = ms//self.DIGIT_MS
        age = ms%self.DIGIT_MS
        if age < 800:
            scale = smooth(age/800.0)
        elif age < 1550:
            scale = 1.0
        else:
            scale = 1.0-smooth((age-1550)/800.0)

        colour = palette[digit]
        if digit > 0 and age < 170:
            colour = mix(palette[digit-1], colour, smooth(age/170.0))

        # Max-composite overlapping samples so a tiny digit becomes ONE
        # bright dot, not a saturated clump. At full size the exact 5x7
        # font is restored. No intermediate blackout between digits.
        mask = self.mask
        for i in range(len(mask)):
            mask[i] = 0
        for dx, dy in self.points[digit]:
            x, y = 3.0+dx*scale, 3.0+dy*scale
            ix, iy = int(x), int(y)
            fx, fy = x-ix, y-iy
            self.put(ix, iy, (1.0-fx)*(1.0-fy))
            self.put(ix+1, iy, fx*(1.0-fy))
            self.put(ix, iy+1, (1.0-fx)*fy)
            self.put(ix+1, iy+1, fx*fy)
        for i, w in enumerate(mask):
            if w > 0:
                f.pixel(i%SIZE, i//SIZE, colour, int(Q*math.sqrt(w)+0.5))

# ---------------- Runtime ----------------
SCENES = (Fireworks, Marquee, Fountain, Vortex, Zoom)
SCENE_NAMES = ("Midnight Fireworks", "2027 Marquee", "Golden Fountain",
               "Galactic Vortex", "2027 Zoom")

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
    print("[New Year] 7x7 array; five scenes. LEDs:", NUM_LEDS)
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
