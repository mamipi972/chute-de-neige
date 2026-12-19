# Changelog — Journal des modifications

## 1.3 — 2026-12-19

**English**

- Pixels are read and written in GIMP's own 8-bit formats when there is no
  partial transparency, instead of asking GIMP for a colour conversion on
  every frame.
- The progress window refreshes its thumbnail at most about 7 times a second.
- The timing log splits creation into computing, writing layers and progress
  window.

**Français**

- Les pixels sont lus et écrits dans les formats 8 bits propres à GIMP quand
  il n'y a pas de transparence partielle, au lieu de demander à GIMP une
  conversion de couleurs à chaque image.
- La fenêtre de progression rafraîchit sa vignette au plus 7 fois par seconde
  environ.
- Le journal des durées détaille la création : calcul, écriture des calques,
  fenêtre de progression.

## 1.2 — 2026-12-19

**English**

- Faster start: a single-layer photo is read directly, without copying the
  image; a multi-layer image's frames are only read if "Existing animation"
  is chosen.
- Lighter animations: frames have no transparency channel when the
  background has none (a quarter less memory for playback and export).
- "Play the animation at the end" is now unchecked by default: with many
  frames, GIMP's playback is slow to open.
- The status line warns above 100 frames.
- Each run's step durations are written to `chute-de-neige-durees.log`.

**Français**

- Démarrage plus rapide : une photo d'un seul calque est lue directement,
  sans copier l'image ; les calques d'une image à plusieurs calques ne sont
  lus que si « Animation existante » est choisie.
- Animations plus légères : les images n'ont pas de canal de transparence
  quand le fond n'en a pas (un quart de mémoire en moins pour la lecture et
  l'export).
- « Lire l'animation à la fin » est désormais décochée par défaut : avec
  beaucoup d'images, la lecture de GIMP est lente à s'ouvrir.
- La ligne d'état prévient au-delà de 100 images.
- La durée de chaque étape est notée dans `chute-de-neige-durees.log`.

## 1.1 — 2026-12-13

**English**

- Fall speed is now set in seconds (time for a foreground flake to cross the
  image); the number of frames is computed so that the loop never jumps.
- Real depth: the Depth setting links size, speed, paleness and blur of the
  three planes (parallax). Each plane can still be set by hand.
- Foreground flakes are softened, as if too close to be in focus.
- The interface follows GIMP's language: French, or English otherwise.
- Default shape: soft round flakes.

**Français**

- La vitesse se règle en secondes (temps de traversée de l'image par un
  flocon du premier plan) ; le nombre d'images est calculé pour que la boucle
  ne saute jamais.
- Vrai relief : la Profondeur lie la taille, la vitesse, la pâleur et le flou
  des trois plans (parallaxe). Chaque plan reste réglable à la main.
- Les flocons du premier plan sont adoucis, comme trop proches pour être nets.
- L'interface suit la langue de GIMP : français, ou anglais sinon.
- Forme par défaut : flocons doux et ronds.

## 1.0 — 2026-12-13

**English** — First version: looping snow animation in a new image, animated
preview, presets, existing animations, selection, in-place editing.

**Français** — Première version : animation de neige en boucle dans une
nouvelle image, aperçu animé, modèles, animations existantes, sélection,
modification sur place.
