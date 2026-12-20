# Plasma Stick 2040 W – Conway's Christmas Lights

**Author:** (shared publicly, consider thanking [KarstenJohansson@gmail.com](mailto:KarstenJohansson@gmail.com) if you use this!)  
**License:** Public Domain / Unlicense  
**Hardware:** Pimoroni Plasma Stick 2040 W, 50 WS2812/NeoPixel LEDs and MicroPython

---

## 📖 Overview

This project transforms your Plasma Stick into a miniature animated Christmas window display using a single strand of 50 LEDs arranged into a 7 × 7 grid.

It combines traditional Christmas imagery with a little computer science. The show begins with a glider from Conway's Game of Life, followed by a Christmas tree, falling snow, a flickering candle and an animated wreath. The deliberately low-resolution display has a nostalgic Christmas-light charm, with independently twinkling lights, classic festive colours and subtle brightness effects.

Each of the five scenes runs for 30 seconds. The complete two-and-a-half-minute show repeats automatically for as long as the device is powered.

The code is **PUBLIC DOMAIN**. You are free to copy, modify and share it however you like. If you do use it, I would appreciate a thank you, not for the code itself, but for the thought and care that went into creating it and making it available to others.

---

## 🛠 Installation (Choose the UF2 file for your Plasma device model)

