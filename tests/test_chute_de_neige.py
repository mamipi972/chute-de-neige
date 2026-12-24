# -*- coding: utf-8 -*-
"""
Tests de « Chute de neige », sans GIMP.

    python3 -m unittest discover -s tests -t tests              moteur seul
    xvfb-run -a python3 -m unittest discover -s tests -t tests  moteur + greffon + fenêtre

Les tests du greffon demandent PyGObject et GTK 3 ; ceux de la fenêtre, un
écran réel ou virtuel. Ils sont sautés, en le disant, quand cela manque.
"""
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

import cairo

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import chute_de_neige_core as core  # noqa: E402

core.LANGUE = "fr"      # les tests lisent les textes français, quelle que soit la machine

try:
    import faux_gimp
    PROFIL = tempfile.mkdtemp(prefix="faux-profil-gimp-")
    greffon, Gimp = faux_gimp.charger("chute-de-neige.py", PROFIL)
    from gi.repository import GLib, Gtk
    RAISON = None
except Exception as e:  # noqa: BLE001 — PyGObject ou GTK 3 absents
    greffon = None
    RAISON = "PyGObject / GTK 3 indisponibles (%s)" % e

ECRAN = greffon is not None and Gtk.init_check(sys.argv)[0] if greffon else False


# --------------------------------------------------------------------------
# Outils
# --------------------------------------------------------------------------
def octets(surf):
    """Pixels d'une surface, sans le bourrage de fin de ligne."""
    surf.flush()
    w, h, stride = surf.get_width(), surf.get_height(), surf.get_stride()
    raw = bytes(surf.get_data())
    return b"".join(raw[y * stride:y * stride + w * 4] for y in range(h))


def fond_uni(w, h, rgb=(0.8, 0.1, 0.1)):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    c = cairo.Context(s)
    c.set_source_rgb(*rgb)
    c.paint()
    s.flush()
    return s


def rgba_uni(w, h, rgba):
    return bytes(rgba) * (w * h)


