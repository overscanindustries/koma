[日本語](ja/user-guide.md)

# User guide

See [docs/install.md](install.md) to install Koma.

## The menu

Press **MENU** in a photo mode. Koma uses three tabs: **SHOOTING**, **CUSTOM**, and **SETUP** (in movie mode, `MOVIE` replaces `SHOOTING`).

| Tab | Koma controls |
|---|---|
| **SHOOTING** | `IMAGE CONTROL`, `AUTO-ISO MAX`, `MIN. SHUTTER`, `SNAP FOCUS DIST.`, `FULL PRESS SNAP`, `LONG EXP. LIMIT` |
| **CUSTOM** | `ADJ. LOOK LIST` |
| **SETUP** | `HIGHLIGHT ALERT`, `FOCUS PEAKING`, `KOMA FEATURES`, `BACK UP TO SD`, `KOMA VERSION` |

Updating from Koma 1.0 keeps your looks and settings (`STANDARD` is now Ricoh's stock `NORMAL` with no editable values).

## Looks

### Choose a look

Open **SHOOTING → IMAGE CONTROL**, browse with **UP** / **DOWN**, and press **MENU/OK** to apply.

- **Stock:** `STANDARD`
- **Color:** `POSITIVE`, `NEGATIVE`, `WARM NEG`, `SLIDE 50`, `RETRO`, `BLEACH`
- **Monochrome:** `MONO`, `SOFT MONO`, `MATTE`, `FINE 100`, `FILM 400`, `DENSE`, `HARD MONO`, `HICON B&W`, `NOIR`, `SHINJUKU`
- **Single-color:** `SELECT` (keeps one hue band in color, turns the rest monochrome)
- **Custom slots:** `CUSTOM 1`, `CUSTOM 2`, `CUSTOM 3`

### Edit a look

Highlight any look (except `STANDARD`) and press **RIGHT**. Pick a row with **UP** / **DOWN**, adjust with **LEFT** / **RIGHT**, and press **MENU/OK** to save and apply (half-press shutter to cancel).

The top three rows adapt to the look type:

| Look type | Row 1 | Row 2 | Row 3 |
|---|---|---|---|
| **Monochrome** | `FILTER EFF.` (`OFF`, `YELLOW`, `ORANGE`, `RED`, `GREEN`) | `TONING` (`OFF`, `SEPIA`, `SELENIUM`, `BLUE`, `GREEN`) | `TONE LEVEL` (`1`–`5`) |
| **Color** | `SATURATION` (`-3` to `+3`) | `WARMTH` (`COOL 3` to `WARM 3`) | `TINT` (`MAG 3` to `GREEN 3`) |
| **`SELECT`** | `COLOR` (`RED`, `ORANGE`, `YELLOW`, `GREEN`, `BLUE`, `MAGENTA`) | `RANGE` (`NARROW`, `WIDE`) | `SATURATION` (`-3` to `+3`) |

`TONE LEVEL` displays `--` while `TONING` is `OFF`. An asterisk (`*`) marks a modified look or row; highlight a row to see its default at the bottom of the screen.

Open **DETAILS** (**RIGHT** or **MENU/OK**) for:

| Row | Values | Effect |
|---|---|---|
| `CONTRAST` | `-4` to `+4` | Steepens or softens the curve |
| `KEY` | `-4` to `+4` | Shifts overall brightness |
| `HIGHLIGHT`, `SHADOW` | `-4` to `+4` | Moves shoulder and toe |
| `SHARPNESS` | `-2` to `+2` | Edge sharpness |
| `GRAIN`, `VIGNETTE` | `OFF`, `1`, `2`, `3` | Film grain and corner falloff |
| `SAVE TO CUSTOM` | `CUSTOM 1`–`3` | Copies edits to a custom slot without changing the original |
| `CURVE` | `R3`, `STANDARD`, `HARD`, `HI-CONT`, `SOFT MONO`, `FILM 400`, `FINE 100`, `BLEACH` | Custom slots (and looks whose curve was changed in 1.0) |

Select **RESET TO DEFAULT** (**RIGHT** → `YES` → **MENU/OK**) to restore a look.

<img src="assets/screens/look-editor.png" alt="The app's look editor for SHINJUKU beside a preview on the last photo" width="640">

### Custom slots, `ADJ.` dial, and `MY SETTINGS`

- **Custom slots (`CUSTOM 1`–`3`):** Press **RIGHT** to `COPY FROM` any look, `ADJUST` the slot, or `RESET TO DEFAULT` (returns to `MONO`).
- **`ADJ.` dial:** Assign image control to the `ADJ.` dial in **CUSTOM**, then choose which looks it cycles through in **CUSTOM → ADJ. LOOK LIST** (**RIGHT** adds, **LEFT** removes, **MENU/OK** saves).
- **`MY SETTINGS`:** Saves and recalls the active look alongside your other settings.

### Look reference

**Monochrome:** `MONO` (deeper mids, smooth highlight roll-off) · `SOFT MONO` (GR III Soft Monotone, low contrast, lifted) · `HARD MONO` (GR III Hard Monotone, high contrast, faint blue toning) · `HICON B&W` (GR Hi-Contrast B&W) · `SHINJUKU` (crushed blacks, bright whites, red filter, sharpness +2) · `FILM 400` (400-speed curve, yellow filter) · `FINE 100` (100-speed curve) · `DENSE` (long tonal scale, firmer than Soft Mono) · `NOIR` (low key, red filter, deep blacks) · `MATTE` (flat, lifted shadows).

**Color:** `POSITIVE` (bright key, deep shadows, rich warms) · `NEGATIVE` (soft, lifted shadows, muted) · `BLEACH` (crushed mids, low saturation, teal lean) · `RETRO` (warm, faded, sepia lean) · `WARM NEG` (soft portrait negative, faint magenta) · `SLIDE 50` (deep contrast, saturated, slightly warm).

**`SELECT`:** Keeps one chosen hue band in color and turns the rest monochrome.

<img src="img/select-real.jpg" alt="Stock frame beside the same scene shot with SELECT, COLOR=RED" width="640">

*Left: stock. Right: `SELECT` with `COLOR = RED`.*

> **LCD preview:** Live view shows saturation, tint, filter, and toning, but omits the tone curve, warmth, grain, vignette, and `SELECT`'s kept color. The saved photo gets everything.

## Focus and exposure

| Row | Values | Effect |
|---|---|---|
| `SNAP FOCUS DIST.` | `1M`, `1.5M`, `2M`, `2.5M`, `5M`, `∞` | Distance used by Snap focus and Full-Press Snap |
| `FULL PRESS SNAP` | `OFF`, `ON` | In AF, a quick full press shoots at your snap distance without hunting; a half-press still autofocuses |
| `AUTO-ISO MAX` | `DEFAULT`, `200`, `400`, `800`, `1600` | Auto-ISO ceiling (flash off) |
| `MIN. SHUTTER` | `DEFAULT`, `1/250`–`1/2` | Auto ISO rises before shutter drops below this speed (flash off) |
| `LONG EXP. LIMIT` | `180S`, `240S` | Maximum long-exposure duration |
| `HIGHLIGHT ALERT` | `OFF`, `ON` | Clipped highlights blink in live view, histogram, and playback |
| `FOCUS PEAKING` | `OFF`, `RED`, `YELLOW` | Marks in-focus edges in live view |

## System, clock, and card files

- **`KOMA FEATURES`:** `FULL` or `ESSENTIAL` (takes effect on next start; `ESSENTIAL` keeps menus, large cards, settings I/O, logs, tethering, and live view).
- **`BACK UP TO SD`:** Writes and verifies `PARAM.SAV` on the card.
- **`KOMA VERSION`:** Shows `2.40K1.1` and the build ID.
- **Clock keeper:** Saves the clock to `KOMATIME.TXT` at power-off (except with USB connected or a low battery) and restores it plus 60 minutes if the camera loses its clock. To set a lost clock from a computer, write `YYYY-MM-DD HH:MM:SS` to `KOMATIME.TXT`.

| File | Purpose |
|---|---|
| `KOMALOG.TXT` | Start log and build ID |
| `KOMATIME.TXT` | Saved date and time |
| `KOMABATT.TXT` | Battery readings written at power-off |
| `PARAM.CUR` | Settings snapshot written at every boot |
| `PARAM.SAV` | Manual backup from `BACK UP TO SD` |
| `PARAM.DAT` | Settings to import at next boot (renamed to `PARAM.OK` or error logged to `PARAM.BAD`) |

## The Koma app

Set **SETUP → USB CONNECTION = ORIGINAL**, turn the camera **on first**, connect USB, and run `koma`.

| Page | Use |
|---|---|
| **Overview** | Camera status, active look, last photo, and setup |
| **Shoot** | Live view, tethered shooting, interval shooting, and exposure controls |
| **Photos** | Browse and import photos from the card |
| **Looks** | Preview and edit looks on your last photo |
| **Webcam** | Stream the camera as a webcam via OBS Virtual Camera |
| **Settings** | Edit camera menus, back up/restore/copy settings, update Koma, or restore stock firmware |

The app works with both Koma 1.0 and 1.1 on the camera.