1. If MicroPython is not already installed, the firmware used for this family of projects is available from [Pimoroni's Plasma v1.0.0 release](https://github.com/pimoroni/plasma/releases/tag/v1.0.0). For the Plasma Stick 2040 W, the file is `plasma_stick_2040_w-v1.0.0-micropython-with-filesystem.uf2`.
2. Arrange your strand of 50 LEDs as shown below and connect it to the device, observing the LED strip's data direction and power connections.
3. Copy `main.py` to the Plasma file system using Thonny or your usual MicroPython file-transfer method.
4. Reset the device. The program auto-runs at power-on (no REPL needed).

The program deliberately uses the original Pimoroni `plasma` API. If you already have compatible, working firmware installed, there is no need to update it. Wi-Fi is not required.

---

## 🔌 LED Arrangement

The display uses 49 of the 50 LEDs. A single strand is folded back and forth into seven rows, rather than using a purpose-built LED matrix. The remaining LED (index 0, nearest the controller) is kept off.

The following diagram shows the zero-based physical LED indices in the intended viewing orientation:

```text
49  48  47  46  45  44  43
36  37  38  39  40  41  42
35  34  33  32  31  30  29
22  23  24  25  26  27  28
21  20  19  18  17  16  15
 8   9  10  11  12  13  14
 7   6   5   4   3   2   1
                         0 (unused)
                         |
                    Plasma Stick
```

- The data input begins at the bottom-right corner and the last LED is at the top-left.
- LED 46, in the centre of the top row, becomes the star on the Christmas tree.
- The `led_index(x, y)` helper translates grid coordinates into the reversed serpentine order of the physical strand. Coordinates start at `(0, 0)` in the upper-left.
- When installing the lights in a window, remember that the view from outside is mirrored relative to the view from inside. Use the diagram for the audience-facing side of the display.

---

## 🎛 Controls

- **Automatic operation**
  - Each scene runs for 30 seconds before advancing to the next.
  - After the fifth scene, the show returns to the first.
- **BOOT/SEL button** (when supported by the installed firmware)
  - Short press → next scene.
  - Long press (700 ms or longer) → restart from Scene 1.
- **REPL**
  - `Ctrl-C` → stop the program and turn off all LEDs.
  - `run()` → start the show again from Scene 1, if the program's functions are still loaded.

An optional external momentary button can be configured with `BUTTON_GPIO` if the firmware does not expose the BOOT/SEL button. No button is necessary for automatic operation.

---

## 🎄 Scenes

1. **Christmas Glider** – A genuine Conway's Game of Life glider travels diagonally across the grid in festive red and green. The glider then comes to rest and a decorative red ribbon with a golden centre gradually appears.
2. **Enchanted Tree** – A glowing star appears at the top, followed by growing green branches, randomly appearing ornaments and travelling golden reflections. The ornaments fade independently, so the tree looks a little different every time.
3. **Christmas Snowfall** – Independently timed snowflakes fall, drift sideways and accumulate in little piles at the bottom of the display. An occasional gust of wind sweeps the snow away, allowing the snowfall to begin again.
4. **Christmas Candle** – A traditional red candle surrounded by green foliage, with a warm amber and white flame. Random variations in brightness and occasional simulated breezes make the flame flicker and sway.
5. **Christmas Wreath** – A green wreath grows in both directions around the grid. Red and gold decorations travel around the ring, opposing waves of brightness circulate through it and a festive red bow completes the scene.

### 🧬 A Little Christmas Computer Science

The opening glider is not a pre-drawn animation. Its generations are calculated using Conway's original Game of Life rules (B3/S23):

- A dead cell becomes alive when it has exactly three live neighbours.
- A live cell survives when it has two or three live neighbours.
- All other cells become or remain dead.

The glider advances through 17 calculated states (generations 0 through 16), one generation every 800 ms. Its colours and brightness are decorative; they do not affect the simulation.

Once the glider has completed its journey, it is held in place while the ribbon appears. The ribbon itself is decorative, not another Game of Life generation.

---

## 💡 Tips & Configuration

The principal settings are near the beginning of `main.py`:

```python
NUM_LEDS = 50
FPS = 60
COLOR_ORDER = plasma.COLOR_ORDER_RGB
BASE_BRIGHT = 0.28
SCENE_MS = 30000
```

- **Brightness:** `BASE_BRIGHT` sets the overall brightness ceiling. The supplied value of `0.28` means 28% of the maximum RGB channel value. Individual scenes can vary the brightness below that ceiling.
- **Power:** Keep brightness modest when powering the strand from USB. For a longer strand or higher brightness, use a suitably rated 5 V power supply with a common ground and follow the device's power specifications.
- **Colour order:** If red and green are swapped on your particular LED strand, adjust `COLOR_ORDER` to match its hardware.
- **Timing:** `FPS` sets the target frame rate; individual animation events run on their own clocks. Changing `SCENE_MS` alters the scene duration, although some animations contain their own timing constants and may also need adjusting.
- **Grid size:** The artwork is designed specifically for 7 × 7. Changing the number of LEDs alone will not resize the scenes.

---

## ➕ Custom Scenes

Unlike the earlier ambient-light projects, this program uses scene classes. This allows each scene to maintain its own state, including ornament lifetimes, snow accumulation and random flame variations.

To create an additional scene, define a class with a `render(t, frame)` method:

```python
class ChristmasStar:
    def render(self, t, frame):
        # t: elapsed time in milliseconds for the current scene
        # frame: the LED buffer, cleared automatically before rendering
        for x, y in ((3, 1), (3, 2), (2, 3), (3, 3),
                     (4, 3), (3, 4), (3, 5)):
            put(frame, x, y, GOLD, shimmer(t, x, y))
```

Add your new class to the `SCENES` tuple and its corresponding name to `SCENE_NAMES`, keeping both in the same order:

```python
SCENES = (Glider, Tree, Snow, Candle, Wreath, ChristmasStar)
SCENE_NAMES = ("Christmas Glider", "Enchanted Tree",
               "Christmas Snowfall", "Christmas Candle",
               "Christmas Wreath", "Christmas Star")
```

The new scene will automatically become part of the repeating show. The shared `put()` helper handles the physical LED mapping and applies the master brightness ceiling.

---

## ⚖️ License

This project is released into the **Public Domain** under the Unlicense. Do whatever you like with it.

If you find it useful, please consider adding a note of thanks to the author for the effort of building and sharing this project with the public.

---

🎄 Merry Christmas from ksaj!