def masque(w, h, gauche):
    """Surface A8 : opaque sur la moitié gauche si gauche, sinon vide."""
    s = cairo.ImageSurface(cairo.FORMAT_A8, w, h)
    if gauche:
        c = cairo.Context(s)
        c.rectangle(0, 0, w // 2, h)
        c.fill()
    s.flush()
    return s


def images(n, delai=150, **autres):
    """Réglages qui donnent exactement n images (plans tous au même temps de chute)."""
    d = dict({"chute": round(n * delai / 1000.0, 2), "profondeur": 0.0, "delai": delai,
              "plans_libres": False}, **autres)
    assert core.frames_needed(d) == n, (n, core.frames_needed(d))
    return d


def neige_seule(prep, p, i, w, h, mask=None):
    """Alpha des flocons sur fond transparent."""
    return octets(core.draw_frame(prep, p, i, w, h, None, mask))[3::4]


# --------------------------------------------------------------------------
# Moteur
# --------------------------------------------------------------------------
class Reglages(unittest.TestCase):
    def test_reglages_complets_et_bornes(self):
        p = core.normalize({"chute": 9999, "densite": -5, "vent": 300, "couleur": [2, -1, 0.5, 1],
                            "forme": "triangle", "inconnu": 1, "_date": "x"})
        self.assertEqual(set(p) - {"_date"}, set(core.DEFAULTS))
        self.assertEqual(p["chute"], core.CHUTE_MAX)
        self.assertEqual(p["densite"], core.DENSITE_MIN)
        self.assertEqual(p["vent"], 100.0)
        self.assertEqual(p["couleur"], [1.0, 0.0, 0.5, 1.0])
        self.assertEqual(p["forme"], core.DEFAULTS["forme"])
        self.assertEqual(p["_date"], "x")

    def test_mauvais_type_ignore(self):
        p = core.normalize({"taille": "grande", "zone": "oui", "couleur": "blanc"})
        self.assertEqual(p["taille"], core.DEFAULTS["taille"])
        self.assertEqual(p["zone"], core.DEFAULTS["zone"])
        self.assertEqual(p["couleur"], core.DEFAULTS["couleur"])

    def test_entiers_restent_entiers(self):
        p = core.normalize({"delai": 80.6, "chute_avant": 2.444, "graine": 7.2,
                            "chute_fond": 0.1, "vitesse_avant": 5, "images": 30})
        self.assertEqual((p["delai"], p["chute_avant"], p["graine"]), (81, 2.44, 7))
        self.assertEqual(p["chute_fond"], core.CHUTE_MIN)
        self.assertNotIn("vitesse_avant", p, "anciennes clés écartées sans planter")
        self.assertNotIn("images", p)
        self.assertIsInstance(p["delai"], int)

    def test_temps_par_plan_par_defaut_coherents(self):
        """Les temps « libres » d'origine sont ceux que donnent les plans liés d'origine."""
        d = core.normalize({})
        self.assertEqual({c: d["chute_" + c] for c in ("avant", "milieu", "fond")},
                         core.plan_times(d))

    def test_forme_par_defaut_ronds_doux(self):
        self.assertEqual(core.DEFAULTS["forme"], "doux")
        self.assertEqual(core.apply_preset(core.normalize({}), "douce")["forme"], "doux")

    def test_modeles_dans_les_bornes_sans_toucher_couleur_graine_source(self):
        base = core.normalize({"couleur": [0.2, 0.4, 1, 1], "graine": 42, "source": "anim"})
        for cle, _nom, valeurs in core.PRESETS:
            p = core.apply_preset(base, cle)
            for k, v in valeurs.items():
                self.assertEqual(p[k], core.normalize({k: v})[k], (cle, k))
            self.assertEqual((p["couleur"], p["graine"], p["source"]),
                             ([0.2, 0.4, 1, 1], 42, "anim"), cle)

    def test_modeles_sans_saccade_sur_image_courante(self):
        for cle, _nom, _v in core.PRESETS:
            p = core.apply_preset(core.normalize({}), cle)
            self.assertNotIn("saccader", core.prepare(p, 1280, 720)["info"]["message"], cle)

    def test_nombre_images_multiple_de_la_source(self):
        self.assertEqual(core.frames_for_source(24, 1), 24)
        self.assertEqual(core.frames_for_source(24, 5), 25)
        self.assertEqual(core.frames_for_source(24, 6), 24)
        self.assertEqual(core.frames_for_source(10, 200), 200)

    def test_delai_et_type_de_source(self):
        self.assertEqual(core.parse_delay("Image 3 (120ms) (replace)"), 120)
        self.assertEqual(core.parse_delay("Fond"), None)
        self.assertEqual(core.guess_source_mode(["Fond"], "x.gif"), "fixe")
        self.assertEqual(core.guess_source_mode(["a", "b"], "/tmp/x.GIF"), "anim")
        self.assertEqual(core.guess_source_mode(["Frame 1 (80ms)", "Frame 2"], "x.png"), "anim")
        self.assertEqual(core.guess_source_mode(["Ciel", "Maison"], "x.xcf"), "fixe")


class Trajectoires(unittest.TestCase):
    def setUp(self):
        self.p = core.normalize(images(12, vent=40.0, forme="melange"))
        self.prep = core.prepare(self.p, 320, 200)

    def test_boucle_parfaite(self):
        n = self.prep["n"]
        a, b = core.positions(self.prep, 0), core.positions(self.prep, n)
        self.assertEqual(len(a), len(b))
        for (x0, y0, *_r0), (x1, y1, *_r1) in zip(a, b):
            self.assertAlmostEqual(x0, x1, places=6)
            self.assertAlmostEqual(y0, y1, places=6)
        self.assertEqual(neige_seule(self.prep, self.p, 0, 320, 200),
                         neige_seule(self.prep, self.p, n, 320, 200))

    def test_raccord_invisible(self):
        """Entre deux images consécutives, aucun flocon visible ne saute plus loin qu'un pas normal."""
        p = core.normalize({"plans_libres": True, "chute_avant": 0.7, "chute_milieu": 1.5,
                            "chute_fond": 1.9, "vent": 70.0, "tourbillon": 80.0})
        prep = core.prepare(p, 300, 200)
        hv, n = prep["hv"], prep["n"]
        for i in range(n):
            for f, (xa, ya, r, *_a), (xb, yb, *_b) in zip(prep["flocons"], core.positions(prep, i),
                                                         core.positions(prep, i + 1)):
                visible = -r <= ya <= 200 + r and -r <= yb <= 200 + r
                if visible:
                    dy = yb - ya
                    self.assertGreater(dy, 0, "un flocon visible remonte")
                    self.assertAlmostEqual(dy, f["k"] * f["hv"] / n, places=6)

    def test_les_images_different(self):
        self.assertNotEqual(neige_seule(self.prep, self.p, 0, 320, 200),
                            neige_seule(self.prep, self.p, 1, 320, 200))

    def test_meme_graine_meme_neige_autre_graine_autre_neige(self):
        a = core.prepare(self.p, 320, 200)
        self.assertEqual(core.positions(a, 3), core.positions(self.prep, 3))
        q = dict(self.p, graine=self.p["graine"] + 1)
        self.assertNotEqual(core.positions(core.prepare(q, 320, 200), 3), core.positions(a, 3))

    def test_vent_pousse_du_bon_cote(self):
        for vent, signe in ((60.0, 1), (-60.0, -1)):
            p = core.normalize({"vent": vent, "tourbillon": 0.0})
            prep = core.prepare(p, 300, 200)
            dx = [b[0] - a[0] for a, b in zip(core.positions(prep, 0), core.positions(prep, 1))
                  if b[1] > a[1]]                     # flocons qui n'ont pas fait le tour
            self.assertGreater(signe * sum(dx) / len(dx), 0.1)

    def test_densite_proportionnelle_a_la_surface(self):
        n1 = core.prepare(self.p, 400, 300)["info"]["nombre"]
        n2 = core.prepare(self.p, 800, 600)["info"]["nombre"]
        self.assertAlmostEqual(n2 / float(n1), 4.0, delta=0.5)

    def test_plafond_de_flocons_dit(self):
        prep = core.prepare(core.normalize({"densite": 200.0}), 4000, 3000)
        self.assertEqual(prep["info"]["nombre"], core.NB_FLOCONS_MAX)
        self.assertIn("plafonnée", prep["info"]["message"])

    def test_saccade_signalee(self):
        prep = core.prepare(core.normalize({"plans_libres": True, "chute_avant": 0.5,
                                            "chute_fond": 2.0, "delai": 200}), 400, 300)
        self.assertIn("saccader", prep["info"]["message"])
        self.assertEqual(core.prepare(core.normalize({}), 400, 300)["info"]["message"], "")

    def test_nombre_images_impose(self):
        prep = core.prepare(core.normalize({}), 100, 100, 150)
        self.assertEqual(prep["n"], 150)


class Profondeur(unittest.TestCase):
    """Trois plans : chacun son temps de chute exact, sa taille, sa pâleur et sa douceur."""

    def setUp(self):
        self.p = core.normalize({"plans_libres": True, "chute_avant": 2.0, "chute_milieu": 3.0,
                                 "chute_fond": 5.0, "profondeur": 80.0, "tourbillon": 0.0})
        self.prep = core.prepare(self.p, 400, 300)

    def temps(self, plan):
        """Temps (s) mis par les flocons du plan pour parcourir la hauteur de référence."""
        n, hv = self.prep["n"], self.prep["hv"]
        dys = [b[1] - a[1] for f, a, b in zip(self.prep["flocons"], core.positions(self.prep, 0),
                                              core.positions(self.prep, 1))
               if f["plan"] == plan and b[1] > a[1]]
        par_image = sum(dys) / len(dys)
        return hv / par_image * self.p["delai"] / 1000.0

    def test_chaque_plan_a_son_temps_de_chute(self):
        self.assertAlmostEqual(self.temps("avant"), 2.0, places=4)
        self.assertAlmostEqual(self.temps("milieu"), 3.0, places=4)
        self.assertAlmostEqual(self.temps("fond"), 5.0, places=4)

    def test_boucle_assez_longue_pour_le_plan_le_plus_lent(self):
        self.assertEqual(self.prep["n"], int(math.ceil(5.0 * 1000 / self.p["delai"])))
        self.assertEqual(self.prep["info"]["temps"], {"avant": 2.0, "milieu": 3.0, "fond": 5.0})

    def test_plans_lies_la_vitesse_suit_la_taille(self):
        """Parallaxe : rapport des vitesses = rapport des tailles, entre fond et premier plan."""
        p = core.normalize({"chute": 3.0, "profondeur": 57.0, "tourbillon": 0.0})
        t = core.plan_times(p)
        self.assertEqual(t["avant"], 3.0)
        self.assertGreater(t["milieu"], t["avant"])
        self.assertGreater(t["fond"], t["milieu"])
        prep = core.prepare(p, 400, 300)
        moy = {c: sum(f["r"] for f in prep["flocons"] if f["plan"] == c) /
               len([f for f in prep["flocons"] if f["plan"] == c]) for c in ("fond", "avant")}
        self.assertAlmostEqual(moy["fond"] / moy["avant"], t["avant"] / t["fond"], delta=0.05)
        self.assertEqual(core.plan_times(dict(p, profondeur=0.0)),
                         {"fond": 3.0, "milieu": 3.0, "avant": 3.0})

    def test_avant_plus_gros_plus_opaque_et_plus_flou_que_le_fond(self):
        def moyenne(plan, cle):
            v = [f[cle] for f in self.prep["flocons"] if f["plan"] == plan]
            return sum(v) / len(v)
        self.assertGreater(moyenne("avant", "r"), moyenne("milieu", "r"))
        self.assertGreater(moyenne("milieu", "r"), moyenne("fond", "r"))
        self.assertGreater(moyenne("avant", "alpha"), moyenne("fond", "alpha"))
        self.assertGreater(core.flou_plan(self.p, 1.0), core.flou_plan(self.p, 0.0))
        self.assertEqual(core.flou_plan(dict(self.p, profondeur=0.0), 1.0),
                         core.flou_plan(dict(self.p, profondeur=0.0), 0.0))

    def test_densite_visible_identique_quelle_que_soit_la_vitesse(self):
        """Un plan plus rapide passe plus de temps hors champ : on y met plus de flocons."""
        def visibles(t_fond):
            p = core.normalize({"plans_libres": True, "chute_fond": t_fond, "chute_milieu": 4.0,
                                "chute_avant": 4.0, "graine": 5})
            prep = core.prepare(p, 600, 400, 50)
            tot = 0
            for i in range(0, prep["n"], 4):
                tot += sum(1 for f, (x, y, *_r) in zip(prep["flocons"], core.positions(prep, i))
                           if f["plan"] == "fond" and 0 <= x < 600 and 0 <= y < 400)
            return tot
        self.assertAlmostEqual(visibles(2.5) / float(visibles(4.0)), 1.0, delta=0.15)

    def test_profondeur_nulle_meme_taille_partout(self):
        p = core.normalize({"profondeur": 0.0})
        tailles = {round(f["r"], 6) for f in core.prepare(p, 300, 200)["flocons"]}
        self.assertEqual(len(tailles), 1)

    def test_animation_lourde_signalee(self):
        p = core.normalize({"plans_libres": True, "chute_avant": 2.0, "chute_milieu": 5.0,
                            "chute_fond": 13.0})
        prep = core.prepare(p, 300, 200)
        self.assertGreater(prep["n"], core.IMAGES_LOURD)
        self.assertIn("seront lents", prep["info"]["message"])
        self.assertNotIn("seront lents", core.prepare(core.normalize({}), 300, 200)["info"]["message"])

    def test_effet_inverse_signale(self):
        p = core.normalize({"plans_libres": True, "chute_avant": 5.0, "chute_fond": 2.0})
        self.assertIn("inversé", core.prepare(p, 300, 200)["info"]["message"])

    def test_limite_d_images_signalee(self):
        p = core.normalize({"chute": 15.0, "profondeur": 100.0, "delai": 20})
        prep = core.prepare(p, 300, 200)
        self.assertEqual(prep["n"], core.IMAGES_MAX)
        self.assertIn("limitée", prep["info"]["message"])
        self.assertLess(prep["info"]["temps"]["fond"], core.plan_times(p)["fond"])

    def test_resume(self):
        txt = core.summary(self.prep, self.p)
        self.assertIn("%d flocons" % self.prep["info"]["nombre"], txt)
        self.assertIn("(%d images)" % self.prep["n"], txt)
        self.assertEqual(sum(self.prep["info"]["plans"].values()), self.prep["info"]["nombre"])


class Langue(unittest.TestCase):
    def test_detection(self):
        d = core.detect_language
        self.assertEqual(d({"LANGUAGE": "fr_FR:en"}), "fr")
        self.assertEqual(d({"LANGUAGE": "en_GB", "LANG": "fr_FR.UTF-8"}), "en")
        self.assertEqual(d({"LANG": "fr_CA.UTF-8"}), "fr")
        self.assertEqual(d({"LANG": "de_DE.UTF-8"}), "en", "autre langue : anglais")
        self.assertEqual(d({"LANG": "C"}), "en")
        self.assertEqual(d({}), "en")

    def test_chaque_texte_a_sa_traduction(self):
        """Tout texte passé à _() (et chaque libellé de liste) a sa version anglaise."""
        import ast
        textes = set()
        for nom in ("chute-de-neige.py", "chute_de_neige_core.py"):
            with open(os.path.join(RACINE, nom), encoding="utf-8") as f:
                arbre = ast.parse(f.read())
            for n in ast.walk(arbre):
                if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "_"
                        and n.args and isinstance(n.args[0], ast.Constant)):
                    textes.add(n.args[0].value)
        textes |= {lab for _k, lab, _v in core.PRESETS}
        textes |= {lab for _k, lab in core.FORMES + core.SOURCES}
        textes.add("Chute de neige")
        manquants = sorted(textes - set(core.EN))
        self.assertEqual(manquants, [], "sans traduction anglaise")
        self.assertEqual(sorted(set(core.EN) - textes), [], "traductions qui ne servent plus")

    def test_formats_identiques(self):
        """Mêmes %d / %s dans les deux langues : sinon le texte plante à l'affichage."""
        import re
        for fr, en in core.EN.items():
            self.assertEqual(re.findall(r"%[a-z%]", fr), re.findall(r"%[a-z%]", en), fr)

    def test_anglais_quand_demande(self):
        ancien = core.LANGUE
        try:
            core.LANGUE = "en"
            prep = core.prepare(core.normalize({}), 200, 100)
            self.assertIn("flakes", core.summary(prep, core.normalize({})))
            self.assertIn("3.0", core.nombre(3.0))
            core.LANGUE = "fr"
            self.assertIn("flocons", core.summary(prep, core.normalize({})))
            self.assertEqual(core.nombre(3.0), "3,0")
        finally:
            core.LANGUE = ancien


