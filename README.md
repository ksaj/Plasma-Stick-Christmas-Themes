# Plasma Stick 2040 W – Multi-Scene Christmas Lights

**Author:** (shared publicly, consider thanking [KarstenJohansson@gmail.com](mailto:KarstenJohansson@gmail.com) if you use this!)  
**License:** Public Domain / Unlicense  
**Hardware:** Pimoroni Plasma Stick 2040 W, 50 WS2812/NeoPixel LEDs and MicroPython

---

## 📖 Overview

This project transforms your Plasma Stick into a miniature animated Christmas window display using a single strand of 50 LEDs arranged into a 7 × 7 grid.

It's designed to bring a little old-fashioned Christmas charm to a modern LED display. Five animated scenes range from a mathematical glider with a festive ribbon to an ornament-covered Christmas tree, drifting snowfall, a flickering candle and a glowing wreath.

The deliberately low-resolution display captures the nostalgic feel of traditional Christmas lights, with classic festive colours, independently twinkling pixels and a mixture of discrete movement and smooth brightness effects. Several scenes incorporate random behaviour, so successive runs are not always identical.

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

1. **Christmas Glider** – A festive red-and-green glider moves diagonally across the display using the actual rules of Conway's Game of Life (B3/S23). Seventeen generations are calculated, with a new generation displayed every 800 ms. At the end of its journey, the glider is held in place while a sparkling red ribbon with a golden centre gradually appears. The ribbon is decorative, rather than part of the Life simulation.
2. **Enchanted Tree** – A glowing star appears first, followed by successive rows of green branches and a small trunk. Red, gold, icy blue and warm white ornaments appear and fade at random locations, each with its own lifetime. Golden reflections sweep across the branches, and the star brightens during the finale.
3. **Christmas Snowfall** – White and icy-blue snowflakes fall at different speeds, occasionally drifting sideways in the wind. Snow gathers into little piles at the bottom of the grid. When enough snow has accumulated, or after a period of time, a gust of wind clears the display from left to right and the snowfall begins again.
4. **Christmas Candle** – A classic red Christmas candle sits on a bed of green foliage, topped with a warm golden and white flame. The flame sways from side to side and flickers with smoothly changing random brightness. Occasional simulated breezes cause it to lean and dim before recovering.
5. **Christmas Wreath** – Green foliage grows in both directions around the display to form a wreath. Red and gold decorations travel around the ring, changing direction, while opposing waves of brightness circle the foliage. A stationary red ribbon with a golden centre completes the arrangement.

All five scenes have their own animation logic. The glider uses a cellular automaton; the tree independently animates its ornaments; the snow models falling and accumulating flakes; the candle simulates a moving flame; and the wreath uses circular colour and brightness waves. No image files or pre-recorded animations are needed.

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
