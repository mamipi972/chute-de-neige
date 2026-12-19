#!/usr/bin/env python3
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
Chute de neige — greffon GIMP 3
Crée une animation en boucle de neige qui tombe sur une image (ou sur une
animation existante), dans une NOUVELLE image : l'original n'est pas touché.
Chaque image de l'animation est un calque « (80ms) (replace) » prêt pour
Fichier ▸ Exporter sous… en GIF ou WebP animé.

Installation : copier le dossier « chute-de-neige » (chute-de-neige.py +
chute_de_neige_core.py) dans le dossier plug-ins de GIMP 3.
Menu : Filtres ▸ Animation ▸ Chute de neige…
"""
import datetime
import json
import os
import sys
import time
import traceback

T_DEBUT = time.time()                   # avant les imports de GIMP : mesure aussi leur durée
import gi
gi.require_version("Gimp", "3.0")
gi.require_version("GimpUi", "3.0")
gi.require_version("Gegl", "0.4")
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gimp, GimpUi, Gegl, GLib, GObject, Gtk, Gdk, Gio  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cairo  # noqa: E402  (active aussi le lien pycairo <-> GTK pour le dessin)
import chute_de_neige_core as core  # noqa: E402
from chute_de_neige_core import _  # noqa: E402  (textes dans la langue de GIMP)

PROC = "plug-in-chute-de-neige"         # nom de la procédure : stable, jamais renommé
PARASITE = "chute-de-neige-params"      # réglages gardés dans l'image animée
LAST_FILE = "chute-de-neige-last.json"  # derniers réglages, dans le profil GIMP
LOG_FILE = "chute-de-neige-erreurs.log" # détail des erreurs, dans le profil GIMP
TIME_FILE = "chute-de-neige-durees.log" # durée de chaque étape, pour comprendre une lenteur
TIME_LINES = 30                         # lignes gardées dans ce journal
NOM = "Chute de neige"
# début du nom de chaque image produite ; les deux langues sont reconnues en modification
PREFIXES = ("Chute de neige : image ", "Snowfall: frame ")


class Annule(Exception):
    """L'utilisateur a cliqué sur Annuler pendant la création."""


# --------------------------------------------------------------------------
# Utilitaires GIMP (appels repris de greffons qui tournent dans GIMP 3)
# --------------------------------------------------------------------------
def _cfg_path(name):
    return os.path.join(Gimp.directory(), name)