class Rendu(unittest.TestCase):
    def test_taille_demandee_et_fond_conserve_hors_flocons(self):
        p = core.normalize({"densite": 5.0})
        prep = core.prepare(p, 200, 120)
        fond = fond_uni(200, 120)
        img = octets(core.draw_frame(prep, p, 0, 200, 120, fond))
        self.assertEqual(len(img), 200 * 120 * 4)
        ref = octets(fond)
        identiques = sum(1 for k in range(0, len(img), 4) if img[k:k + 4] == ref[k:k + 4])
        self.assertGreater(identiques, 0.8 * 200 * 120, "la neige ne recouvre pas tout le fond")
        self.assertLess(identiques, 200 * 120, "il y a bien de la neige")

    def test_la_neige_est_de_la_couleur_choisie(self):
        p = core.normalize({"couleur": [0.0, 0.0, 1.0, 1.0], "flou": 0.0, "taille": 4.0,
                            "opacite": 100.0, "profondeur": 0.0})
        prep = core.prepare(p, 200, 200)
        px = octets(core.draw_frame(prep, p, 0, 200, 200))
        bleus = [px[k:k + 4] for k in range(0, len(px), 4) if px[k + 3] == 255]
        self.assertTrue(bleus)
        for b, g, r, _a in bleus:
            self.assertEqual((r, g), (0, 0))
            self.assertEqual(b, 255)

    def test_selection_respectee(self):
        p = core.normalize({"densite": 120.0})
        prep = core.prepare(p, 200, 100)
        alpha = neige_seule(prep, p, 0, 200, 100, masque(200, 100, True))
        droite = [alpha[y * 200 + x] for y in range(100) for x in range(101, 200)]
        gauche = [alpha[y * 200 + x] for y in range(100) for x in range(0, 99)]
        self.assertEqual(max(droite), 0, "rien hors de la sélection")
        self.assertGreater(max(gauche), 0)
        self.assertEqual(max(neige_seule(prep, p, 0, 200, 100, masque(200, 100, False))), 0)

    def test_apercu_reduit_meme_neige(self):
        """L'aperçu est le même dessin réduit : la neige occupe la même part de l'image."""
        p = core.normalize({"taille": 3.0, "densite": 30.0})
        prep = core.prepare(p, 800, 400)
        grand = neige_seule(prep, p, 2, 800, 400)
        petit = neige_seule(prep, p, 2, 200, 100)
        part_g = sum(grand) / (255.0 * len(grand))
        part_p = sum(petit) / (255.0 * len(petit))
        self.assertAlmostEqual(part_p / part_g, 1.0, delta=0.25)

    def test_cas_limites(self):
        for w, h in ((1, 1), (3, 500), (500, 3)):
            p = core.normalize({})
            prep = core.prepare(p, w, h)
            self.assertEqual(core.draw_frame(prep, p, 0, w, h).get_width(), w)

    def test_duree_raisonnable_grande_image(self):
        p = core.apply_preset(core.normalize({}), "tempete")
        prep = core.prepare(p, 1920, 1080)
        t = time.time()
        core.draw_frame(prep, p, 0, 1920, 1080, fond_uni(1920, 1080), None, core.Sprites())
        self.assertLess(time.time() - t, 5.0)

    def test_ligne_de_commande(self):
        d = tempfile.mkdtemp()
        try:
            r = subprocess.run([sys.executable, os.path.join(RACINE, "chute_de_neige_core.py"),
                                "--taille", "80x50", d, "--reglages", json.dumps(images(6))],
                               capture_output=True, text=True, timeout=60,
                               env=dict(os.environ, LANGUAGE="fr_FR"))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(sorted(os.listdir(d))[-1], "image_006.png")
            self.assertIn("6 images", r.stdout)
        finally:
            shutil.rmtree(d)


