# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Miguel
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""
Moteur du greffon « Chute de neige » pour GIMP 3.

Indépendant de GIMP : n'utilise que la bibliothèque standard et pycairo.
Il calcule des flocons qui tombent en boucle parfaite (la dernière image
s'enchaîne sans saut avec la première) et dessine chaque image de
l'animation dans une surface cairo.

Trois plans donnent la profondeur (parallaxe) : arrière-plan, plan du milieu
et premier plan. Comme dans la réalité, un flocon deux fois plus loin paraît
deux fois plus petit ET tombe deux fois moins vite à l'écran : la Profondeur
règle ensemble la taille, la vitesse et la pâleur des plans, et rend les
flocons du premier plan plus flous (comme hors de la mise au point). Les
vitesses se règlent en secondes (temps pour traverser l'image), et le nombre
d'images de l'animation en découle : il faut au moins le temps de chute du
plan le plus lent pour que la boucle ne saute pas.

Principe de la boucle : chaque flocon parcourt un nombre ENTIER de fois une
hauteur de bouclage (l'image plus une marge hors champ) pendant l'animation ;
son balancement et sa rotation font un nombre entier de tours. Pour qu'un plan
tombe à une vitesse quelconque (1,5 traversée par boucle, par exemple), sa
hauteur de bouclage est agrandie : le flocon passe un peu plus de temps hors
champ, et le nombre de flocons du plan est augmenté d'autant pour que la
densité visible ne change pas. Le vent incline la trajectoire : quand le flocon
sort en bas, il revient en haut, hors champ, à sa position de départ. Rien ne
se voit au raccord.

Ligne de commande (pour essayer sans GIMP) :
    python3 chute_de_neige_core.py photo.png dossier_sortie [--reglages '{"densite": 40}']
    python3 chute_de_neige_core.py --taille 640x360 dossier_sortie
"""
import json
import math
import os
import random
import re
import sys

import cairo

VERSION = "1.2"


# --------------------------------------------------------------------------
# Langue : français si GIMP (ou le système) est en français, anglais sinon
# --------------------------------------------------------------------------
def detect_language(env=None):
    """
    « fr » ou « en ». GIMP transmet sa langue d'interface aux greffons par la variable
    LANGUAGE ; à défaut on lit les autres variables, puis la langue du système.
    """
    env = os.environ if env is None else env
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        v = (env.get(var) or "").split(":")[0].strip().lower()
        if v and v not in ("c", "posix", "c.utf-8"):
            return "fr" if v.startswith("fr") else "en"
    if env is os.environ:
        try:                                            # Windows : langue de l'interface
            import ctypes
            lid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            return "fr" if (lid & 0x3FF) == 0x0C else "en"
        except Exception:
            pass
        try:
            import locale
            loc = (locale.getlocale()[0] or "").lower()
            if loc:
                return "fr" if loc.startswith("fr") else "en"
        except Exception:
            pass
    return "en"


LANGUE = detect_language()


def _(texte):
    """Texte dans la langue de l'interface (le français est la langue des sources)."""
    if LANGUE == "fr":
        return texte
    return EN.get(texte, texte)

# Chaque réglage a ici sa valeur d'origine ; son type sert de référence.
DEFAULTS = {
    "delai": 80,                       # durée d'une image (ms)
    "densite": 60.0,                   # flocons pour 100 000 px² d'image
    "taille": 3.3,                     # diamètre des flocons du premier plan (% du petit côté)
    "chute": 4.0,                      # temps (s) pour qu'un flocon du premier plan traverse l'image
    "plans_libres": False,             # régler soi-même le temps de chute de chaque plan
    "chute_avant": 4.0,                # temps de chute (s) quand les plans sont libres : premier plan
    "chute_milieu": 5.09,              # … plan du milieu (valeurs = plans liés par défaut)
    "chute_fond": 6.99,                # … arrière-plan
    "vent": 10.0,                      # -100 (vers la gauche) à 100 (vers la droite)
    "tourbillon": 30.0,                # balancement latéral (%)
    "profondeur": 57.0,                # écart de taille, vitesse, pâleur et flou entre les plans (%)
    "forme": "doux",                   # doux | cristaux | melange
    "flou": 48.0,                      # douceur du bord des flocons (%)
    "couleur": [1.0, 1.0, 1.0, 1.0],
    "opacite": 90.0,                   # opacité des flocons du premier plan (%)
    "graine": 43915,                   # change la répartition des flocons
    "source": "fixe",                  # fixe : image aplatie ; anim : un calque = une image
    "zone": True,                      # limiter la neige à la sélection, s'il y en a une
    "lecture": False,                  # ouvrir la lecture de GIMP à la fin (lente si beaucoup d'images)
}

# Réglages qui changent les trajectoires ; les autres ne touchent que le dessin.
GEOMETRY_KEYS = ("delai", "densite", "taille", "chute", "plans_libres", "chute_avant",
                 "chute_milieu", "chute_fond", "vent", "tourbillon", "profondeur", "forme",
                 "graine")

# Les trois plans, du fond vers l'avant : (clé, nom, profondeur z, part des flocons)
PLANS = [("fond", "arrière-plan", 0.0, 0.50),
         ("milieu", "plan du milieu", 0.5, 0.30),
         ("avant", "premier plan", 1.0, 0.20)]
VARIATION_PLAN = 0.12                  # écart de z autour du plan : tailles un peu variées

FORMES = [("doux", "Flocons doux (ronds)"),
          ("cristaux", "Cristaux étoilés"),
          ("melange", "Mélange des deux")]
SOURCES = [("fixe", "Image fixe (calques visibles fusionnés)"),
           ("anim", "Animation existante (un calque = une image)")]

# Bornes et constantes — une seule définition, citée par la fenêtre et la documentation
IMAGES_MIN, IMAGES_MAX = 4, 240        # nombre d'images (calculé, borné)
DELAI_MIN, DELAI_MAX = 20, 500         # ms par image
DENSITE_MIN, DENSITE_MAX = 1.0, 200.0  # flocons / 100 000 px²
TAILLE_MIN, TAILLE_MAX = 0.1, 5.0      # % du petit côté
CHUTE_MIN, CHUTE_MAX = 0.5, 15.0       # temps de chute (s) pour traverser l'image
GRAINE_MAX = 99999
NB_FLOCONS_MAX = 6000                  # plafond, pour garder le calcul rapide
PENTE_MAX = 1.0                        # vent à 100 % : 1 px de côté pour 1 px de chute (45°)
BALANCEMENT_MAX = 0.04                 # tourbillon à 100 % : 4 % du petit côté
TAILLE_LOINTAINE = 0.75                # profondeur 100 % : fond 75 % plus petit…
RALENTI_LOINTAIN = TAILLE_LOINTAINE    # … et 75 % plus lent : la vitesse suit la taille (parallaxe)
FLOU_AVANT = 0.6                       # profondeur 100 % : premier plan rapproché du flou maximal
OPACITE_LOINTAINE = 0.6                # profondeur 100 % : lointains 60 % plus transparents
PART_CRISTAUX_MELANGE = 0.35           # part de cristaux dans le mélange
IMAGES_LOURD = 100                     # au-delà : création, lecture et export nettement plus longs
PAS_SACCADE = 0.12                     # au-delà de 12 % de la hauteur par image, la chute saccade

PRESETS = [
    ("douce", "Neige douce", dict(densite=60.0, taille=3.3, chute=4.0, plans_libres=False,
                                  vent=10.0, tourbillon=30.0, profondeur=57.0, forme="doux",
                                  flou=48.0, opacite=90.0, delai=80)),
    ("legere", "Quelques flocons", dict(densite=15.0, taille=3.0, chute=5.0, plans_libres=False,
                                        vent=5.0, tourbillon=45.0, profondeur=50.0, forme="doux",
                                        flou=40.0, opacite=95.0, delai=80)),
    ("tempete", "Tempête de neige", dict(densite=160.0, taille=1.5, chute=1.2, plans_libres=False,
                                         vent=60.0, tourbillon=15.0, profondeur=70.0,
                                         forme="doux", flou=60.0, opacite=85.0, delai=50)),
    ("cristaux", "Gros cristaux de Noël", dict(densite=8.0, taille=5.0, chute=5.0,
                                               plans_libres=False, vent=0.0, tourbillon=40.0,
                                               profondeur=55.0, forme="cristaux", flou=20.0,
                                               opacite=95.0, delai=80)),
    ("nuit", "Neige floue de nuit", dict(densite=30.0, taille=4.5, chute=4.0, plans_libres=False,
                                         vent=-8.0, tourbillon=35.0, profondeur=75.0,
                                         forme="doux", flou=100.0, opacite=70.0, delai=80)),
    ("vitrine", "Vitrine de Noël (mélange)", dict(densite=25.0, taille=4.5, chute=5.0,
                                                  plans_libres=False, vent=0.0, tourbillon=50.0,
                                                  profondeur=65.0, forme="melange", flou=35.0,
                                                  opacite=95.0, delai=70)),
]


# --------------------------------------------------------------------------
# Traduction anglaise de chaque texte affiché (clé : le texte français)
# --------------------------------------------------------------------------
EN = {
    # nom, menu, procédure
    "Chute de neige": "Snowfall",
    "Chute de _neige…": "_Snowfall…",
    "Animation de neige qui tombe, en boucle": "Looping falling-snow animation",
    "Crée une nouvelle image animée où la neige tombe sur l'image (ou sur chaque image "
    "d'une animation existante). L'original n'est pas modifié. Relancer le greffon sur "
    "l'animation créée permet d'en changer les réglages.":
        "Creates a new animated image in which snow falls over the image (or over each frame "
        "of an existing animation). The original is not modified. Run the plug-in again on the "
        "animation to change its settings.",
    "_Réglages": "_Settings",
    "Réglages au format JSON (vide : derniers réglages utilisés)":
        "Settings as JSON (empty: last settings used)",
    # modèles, formes, fonds
    "Neige douce": "Gentle snow",
    "Quelques flocons": "A few flakes",
    "Tempête de neige": "Blizzard",
    "Gros cristaux de Noël": "Big Christmas crystals",
    "Neige floue de nuit": "Blurry night snow",
    "Vitrine de Noël (mélange)": "Christmas shop window (mix)",
    "Flocons doux (ronds)": "Soft flakes (round)",
    "Cristaux étoilés": "Star crystals",
    "Mélange des deux": "Mix of both",
    "Image fixe (calques visibles fusionnés)": "Still image (visible layers merged)",
    "Animation existante (un calque = une image)": "Existing animation (one layer = one frame)",
    # fenêtre
    "_Annuler": "_Cancel",
    "_Créer l'animation": "_Create animation",
    "<b>Modification de l'animation</b> — les images seront recalculées à partir de : ":
        "<b>Editing the animation</b> — frames will be rebuilt from: ",
    "Modèle :": "Preset:",
    "— choisir un modèle —": "— choose a preset —",
    "Point de départ tout prêt ; ne change ni la couleur, ni la répartition des flocons.":
        "A ready-made starting point; it changes neither the colour nor the flake layout.",
    "Réinitialiser": "Reset",
    "Revenir aux réglages d'origine du greffon": "Go back to the plug-in's original settings",
    "⏸ Pause": "⏸ Pause",
    "▶ Lecture": "▶ Play",
    "Arrêter ou relancer l'aperçu animé": "Stop or restart the animated preview",
    "Image %d / %d": "Frame %d / %d",
    "Flocons": "Flakes",
    "Forme": "Shape",
    "Ronds et doux, cristaux à six branches, ou un mélange des deux.":
        "Soft and round, six-branched crystals, or a mix of both.",
    "Taille (%)": "Size (%)",
    "Diamètre des flocons du premier plan, en % du petit côté de l'image ; "
    "ceux du fond sont plus petits selon la Profondeur.":
        "Diameter of the foreground flakes, as % of the image's shorter side; "
        "background flakes are smaller depending on Depth.",
    "Quantité": "Amount",
    "Nombre de flocons pour 100 000 pixels d'image (un carré de 316 × 316).":
        "Number of flakes per 100,000 image pixels (a 316 × 316 square).",
    "Douceur du bord (%)": "Edge softness (%)",
    "0 : flocons nets. 100 : flocons très flous. Le premier plan est en plus adouci selon "
    "la Profondeur.":
        "0: crisp flakes. 100: very blurry flakes. The foreground is softened further "
        "depending on Depth.",
    "Couleur": "Colour",
    "Couleur des flocons (blanc par défaut)": "Flake colour (white by default)",
    "Opacité (%)": "Opacity (%)",
    "Opacité des flocons du premier plan ; ceux du fond sont plus pâles.":
        "Opacity of the foreground flakes; background ones are paler.",
    "Mouvement": "Motion",
    "Vitesse et profondeur": "Speed and depth",
    "Temps de chute (s)": "Fall time (s)",
    "Temps qu'il faut à un flocon du premier plan pour traverser l'image, de haut en bas. "
    "Plus il est long, plus la neige tombe lentement. Les plans plus lointains tombent plus "
    "lentement encore.":
        "Time a foreground flake takes to cross the image from top to bottom. The longer it "
        "is, the slower the snow falls. More distant planes fall slower still.",
    "Profondeur (%)": "Depth (%)",
    "Effet de profondeur (parallaxe) : plus il est fort, plus les flocons du fond sont "
    "petits, pâles et lents, et ceux de devant gros, rapides et flous. À 0, tous les "
    "flocons sont pareils.":
        "Depth (parallax) effect: the stronger it is, the smaller, paler and slower the "
        "background flakes, and the larger, faster and blurrier the foreground ones. At 0, "
        "all flakes are alike.",
    "Régler chaque plan séparément": "Set each plane separately",
    "Décoché : les trois temps de chute sont calculés à partir du Temps de chute et de la "
    "Profondeur (affichés ci-dessous). Coché : vous les réglez vous-même.":
        "Unchecked: the three fall times are computed from Fall time and Depth (shown "
        "below). Checked: you set them yourself.",
    "Temps (s) pour traverser l'image. Plus long = plus lent.":
        "Time (s) to cross the image. Longer = slower.",
    "Premier plan (s)": "Foreground (s)",
    "Plan du milieu (s)": "Middle (s)",
    "Arrière-plan (s)": "Background (s)",
    "Gros flocons, devant. ": "Large flakes, in front. ",
    "Flocons moyens. ": "Medium flakes. ",
    "Petits flocons pâles, au fond. ": "Small pale flakes, at the back. ",
    "Trajectoire": "Path",
    "Vent": "Wind",
    "Négatif : vers la gauche. Positif : vers la droite. 100 : chute à 45°.":
        "Negative: to the left. Positive: to the right. 100: falls at 45°.",
    "Tourbillon (%)": "Swirl (%)",
    "Balancement des flocons de gauche à droite pendant leur chute.":
        "Side-to-side sway of the flakes as they fall.",
    "Répartition": "Layout",
    "Numéro de tirage : un autre nombre place les flocons autrement.":
        "Draw number: another number places the flakes differently.",
    "🎲 Nouveau tirage": "🎲 New draw",
    "Placer les flocons autrement, sans rien changer d'autre":
        "Place the flakes differently without changing anything else",
    "Animation": "Animation",
    "Durée d'une image (ms)": "Frame duration (ms)",
    "80 ms donne environ 12 images par seconde. Plus court : chute plus fluide, mais plus "
    "d'images et un fichier plus lourd.":
        "80 ms is about 12 frames per second. Shorter: smoother fall, but more frames and a "
        "heavier file.",
    "Le nombre d'images est calculé : la boucle dure au moins le temps de chute du plan le "
    "plus lent, pour s'enchaîner sans saut.":
        "The number of frames is computed: the loop lasts at least the fall time of the "
        "slowest plane, so that it repeats without a jump.",
    "Fond": "Background",
    "Image fixe : la neige tombe sur l'image telle qu'elle s'affiche.\nAnimation existante : "
    "chaque calque est une image de l'animation, la neige est ajoutée à chacune.":
        "Still image: snow falls on the image as displayed.\nExisting animation: each layer "
        "is one frame of the animation, and snow is added to each.",
    "Le choix « Animation existante » demande une image à plusieurs calques.":
        "\"Existing animation\" needs an image with several layers.",
    "Neige seulement dans la sélection": "Snow only inside the selection",
    "Les flocons n'apparaissent que dans la zone sélectionnée (par exemple le ciel).":
        "Flakes only appear inside the selected area (the sky, for example).",
    "Faites une sélection avant de lancer le greffon pour limiter la neige.":
        "Make a selection before running the plug-in to limit where snow falls.",
    "Lire l'animation à la fin": "Play the animation at the end",
    "Ouvre Filtres ▸ Animation ▸ Lecture sur l'image créée. Avec beaucoup d'images, "
    "elle met du temps à s'ouvrir : l'aperçu de cette fenêtre montre déjà l'animation.":
        "Opens Filters ▸ Animation ▸ Playback on the new image. With many frames it takes a "
        "while to open: this window's preview already shows the animation.",
    "%d images : la lecture et l'export GIF dans GIMP seront lents. Un arrière-plan moins "
    "lent réduit ce nombre.":
        "%d frames: playback and GIF export in GIMP will be slow. A less slow background "
        "reduces this number.",
    "Lecture des %d calques de l'animation…": "Reading the animation's %d layers…",
    # ligne d'état
    "%d flocons — chute en %s s devant, %s s au milieu, %s s au fond — boucle de %s s "
    "(%d images)":
        "%d flakes — fall in %s s in front, %s s in the middle, %s s at the back — "
        "%s s loop (%d frames)",
    "Nombre d'images arrondi à un multiple des %d images de l'animation.":
        "Number of frames rounded to a multiple of the animation's %d frames.",
    "Densité plafonnée à %d flocons pour cette taille d'image.":
        "Amount capped at %d flakes for this image size.",
    "La chute risque de saccader (%d %% de la hauteur par image) : allongez le temps de "
    "chute ou raccourcissez la durée d'une image.":
        "The fall may look jerky (%d %% of the height per frame): lengthen the fall time or "
        "shorten the frame duration.",
    "Animation limitée à %d images : la neige tombe plus vite que demandé. Allongez la "
    "durée d'une image.":
        "Animation limited to %d frames: snow falls faster than requested. Lengthen the "
        "frame duration.",
    "Le premier plan tombe moins vite que l'arrière-plan : l'effet de profondeur est "
    "inversé.":
        "The foreground falls slower than the background: the depth effect is reversed.",
    "Erreur : %s: %s": "Error: %s: %s",
    # création
    " — création": " — creating",
    "Préparation…": "Preparing…",
    "Annulation…": "Cancelling…",
    "Image %d sur %d": "Frame %d of %d",
    "%s — encore environ %d s": "%s — about %d s left",
    # erreurs et finition
    "lecture du calque « %s » : %d octets reçus, %d attendus":
        "reading layer \"%s\": %d bytes received, %d expected",
    "l'image n'a aucun calque.": "the image has no layers.",
    "aucun calque visible : rendez visible au moins un calque.":
        "no visible layer: make at least one layer visible.",
    "l'image d'origine de cette animation est introuvable (fermée sans avoir été "
    "enregistrée). Ouvrez-la et relancez le greffon dessus : les réglages de cette "
    "animation y seront repris.":
        "the original image of this animation cannot be found (closed without being saved). "
        "Open it and run the plug-in on it: this animation's settings will be picked up.",
    "image n° %s": "image #%s",
    "lecture de l'image impossible (%s: %s).": "cannot read the image (%s: %s).",
    "la procédure plug-in-animationplay est introuvable":
        "the plug-in-animationplay procedure cannot be found",
    "enregistrement des réglages (animation modifiable)":
        "saving the settings (editable animation)",
    "affichage de l'animation": "displaying the animation",
    "lecture de l'animation": "playing the animation",
    " — animation créée, mais :": " — animation created, but:",
    "Détails : %s dans le dossier de profil GIMP.": "Details: %s in the GIMP profile folder.",
}


# --------------------------------------------------------------------------
# Réglages
# --------------------------------------------------------------------------
def _borne(v, lo, hi):
    return min(hi, max(lo, v))


def normalize(p):
    """Complète un dictionnaire de réglages et ramène chaque valeur dans ses bornes."""
    out = dict(DEFAULTS)
    for k, v in (p or {}).items():
        if k.startswith("_"):
            out[k] = v                                  # données privées du greffon
        elif k in DEFAULTS:
            ref = DEFAULTS[k]
            nombre = isinstance(ref, (int, float)) and not isinstance(ref, bool)
            if type(ref) is type(v) or (nombre and isinstance(v, (int, float))
                                        and not isinstance(v, bool)):
                out[k] = v                              # un mauvais type est ignoré, sans planter
    out["delai"] = int(_borne(int(round(out["delai"])), DELAI_MIN, DELAI_MAX))
    out["densite"] = float(_borne(float(out["densite"]), DENSITE_MIN, DENSITE_MAX))
    out["taille"] = float(_borne(float(out["taille"]), TAILLE_MIN, TAILLE_MAX))
    for k in ("chute", "chute_avant", "chute_milieu", "chute_fond"):
        out[k] = round(float(_borne(float(out[k]), CHUTE_MIN, CHUTE_MAX)), 2)
    out["vent"] = float(_borne(float(out["vent"]), -100.0, 100.0))
    for k in ("tourbillon", "profondeur", "flou", "opacite"):
        out[k] = float(_borne(float(out[k]), 0.0, 100.0))
    out["graine"] = int(_borne(int(round(out["graine"])), 0, GRAINE_MAX))
    if out["forme"] not in [f for f, _l in FORMES]:
        out["forme"] = DEFAULTS["forme"]
    if out["source"] not in [s for s, _l in SOURCES]:
        out["source"] = DEFAULTS["source"]
    c = out["couleur"]
    if not (isinstance(c, (list, tuple)) and len(c) == 4):
        c = DEFAULTS["couleur"]
    try:
        out["couleur"] = [float(_borne(float(v), 0.0, 1.0)) for v in c]
    except (TypeError, ValueError):
        out["couleur"] = list(DEFAULTS["couleur"])
    return out


def apply_preset(p, preset):
    """Applique un modèle. Ne touche ni à la couleur, ni à la graine, ni à la source."""
    q = dict(p)
    for key, _label, values in PRESETS:
        if key == preset:
            q.update(values)
    return normalize(q)


def frames_for_source(n, m):
    """Nombre d'images final : un multiple du nombre d'images de l'animation source (m)."""
    n, m = max(1, int(n)), max(1, int(m))
    if m == 1:
        return n
    return max(m, int(math.ceil(n / float(m))) * m)


def plan_times(p):
    """
    Temps de chute (s) de chaque plan, pour traverser l'image : {"fond": …, "milieu": …, "avant": …}.
    Plans liés : le temps du premier plan, allongé vers le fond selon la Profondeur, dans le
    même rapport que la taille — un flocon deux fois plus petit tombe deux fois moins vite.
    """
    p = normalize(p)
    if p["plans_libres"]:
        return {c: p["chute_" + c] for c, _n, _z, _p in PLANS}
    prof = p["profondeur"] / 100.0
    return {c: round(p["chute"] / (1.0 - prof * RALENTI_LOINTAIN * (1.0 - z)), 2)
            for c, _n, z, _p in PLANS}


def frames_needed(p, m=1):
    """
    Nombre d'images de l'animation : de quoi laisser le plan le plus lent traverser l'image
    une fois (sinon la boucle sauterait), borné, puis arrondi au multiple des m images
    d'une animation source.
    """
    p = normalize(p)
    lent = max(plan_times(p).values())
    n = int(math.ceil(lent * 1000.0 / p["delai"] - 1e-9))
    n = min(IMAGES_MAX, max(IMAGES_MIN, n))
    return frames_for_source(n, m)


_RE_DELAI = re.compile(r"\((\d+)\s*ms\)", re.IGNORECASE)
_RE_MODE = re.compile(r"\((replace|combine)\)", re.IGNORECASE)


def parse_delay(name):
    """Durée écrite dans un nom de calque à la manière de GIMP : « Image 1 (80ms) »."""
    m = _RE_DELAI.search(name or "")
    return int(m.group(1)) if m else None


def guess_source_mode(layer_names, filename=""):
    """« anim » si l'image ressemble à une animation (plusieurs calques et indices), sinon « fixe »."""
    names = list(layer_names or [])
    if len(names) < 2:
        return "fixe"
    ext = os.path.splitext(filename or "")[1].lower()
    if ext in (".gif", ".webp", ".mng", ".apng"):
        return "anim"
    if any(_RE_DELAI.search(n or "") or _RE_MODE.search(n or "") for n in names):
        return "anim"
    return "fixe"


# --------------------------------------------------------------------------
# Trajectoires
# --------------------------------------------------------------------------
def prepare(p, w, h, n=None):
    """
    Calcule les flocons pour une image de w × h pixels, sur n images (par défaut frames_needed).
    Les positions sont en pixels de l'image : elles ne dépendent pas de la taille du rendu.
    """
    p = normalize(p)
    n = max(1, int(n or frames_needed(p)))
    duree = n * p["delai"] / 1000.0                     # durée de la boucle (s)
    temps = plan_times(p)
    w, h = max(1, int(w)), max(1, int(h))
    petit = float(min(w, h))
    prof = p["profondeur"] / 100.0
    r_proche = max(0.3, p["taille"] / 100.0 * petit / 2.0)
    balance = p["tourbillon"] / 100.0 * BALANCEMENT_MAX * petit
    marge = r_proche * 3.0 + balance + 2.0
    hv = h + 2.0 * marge                                # plus petite hauteur de bouclage
    pente = p["vent"] / 100.0 * PENTE_MAX

    # par plan : hauteur de bouclage et nombre de flocons voulus
    plans = []
    for cle, nom, zp, part in PLANS:
        t = max(1.0, duree / temps[cle])                # traversées par boucle (au moins une)
        k = max(1, int(math.floor(t + 1e-9)))           # nombre entier de tours de bouclage
        hp = hv * t / k                                 # hauteur agrandie : vitesse exacte
        x_min = -marge - max(0.0, pente * hp)
        x_max = w + marge - min(0.0, pente * hp)
        voulu = part * p["densite"] * (x_max - x_min) * hp / 100000.0
        plans.append((cle, nom, zp, k, hp, x_min, x_max, voulu, t))
    total = sum(pl[7] for pl in plans)
    reduction = min(1.0, NB_FLOCONS_MAX / total) if total > 0 else 1.0

    rnd = random.Random(p["graine"])
    flocons = []
    comptes = {}
    for cle, nom, zp, k, hp, x_min, x_max, voulu, _t in plans:
        nb = max(1, int(round(voulu * reduction)))
        comptes[cle] = nb
        for _i in range(nb):
            z = min(1.0, max(0.0, zp + (rnd.random() * 2 - 1) * VARIATION_PLAN))
            loin = 1.0 - z
            if p["forme"] == "cristaux":
                cristal = True
            elif p["forme"] == "melange":
                cristal = z > 0.35 and rnd.random() < PART_CRISTAUX_MELANGE / 0.5
            else:
                cristal = False
            flocons.append({
                "x0": x_min + rnd.random() * (x_max - x_min),
                "y0": rnd.random() * hp,
                "z": z,
                "plan": cle,
                "r": r_proche * (1.0 - prof * TAILLE_LOINTAINE * loin),
                "k": k,                                 # tours de bouclage par boucle (entier)
                "hv": hp,                               # hauteur de bouclage du plan
                "a": balance * (0.4 + 0.6 * z) * (0.6 + 0.4 * rnd.random()),
                "j": 1 + (rnd.random() < 0.5),          # balancements par boucle (entier)
                "phi": rnd.random(),
                "rot0": rnd.random() * 2.0 * math.pi,
                "tours": rnd.choice((-1, 0, 1)) if cristal else 0,
                "alpha": 1.0 - prof * OPACITE_LOINTAINE * loin,
                "cristal": cristal,
            })
    flocons.sort(key=lambda f: f["z"])                  # lointains dessinés d'abord

    tmax = max(pl[8] for pl in plans)
    pas = tmax * hv / float(n) / float(h)
    reel = {pl[0]: round(duree / pl[8], 2) for pl in plans}     # temps de chute obtenus
    messages = []
    if reduction < 1.0:
        messages.append(_("Densité plafonnée à %d flocons pour cette taille d'image.")
                        % NB_FLOCONS_MAX)
    if pas > PAS_SACCADE:
        messages.append(_("La chute risque de saccader (%d %% de la hauteur par image) : "
                          "allongez le temps de chute ou raccourcissez la durée d'une image.")
                        % round(pas * 100))
    if any(reel[c] < temps[c] - 0.05 for c in reel):
        messages.append(_("Animation limitée à %d images : la neige tombe plus vite que "
                          "demandé. Allongez la durée d'une image.") % n)
    if n > IMAGES_LOURD:
        messages.append(_("%d images : la lecture et l'export GIF dans GIMP seront lents. "
                          "Un arrière-plan moins lent réduit ce nombre.") % n)
    if temps["avant"] > temps["fond"]:
        messages.append(_("Le premier plan tombe moins vite que l'arrière-plan : "
                          "l'effet de profondeur est inversé."))
    return {"w": w, "h": h, "marge": marge, "hv": hv, "pente": pente, "n": n,
            "flocons": flocons,
            "info": {"nombre": len(flocons), "plans": comptes, "pas": pas, "temps": reel,
                     "message": " ".join(messages)}}


def positions(prep, i):
    """
    Position de chaque flocon à l'image i (0 ≤ i < n) :
    liste de (x, y, rayon, angle, alpha, cristal, z).
    """
    n = prep["n"]
    t = (i % n) / float(n)
    marge, pente = prep["marge"], prep["pente"]
    out = []
    for f in prep["flocons"]:
        hv = f["hv"]
        yv = (f["y0"] + f["k"] * hv * t) % hv
        x = f["x0"] + pente * yv + f["a"] * math.sin(2.0 * math.pi * (f["j"] * t + f["phi"]))
        out.append((x, yv - marge, f["r"], f["rot0"] + 2.0 * math.pi * f["tours"] * t,
                    f["alpha"], f["cristal"], f["z"]))
    return out


# --------------------------------------------------------------------------
# Dessin
# --------------------------------------------------------------------------
class Sprites:
    """Flocons prédessinés, par rayon (au quart de pixel près), forme, douceur et couleur."""

    def __init__(self):
        self.cache = {}

    def get(self, r, cristal, flou, couleur):
        rq = max(0.25, round(r * 4.0) / 4.0)
        cle = (rq, cristal, round(flou), tuple(round(c, 3) for c in couleur[:3]))
        s = self.cache.get(cle)
        if s is None:
            if len(self.cache) > 4000:
                self.cache.clear()
            s = _sprite(rq, cristal, flou / 100.0, couleur)
            self.cache[cle] = s
        return s


def _sprite(r, cristal, douceur, couleur):
    taille = int(math.ceil(2.0 * r * (1.25 if cristal else 1.0))) + 4
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, taille, taille)
    c = cairo.Context(surf)
    cx = cy = taille / 2.0
    rr, gg, bb = couleur[:3]
    if cristal and r >= 1.5:
        # halo doux, plus présent quand la douceur augmente
        g = cairo.RadialGradient(cx, cy, 0, cx, cy, r)
        g.add_color_stop_rgba(0, rr, gg, bb, 0.25 + 0.45 * douceur)
        g.add_color_stop_rgba(1, rr, gg, bb, 0)
        c.set_source(g)
        c.arc(cx, cy, r, 0, 2 * math.pi)
        c.fill()
        c.set_source_rgba(rr, gg, bb, 1.0 - 0.45 * douceur)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_line_width(max(0.6, r * 0.16))
        for b in range(6):
            a = b * math.pi / 3.0
            ux, uy = math.cos(a), math.sin(a)
            c.move_to(cx, cy)
            c.line_to(cx + ux * r, cy + uy * r)
            for d, lg in ((0.5, 0.32), (0.75, 0.22)):        # petites branches en V
                px, py = cx + ux * r * d, cy + uy * r * d
                for s in (-1, 1):
                    a2 = a + s * math.pi / 4.0
                    c.move_to(px, py)
                    c.line_to(px + math.cos(a2) * r * lg, py + math.sin(a2) * r * lg)
        c.stroke()
    else:
        coeur = max(0.0, 1.0 - 0.9 * douceur)                 # part du rayon entièrement opaque
        g = cairo.RadialGradient(cx, cy, 0, cx, cy, r)
        g.add_color_stop_rgba(0, rr, gg, bb, 1)
        g.add_color_stop_rgba(coeur, rr, gg, bb, 1)
        if coeur < 1.0:
            g.add_color_stop_rgba(coeur + (1 - coeur) * 0.5, rr, gg, bb, 0.45)
        g.add_color_stop_rgba(1, rr, gg, bb, 0)
        c.set_source(g)
        c.arc(cx, cy, r, 0, 2 * math.pi)
        c.fill()
    surf.flush()
    return surf


def flou_plan(p, z):
    """Douceur du bord d'un flocon à la profondeur z : le premier plan est plus flou."""
    f = p["flou"] + (100.0 - p["flou"]) * p["profondeur"] / 100.0 * FLOU_AVANT * z
    return round(f / 5.0) * 5.0                         # par pas de 5 : moins de dessins en cache


def draw_snow(ctx, prep, p, i, echelle, sprites=None):
    """Dessine les flocons de l'image i sur un contexte cairo, à l'échelle donnée."""
    sprites = sprites or Sprites()
    couleur, opa = p["couleur"], p["opacite"] / 100.0 * p["couleur"][3]
    w, h = prep["w"] * echelle, prep["h"] * echelle
    for x, y, r, angle, alpha, cristal, z in positions(prep, i):
        rs = r * echelle
        x, y = x * echelle, y * echelle
        if x < -rs * 2 or y < -rs * 2 or x > w + rs * 2 or y > h + rs * 2:
            continue
        spr = sprites.get(rs, cristal, flou_plan(p, z), couleur)
        half = spr.get_width() / 2.0
        ctx.save()
        ctx.translate(x, y)
        if cristal and angle:
            ctx.rotate(angle)
        ctx.set_source_surface(spr, -half, -half)
        ctx.paint_with_alpha(max(0.0, min(1.0, alpha * opa)))
        ctx.restore()


def draw_frame(prep, p, i, width, height, background=None, mask=None, sprites=None):
    """
    Rend l'image i de l'animation dans une surface ARGB32 de width × height pixels.
    background : surface cairo du fond (n'importe quelle taille, étirée au cadre), ou None.
    mask : surface A8 à la taille de l'image (sélection) qui limite la neige, ou None.
    """
    width, height = max(1, int(width)), max(1, int(height))
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    c = cairo.Context(surf)
    if background is not None:
        c.save()
        c.scale(width / float(background.get_width()), height / float(background.get_height()))
        c.set_source_surface(background, 0, 0)
        c.get_source().set_filter(cairo.FILTER_GOOD)
        c.paint()
        c.restore()
    echelle = width / float(prep["w"])
    c.push_group()
    draw_snow(c, prep, p, i, echelle, sprites)
    motif = c.pop_group()
    c.set_source(motif)
    if mask is not None:
        m = cairo.SurfacePattern(mask)
        m.set_matrix(cairo.Matrix(xx=mask.get_width() / float(width),
                                  yy=mask.get_height() / float(height)))
        c.mask(m)
    else:
        c.paint()
    surf.flush()
    return surf


def summary(prep, p):
    """Phrase d'état : ce que le calcul donne."""
    duree = prep["n"] * p["delai"] / 1000.0
    tp = prep["info"]["temps"]
    return _("%d flocons — chute en %s s devant, %s s au milieu, %s s au fond — "
             "boucle de %s s (%d images)") % (
        prep["info"]["nombre"], nombre(tp["avant"]), nombre(tp["milieu"]), nombre(tp["fond"]),
        nombre(duree), prep["n"])


def nombre(v):
    """Nombre à une décimale, avec la virgule en français."""
    t = "%.1f" % v
    return t.replace(".", ",") if LANGUE == "fr" else t


# --------------------------------------------------------------------------
# Ligne de commande
# --------------------------------------------------------------------------
def main(argv):
    import argparse
    ap = argparse.ArgumentParser(description="Chute de neige animée (images PNG)")
    ap.add_argument("entree", nargs="?", help="image PNG de fond (facultative)")
    ap.add_argument("sortie", help="dossier où écrire image_001.png, image_002.png…")
    ap.add_argument("--taille", default="640x360", help="taille sans image de fond, ex. 640x360")
    ap.add_argument("--reglages", default="{}", help="réglages JSON, mêmes clés que DEFAULTS")
    ap.add_argument("--modele", default="", help="clé d'un modèle : " +
                    ", ".join(k for k, _l, _v in PRESETS))
    a = ap.parse_args(argv)
    p = normalize({})
    if a.modele:
        p = apply_preset(p, a.modele)
    p.update(json.loads(a.reglages))
    p = normalize(p)
    fond = None
    if a.entree:
        fond = cairo.ImageSurface.create_from_png(a.entree)
        w, h = fond.get_width(), fond.get_height()
    else:
        w, h = [int(v) for v in a.taille.lower().split("x")]
    prep = prepare(p, w, h)
    os.makedirs(a.sortie, exist_ok=True)
    sprites = Sprites()
    for i in range(prep["n"]):
        draw_frame(prep, p, i, w, h, fond, None, sprites).write_to_png(
            os.path.join(a.sortie, "image_%03d.png" % (i + 1)))
    print(summary(prep, p))
    if prep["info"]["message"]:
        print(prep["info"]["message"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
