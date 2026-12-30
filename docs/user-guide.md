[日本語](ja/user-guide.md)

# User guide

See [installation](install.md) to set up Koma.

## The menu

Press MENU in a photo mode. The tabs are SHOOTING, CUSTOM and SETUP.

| Tab | Koma's rows |
|---|---|
| SHOOTING | IMAGE CONTROL, AUTO-ISO MAX, MIN. SHUTTER, SNAP FOCUS DIST., FULL PRESS SNAP, LONG EXP. LIMIT |
| CUSTOM | ADJ. LOOK LIST |
| SETUP | HIGHLIGHT ALERT, FOCUS PEAKING, KOMA FEATURES, BACK UP TO SD, KOMA VERSION |

The other rows are Ricoh's. In movie mode, MOVIE replaces SHOOTING.

Updating from Koma 1.0 keeps your looks and settings, except that STANDARD is now Ricoh's NORMAL and has no values to edit.

## Looks

### Choose a look

Open SHOOTING > IMAGE CONTROL. Browse with UP and DOWN and press MENU/OK to apply. The list holds:

STANDARD, POSITIVE, NEGATIVE, WARM NEG, SLIDE 50, RETRO, BLEACH, MONO, SOFT MONO, MATTE, FINE 100, FILM 400, DENSE, HARD MONO, HICON B&W, NOIR, SHINJUKU, SELECT, CUSTOM 1, CUSTOM 2, CUSTOM 3.

### Edit a look

Press RIGHT on a look. Use UP and DOWN to pick a row, LEFT and RIGHT to change it. MENU/OK saves the edits and applies the look. A half press of the shutter cancels.

The first three rows depend on the look:

| Look | Row 1 | Row 2 | Row 3 |
|---|---|---|---|
| Black and white | FILTER EFF.: OFF, YELLOW, ORANGE, RED, GREEN | TONING: OFF, SEPIA, SELENIUM, BLUE, GREEN | TONE LEVEL: 1 to 5 |
| Color | SATURATION: -3 to +3 | WARMTH: COOL 3 to WARM 3 | TINT: MAG 3 to GREEN 3 |
| SELECT | COLOR: RED, ORANGE, YELLOW, GREEN, BLUE, MAGENTA | RANGE: NARROW, WIDE | SATURATION: -3 to +3 |

TONE LEVEL shows `--` while TONING is OFF.

An asterisk marks a look or a row that differs from its default. Highlight the row to see the default at the bottom of the screen.

**DETAILS** (RIGHT or MENU/OK) holds the rest. BACK returns with your edits.

| Row | Values | Effect |
|---|---|---|
| CONTRAST | -4 to +4 | Steepens the curve |
| KEY | -4 to +4 | Moves the whole range lighter or darker |
| HIGHLIGHT, SHADOW | -4 to +4 | Moves the shoulder and the toe |
| SHARPNESS | -2 to +2 | |
| GRAIN, VIGNETTE | OFF, 1, 2, 3 | |
| SAVE TO CUSTOM | CUSTOM 1 to 3 | Copies the edits to that slot and applies it; the original look is unchanged |
| CURVE | R3, STANDARD, HARD, HI-CONT, SOFT MONO, FILM 400, FINE 100, BLEACH | Custom slots, and looks whose curve you changed in Koma 1.0 |

**RESET TO DEFAULT** restores this look. Press RIGHT for YES, then MENU/OK.

The app's look editor has the same rows and previews them on your last photo.

<img src="assets/screens/look-editor.png" alt="The app's look editor for SHINJUKU beside a preview on the last photo" width="640">

### Custom slots

Press RIGHT on CUSTOM 1, 2 or 3.

- COPY FROM: pick a look with LEFT and RIGHT and press MENU/OK. Choose YES to replace the slot with that look and its edits.
- ADJUST: edit the slot as it is.
- RESET TO DEFAULT returns the slot to MONO.

### Looks on the ADJ. dial

Assign the image setting to the ADJ. dial in CUSTOM. The dial then steps through the looks in CUSTOM > ADJ. LOOK LIST. Press RIGHT to add a look, LEFT to remove it and MENU/OK to save. The default list is STANDARD, MONO, HARD MONO, HICON B&W, SHINJUKU, POSITIVE and CUSTOM 1.

### MY SETTINGS

MY SETTINGS stores the look with your other settings and recalls it. Later edits to a look apply there too.

### Black-and-white looks

