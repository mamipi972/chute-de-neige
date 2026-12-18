# Snowfall (Chute de neige) — animated snow with real depth, for GIMP 3

*Version française : [LISEZMOI.md](LISEZMOI.md)*

Make snow fall over any image, in a seamless loop, with a real sense of
depth: large, fast, blurred flakes in front, small, pale, slow flakes at the
back. The plug-in creates a **new animated image**, ready to export as a GIF
or WebP. The original image is never modified. No AI, nothing to install:
copy one folder and you are done.

![Snow with depth on a greeting card](captures/exemple-profondeur.gif)

*Default settings on a greeting card: large foreground flakes fall in 4 s,
small pale background flakes in 7 s.*

**What sets it apart**

- **Real depth**: flake size, speed, paleness and blur follow their distance,
  as in real life (parallax).
- **A seamless loop**: the last frame flows into the first without a jump.
- **An animated preview**: snow falls in the window while you adjust it; what
  you see is what will be created.
- **On a photo or on an existing animated GIF**, over the whole image or only
  inside a selection (the sky, for example).
- **Editable afterwards**: run the plug-in again on the animation to change
  its settings.
- **In English or French**, following GIMP's language.

![The plug-in window in GIMP 3.2](captures/gimp-window-en.png)

![Gentle snow](captures/exemple-douce.gif) ![Big crystals](captures/exemple-cristaux.gif)

![Blizzard](captures/exemple-tempete.gif) ![Blurry night snow](captures/exemple-nuit.gif)

*Presets "Gentle snow", "Big Christmas crystals", "Blizzard" and "Blurry
night snow", produced by the plug-in on a scene drawn for the example.*

Labels below are given in English, with the French name in brackets.

## Download