# --------------------------------------------------------------------------
# Greffon, par la doublure
# --------------------------------------------------------------------------
def lancer(image, mode=None, **arguments):
    proc = greffon.ChuteDeNeige().do_create_procedure(greffon.PROC)
    return proc.run_func(proc, mode if mode is not None else Gimp.RunMode.NONINTERACTIVE, image,
                         image.get_selected_layers(), faux_gimp.FauxConfig(**arguments), None)


def nouvelles_images(avant):
    return [im for im in faux_gimp.IMAGES[avant:] if not im.deleted]


ROUGE = (200, 20, 20, 255)


@unittest.skipIf(greffon is None, RAISON)
class Greffon(unittest.TestCase):
    def setUp(self):
        global PROFIL
        PROFIL = tempfile.mkdtemp(prefix="faux-profil-gimp-")
        faux_gimp._PROFIL[0] = PROFIL
        del faux_gimp.MESSAGES[:]
        del faux_gimp.HORS_GROUPE[:]
        faux_gimp.FICHIERS.clear()
        faux_gimp.PROCS_PDB.clear()

    def test_enregistrement(self):
        proc = greffon.ChuteDeNeige().do_create_procedure(greffon.PROC)
        self.assertEqual(proc.name, "plug-in-chute-de-neige")
        self.assertEqual(proc.menu_paths, ["<Image>/Filters/Animation/"])
        self.assertIn("INDEXED", proc.image_types)
        self.assertIn("settings", proc.arguments)
        self.assertTrue(proc.menu_label.endswith("…"))

    def test_nouvelle_animation_original_intact(self):
        image, calque = faux_gimp.image_avec_calque(rgba_uni(60, 40, ROUGE), 60, 40)
        avant_octets = bytes(calque.buffer.data)
        n0 = len(faux_gimp.IMAGES)
        st, err = lancer(image, settings=json.dumps(images(8, delai=90, densite=150.0)))
        self.assertEqual(st, Gimp.PDBStatusType.SUCCESS, err)
        self.assertEqual(bytes(calque.buffer.data), avant_octets, "original intact")
        self.assertEqual(image.layers, [calque])
        self.assertEqual(image.undo_groups, 0, "rien n'est fait dans l'image d'origine")
        anim = nouvelles_images(n0)
        self.assertEqual(len(anim), 1, "une seule nouvelle image, la copie de fusion est supprimée")
        anim = anim[0]
        self.assertEqual((anim.w, anim.h), (60, 40))
        noms = [l.name for l in anim.layers]
        self.assertEqual(len(noms), 8)
        self.assertEqual(noms[-1], "Chute de neige : image 01 (90ms) (replace)", "image 1 en bas")
        self.assertEqual(noms[0], "Chute de neige : image 08 (90ms) (replace)")
        self.assertEqual(anim.displayed, 1)
        self.assertTrue(anim.undo_enabled)
        self.assertEqual(faux_gimp.MESSAGES, [])
        # chaque image : le fond rouge, et de la neige
        for l in anim.layers:
            px = l.buffer.bgra()
            self.assertEqual(l.buffer.fmt, "R'G'B' u8", "fond opaque : format natif sans alpha")
            couleurs = {px[k:k + 4] for k in range(0, len(px), 4)}
            self.assertIn(bytes((20, 20, 200, 255)), couleurs)      # BGRA du rouge
            self.assertGreater(len(couleurs), 1)
        self.assertNotEqual(anim.layers[0].buffer.bgra(), anim.layers[1].buffer.bgra())
        # réglages gardés dans l'image animée, en ASCII, avec la trace de l'origine
        par = anim.get_parasite(greffon.PARASITE)
        brut = bytes(par.get_data())
        brut.decode("ascii")
        gardes = json.loads(brut)
        self.assertEqual(gardes["_src_id"], image.get_id())
        self.assertEqual(gardes["delai"], 90)
        # derniers réglages dans le profil, sans clé privée
        with open(os.path.join(PROFIL, greffon.LAST_FILE), encoding="utf-8") as f:
            dernier = json.load(f)
        self.assertEqual(dernier["delai"], 90)
        self.assertFalse([k for k in dernier if k.startswith("_")])

    def test_calques_caches_ignores_en_image_fixe(self):
        image, calque = faux_gimp.image_avec_calque(rgba_uni(30, 20, ROUGE), 30, 20)
        cache = faux_gimp.FauxLayer(image, "Caché", 30, 20, rgba_uni(30, 20, (0, 255, 0, 255)))
        cache.visible = False
        image.insert_layer(cache, None, 0)
        n0 = len(faux_gimp.IMAGES)
        st, err = lancer(image, settings=json.dumps(images(4, densite=1.0)))
        self.assertEqual(st, Gimp.PDBStatusType.SUCCESS, err)
        px = nouvelles_images(n0)[0].layers[0].buffer.bgra()
        self.assertNotIn(bytes((0, 255, 0, 255)), {px[k:k + 4] for k in range(0, len(px), 4)})

    def test_animation_existante(self):
        image = faux_gimp.FauxImage(20, 10)
        couleurs = [(255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255)]
        for k, c in enumerate(couleurs):        # insertion en haut : image 1 finit en bas
            image.insert_layer(faux_gimp.FauxLayer(image, "Frame %d (120ms)" % (k + 1), 20, 10,
                                                   rgba_uni(20, 10, c)), None, 0)
        image.set_selected_layers([image.layers[0]])
        n0 = len(faux_gimp.IMAGES)
        st, err = lancer(image, settings=json.dumps({"chute": 0.8, "profondeur": 0.0,
                                                     "densite": 1.0}))
        self.assertEqual(st, Gimp.PDBStatusType.SUCCESS, err)
        anim = nouvelles_images(n0)[0]
        self.assertEqual(len(anim.layers), 9, "0,8 s / 120 ms = 7 images, portées à 9 : multiple de 3")
        self.assertIn("(120ms)", anim.layers[0].name, "durée reprise de l'animation")
        for k, l in enumerate(reversed(anim.layers)):
            r, g, b, _a = couleurs[k % 3]
            px = l.buffer.bgra()
            self.assertIn(bytes((b, g, r, 255)), {px[j:j + 4] for j in range(0, len(px), 4)}, k)

    def test_selection_respectee(self):
        w, h = 40, 20
        image, calque = faux_gimp.image_avec_calque(rgba_uni(w, h, ROUGE), w, h)
        image.select(bytes([255 if x < w // 2 else 0 for _y in range(h) for x in range(w)]))
        n0 = len(faux_gimp.IMAGES)
        st, err = lancer(image, settings=json.dumps(images(4, densite=200.0, taille=5.0)))
        self.assertEqual(st, Gimp.PDBStatusType.SUCCESS, err)
        anim = nouvelles_images(n0)[0]
        rouge = bytes((20, 20, 200, 255))
        neige_a_gauche = False
        for l in anim.layers:
            px = l.buffer.bgra()
            for y in range(h):
                for x in range(w // 2 + 1, w):
                    k = (y * w + x) * 4
                    self.assertEqual(px[k:k + 4], rouge, "pas de neige hors sélection")
                for x in range(0, w // 2 - 1):
                    k = (y * w + x) * 4
                    neige_a_gauche |= px[k:k + 4] != rouge
        self.assertTrue(neige_a_gauche)
        self.assertFalse(image.selection_empty, "la sélection de l'utilisateur reste là")

    def test_zone_decochee_neige_partout(self):
        w, h = 40, 20
        image, _c = faux_gimp.image_avec_calque(rgba_uni(w, h, ROUGE), w, h)
        image.select(bytes([255 if x < w // 2 else 0 for _y in range(h) for x in range(w)]))
        n0 = len(faux_gimp.IMAGES)
        lancer(image, settings=json.dumps(images(4, densite=200.0, taille=5.0, zone=False)))
        px = nouvelles_images(n0)[0].layers[0].buffer.bgra()
        droite = {px[(y * w + x) * 4:(y * w + x) * 4 + 4] for y in range(h) for x in range(w // 2 + 1, w)}
        self.assertGreater(len(droite), 1)

    def _animation(self, w=30, h=20, **reglages):
        image, calque = faux_gimp.image_avec_calque(rgba_uni(w, h, ROUGE), w, h)
        n0 = len(faux_gimp.IMAGES)
        st, err = lancer(image, settings=json.dumps(images(6, **reglages)))
        self.assertEqual(st, Gimp.PDBStatusType.SUCCESS, err)
        return image, nouvelles_images(n0)[0]

    def test_modification_sur_place(self):
        image, anim = self._animation()
        texte = faux_gimp.FauxLayer(anim, "Joyeux Noël", 30, 20)      # ajouté par l'utilisateur
        anim.insert_layer(texte, None, 0)
        anciens = list(anim.layers[1:])
        n0 = len(faux_gimp.IMAGES)
        st, err = lancer(anim, settings=json.dumps(images(10, delai=50)))
        self.assertEqual(st, Gimp.PDBStatusType.SUCCESS, err)
        self.assertEqual(nouvelles_images(n0), [], "pas de nouvelle image : modifiée sur place")
        self.assertIs(anim.layers[0], texte, "les calques de l'utilisateur restent, à leur place")
        self.assertEqual(len(anim.layers), 11)
        self.assertTrue(all(not l.valid for l in anciens), "anciennes images retirées")
        self.assertEqual(anim.layers[-1].name, "Chute de neige : image 01 (50ms) (replace)")
        self.assertEqual(anim.undo_groups, 1, "une seule étape d'annulation")
        self.assertEqual(anim.undo_depth, 0, "groupe refermé")
        self.assertEqual(faux_gimp.HORS_GROUPE, [])
        self.assertEqual(json.loads(bytes(anim.get_parasite(greffon.PARASITE).get_data()))["delai"], 50)
        self.assertEqual(json.loads(bytes(anim.get_parasite(greffon.PARASITE).get_data()))["_src_id"],
                         image.get_id())

    def test_modification_origine_fermee_rechargee_du_disque(self):
        image, anim = self._animation()
        chemin = "/photos/sapin.png"
        par = json.loads(bytes(anim.get_parasite(greffon.PARASITE).get_data()))
        par["_src_file"] = chemin
        greffon.write_parasite(anim, par)
        image.deleted = True                                    # l'image d'origine est fermée
        faux_gimp.FICHIERS[chemin] = lambda: faux_gimp.image_avec_calque(
            rgba_uni(30, 20, (0, 0, 255, 255)), 30, 20)[0]
        reel = os.path.isfile
        try:
            greffon.os.path.isfile = lambda p: p == chemin or reel(p)
            n0 = len(faux_gimp.IMAGES)
            st, err = lancer(anim, settings='{"densite": 1}')
        finally:
            greffon.os.path.isfile = reel
        self.assertEqual(st, Gimp.PDBStatusType.SUCCESS, err)
        self.assertEqual(nouvelles_images(n0), [], "l'image rechargée est refermée")
        px = anim.layers[0].buffer.bgra()
        self.assertIn(bytes((255, 0, 0, 255)), {px[k:k + 4] for k in range(0, len(px), 4)})

    def test_modification_origine_introuvable(self):
        image, anim = self._animation()
        avant = [l.name for l in anim.layers]
        image.deleted = True
        st, err = lancer(anim)
        self.assertEqual(st, Gimp.PDBStatusType.EXECUTION_ERROR)
        self.assertIn("Ouvrez-la et relancez", str(err))
        self.assertEqual([l.name for l in anim.layers], avant, "rien n'a changé")
        self.assertEqual(anim.undo_groups, 0)
        with open(os.path.join(PROFIL, greffon.LAST_FILE), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["chute"], 0.9, "réglages repris au prochain lancement")

    def test_echec_sans_trace(self):
        image, calque = faux_gimp.image_avec_calque(rgba_uni(10, 10, ROUGE), 10, 10)
        calque.visible = False
        n0 = len(faux_gimp.IMAGES)
        st, err = lancer(image)
        self.assertEqual(st, Gimp.PDBStatusType.EXECUTION_ERROR)
        self.assertIn("aucun calque visible", str(err))
        self.assertEqual(nouvelles_images(n0), [], "aucune image laissée")
        self.assertTrue(os.path.isfile(os.path.join(PROFIL, greffon.LOG_FILE)))

    def test_echec_pendant_la_creation_sans_trace(self):
        image, calque = faux_gimp.image_avec_calque(rgba_uni(10, 10, ROUGE), 10, 10)
        n0 = len(faux_gimp.IMAGES)
        reel = greffon.core.draw_frame
        etat = {"n": 0}

        def casse(*a, **k):
            etat["n"] += 1
            if etat["n"] == 3:
                raise MemoryError("plus de mémoire")
            return reel(*a, **k)
        greffon.core.draw_frame = casse
        try:
            st, err = lancer(image, settings=json.dumps(images(6)))
        finally:
            greffon.core.draw_frame = reel
        self.assertEqual(st, Gimp.PDBStatusType.EXECUTION_ERROR)
        self.assertIn("MemoryError", str(err))
        self.assertEqual(nouvelles_images(n0), [])

    def test_finition_ratee_garde_l_animation(self):
        image, calque = faux_gimp.image_avec_calque(rgba_uni(10, 10, ROUGE), 10, 10)
        n0 = len(faux_gimp.IMAGES)
        reel = Gimp.Parasite.new

        def refuse(*a):
            raise RuntimeError("parasite refusé")
        Gimp.Parasite.new = refuse
        try:
            st, err = lancer(image, settings=json.dumps(images(4)))
        finally:
            Gimp.Parasite.new = reel
        self.assertEqual(st, Gimp.PDBStatusType.SUCCESS, err)
        self.assertEqual(len(nouvelles_images(n0)[0].layers), 4)
        self.assertEqual(len(faux_gimp.MESSAGES), 1)
        self.assertIn("parasite refusé", faux_gimp.MESSAGES[0])
        with open(os.path.join(PROFIL, greffon.LOG_FILE), encoding="utf-8") as f:
            self.assertIn("parasite refusé", f.read())

    def test_lecture_de_gimp_desactivee_par_defaut(self):
        self.assertFalse(core.DEFAULTS["lecture"])

    def test_calque_unique_lu_sans_copier_l_image(self):
        image, calque = faux_gimp.image_avec_calque(rgba_uni(30, 20, ROUGE), 30, 20)
        del faux_gimp.DUPLICATIONS[:]
        st, err = lancer(image, settings=json.dumps(images(4)))
        self.assertEqual(st, Gimp.PDBStatusType.SUCCESS, err)
        self.assertEqual(faux_gimp.DUPLICATIONS, [], "photo simple : aucune copie de l'image")

    def test_copie_et_fusion_quand_il_le_faut(self):
        for regle in ("opacite", "plusieurs", "mode", "masque"):
            image, calque = faux_gimp.image_avec_calque(rgba_uni(30, 20, ROUGE), 30, 20)
            if regle == "opacite":
                calque.opacity = 50.0
            elif regle == "mode":
                calque.mode = Gimp.LayerMode.MULTIPLY
            elif regle == "masque":
                calque.mask = object()
            else:
                image.insert_layer(faux_gimp.FauxLayer(image, "Texte", 30, 20), None, 0)
            del faux_gimp.DUPLICATIONS[:]
            st, err = lancer(image, settings=json.dumps(images(4)))
            self.assertEqual(st, Gimp.PDBStatusType.SUCCESS, err)
            self.assertEqual(len(faux_gimp.DUPLICATIONS), 1, regle)

    def test_images_sans_transparence_si_le_fond_est_opaque(self):
        image, calque = faux_gimp.image_avec_calque(rgba_uni(20, 10, ROUGE), 20, 10)
        n0 = len(faux_gimp.IMAGES)
        lancer(image, settings=json.dumps(images(4)))
        self.assertEqual({l.type for l in nouvelles_images(n0)[0].layers},
                         {Gimp.ImageType.RGB_IMAGE})
        image, calque = faux_gimp.image_avec_calque(rgba_uni(20, 10, (200, 20, 20, 120)), 20, 10)
        n0 = len(faux_gimp.IMAGES)
        lancer(image, settings=json.dumps(images(4)))
        self.assertEqual({l.type for l in nouvelles_images(n0)[0].layers},
                         {Gimp.ImageType.RGBA_IMAGE}, "fond transparent : la transparence reste")

    def test_formats_natifs_de_gimp(self):
        """Opaque : lecture et écriture au format propre de GIMP, sans conversion de couleurs."""
        cas = [("RVBA opaque", 4, rgba_uni(20, 10, ROUGE), "R'G'B'A u8"),
               ("RVB", 3, bytes((200, 20, 20)) * 200, "R'G'B' u8")]
        for nom, canaux, octets_, attendu in cas:
            image = faux_gimp.FauxImage(20, 10)
            calque = faux_gimp.FauxLayer(image, "Photo", 20, 10)
            calque.buffer = faux_gimp.FauxBuffer(20, 10, canaux, octets_)
            image.insert_layer(calque, None, 0)
            image.set_selected_layers([calque])
            del faux_gimp.LECTURES[:], faux_gimp.ECRITURES[:]
            n0 = len(faux_gimp.IMAGES)
            st, err = lancer(image, settings=json.dumps(images(4, densite=1.0)))
            self.assertEqual(st, Gimp.PDBStatusType.SUCCESS, err)
            self.assertEqual(faux_gimp.LECTURES, [attendu], nom)
            self.assertEqual(set(faux_gimp.ECRITURES), {"R'G'B' u8"}, nom)
            px = nouvelles_images(n0)[0].layers[-1].buffer.bgra()
            self.assertIn(bytes((20, 20, 200, 255)), {px[k:k + 4] for k in range(0, len(px), 4)}, nom)

    def test_chrono_de_la_creation(self):
        cible = faux_gimp.FauxImage(40, 30)
        p = core.normalize(images(4))
        prep = core.prepare(p, 40, 30)
        chrono = {}
        greffon.build_frames(cible, prep, p, [fond_uni(40, 30)], None,
                             greffon.SansFenetre(4, (40, 30)), 0, chrono)
        self.assertEqual(set(chrono), {"calcul", "écriture", "progression"})
        self.assertGreater(chrono["calcul"], 0)
        self.assertGreater(chrono["écriture"], 0)

    def test_transparence_partielle_confiee_a_gimp(self):
        image, calque = faux_gimp.image_avec_calque(rgba_uni(20, 10, (200, 20, 20, 120)), 20, 10)
        del faux_gimp.LECTURES[:], faux_gimp.ECRITURES[:]
        lancer(image, settings=json.dumps(images(4, densite=1.0)))
        self.assertEqual(faux_gimp.LECTURES, ["R'G'B'A u8", "cairo-ARGB32"])
        self.assertEqual(set(faux_gimp.ECRITURES), {"cairo-ARGB32"})

    def test_journal_des_durees(self):
        image, calque = faux_gimp.image_avec_calque(rgba_uni(20, 10, ROUGE), 20, 10)
        for _k in range(greffon.TIME_LINES + 3):
            lancer(image, settings=json.dumps(images(4)))
        with open(os.path.join(PROFIL, greffon.TIME_FILE), encoding="utf-8") as f:
            lignes = f.read().splitlines()
        self.assertEqual(len(lignes), greffon.TIME_LINES, "journal borné")
        for mot in ("démarrage", "lecture", "taille 20x10", "images 4", "création",
                    "dont calcul", "dont écriture", "dont progression", "affichage"):
            self.assertIn(mot, lignes[-1])

    def test_reglages_illisibles(self):
        image, calque = faux_gimp.image_avec_calque(rgba_uni(10, 10, ROUGE), 10, 10)
        st, err = lancer(image, settings="{pas du json")
        self.assertEqual(st, Gimp.PDBStatusType.EXECUTION_ERROR)


# --------------------------------------------------------------------------
# Fenêtre, construite pour de bon
# --------------------------------------------------------------------------
@unittest.skipIf(greffon is None, RAISON)
@unittest.skipUnless(ECRAN, "pas d'écran (lancer avec xvfb-run)")
class Fenetre(unittest.TestCase):
    def setUp(self):
        faux_gimp._PROFIL[0] = tempfile.mkdtemp(prefix="faux-profil-gimp-")
        del faux_gimp.MESSAGES[:]
        faux_gimp.PROCS_PDB.clear()

    def dialogue(self, nb_calques=1, mask=None, **p):
        fond = fond_uni(160, 100)
        anim = [fond_uni(160, 100, (0, k / 4.0, 0)) for k in range(nb_calques)]
        return greffon.Dialogue((160, 100), core.normalize(p), fond, anim, mask)

    def attendre(self, ms=250):
        fin = time.time() + ms / 1000.0
        while time.time() < fin:
            while Gtk.events_pending():
                Gtk.main_iteration_do(False)
            time.sleep(0.01)

    def test_chaque_reglage_a_son_widget(self):
        d = self.dialogue()
        self.assertEqual(set(d.widgets), set(core.DEFAULTS))
        d.widgets["plans_libres"][1].set_active(True)
        d.widgets["chute_milieu"][1].set_value(6.7)
        self.assertAlmostEqual(d.p["chute_milieu"], 6.7)
        d.stop()
        d.dlg.destroy()

    def test_widget_vers_reglage_et_recalcul(self):
        d = self.dialogue()
        d.widgets["densite"][1].set_value(120)
        self.assertEqual(d.p["densite"], 120.0)
        self.assertIsNotNone(d.timer, "recalcul programmé")
        d.widgets["profondeur"][1].set_value(0)
        d.widgets["delai"][1].set_value(100)
        d.widgets["chute"][1].set_value(4.0)
        self.assertEqual(d.p["delai"], 100)
        d.widgets["forme"][1].set_active_id("cristaux")
        self.assertEqual(d.p["forme"], "cristaux")
        self.attendre(400)
        self.assertEqual(d.prep["n"], 40, "4 s / 100 ms")
        d.stop()
        d.dlg.destroy()

    def test_couleur_ne_recalcule_pas_la_geometrie(self):
        d = self.dialogue()
        prep = d.prepare()
        d.p["couleur"] = [1, 0, 0, 1]
        d.p["flou"] = 90.0
        self.assertIs(d.prepare(), prep)
        d.p["vent"] = -50.0
        self.assertIsNot(d.prepare(), prep)
        d.stop()
        d.dlg.destroy()

    def test_modele_et_reinitialisation(self):
        d = self.dialogue(graine=77)
        d.preset_combo.set_active_id("tempete")
        self.assertEqual(d.p["densite"], 160.0)
        self.assertEqual(d.widgets["densite"][1].get_value(), 160.0)
        self.assertEqual(d.p["graine"], 77, "un modèle ne change pas la répartition")
        d._on_reset(None)
        self.assertEqual(public_sans_source(d.p), public_sans_source(core.normalize({})))
        d.stop()
        d.dlg.destroy()

    def test_plans_lies_puis_libres(self):
        d = self.dialogue(chute=3.0, profondeur=57.0)
        attendu = core.plan_times(d.p)
        for c in ("avant", "milieu", "fond"):
            self.assertFalse(d.rows["chute_" + c][1].get_sensitive(), "grisé quand lié")
            self.assertAlmostEqual(d.widgets["chute_" + c][1].get_value(), attendu[c], places=2)
        self.assertTrue(d.rows["chute"][1].get_sensitive())
        d.widgets["plans_libres"][1].set_active(True)
        self.assertTrue(d.rows["chute_fond"][1].get_sensitive())
        self.assertFalse(d.rows["chute"][1].get_sensitive())
        self.assertEqual(core.plan_times(d.p), attendu, "cocher ne change rien à ce qu'on voit")
        d.widgets["chute"][1].set_value(9.0)               # grisé : sans effet
        self.assertEqual(core.plan_times(d.p), attendu)
        d.stop()
        d.dlg.destroy()

    def test_fenetre_en_anglais(self):
        ancien = core.LANGUE
        core.LANGUE = "en"
        try:
            d = self.dialogue()
            textes = []

            def lire(w):
                if isinstance(w, Gtk.Label):
                    textes.append(w.get_text())
                if isinstance(w, Gtk.Container):
                    w.foreach(lire)
            lire(d.dlg)
            self.attendre(300)
            self.assertIn("Fall time (s)", textes)
            self.assertIn("Shape", textes)
            self.assertNotIn("Temps de chute (s)", textes)
            self.assertIn("flakes", d.status.get_text())
            self.assertEqual(d.widgets["forme"][1].get_active_text(), "Soft flakes (round)")
            d.stop()
            d.dlg.destroy()
            self.assertTrue(greffon.frame_name(0, 80).startswith("Snowfall: frame 01"))
        finally:
            core.LANGUE = ancien

    def test_calques_de_l_animation_lus_seulement_a_la_demande(self):
        lus = []

        def charger():
            lus.append(1)
            return [fond_uni(160, 100, (0, k / 4.0, 0)) for k in range(3)]
        lazy = greffon.LazyFrames(charger, 3)
        d = greffon.Dialogue((160, 100), core.normalize({"source": "fixe"}), fond_uni(160, 100),
                             lazy, None)
        self.attendre(300)
        self.assertEqual(lus, [], "image fixe : les calques ne sont pas lus")
        self.assertTrue(d.rows["source"][1].get_sensitive(), "3 calques : le choix reste possible")
        d.widgets["source"][1].set_active_id("anim")
        self.attendre(300)
        self.assertEqual(lus, [1])
        self.assertEqual(d.frames_count() % 3, 0)
        d.stop()
        d.dlg.destroy()

    def test_grises(self):
        d = self.dialogue(nb_calques=1, mask=None)
        self.assertFalse(d.rows["source"][1].get_sensitive())
        self.assertFalse(d.rows["zone"][0].get_sensitive())
        d.stop()
        d.dlg.destroy()
        d = self.dialogue(nb_calques=3, mask=masque(160, 100, True))
        self.assertTrue(d.rows["source"][1].get_sensitive())
        self.assertTrue(d.rows["zone"][0].get_sensitive())
        d.stop()
        d.dlg.destroy()

    def test_apercu_anime_et_pause(self):
        d = self.dialogue(delai=20)
        self.attendre(400)
        self.assertGreater(d.frame, 2, "l'aperçu avance tout seul")
        self.assertIn("/ %d" % d.prep["n"], d.frame_label.get_text())
        d._on_play(None)
        f = d.frame
        self.attendre(200)
        self.assertEqual(d.frame, f, "pause")
        d.stop()
        d.dlg.destroy()

    def test_animation_source_arrondit_le_nombre_d_images(self):
        d = self.dialogue(nb_calques=5, source="anim", **images(24, delai=100))
        self.attendre(300)
        self.assertEqual(d.frames_count(), 25)
        self.assertIn("(25 images)", d.status.get_text())
        self.assertIn("multiple des 5 images", d.status.get_text())
        d.stop()
        d.dlg.destroy()

    def test_erreur_de_calcul_affichee_sans_planter(self):
        d = self.dialogue()
        reel = greffon.core.prepare
        greffon.core.prepare = lambda *a, **k: 1 / 0
        try:
            d.p["vent"] = 33.0
            d._refresh()
        finally:
            greffon.core.prepare = reel
        self.assertIn("ZeroDivisionError", d.status.get_text())
        d.p["vent"] = 34.0
        d._refresh()
        self.assertIn("flocons", d.status.get_text())
        d.stop()
        d.dlg.destroy()

    def test_progression_et_annulation(self):
        pr = greffon.Progression(4, (160, 100))
        pr.step(0, fond_uni(160, 100), "Image 1 sur 4")
        self.assertAlmostEqual(pr.bar.get_fraction(), 0.25)
        pr.btn.clicked()
        with self.assertRaises(greffon.Annule):
            pr.step(1, None, "Image 2 sur 4")
        pr.close()

    def _interactif(self, avant_valider=None, annuler_a=None):
        image, calque = faux_gimp.image_avec_calque(rgba_uni(60, 40, ROUGE), 60, 40)
        lus = []
        faux_gimp.PROCS_PDB["plug-in-animationplay"] = lambda cfg: lus.append(cfg)
        reel_run = greffon.Dialogue.run

        def run_auto(dlg):
            def valider():
                if avant_valider:
                    avant_valider(dlg)
                dlg.dlg.response(Gtk.ResponseType.OK)
                return False
            GLib.timeout_add(150, valider)
            return reel_run(dlg)
        reel_step = greffon.Progression.step

        def step(pr, i, surf, text):
            if annuler_a is not None and i == annuler_a:
                pr.btn.clicked()
            return reel_step(pr, i, surf, text)
        greffon.Dialogue.run = run_auto
        greffon.Progression.step = step
        try:
            n0 = len(faux_gimp.IMAGES)
            res = lancer(image, Gimp.RunMode.INTERACTIVE)
        finally:
            greffon.Dialogue.run = reel_run
            greffon.Progression.step = reel_step
        return res, nouvelles_images(n0), lus

    def test_lancement_interactif_complet(self):
        def regler(dlg):
            dlg.widgets["profondeur"][1].set_value(0)
            dlg.widgets["delai"][1].set_value(200)
            dlg.widgets["chute"][1].set_value(1.0)
            dlg.widgets["lecture"][1].set_active(True)
        (st, err), anims, lus = self._interactif(regler)
        self.assertEqual(st, Gimp.PDBStatusType.SUCCESS, err)
        self.assertEqual(len(anims), 1)
        self.assertEqual(len(anims[0].layers), 5)
        self.assertEqual(len(lus), 1, "la lecture de l'animation est ouverte")

    def test_annulation_pendant_la_creation(self):
        (st, err), anims, lus = self._interactif(annuler_a=2)
        self.assertEqual(st, Gimp.PDBStatusType.CANCEL)
        self.assertEqual(anims, [], "rien n'est laissé")
        self.assertEqual(lus, [])

    def test_lecture_absente_le_dit_sans_perdre_l_animation(self):
        image, calque = faux_gimp.image_avec_calque(rgba_uni(20, 20, ROUGE), 20, 20)
        reel_run = greffon.Dialogue.run

        def run_auto(dlg):
            def valider():
                dlg.widgets["lecture"][1].set_active(True)
                dlg.dlg.response(Gtk.ResponseType.OK)
                return False
            GLib.timeout_add(100, valider)
            return reel_run(dlg)
        greffon.Dialogue.run = run_auto
        try:
            n0 = len(faux_gimp.IMAGES)
            st, err = lancer(image, Gimp.RunMode.INTERACTIVE)
        finally:
            greffon.Dialogue.run = reel_run
        self.assertEqual(st, Gimp.PDBStatusType.SUCCESS, err)
        self.assertEqual(len(nouvelles_images(n0)), 1)
        self.assertEqual(len(faux_gimp.MESSAGES), 1)
        self.assertIn("lecture de l'animation", faux_gimp.MESSAGES[0])


def public_sans_source(p):
    return {k: v for k, v in p.items() if not k.startswith("_") and k != "source"}


if __name__ == "__main__":
    unittest.main()