| Look | Description |
|---|---|
| MONO | Deeper mids, earlier highlight roll-off, no filter |
| SOFT MONO | GR III Soft Monotone: low contrast, lifted |
| HARD MONO | GR III Hard Monotone: very high contrast, faint blue toning |
| HICON B&W | GR Hi-Contrast B&W: near-black shadows, bright whites |
| SHINJUKU | Hard contrast, crushed blacks, bright clipped whites, red filter, sharpness +2 |
| FILM 400 | 400-speed film curve, yellow filter |
| FINE 100 | Fine-grain 100-speed film curve |
| DENSE | Long, dense scale, darker and firmer than SOFT MONO |
| NOIR | Low key, red filter, deep blacks |
| MATTE | Flat, lifted shadows, soft whites |

### Color looks

| Look | Description |
|---|---|
| POSITIVE | Key up, deep shadows, warm hues kept, cool hues muted |
| NEGATIVE | Soft, faded, lifted shadows, muted |
| BLEACH | Bright crushed mids, low saturation, teal lean, own curve |
| RETRO | Warm, faded, low contrast, sepia lean |
| WARM NEG | Warm portrait negative: soft contrast, faint magenta |
| SLIDE 50 | Slide film: deep contrast, very saturated, slightly warm |

### SELECT

SELECT turns the frame mono except one color. COLOR picks it, RANGE sets how much of the neighboring hues stay, and SATURATION sets its strength.

<img src="img/select-real.jpg" alt="Stock frame beside the same scene shot with SELECT, COLOR=RED" width="640">

Left: stock. Right: SELECT with COLOR set to RED.

### Preview on the LCD

The LCD shows a look's saturation, tint, filter and toning, but not its curve, warmth, grain, vignette or SELECT's kept color. The photo gets everything.

## Focus and exposure

| Row | Values | Effect |
|---|---|---|
| SNAP FOCUS DIST. | 1M, 1.5M, 2M, 2.5M (Ricoh's), 5M, ∞ | The distance used by snap focus and FULL PRESS SNAP |
| FULL PRESS SNAP | OFF, ON | With AF, a quick full press shoots at the snap distance without focusing. A half press still autofocuses |
| AUTO-ISO MAX | DEFAULT, 200, 400, 800, 1600 | Highest Auto ISO, with flash off |
| MIN. SHUTTER | DEFAULT, 1/250 to 1/2 | Auto ISO rises before the shutter gets slower than this, with flash off. At AUTO-ISO MAX the shutter can still slow further |
| LONG EXP. LIMIT | 180S (Ricoh's), 240S | Longest exposure |
| HIGHLIGHT ALERT | OFF, ON | Clipped areas blink in live view, the histogram display and playback |
| FOCUS PEAKING | OFF, RED, YELLOW | Marks edges in live view |

## Koma features and backup

- KOMA FEATURES: FULL or ESSENTIAL, from the next start. ESSENTIAL keeps the menus, card support, settings import, log files, tethering and live view. Other rows read FULL ONLY.
- BACK UP TO SD writes your settings to `PARAM.SAV` on the card and checks the file. It replaces the previous one.
- KOMA VERSION shows `2.40K1.1` and the build number.

## Clock

Koma saves the time in `KOMATIME.TXT` on the card at power-off, except while USB is connected or the battery is too low. If the camera has lost its clock at power-on, Koma restores the saved time plus 60 minutes. Check DATE SETTINGS if exact times matter.

To set a lost clock from a computer, write one line, `YYYY-MM-DD HH:MM:SS`, to `KOMATIME.TXT`. That time is used as written.

## Files on the card

| File | Content |
|---|---|
| `KOMALOG.TXT` | Start log and build number |
| `KOMATIME.TXT` | Saved time |
| `KOMABATT.TXT` | Battery readings, written at power-off |
| `PARAM.CUR` | Your settings, written at each start |
| `PARAM.SAV` | BACK UP TO SD |
| `PARAM.DAT` | Settings to load at the next start. The camera renames it `PARAM.OK`, or writes the reason to `PARAM.BAD` |

## The app

Set SETUP > USB CONNECTION to ORIGINAL, turn the camera on, connect USB and run `koma`.

| Page | Use |
|---|---|
| Overview | Start setup or check the camera |
| Shoot | Live view, tethered shooting, interval shooting and camera controls |
| Photos | Import or download images |
| Looks | Choose and edit looks |
| Webcam | Webcam setup and live stream |
| Settings | Camera menu, backup and restore, copy settings to another camera, update Koma, restore Ricoh's firmware |

The app works with Koma 1.0 and 1.1 on the camera.