- **Easiest**: in [Releases](https://github.com/mamipi972/chute-de-neige/releases),
  download `chute-de-neige-1.1.zip` and unzip it. It contains the
  `chute-de-neige` folder, already correctly named.
- **With the green "Code ▸ Download ZIP" button**: the folder is called
  `chute-de-neige-main`. Rename it **`chute-de-neige`**, or GIMP will not
  see the plug-in.
- **With Git**, from your personal plug-ins folder (see
  [Installation](#installation)):

  ```bash
  git clone https://github.com/mamipi972/chute-de-neige.git
  ```

## Installation

1. Copy the **`chute-de-neige`** folder (containing `chute-de-neige.py` and
   `chute_de_neige_core.py`) into your **personal plug-ins folder**. For
   GIMP 3.2:
   - **Windows**: `%APPDATA%\GIMP\3.2\plug-ins\`, that is
     `C:\Users\<your name>\AppData\Roaming\GIMP\3.2\plug-ins\` — nothing else
     to do. The `AppData` folder is hidden: type `%APPDATA%\GIMP` in File
     Explorer's address bar to go straight there;
   - **macOS**: `~/Library/Application Support/GIMP/3.2/plug-ins/`, then in a
     terminal:

     ```bash
     chmod +x ~/Library/Application\ Support/GIMP/3.2/plug-ins/chute-de-neige/chute-de-neige.py
     ```

   - **Linux**: `~/.config/GIMP/3.2/plug-ins/`, then:

     ```bash
     chmod +x ~/.config/GIMP/3.2/plug-ins/chute-de-neige/chute-de-neige.py
     ```

     With the Flatpak: `~/.var/app/org.gimp.GIMP/config/GIMP/3.2/plug-ins/`.
2. The number follows your GIMP version: `3.2` for GIMP 3.2, `3.0` for
   GIMP 3.0. To check, open **Edit ▸ Preferences ▸ Folders ▸ Plug-ins**
   (*Édition ▸ Préférences ▸ Dossiers ▸ Greffons*). GIMP lists two folders
   there:
   - the **first** one is your personal folder (on Windows, inside
     `AppData\Roaming`): **this is the one to use**;
   - the second one belongs to GIMP's installation (`…\Programs\GIMP 3\…` or
     `C:\Program Files\GIMP 3\…`). Avoid it: updating or reinstalling GIMP
     may replace it, and under `C:\Program Files` you need administrator
     rights to write there.
3. The folder must keep the name **`chute-de-neige`**, the same as the
   script, and hold both files directly:
   `…\plug-ins\chute-de-neige\chute-de-neige.py`. With another name
   (`chute-de-neige-main`) or an extra folder level left by unzipping
   (`chute-de-neige\chute-de-neige\`), GIMP will not show the plug-in.
4. Restart GIMP. The plug-in is in **Filters ▸ Animation ▸ Snowfall…** (*Chute de neige…* in French)

### If the menu entry does not appear

1. Check the location first (steps 1 to 3 above): it is the most common
   cause.
2. Close GIMP, then start it from a terminal to read its messages:
   - **Windows**: open **PowerShell** (not the **Run** dialog), paste this
     command, then press Enter:

     ```powershell
     & "$(Get-ItemProperty Registry::'HKEY_*\Software\Microsoft\Windows\CurrentVersion\Uninstall\GIMP-3*' | Select-Object -ExpandProperty InstallLocation)bin\gimp" --verbose --console-messages
     ```

     With GIMP installed from the Microsoft Store:
     `gimp-3 --verbose --console-messages`.
   - **macOS**:

     ```bash
     /Applications/GIMP.app/Contents/MacOS/gimp --verbose --console-messages
     ```

   - **Linux**: `gimp --verbose --console-messages`; with the Flatpak:
     `flatpak run org.gimp.GIMP --verbose --console-messages`.

   If no line mentions `chute-de-neige`, GIMP does not see the folder: go
   back to step 1. If a line mentions it, the Python error should follow,
   with its line number. On Windows it may be missing: GIMP runs Python
   plug-ins there without a console.

## Usage

1. Open a photo, a drawing or an animated GIF.
2. *Optional*: select the area where snow should fall (the sky, a window…).
   Without a selection, snow falls on the whole image.
3. **Filters ▸ Animation ▸ Snowfall…**
4. Pick a **Preset** (*Modèle*), then adjust. The preview **plays the
   animation** continuously: what you see is what will be created.
   **Pause** stops it.
5. Click **Create animation** (*Créer l'animation*). A window shows each
   frame as it is built, with the remaining time and a **Cancel** (*Annuler*)
   button.
6. The new image opens, and playback starts if **Play the animation at the end**
   is checked.
7. **File ▸ Export As…**, name ending in `.gif` (or `.webp`), then check
   **As animation** and **Loop forever**. Frame durations and the "replace"
   mode are already written in each layer name: keep the option that uses them.

### "Flakes" tab (*Flocons*)

| Setting | Meaning |
|---|---|
| **Shape** (*Forme*) | Soft round flakes, six-branched crystals, or a mix. Crystals rotate slowly as they fall. |
| **Size (%)** (*Taille*) | Diameter of the foreground flakes, as % of the image's shorter side (0.1 to 5). Middle and background flakes are smaller, depending on **Depth**. The look is the same at any resolution. |
| **Amount** (*Quantité*) | Flakes per 100,000 image pixels. |
| **Edge softness (%)** (*Douceur du bord*) | 0: crisp flakes. 100: very blurry. The foreground is softened further depending on **Depth**, as if too close to be in focus. |
| **Colour** (*Couleur*) | White by default. |
| **Opacity (%)** (*Opacité*) | Opacity of the foreground flakes. Background ones are paler. |

### "Motion" tab (*Mouvement*)

Snow falls on **three planes**: large, fast, slightly blurred flakes in the
**foreground**, medium ones in the **middle**, small, pale, slow ones in the
**background**. Half the flakes are in the background, 30 % in the middle and
20 % in front.

**Where the sense of depth comes from.** A flake twice as far away looks half
the size, and it also falls half as fast on screen. The eye reads this match
between size and speed as depth (parallax). If large and small flakes fall at
almost the same speed, the picture looks flat even with different sizes. So by
default the plug-in works out each plane's speed from its size.

| Setting | Meaning |
|---|---|
| **Fall time (s)** (*Temps de chute*) | Time a **foreground** flake takes to cross the image from top to bottom (0.5 to 15 s; 4 s by default). The longer it is, the slower the snow. Background planes fall slower still. |
| **Depth (%)** (*Profondeur*) | Strength of the depth effect. It sets the size, speed, paleness and blur of the planes together: at 57 %, background flakes are 43 % smaller and fall 43 % slower than foreground ones. At 0, all flakes are alike. |
| **Set each plane separately** (*Régler chaque plan séparément*) | Unchecked (default): the three planes' fall times are computed and shown greyed out. Checked: you set each plane's fall time yourself, starting from the values shown. If the foreground falls slower than the background, the status line warns that the effect is reversed. |
| **Foreground (s)**, **Middle (s)**, **Background (s)** | Fall time of each plane. Defaults 4.0, 5.1, 7.0 s. |
| **Wind** (*Vent*) | Negative: to the left; positive: to the right. At 100, snow falls at 45°. |
| **Swirl (%)** (*Tourbillon*) | Side-to-side sway of the flakes. |
| **Layout** (*Répartition*) and **🎲 New draw** (*Nouveau tirage*) | Places the flakes differently without changing anything else. The same number always gives the same snow. |

### "Animation" tab

| Setting | Meaning |
|---|---|
| **Frame duration (ms)** (*Durée d'une image*) | 80 ms is about 12 frames per second. Shorter: smoother fall, but more frames. |
| **Background** (*Fond*) | *Still image*: snow falls on the image as displayed (visible layers merged). *Existing animation*: each layer is one frame and snow is added to each. Greyed out when the image has a single layer. |
| **Snow only inside the selection** (*Neige seulement dans la sélection*) | Greyed out when there is no selection. |
| **Play the animation at the end** (*Lire l'animation à la fin*) | Opens **Filters ▸ Animation ▸ Playback** on the new image. |

**The number of frames is computed.** For the loop to repeat without a jump,
it must last at least the fall time of the slowest plane. With the default
settings: 7 s, i.e. 88 frames of 80 ms. Slower snow therefore means a longer
animation and a heavier file. The maximum is 240 frames; beyond that, the
status line says so and snow falls a little faster than requested.

The line under the preview gives the number of flakes, each plane's fall
time, the loop duration and the number of frames. It also warns when the fall
may look jerky and when the amount has been capped.

### Presets

Gentle snow · A few flakes · Blizzard · Big Christmas crystals · Blurry night
snow · Christmas shop window (mix). A preset never changes the colour, the flake layout or the
background. **Reset** (*Réinitialiser*) restores the original settings.

### Adding snow to an animated GIF

Open the GIF: GIMP turns each frame into a layer. The plug-in recognises it
(`.gif`/`.webp` extension, or layer names containing `(…ms)`), selects
**Existing animation** and reuses the frame duration. The number of frames
is raised to the next multiple of the animation's frame count (for example
88 → 90 for a 5-frame animation) so that both loops end together.

## Language

The window, the messages and the names of the created layers are **in French
if GIMP is in French, and in English otherwise** (including any other
language). The plug-in reads the language GIMP passes to its plug-ins, set in
**Edit ▸ Preferences ▸ Interface** or in the Welcome dialog, **Personalise**
tab; restart GIMP afterwards. The menu entry and the window follow. When
editing an animation, the
plug-in recognises its layers in either language.

![The menu in English](captures/gimp-menu-en.png)

## What the plug-in creates

- A **new image**, the size of the original, in RGB.
- One layer per frame, named `Chute de neige : image 01 (80ms) (replace)`.
  Frame 1 is at the bottom of the stack, as GIMP's playback and GIF export
  expect.
- The last frame flows into the first without a jump: each flake makes a
  whole number of laps per loop, and its sway completes a whole number of
  cycles. For a plane to fall in exactly the requested time, its path spends a
  little longer outside the frame, and the plane gets proportionally more
  flakes: the visible amount does not change.
- The original image is untouched: no layer, selection or history change.

## Editing an animation you already made

Run **Filters ▸ Animation ▸ Snowfall…** again on the animated image.
The plug-in finds its settings (stored in the image, and in the XCF file if
you save it) and the original image. After you confirm, the snow frames are
**replaced in place**:

- layers you added yourself (a "Merry Christmas" text, for example) stay
  where they are;
- the change is undone in a single step (**Edit ▸ Undo**).

The original image must still be open, or saved in a file that has not moved.
Otherwise the plug-in says so: open the original image and run the plug-in
on it; the animation's settings are picked up there.

## Resetting

The **Reset** button restores the original settings. To also clear
the remembered settings, delete `chute-de-neige-last.json` from GIMP's
profile folder, the one that holds `plug-ins` (`%APPDATA%\GIMP\3.2\`,
`~/Library/Application Support/GIMP/3.2/` or `~/.config/GIMP/3.2/`; `3.0`
with GIMP 3.0).

## Scripting

From **Filters ▸ Development ▸ Python-Fu ▸ Console**:

```python
image = Gimp.get_images()[0]
proc = Gimp.get_pdb().lookup_procedure("plug-in-chute-de-neige")
cfg = proc.create_config()
cfg.set_property("run-mode", Gimp.RunMode.NONINTERACTIVE)
cfg.set_property("image", image)
cfg.set_core_object_array("drawables", image.get_selected_layers())
cfg.set_property("settings", '{"chute": 5, "profondeur": 70, "vent": -20}')
proc.run(cfg)
```

The `settings` keys are those of `DEFAULTS` in `chute_de_neige_core.py`.
Missing keys take the last settings used.

The engine also runs without GIMP, with Python and pycairo. It writes one PNG
per frame:

```bash
python3 chute_de_neige_core.py photo.png output_folder --modele tempete
```

## Notes and limitations

- RGB, greyscale and indexed images (an opened GIF is indexed). The result is
  always RGB; GIF export reduces it to 256 colours.
- Flakes are drawn, not simulated: they do not pile up on the ground and do
  not avoid objects. To keep them in the sky, select the sky.
- Backgrounds are kept in memory while the frames are built: a very long,
  very large source animation needs a lot of memory.
- Slow snow needs many frames. On a large image, the GIF can weigh tens of
  MB: scale the image down (**Image ▸ Scale Image**) before running the
  plug-in if the animation is meant for the web.
- The amount is capped at 6,000 flakes; the status line says so.
- A GIF keeps only 256 colours and on/off transparency: soft flake edges
  suffer a little. Animated WebP keeps them.
- On error, details are written to `chute-de-neige-erreurs.log` in GIMP's
  profile folder. Please attach this file to any bug report.

## Similar plug-ins and scripts

Search done on 13 December 2026. No animated-snow plug-in for GIMP 3 was found.

| | Chute de neige (this plug-in) | Animated Snow (fence-post) | Falling snow (JimmyMarco) | Snowflake fall (F. Tiercelin) | G'MIC "Rain & snow" |
|---|---|---|---|---|---|
| GIMP version | 3 | 2.8, then 2.10.14 | 2.10 (Script-Fu) | 2.10 (Python 2) | 2.10 and 3 (G'MIC-Qt) |
| Animation | yes, looping | yes | yes, 5 to 50 frames | yes, looping | no, single image |
| On an existing animation | yes | — | — | yes | — |
| Animated preview before creating | yes | no | no (playback at the end) | no | still preview |
| Flake shapes | round, crystals | — | any brush | — | drops / streaks |
| Restricted to selection | yes | — | yes | — | — |

Cells marked "—" could not be checked. Sources:
[Animated Snow, fence-post](https://art.cleberg.net/post/fence-post/GIMP-Animated-Snowfall-Script-144814233),
[why it stopped working in 2.10](https://www.gimp-forum.net/Thread-Snow-effect-Gimp-2-8-or-2-10),
[Falling snow, gimp-forum.net](https://www.gimp-forum.net/Thread-Falling-snow-animated-Scheme-Script-for-Gimp),
[Snowflake fall, VCMI forum](https://forum.vcmi.eu/t/this-script-adds-looping-snow-effect/6118),
[G'MIC-Qt for GIMP 3](https://gmic.eu/gmic36/).

**In short**: the GIMP 2 scripts rely on the old interfaces (2.10 Script-Fu,
or Python 2 and `gimpfu`, which GIMP 3 no longer has); this plug-in is
written for GIMP 3's Python interface. G'MIC remains a good choice for a still
image of rain or snow.

## Code layout and tests

```
chute-de-neige/
├── chute-de-neige.py         registration, layer reading/writing, windows
├── chute_de_neige_core.py    flakes, loop, cairo drawing — no GIMP import
├── tests/
│   ├── faux_gimp.py          stand-in for the GIMP 3 API
│   └── test_chute_de_neige.py
├── captures/                 animations produced by the plug-in, GIMP screenshots
├── LISEZMOI.md  README.md  CHANGELOG.md  LICENSE
```

```bash
python3 -m unittest discover -s tests -t tests
```

```bash
xvfb-run -a python3 -m unittest discover -s tests -t tests
```

The first command tests the engine; the second adds the plug-in (through the
stand-in) and the window, really built with GTK 3 on a virtual display. The
tests check, among other things: the seamless loop, no jump between two
frames, the exact fall time of each plane, speed following size (parallax),
foreground blur, a loop long enough for the slowest plane, visible amount
independent of speed, an English translation for every text, wind direction, selection respected, original untouched, layer order
and names, in-place editing in a single undo step, cancelling during creation
without leaving anything behind, and a failed finishing step that keeps the
animation.

They cannot check that the real GIMP behaves like the stand-in.

## Verification status

Status as of **13 December 2026**, version **1.1**.

**Tried in a real GIMP**, by the author, on **Windows** with **GIMP 3.2.6**:

- the plug-in appears in **Filters ▸ Animation**;
- the window opens, and the animated preview shows the image and the snow
  (so reading the image's pixels works);
- when GIMP's language is changed, the menu entry and the window switch
  between French and English.

**Verified outside GIMP**: 65 tests pass (engine, plug-in through a stand-in
for the GIMP API, GTK 3 window on a virtual display). Each key behaviour was
deliberately broken to make sure the tests catch it. These tests cannot prove
that the real GIMP behaves like the stand-in.

**Not yet observed in GIMP**, to be confirmed:

- creating the new animated image (`Gimp.Image.new`, `Gimp.Display.new`) and
  the progress window;
- settings stored in the image (image parasites) and editing an animation
  already made, including when the original image was closed
  (`Gimp.Image.get_by_id`, `Gimp.file_load`);
- playback opening automatically (`plug-in-animationplay`);
- snow on an opened animated GIF (**indexed** image);
- animated GIF and WebP export from layers named `(80ms) (replace)`;
- macOS and Linux.

This section carries a date and a version because it will go stale: after
each new test, replace it with what was observed, by whom, on which system
and with which version.

## Licence

Copyright © 2026 Miguel

This program is free software: you can redistribute it and/or modify it
under the terms of the GNU General Public License as published by the Free
Software Foundation, either version 3 of the License, or (at your option)
any later version — the same licence as GIMP. This program is distributed in
the hope that it will be useful, but WITHOUT ANY WARRANTY; without even the
implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See
the `LICENSE` file for the full text.

SPDX-License-Identifier: `GPL-3.0-or-later`