def load_json(name, default):
    try:
        with open(_cfg_path(name), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(name, data):
    try:
        with open(_cfg_path(name), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def public(p):
    return {k: v for k, v in p.items() if not k.startswith("_")}


def log_error(where):
    """Écrit le détail de l'erreur dans le journal du profil GIMP."""
    try:
        with open(_cfg_path(LOG_FILE), "a", encoding="utf-8") as f:
            f.write("---- %s — %s\n" % (datetime.datetime.now().isoformat(" ", "seconds"), where))
            f.write(traceback.format_exc())
    except Exception:
        pass


def log_times(etapes):
    """Ajoute une ligne « étape : durée » au journal des durées (les 30 dernières sont gardées)."""
    try:
        chemin = _cfg_path(TIME_FILE)
        try:
            with open(chemin, encoding="utf-8") as f:
                lignes = f.read().splitlines()
        except OSError:
            lignes = []
        lignes.append(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S") + "  " +
                      "  ".join("%s %.2f s" % (k, v) if isinstance(v, float) else "%s %s" % (k, v)
                                for k, v in etapes))
        with open(chemin, "w", encoding="utf-8") as f:
            f.write("\n".join(lignes[-TIME_LINES:]) + "\n")
    except Exception:
        pass


class LazyFrames:
    """Images d'une animation source, lues seulement si on en a besoin (lecture coûteuse)."""

    def __init__(self, loader, count):
        self.loader, self.count, self.frames = loader, count, None

    def _load(self):
        if self.frames is None:
            self.frames = self.loader()
        return self.frames

    def __len__(self):
        return self.count if self.frames is None else len(self.frames)

    def __getitem__(self, i):
        return self._load()[i]

    def __iter__(self):
        return iter(self._load())


def is_opaque(surf):
    """Vrai si aucun pixel n'est transparent (l'animation peut alors se passer de canal alpha)."""
    surf.flush()
    alpha = bytes(surf.get_data())[3::4]
    return alpha.count(255) == len(alpha)


def simple_single_layer(image):
    """Le calque unique, s'il s'affiche tel quel (visible, opaque à 100 %, normal, sans masque)."""
    layers = top_layers(image)
    if len(layers) != 1:
        return None
    l = layers[0]
    try:
        modes = [getattr(Gimp.LayerMode, m) for m in ("NORMAL", "NORMAL_LEGACY")
                 if hasattr(Gimp.LayerMode, m)]
        if (l.get_visible() and l.get_opacity() >= 99.99 and l.get_mask() is None
                and not l.is_group() and l.get_mode() in modes):
            return l
    except Exception:
        pass
    return None


def get_offsets(layer):
    r = layer.get_offsets()
    return (r[1], r[2]) if len(r) == 3 else (r[0], r[1])


def read_parasite(obj):
    try:
        par = obj.get_parasite(PARASITE)
        if par is None:
            return None
        return json.loads(bytes(bytearray(par.get_data())).decode("utf-8"))
    except Exception:
        return None


def write_parasite(obj, p):
    # ASCII pur : certaines versions de GIMP refusent les octets > 127 dans un parasite.
    data = json.dumps(p, ensure_ascii=True).encode("ascii")
    flags = getattr(Gimp, "PARASITE_PERSISTENT", 1) | getattr(Gimp, "PARASITE_UNDOABLE", 2)
    try:
        par = Gimp.Parasite.new(PARASITE, flags, data)
    except TypeError:
        par = Gimp.Parasite.new(PARASITE, flags, list(data))
    obj.attach_parasite(par)


def top_layers(image):
    """Calques du premier niveau, du haut de la pile vers le bas."""
    try:
        return list(image.get_layers())
    except Exception:
        return list(image.list_layers())


def image_filename(image):
    try:
        f = image.get_file()
        return f.get_path() if f is not None else ""
    except Exception:
        return ""


# ------------------------------------------------------------ lecture
def read_surface(drawable):
    """
    Pixels d'un calque dans une surface cairo ARGB32 (prémultipliée).
    Cas courant (aucun pixel transparent) : lecture au format propre de GIMP, puis simple
    réordonnancement des octets en Python — évite une conversion de couleurs dans GIMP.
    """
    w, h = drawable.get_width(), drawable.get_height()
    rect = Gegl.Rectangle.new(0, 0, w, h)
    buf = drawable.get_buffer()
    n = w * h
    try:
        if not drawable.has_alpha():
            raw = bytes(buf.get(rect, 1.0, "R'G'B' u8", Gegl.AbyssPolicy.CLAMP))
            if len(raw) == n * 3:
                data = bytearray(n * 4)
                data[0::4], data[1::4], data[2::4] = raw[2::3], raw[1::3], raw[0::3]
                data[3::4] = b"\xff" * n
                return cairo.ImageSurface.create_for_data(data, cairo.FORMAT_ARGB32, w, h, w * 4)
        else:
            data = bytearray(buf.get(rect, 1.0, "R'G'B'A u8", Gegl.AbyssPolicy.CLAMP))
            if len(data) == n * 4 and data[3::4].count(255) == n:
                data[0::4], data[2::4] = data[2::4], data[0::4]   # RGBA -> BGRA
                return cairo.ImageSurface.create_for_data(data, cairo.FORMAT_ARGB32, w, h, w * 4)
    except Exception:
        pass
    # transparence partielle : GIMP prémultiplie lui-même
    try:
        data = bytearray(buf.get(rect, 1.0, "cairo-ARGB32", Gegl.AbyssPolicy.CLAMP))
    except Exception:
        # repli : RGBA prémultiplié -> BGRA prémultiplié (ordre de cairo, petit-boutiste)
        data = bytearray(buf.get(rect, 1.0, "R'aG'aB'aA u8", Gegl.AbyssPolicy.CLAMP))
        data[0::4], data[2::4] = data[2::4], data[0::4]
    if len(data) != w * h * 4:
        raise ValueError(_("lecture du calque « %s » : %d octets reçus, %d attendus")
                         % (drawable.get_name(), len(data), w * h * 4))
    return cairo.ImageSurface.create_for_data(data, cairo.FORMAT_ARGB32, w, h, w * 4)


def on_canvas(surf, x, y, w, h):
    """Pose une surface à ses décalages sur un fond transparent de la taille de l'image."""
    out = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    c = cairo.Context(out)
    c.set_source_surface(surf, x, y)
    c.paint()
    out.flush()
    return out


def read_backgrounds(image, mode):
    """
    Fonds de l'animation, à la taille de l'image.
    fixe : une seule surface, les calques visibles fusionnés (sur une copie jetable).
    anim : une surface par calque du premier niveau, du bas de la pile (image 1) vers le haut.
    """
    w, h = image.get_width(), image.get_height()
    if mode == "anim":
        out = []
        for layer in reversed(top_layers(image)):
            x, y = get_offsets(layer)
            out.append(on_canvas(read_surface(layer), x, y, w, h))
        if not out:
            raise ValueError(_("l'image n'a aucun calque."))
        return out
    seul = simple_single_layer(image)
    if seul is not None:
        # cas le plus courant (une photo) : on lit le calque directement, sans copier l'image
        x, y = get_offsets(seul)
        return [on_canvas(read_surface(seul), x, y, w, h)]
    dup = image.duplicate()
    try:
        try:
            dup.undo_disable()
        except Exception:
            pass
        merged = dup.merge_visible_layers(Gimp.MergeType.CLIP_TO_IMAGE)
        if merged is None:
            raise ValueError(_("aucun calque visible : rendez visible au moins un calque."))
        x, y = get_offsets(merged)
        return [on_canvas(read_surface(merged), x, y, w, h)]
    finally:
        dup.delete()


def read_selection_mask(image):
    """Sélection de l'image dans une surface A8, ou None s'il n'y en a pas."""
    if Gimp.Selection.is_empty(image):
        return None
    w, h = image.get_width(), image.get_height()
    raw = bytes(image.get_selection().get_buffer().get(
        Gegl.Rectangle.new(0, 0, w, h), 1.0, "Y u8", Gegl.AbyssPolicy.NONE))
    stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_A8, w)
    data = bytearray(stride * h)
    for y in range(h):
        data[y * stride:y * stride + w] = raw[y * w:(y + 1) * w]
    return cairo.ImageSurface.create_for_data(data, cairo.FORMAT_A8, w, h, stride)


# ------------------------------------------------------------ écriture
def _fill_buffer(buf, surf, alpha=True):
    w, h = surf.get_width(), surf.get_height()
    surf.flush()
    data = bytes(surf.get_data())
    rect = Gegl.Rectangle.new(0, 0, w, h)
    if not alpha:
        # image opaque : BGRA -> RGB, le format propre d'un calque RVB 8 bits de GIMP
        rgb = bytearray(w * h * 3)
        rgb[0::3], rgb[1::3], rgb[2::3] = data[2::4], data[1::4], data[0::4]
        buf.set(rect, "R'G'B' u8", bytes(rgb))
        buf.flush()
        return
    try:
        buf.set(rect, "cairo-ARGB32", data)
    except Exception:
        # repli : BGRA prémultiplié (petit-boutiste) -> RGBA prémultiplié
        b = bytearray(data)
        b[0::4], b[2::4] = b[2::4], b[0::4]
        buf.set(rect, "R'aG'aB'aA u8", bytes(b))
    buf.flush()


def write_layer(image, surf, name, position, alpha=True):
    """Crée un calque (au premier niveau) à partir d'une surface cairo ARGB32.
    alpha=False : calque sans transparence, un quart plus léger en mémoire."""
    w, h = surf.get_width(), surf.get_height()
    kind = Gimp.ImageType.RGBA_IMAGE if alpha else Gimp.ImageType.RGB_IMAGE
    layer = Gimp.Layer.new(image, name, w, h, kind, 100.0, Gimp.LayerMode.NORMAL)
    image.insert_layer(layer, None, position)
    layer.set_offsets(0, 0)
    _fill_buffer(layer.get_buffer(), surf, alpha)
    layer.update(0, 0, w, h)
    return layer


def frame_name(i, delai):
    # « (80ms) (replace) » : convention lue par l'export GIF et WebP animé de GIMP
    prefixe = PREFIXES[0] if core.LANGUE == "fr" else PREFIXES[1]
    return "%s%02d (%dms) (replace)" % (prefixe, i + 1, delai)


def is_frame(layer):
    """Calque produit par le greffon (dans l'une ou l'autre langue)."""
    return layer.get_name().startswith(PREFIXES)


def geometry_key(p, n):
    return json.dumps([p[k] for k in core.GEOMETRY_KEYS] + [n])


def rgba_to_gdk(c):
    g = Gdk.RGBA()
    g.red, g.green, g.blue, g.alpha = c
    return g


def scaled(surf, w, h):
    out = cairo.ImageSurface(cairo.FORMAT_ARGB32, max(1, int(w)), max(1, int(h)))
    c = cairo.Context(out)
    c.scale(out.get_width() / float(surf.get_width()), out.get_height() / float(surf.get_height()))
    c.set_source_surface(surf, 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    out.flush()
    return out


def checkerboard(cr, w, h):
    cr.set_source_rgb(0.62, 0.62, 0.62)
    cr.rectangle(0, 0, w, h)
    cr.fill()
    cr.set_source_rgb(0.78, 0.78, 0.78)
    for yy in range(0, int(h), 16):
        for xx in range((yy // 16) % 2 * 16, int(w), 32):
            cr.rectangle(xx, yy, 16, 16)
    cr.fill()


# --------------------------------------------------------------------------
# Boîte de dialogue : aperçu animé à gauche, réglages en onglets à droite
# --------------------------------------------------------------------------
class Dialogue:
    PREVIEW_W, PREVIEW_H = 480, 320
    DELAI_MS = 180                  # attente après le dernier réglage avant de recalculer

    def __init__(self, size, params, fond_fixe, images_anim, mask, edit_info=None):
        self.size = size                    # (largeur, hauteur) de l'image
        self.p = core.normalize(params)
        self.fond_fixe = fond_fixe          # calques visibles fusionnés (surface à la taille de l'image)
        self.images_anim = images_anim      # un fond par calque, de l'image 1 à la dernière
        self.mask = mask                    # sélection (A8) ou None
        self.nb_layers = len(images_anim)
        self.edit_info = edit_info
        self.widgets = {}
        self.rows = {}
        self.loading = False
        self.prep = None
        self.prep_key = None
        self.timer = None
        self.play_timer = None
        self.frame = 0
        self.playing = True
        self.small = {}                     # fonds réduits pour l'aperçu, par taille
        self.sprites = core.Sprites()

        GimpUi.init(PROC)
        self.dlg = GimpUi.Dialog(title=_(NOM), role=PROC)
        self.dlg.add_button(_("_Annuler"), Gtk.ResponseType.CANCEL)
        self.dlg.add_button(_("_Créer l'animation"), Gtk.ResponseType.OK)
        self.dlg.set_default_response(Gtk.ResponseType.OK)
        self._build()

    # ------------------------------------------------------------ fenêtre
    def _build(self):
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12, margin=10)
        self.dlg.get_content_area().pack_start(box, True, True, 0)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.pack_start(left, True, True, 0)

        if self.edit_info:
            lab = Gtk.Label(xalign=0)
            lab.set_line_wrap(True)
            lab.set_markup(_("<b>Modification de l'animation</b> — les images seront recalculées "
                             "à partir de : ") + GLib.markup_escape_text(self.edit_info))
            left.pack_start(lab, False, False, 0)

        sbox = Gtk.Box(spacing=6)
        sbox.pack_start(Gtk.Label(label=_("Modèle :")), False, False, 0)
        self.preset_combo = Gtk.ComboBoxText()
        self.preset_combo.append("", _("— choisir un modèle —"))
        for key, label, _values in core.PRESETS:
            self.preset_combo.append(key, _(label))
        self.preset_combo.set_active_id("")
        self.preset_combo.set_tooltip_text(_("Point de départ tout prêt ; ne change ni la couleur, "
                                             "ni la répartition des flocons."))
        self.preset_combo.connect("changed", self._on_preset)
        sbox.pack_start(self.preset_combo, True, True, 0)
        rbtn = Gtk.Button(label=_("Réinitialiser"))
        rbtn.set_tooltip_text(_("Revenir aux réglages d'origine du greffon"))
        rbtn.connect("clicked", self._on_reset)
        sbox.pack_start(rbtn, False, False, 0)
        left.pack_start(sbox, False, False, 0)

        frame = Gtk.Frame()
        self.area = Gtk.DrawingArea()
        self.area.set_size_request(self.PREVIEW_W, self.PREVIEW_H)
        self.area.connect("draw", self._on_draw)
        frame.add(self.area)
        left.pack_start(frame, True, True, 0)

        pbox = Gtk.Box(spacing=6)
        self.play_btn = Gtk.Button(label=_("⏸ Pause"))
        self.play_btn.set_tooltip_text(_("Arrêter ou relancer l'aperçu animé"))
        self.play_btn.connect("clicked", self._on_play)
        pbox.pack_start(self.play_btn, False, False, 0)
        self.frame_label = Gtk.Label(xalign=0)
        pbox.pack_start(self.frame_label, True, True, 0)
        left.pack_start(pbox, False, False, 0)

        self.status = Gtk.Label(xalign=0)
        self.status.set_line_wrap(True)
        self.status.set_max_width_chars(60)
        left.pack_start(self.status, False, False, 0)

        nb = Gtk.Notebook()
        nb.set_size_request(400, -1)
        box.pack_start(nb, False, False, 0)

        g = self._page(nb, _("Flocons"))
        self._combo(g, _("Forme"), "forme", core.FORMES,
                    _("Ronds et doux, cristaux à six branches, ou un mélange des deux."))
        self._slider(g, _("Taille (%)"), "taille", core.TAILLE_MIN, core.TAILLE_MAX, 0.1, 1,
                     _("Diamètre des flocons du premier plan, en % du petit côté de l'image ; "
                       "ceux du fond sont plus petits selon la Profondeur."))
        self._slider(g, _("Quantité"), "densite", core.DENSITE_MIN, core.DENSITE_MAX, 1, 0,
                     _("Nombre de flocons pour 100 000 pixels d'image (un carré de 316 × 316)."))
        self._slider(g, _("Douceur du bord (%)"), "flou", 0, 100, 1, 0,
                     _("0 : flocons nets. 100 : flocons très flous. Le premier plan est "
                       "en plus adouci selon la Profondeur."))
        self._color(g, _("Couleur"), "couleur")
        self._slider(g, _("Opacité (%)"), "opacite", 0, 100, 1, 0,
                     _("Opacité des flocons du premier plan ; ceux du fond sont plus pâles."))

        g = self._page(nb, _("Mouvement"))
        self._title(g, _("Vitesse et profondeur"))
        self._slider(g, _("Temps de chute (s)"), "chute", core.CHUTE_MIN, core.CHUTE_MAX, 0.1, 1,
                     _("Temps qu'il faut à un flocon du premier plan pour traverser l'image, "
                       "de haut en bas. Plus il est long, plus la neige tombe lentement. "
                       "Les plans plus lointains tombent plus lentement encore."))
        self._slider(g, _("Profondeur (%)"), "profondeur", 0, 100, 1, 0,
                     _("Effet de profondeur (parallaxe) : plus il est fort, plus les flocons "
                       "du fond sont petits, pâles et lents, et ceux de devant gros, rapides "
                       "et flous. À 0, tous les flocons sont pareils."))
        self._check(g, _("Régler chaque plan séparément"), "plans_libres",
                    _("Décoché : les trois temps de chute sont calculés à partir du Temps de "
                      "chute et de la Profondeur (affichés ci-dessous). Coché : vous les "
                      "réglez vous-même."))
        aide = _("Temps (s) pour traverser l'image. Plus long = plus lent.")
        self._slider(g, _("Premier plan (s)"), "chute_avant", core.CHUTE_MIN, core.CHUTE_MAX,
                     0.1, 1, _("Gros flocons, devant. ") + aide)
        self._slider(g, _("Plan du milieu (s)"), "chute_milieu", core.CHUTE_MIN, core.CHUTE_MAX,
                     0.1, 1, _("Flocons moyens. ") + aide)
        self._slider(g, _("Arrière-plan (s)"), "chute_fond", core.CHUTE_MIN, core.CHUTE_MAX,
                     0.1, 1, _("Petits flocons pâles, au fond. ") + aide)
        self._title(g, _("Trajectoire"))
        self._slider(g, _("Vent"), "vent", -100, 100, 1, 0,
                     _("Négatif : vers la gauche. Positif : vers la droite. 100 : chute à 45°."))
        self._slider(g, _("Tourbillon (%)"), "tourbillon", 0, 100, 1, 0,
                     _("Balancement des flocons de gauche à droite pendant leur chute."))
        self._slider(g, _("Répartition"), "graine", 0, core.GRAINE_MAX, 1, 0,
                     _("Numéro de tirage : un autre nombre place les flocons autrement."))
        hb = Gtk.Box(spacing=4)
        tirage = Gtk.Button(label=_("🎲 Nouveau tirage"))
        tirage.set_tooltip_text(_("Placer les flocons autrement, sans rien changer d'autre"))
        tirage.connect("clicked", self._on_tirage)
        hb.pack_start(tirage, False, False, 0)
        self._row(g, "", hb)

        g = self._page(nb, _("Animation"))
        self._slider(g, _("Durée d'une image (ms)"), "delai", core.DELAI_MIN, core.DELAI_MAX, 10, 0,
                     _("80 ms donne environ 12 images par seconde. Plus court : chute plus "
                       "fluide, mais plus d'images et un fichier plus lourd."))
        self._note(g, _("Le nombre d'images est calculé : la boucle dure au moins le temps de "
                        "chute du plan le plus lent, pour s'enchaîner sans saut."))
        self._combo(g, _("Fond"), "source", core.SOURCES,
                    _("Image fixe : la neige tombe sur l'image telle qu'elle s'affiche.\n"
                      "Animation existante : chaque calque est une image de l'animation, "
                      "la neige est ajoutée à chacune."))
        self._note(g, _("Le choix « Animation existante » demande une image à plusieurs calques."))
        self._check(g, _("Neige seulement dans la sélection"), "zone",
                    _("Les flocons n'apparaissent que dans la zone sélectionnée "
                      "(par exemple le ciel)."))
        self._note(g, _("Faites une sélection avant de lancer le greffon pour limiter la neige."))
        self._check(g, _("Lire l'animation à la fin"), "lecture",
                    _("Ouvre Filtres ▸ Animation ▸ Lecture sur l'image créée. Avec beaucoup "
                      "d'images, elle met du temps à s'ouvrir : l'aperçu de cette fenêtre "
                      "montre déjà l'animation."))

        self._show_plan_times()
        self._update_sensitivity()
        self.dlg.show_all()
        self._refresh()
        self._start_play()

    def _page(self, nb, title):
        g = Gtk.Grid(column_spacing=8, row_spacing=8, margin=10)
        g.row = 0
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.add(g)
        nb.append_page(sw, Gtk.Label(label=title))
        return g

    # ------------------------------------------------------ constructeurs
    def _row(self, g, label, widget, key=None):
        lab = Gtk.Label(label=label, xalign=0)
        g.attach(lab, 0, g.row, 1, 1)
        g.attach(widget, 1, g.row, 1, 1)
        if key:
            self.rows[key] = (lab, widget)
        g.row += 1

    def _title(self, g, text):
        lab = Gtk.Label(xalign=0)
        lab.set_markup("<b>" + GLib.markup_escape_text(text) + "</b>")
        g.attach(lab, 0, g.row, 2, 1)
        g.row += 1

    def _note(self, g, text):
        lab = Gtk.Label(xalign=0)
        lab.set_markup("<small>" + GLib.markup_escape_text(text) + "</small>")
        lab.set_line_wrap(True)
        lab.set_max_width_chars(46)
        g.attach(lab, 0, g.row, 2, 1)
        g.row += 1

    def _slider(self, g, label, key, lo, hi, step, digits=0, tip=None):
        adj = Gtk.Adjustment(value=self.p[key], lower=lo, upper=hi,
                             step_increment=step, page_increment=step * 10)
        hb = Gtk.Box(spacing=4)
        sc = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=adj,
                       digits=digits, draw_value=False, hexpand=True)
        sc.set_size_request(160, -1)
        sp = Gtk.SpinButton(adjustment=adj, digits=digits, width_chars=6)
        hb.pack_start(sc, True, True, 0)
        hb.pack_start(sp, False, False, 0)
        if tip:
            hb.set_tooltip_text(tip)
        integer = isinstance(core.DEFAULTS[key], int) and not isinstance(core.DEFAULTS[key], bool)
        adj.connect("value-changed", lambda a: self._set(
            key, int(round(a.get_value())) if integer else round(a.get_value(), 2)))
        self.widgets[key] = ("adj", adj)
        self._row(g, label, hb, key)

    def _combo(self, g, label, key, choices, tip=None):
        cb = Gtk.ComboBoxText()
        for k, lab in choices:
            cb.append(k, _(lab))
        cb.set_active_id(self.p[key])
        if tip:
            cb.set_tooltip_text(tip)
        cb.connect("changed", lambda w: w.get_active_id() and self._set(key, w.get_active_id()))
        self.widgets[key] = ("combo", cb)
        self._row(g, label, cb, key)

    def _check(self, g, label, key, tip=None):
        cb = Gtk.CheckButton(label=label)
        cb.set_active(bool(self.p[key]))
        if tip:
            cb.set_tooltip_text(tip)
        cb.connect("toggled", lambda w: self._set(key, w.get_active()))
        self.widgets[key] = ("check", cb)
        g.attach(cb, 0, g.row, 2, 1)
        self.rows[key] = (cb,)
        g.row += 1

    def _color(self, g, label, key):
        b = Gtk.ColorButton.new_with_rgba(rgba_to_gdk(self.p[key]))
        b.set_use_alpha(True)
        b.set_tooltip_text(_("Couleur des flocons (blanc par défaut)"))
        b.connect("color-set", lambda w: self._set(
            key, [w.get_rgba().red, w.get_rgba().green, w.get_rgba().blue, w.get_rgba().alpha]))
        self.widgets[key] = ("color", b)
        self._row(g, label, b, key)

    # ------------------------------------------------------------ réglages
    def _set(self, key, value):
        if self.loading:
            return
        self.p[key] = value
        if key == "source" and value == "anim":
            self._load_frames()
        self._show_plan_times()
        self._update_sensitivity()
        self._changed()

    def _load_frames(self):
        """Lit les calques de l'animation source au moment où on les demande, en le disant."""
        frames = self.images_anim
        if not isinstance(frames, LazyFrames) or frames.frames is not None:
            return
        self.status.set_text(_("Lecture des %d calques de l'animation…") % len(frames))
        win = self.dlg.get_window()
        if win is not None:
            win.set_cursor(Gdk.Cursor.new_from_name(win.get_display(), "wait"))
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        try:
            frames._load()
        finally:
            if win is not None:
                win.set_cursor(None)

    def _show_plan_times(self):
        """Plans liés : les trois temps de chute calculés sont affichés (grisés) et retenus,
        pour que cocher « Régler chaque plan séparément » parte de ce qu'on voit."""
        if self.p["plans_libres"]:
            return
        temps = core.plan_times(self.p)
        self.loading = True
        try:
            for c in ("avant", "milieu", "fond"):
                v = min(core.CHUTE_MAX, temps[c])
                self.p["chute_" + c] = v
                if "chute_" + c in self.widgets:
                    self.widgets["chute_" + c][1].set_value(v)
        finally:
            self.loading = False

    def _update_sensitivity(self):
        """Un réglage sans effet est grisé, pas caché."""
        for w in self.rows.get("source", ()):
            w.set_sensitive(self.nb_layers > 1)
        for w in self.rows.get("zone", ()):
            w.set_sensitive(self.mask is not None)
        libres = bool(self.p["plans_libres"])
        for w in self.rows.get("chute", ()):
            w.set_sensitive(not libres)
        for c in ("chute_avant", "chute_milieu", "chute_fond"):
            for w in self.rows.get(c, ()):
                w.set_sensitive(libres)

    def _sync_widgets(self):
        self.loading = True
        try:
            for key, (kind, w) in self.widgets.items():
                if kind == "adj":
                    w.set_value(self.p[key])
                elif kind == "combo":
                    w.set_active_id(self.p[key])
                elif kind == "check":
                    w.set_active(bool(self.p[key]))
                elif kind == "color":
                    w.set_rgba(rgba_to_gdk(self.p[key]))
        finally:
            self.loading = False
        self._show_plan_times()
        self._update_sensitivity()
        self._changed()

    def _on_preset(self, combo):
        key = combo.get_active_id()
        if key:
            self.p = core.apply_preset(self.p, key)
            self._sync_widgets()

    def _on_reset(self, _btn):
        keep = {k: self.p[k] for k in ("source",)}      # le fond dépend de l'image, pas du goût
        self.p = core.normalize(keep)
        self.preset_combo.set_active_id("")
        self._sync_widgets()

    def _on_tirage(self, _btn):
        self.widgets["graine"][1].set_value((self.p["graine"] * 7919 + 104729) % core.GRAINE_MAX)

    # ------------------------------------------------------------- aperçu
    def backgrounds(self):
        return self.images_anim if self.p["source"] == "anim" else [self.fond_fixe]

    def frames_count(self):
        """Nombre d'images réellement créées : de quoi laisser tomber le plan le plus lent,
        arrondi au multiple des images de l'animation source."""
        return core.frames_needed(self.p, len(self.backgrounds()))

    def _changed(self):
        if self.timer:
            GLib.source_remove(self.timer)
        self.timer = GLib.timeout_add(self.DELAI_MS, self._refresh)

    def prepare(self):
        n = self.frames_count()
        key = geometry_key(self.p, n)
        if key != self.prep_key:
            self.prep = core.prepare(self.p, self.size[0], self.size[1], n)
            self.prep_key = key
        return self.prep

    def _refresh(self):
        self.timer = None
        try:
            prep = self.prepare()
            txt = core.summary(prep, self.p)
            if len(self.backgrounds()) > 1:
                txt += "\n" + _("Nombre d'images arrondi à un multiple des %d images de "
                                "l'animation.") % len(self.backgrounds())
            if prep["info"]["message"]:
                txt += "\n⚠ " + prep["info"]["message"]
            self.status.set_text(txt)
        except Exception as e:
            log_error("aperçu")
            self.prep = None
            self.status.set_text(_("Erreur : %s: %s") % (type(e).__name__, e))
        self._start_play()
        self.area.queue_draw()
        return False

    def _start_play(self):
        if self.play_timer:
            GLib.source_remove(self.play_timer)
            self.play_timer = None
        if self.playing:
            self.play_timer = GLib.timeout_add(int(self.p["delai"]), self._tick)

    def _tick(self):
        if self.prep is not None:
            self.frame = (self.frame + 1) % self.prep["n"]
            self.area.queue_draw()
        return True

    def _on_play(self, _btn):
        self.playing = not self.playing
        self.play_btn.set_label(_("⏸ Pause") if self.playing else _("▶ Lecture"))
        self._start_play()

    def _background_for(self, i, pw, ph):
        bgs = self.backgrounds()
        k = i % len(bgs)
        key = (self.p["source"], k, pw, ph)
        s = self.small.get(key)
        if s is None:
            if len(self.small) > 400:
                self.small.clear()
            s = scaled(bgs[k], pw, ph)
            self.small[key] = s
        return s

    def _on_draw(self, area, cr):
        aw, ah = area.get_allocated_width(), area.get_allocated_height()
        checkerboard(cr, aw, ah)
        if self.prep is None:
            return
        w, h = self.size
        s = min((aw - 12) / float(w), (ah - 12) / float(h))
        pw, ph = max(1, int(w * s)), max(1, int(h * s))
        i = self.frame % self.prep["n"]
        try:
            bg = self._background_for(i, pw, ph)
            mask = self.mask if self.p["zone"] else None
            surf = core.draw_frame(self.prep, self.p, i, pw, ph, bg, mask, self.sprites)
        except Exception as e:
            log_error("dessin de l'aperçu")
            self.status.set_text(_("Erreur : %s: %s") % (type(e).__name__, e))
            return
        cr.set_source_surface(surf, (aw - pw) // 2, (ah - ph) // 2)
        cr.paint()
        self.frame_label.set_text(_("Image %d / %d") % (i + 1, self.prep["n"]))

    def stop(self):
        for attr in ("timer", "play_timer"):
            t = getattr(self, attr)
            if t:
                GLib.source_remove(t)
                setattr(self, attr, None)

    def run(self):
        resp = self.dlg.run()
        self.stop()
        self.dlg.destroy()
        return resp == Gtk.ResponseType.OK


# --------------------------------------------------------------------------
# Fenêtre de progression : l'animation se construit sous les yeux
# --------------------------------------------------------------------------
class Progression:
    VIGNETTE = 360

    def __init__(self, n, size):
        self.n = n
        self.cancelled = False
        self.surf = None
        self.t0 = time.time()
        w, h = size
        s = min(self.VIGNETTE / float(w), 220 / float(h), 1.0)
        self.tw, self.th = max(1, int(w * s)), max(1, int(h * s))

        self.win = Gtk.Window(title=_(NOM) + _(" — création"))
        self.win.set_modal(True)
        self.win.set_keep_above(True)
        self.win.set_position(Gtk.WindowPosition.CENTER)
        self.win.set_deletable(False)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=12)
        self.win.add(box)
        self.area = Gtk.DrawingArea()
        self.area.set_size_request(self.tw, self.th)
        self.area.connect("draw", self._on_draw)
        box.pack_start(self.area, False, False, 0)
        self.label = Gtk.Label(label=_("Préparation…"), xalign=0)
        box.pack_start(self.label, False, False, 0)
        self.bar = Gtk.ProgressBar(show_text=True)
        box.pack_start(self.bar, False, False, 0)
        bb = Gtk.Box()
        self.btn = Gtk.Button(label=_("_Annuler"), use_underline=True)
        self.btn.connect("clicked", self._on_cancel)
        bb.pack_end(self.btn, False, False, 0)
        box.pack_start(bb, False, False, 0)
        self.win.connect("delete-event", lambda *a: self._on_cancel() or True)
        self.win.show_all()
        self.pump()

    def _on_cancel(self, *_a):
        self.cancelled = True
        self.label.set_text(_("Annulation…"))

    def _on_draw(self, area, cr):
        checkerboard(cr, self.tw, self.th)
        if self.surf is not None:
            cr.set_source_surface(self.surf, 0, 0)
            cr.paint()

    def pump(self):
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)

    VIGNETTE_PAS = 0.15          # s entre deux mises à jour de la vignette (réduire coûte)

    def step(self, i, surf, text):
        """Montre l'image i (0 à n-1) qui vient d'être créée. Lève Annule si demandé."""
        maintenant = time.time()
        if surf is not None and (maintenant - getattr(self, "t_vignette", 0) >= self.VIGNETTE_PAS
                                 or i + 1 >= self.n):
            self.surf = scaled(surf, self.tw, self.th)
            self.t_vignette = maintenant
        frac = (i + 1) / float(self.n)
        self.bar.set_fraction(frac)
        ecoule = time.time() - self.t0
        reste = ecoule / frac - ecoule if frac > 0 else 0
        self.bar.set_text("%d %%" % round(frac * 100))
        self.label.set_text(_("%s — encore environ %d s") % (text, round(reste)) if i + 1 < self.n
                            else text)
        self.area.queue_draw()
        self.pump()
        if self.cancelled:
            raise Annule()

    def close(self):
        self.win.destroy()
        self.pump()


class SansFenetre:
    """Même interface que Progression, pour les appels en script : barre de GIMP seulement."""

    def __init__(self, n, size):
        self.n = n

    def step(self, i, surf, text):
        try:
            Gimp.progress_update((i + 1) / float(self.n))
        except Exception:
            pass

    def close(self):
        pass


# --------------------------------------------------------------------------
# Construction de l'animation
# --------------------------------------------------------------------------
def build_frames(target, prep, p, backgrounds, mask, progress, position=0, chrono=None):
    """
    Ajoute les n images de l'animation dans `target`, au premier niveau, à `position`.
    L'image 1 finit en bas de la pile, comme l'attendent la lecture et l'export GIF de GIMP.
    chrono : dictionnaire où cumuler le temps de calcul, d'écriture et de la fenêtre.
    """
    chrono = {} if chrono is None else chrono
    for k in ("calcul", "écriture", "progression"):
        chrono.setdefault(k, 0.0)
    sprites = core.Sprites()
    w, h = target.get_width(), target.get_height()
    # fond sans transparence -> images sans transparence (la neige n'en ajoute pas)
    alpha = not all(is_opaque(b) for b in backgrounds)
    layers = []
    for i in range(prep["n"]):
        bg = backgrounds[i % len(backgrounds)]
        t0 = time.time()
        surf = core.draw_frame(prep, p, i, w, h, bg, mask, sprites)
        t1 = time.time()
        layers.append(write_layer(target, surf, frame_name(i, p["delai"]), position, alpha))
        t2 = time.time()
        progress.step(i, surf, _("Image %d sur %d") % (i + 1, prep["n"]))
        chrono["calcul"] += t1 - t0
        chrono["écriture"] += t2 - t1
        chrono["progression"] += time.time() - t2
    return layers


def run_playback(image):
    """Ouvre la lecture d'animation de GIMP sur l'image (facultatif)."""
    proc = Gimp.get_pdb().lookup_procedure("plug-in-animationplay")
    if proc is None:
        raise RuntimeError(_("la procédure plug-in-animationplay est introuvable"))
    cfg = proc.create_config()
    cfg.set_property("run-mode", Gimp.RunMode.INTERACTIVE)
    cfg.set_property("image", image)
    try:
        cfg.set_core_object_array("drawables", top_layers(image)[:1])
    except Exception:
        pass
    proc.run(cfg)


def find_source(params):
    """Image d'origine d'une animation déjà créée : encore ouverte, sinon rechargée du disque."""
    sid = params.get("_src_id")
    if sid:
        try:
            img = Gimp.Image.get_by_id(int(sid))
            if img is not None and img.is_valid():
                return img, False
        except Exception:
            pass
    path = params.get("_src_file") or ""
    if path and os.path.isfile(path):
        img = Gimp.file_load(Gimp.RunMode.NONINTERACTIVE, Gio.File.new_for_path(path))
        if img is not None:
            return img, True
    return None, False


# --------------------------------------------------------------------------
# Greffon
# --------------------------------------------------------------------------
class ChuteDeNeige(Gimp.PlugIn):
    def do_query_procedures(self):
        return [PROC]

    def do_set_i18n(self, name):
        return False

    def do_create_procedure(self, name):
        proc = Gimp.ImageProcedure.new(self, name, Gimp.PDBProcType.PLUGIN, self.run, None)
        proc.set_image_types("RGB*, GRAY*, INDEXED*")
        proc.set_sensitivity_mask(Gimp.ProcedureSensitivityMask.DRAWABLE |
                                  Gimp.ProcedureSensitivityMask.DRAWABLES |
                                  Gimp.ProcedureSensitivityMask.NO_DRAWABLES)
        proc.set_menu_label(_("Chute de _neige…"))
        proc.add_menu_path("<Image>/Filters/Animation/")
        proc.set_documentation(
            _("Animation de neige qui tombe, en boucle"),
            _("Crée une nouvelle image animée où la neige tombe sur l'image (ou sur chaque image "
              "d'une animation existante). L'original n'est pas modifié. Relancer le greffon sur "
              "l'animation créée permet d'en changer les réglages."),
            name)
        proc.set_attribution("Miguel", "Miguel", "2026")
        proc.add_string_argument("settings", _("_Réglages"),
                                 _("Réglages au format JSON (vide : derniers réglages utilisés)"),
                                 "", GObject.ParamFlags.READWRITE)
        return proc

    def run(self, procedure, run_mode, image, drawables, config, run_data):
        def fail(msg):
            return procedure.new_return_values(Gimp.PDBStatusType.EXECUTION_ERROR,
                                               GLib.Error(_(NOM) + " : " + msg))

        interactive = run_mode == Gimp.RunMode.INTERACTIVE

        # ---- animation déjà créée par le greffon -> mode modification
        stored = read_parasite(image)
        source, loaded = image, False
        if stored is not None:
            try:
                source, loaded = find_source(stored)
            except Exception:
                log_error("recherche de l'image d'origine")
                source = None
            if source is None:
                save_json(LAST_FILE, public(core.normalize(stored)))
                return fail(_("l'image d'origine de cette animation est introuvable (fermée sans "
                              "avoir été enregistrée). Ouvrez-la et relancez le greffon dessus : "
                              "les réglages de cette animation y seront repris."))
            params = dict(stored)
        else:
            params = load_json(LAST_FILE, {})
            if not isinstance(params, dict):
                params = {}

        # ---- lecture de l'image d'origine (jamais modifiée)
        try:
            names = [l.get_name() for l in top_layers(source)]
            if stored is None:
                params["source"] = core.guess_source_mode(names, image_filename(source))
                if params["source"] == "anim":
                    d = core.parse_delay(names[-1] if names else "")
                    if d:
                        params["delai"] = d
            if not interactive:
                extra = config.get_property("settings")
                if extra:
                    params.update(json.loads(extra))
            p = core.normalize(params)
            if len(names) < 2:
                p["source"] = "fixe"
            w, h = source.get_width(), source.get_height()
            t_lecture = time.time()
            fond_fixe = read_backgrounds(source, "fixe")[0]
            if len(names) > 1 and (p["source"] == "anim" or (interactive and loaded)):
                images_anim = read_backgrounds(source, "anim")
            elif len(names) > 1 and interactive:
                # lu seulement si l'utilisateur choisit « Animation existante »
                src = source
                images_anim = LazyFrames(lambda: read_backgrounds(src, "anim"), len(names))
            else:
                images_anim = [fond_fixe]
            mask = read_selection_mask(source)
            src_name = image_filename(source) or (_("image n° %s") % source.get_id())
            durees = [("démarrage", t_lecture - T_DEBUT), ("lecture", time.time() - t_lecture),
                      ("taille", "%dx%d" % (w, h)), ("calques", len(names))]
        except Exception as e:
            log_error("lecture de l'image")
            return fail(_("lecture de l'image impossible (%s: %s).") % (type(e).__name__, e))
        finally:
            if loaded and source is not None:
                try:
                    source.delete()             # image rechargée du disque pour l'occasion
                except Exception:
                    pass

        # ---- réglages : fenêtre ou arguments
        prep = None
        try:
            if interactive:
                t_fen = time.time()
                dlg = Dialogue((w, h), p, fond_fixe, images_anim, mask,
                               src_name if stored is not None else None)
                durees.append(("fenêtre", time.time() - t_fen))
                if not dlg.run():
                    return procedure.new_return_values(Gimp.PDBStatusType.CANCEL, GLib.Error())
                p = core.normalize(public(dlg.p))
                n = dlg.frames_count()
                if dlg.prep is not None and dlg.prep_key == geometry_key(p, n):
                    prep = dlg.prep             # la validation reprend le calcul de l'aperçu
            backgrounds = images_anim if p["source"] == "anim" else [fond_fixe]
            n = core.frames_needed(p, len(backgrounds))
            if prep is None:
                prep = core.prepare(p, w, h, n)
            if not p["zone"]:
                mask = None
        except Exception as e:
            log_error("préparation")
            return fail("%s: %s" % (type(e).__name__, e))
        save_json(LAST_FILE, public(p))

        # ---- construction, avec la fenêtre de progression
        try:
            Gimp.progress_init(_(NOM) + "…")
        except Exception:
            pass
        try:
            progress = Progression(n, (w, h)) if interactive else SansFenetre(n, (w, h))
        except Exception:
            log_error("fenêtre de progression")
            progress = SansFenetre(n, (w, h))

        edit = stored is not None
        if edit:
            target = image
            old = [l for l in top_layers(image) if is_frame(l)]
            image.undo_group_start()                    # la modification se défait en une étape
            try:
                position = min(image.get_item_position(l) for l in old) if old else 0
                build_frames(image, prep, p, backgrounds, mask, progress, position)
                for l in old:
                    image.remove_layer(l)
            except Annule:
                progress.close()
                self._remove_new(image, old)
                image.undo_group_end()
                Gimp.displays_flush()
                return procedure.new_return_values(Gimp.PDBStatusType.CANCEL, GLib.Error())
            except Exception as e:
                log_error("modification de l'animation")
                progress.close()
                self._remove_new(image, old)
                image.undo_group_end()
                Gimp.displays_flush()
                return fail("%s: %s" % (type(e).__name__, e))
        else:
            target = Gimp.Image.new(w, h, Gimp.ImageBaseType.RGB)
            try:
                target.undo_disable()                   # image neuve : rien à y annuler
                t_crea = time.time()
                chrono = {}
                build_frames(target, prep, p, backgrounds, mask, progress, 0, chrono)
                durees += [("images", prep["n"]), ("création", time.time() - t_crea)]
                durees += [("dont " + k, v) for k, v in chrono.items()]
                target.undo_enable()
            except Annule:
                progress.close()
                target.delete()
                return procedure.new_return_values(Gimp.PDBStatusType.CANCEL, GLib.Error())
            except Exception as e:
                log_error("création de l'animation")
                progress.close()
                try:
                    target.delete()
                except Exception:
                    pass
                return fail("%s: %s" % (type(e).__name__, e))
        progress.close()

        # ---- finition : une erreur n'annule pas l'animation déjà créée
        warnings = []

        def step(label, func):
            try:
                func()
            except Exception as e:
                log_error(label)
                warnings.append("%s : %s: %s" % (label, type(e).__name__, e))

        keep = dict(p)
        keep["_date"] = datetime.datetime.now().strftime("%d/%m/%Y %H:%M")
        if edit:
            keep["_src_id"] = stored.get("_src_id")
            keep["_src_file"] = stored.get("_src_file", "")
        else:
            keep["_src_id"] = image.get_id()
            keep["_src_file"] = image_filename(image)
        step(_("enregistrement des réglages (animation modifiable)"),
             lambda: write_parasite(target, keep))
        if edit:
            image.undo_group_end()
        else:
            t_aff = time.time()
            step(_("affichage de l'animation"), lambda: Gimp.Display.new(target))
            Gimp.displays_flush()
            durees.append(("affichage", time.time() - t_aff))
        Gimp.displays_flush()
        log_times(durees)
        if p["lecture"] and interactive:
            step(_("lecture de l'animation"), lambda: run_playback(target))
        if warnings:
            Gimp.message(_(NOM) + _(" — animation créée, mais :") + "\n• " +
                         "\n• ".join(warnings) + "\n\n" +
                         _("Détails : %s dans le dossier de profil GIMP.") % LOG_FILE)
        return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, GLib.Error())

    # --- en mode modification, une annulation ou une erreur retire ce qui a été ajouté
    @staticmethod
    def _remove_new(image, old):
        for l in top_layers(image):
            if is_frame(l) and l not in old:
                try:
                    image.remove_layer(l)
                except Exception:
                    pass


Gimp.main(ChuteDeNeige.__gtype__, sys.argv)
