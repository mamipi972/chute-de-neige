# Chute de neige — de la neige animée, en relief, pour GIMP 3

*English version: [README.md](README.md)*

Faites tomber de la neige sur n'importe quelle image, en boucle, avec un vrai
effet de profondeur : de gros flocons rapides et flous au premier plan, de
petits flocons pâles et lents au fond. Le greffon crée une **nouvelle image**
animée, prête à être exportée en GIF ou en WebP. L'image d'origine n'est
jamais modifiée. Sans IA, sans rien à installer : on copie un dossier, et
c'est tout.

![Neige en relief sur une carte de vœux](captures/exemple-profondeur.gif)

*Réglages par défaut sur une carte de vœux : les gros flocons du premier plan
tombent en 4 s, les petits flocons pâles du fond en 7 s.*

**Ce qui le distingue**

- **Un vrai relief** : la taille, la vitesse, la pâleur et le flou des
  flocons suivent leur distance, comme dans la réalité (parallaxe).
- **Une boucle parfaite** : la dernière image s'enchaîne sans saut avec la
  première.
- **Un aperçu animé** : la neige tombe dans la fenêtre pendant que vous
  réglez ; ce que vous voyez est ce qui sera créé.
- **Sur une photo ou sur un GIF animé existant**, dans toute l'image ou
  seulement dans une sélection (le ciel, par exemple).
- **Modifiable après coup** : relancez le greffon sur l'animation pour en
  changer les réglages.
- **En français ou en anglais**, selon la langue de GIMP.

![La fenêtre du greffon](captures/fenetre-flocons.png)

![Neige douce](captures/exemple-douce.gif) ![Gros cristaux](captures/exemple-cristaux.gif)

![Tempête](captures/exemple-tempete.gif) ![Neige floue de nuit](captures/exemple-nuit.gif)

*Modèles « Neige douce », « Gros cristaux de Noël », « Tempête de neige » et
« Neige floue de nuit », produits par le greffon sur un décor dessiné pour
l'exemple.*

## Téléchargement

- **Le plus simple** : dans la rubrique
  [Releases](https://github.com/mamipi972/chute-de-neige/releases),
  téléchargez `chute-de-neige-1.3.zip` et décompressez-le. Il contient le
  dossier `chute-de-neige`, déjà au bon nom.
- **Avec le bouton vert « Code ▸ Download ZIP »** : le dossier s'appelle
  `chute-de-neige-main`. Renommez-le **`chute-de-neige`**, sinon GIMP ne
  verra pas le greffon.
- **Avec Git**, directement dans le dossier des greffons :

  ```bash
  git clone https://github.com/mamipi972/chute-de-neige.git
  ```

## Installation

1. Copiez le dossier **`chute-de-neige`** (avec `chute-de-neige.py` et
   `chute_de_neige_core.py` dedans) dans le dossier des greffons de GIMP 3 :
   - **Windows** : `%APPDATA%\GIMP\3.0\plug-ins\` — rien d'autre à faire ;
   - **macOS** : `~/Library/Application Support/GIMP/3.0/plug-ins/`, puis
     dans un terminal :

     ```bash
     chmod +x ~/Library/Application\ Support/GIMP/3.0/plug-ins/chute-de-neige/chute-de-neige.py
     ```

   - **Linux** : `~/.config/GIMP/3.0/plug-ins/`, puis :

     ```bash
     chmod +x ~/.config/GIMP/3.0/plug-ins/chute-de-neige/chute-de-neige.py
     ```

     Avec GIMP 3.0 en Flatpak : `~/.var/app/org.gimp.GIMP/config/GIMP/3.0/plug-ins/`.
     Depuis GIMP 3.2, la version Flatpak utilise elle aussi `~/.config/GIMP/3.2/plug-ins/`.
2. **Chaque version a son propre dossier** : `3.0` pour GIMP 3.0, `3.2` pour
   GIMP 3.2. Un greffon copié pour GIMP 3.0 n'est pas vu par GIMP 3.2 :
   copiez-le aussi dans le dossier `3.2`. Le chemin exact se lit dans
   **Édition ▸ Préférences ▸ Dossiers ▸ Greffons**.
3. Le dossier doit garder le nom **`chute-de-neige`**, celui du script :
   sinon GIMP ne montre pas le greffon.
4. Redémarrez GIMP. Le greffon est dans **Filtres ▸ Animation ▸ Chute de neige…**

### Le greffon n'apparaît pas dans le menu

Vérifiez dans cet ordre :

1. **La version de GIMP** (**Aide ▸ À propos**) : il faut GIMP **3.0 ou
   plus récent**. Le greffon ne fonctionne pas avec GIMP 2.10.
2. **Le nom du dossier** : `chute-de-neige`, exactement comme le script. Un
   dossier `chute-de-neige-main` (bouton « Download ZIP » de GitHub) n'est pas
   vu.
3. **Sous Linux et macOS : le droit d'exécution.** GIMP ignore sans rien dire
   un script qui n'est pas exécutable, et une décompression ou une copie peut
   faire perdre ce droit. Dans un terminal :

   ```bash
   chmod +x ~/.config/GIMP/3.0/plug-ins/chute-de-neige/chute-de-neige.py
   ```

   Adaptez le chemin : `3.2` au lieu de `3.0` pour GIMP 3.2 (y compris en
   Flatpak), ou `~/.var/app/org.gimp.GIMP/config/GIMP/3.0/plug-ins/` pour
   GIMP 3.0 en Flatpak. Puis redémarrez GIMP.
4. **Le bon dossier** : celui qu'indique **Édition ▸ Préférences ▸ Dossiers ▸
   Greffons**.
5. **Python dans GIMP** : **Filtres ▸ Développement ▸ Python-Fu ▸ Console**
   doit exister. Sinon, votre GIMP a été installé sans la prise en charge des
   greffons Python : la version Flatpak l'inclut.
6. **Le message d'erreur** : lancez GIMP depuis un terminal avec
   `gimp --verbose` ; une erreur du greffon s'affiche au démarrage.

## Utilisation

1. Ouvrez une photo, un dessin, ou une animation GIF.
2. *Facultatif* : sélectionnez la zone où la neige doit tomber (le ciel, une
   fenêtre…). Sans sélection, elle tombe sur toute l'image.
3. **Filtres ▸ Animation ▸ Chute de neige…**
4. Choisissez un **modèle**, puis ajustez. L'aperçu **joue l'animation** en
   continu : ce que vous voyez est ce qui sera créé. Le bouton **Pause**
   l'arrête.
5. Cliquez sur **Créer l'animation**. Une fenêtre montre chaque image au
   moment où elle est créée, avec le temps restant et un bouton **Annuler**.
6. La nouvelle image s'ouvre. Pour la revoir en mouvement, utilisez
   **Filtres ▸ Animation ▸ Lecture…**, ou cochez au préalable
   **Lire l'animation à la fin** (décochée par défaut : avec beaucoup
   d'images, la lecture de GIMP met du temps à s'ouvrir).
7. **Fichier ▸ Exporter sous…**, nom en `.gif` (ou `.webp`), puis cochez
   **En tant qu'animation** et **Boucle infinie**. Les durées et le mode
   « remplacer » sont déjà écrits dans le nom de chaque calque : laissez
   cochée l'option qui les utilise.

### Onglet « Flocons »

| Réglage | Rôle |
|---|---|
| **Forme** | Flocons doux (ronds), cristaux étoilés à six branches, ou un mélange. Les cristaux tournent lentement en tombant. |
| **Taille (%)** | Diamètre des flocons du premier plan, en % du petit côté de l'image (de 0,1 à 5). Ceux du milieu et du fond sont plus petits, selon la **Profondeur**. Le résultat est le même quelle que soit la définition de l'image. |
| **Quantité** | Nombre de flocons pour 100 000 pixels d'image. |
| **Douceur du bord (%)** | 0 : flocons nets. 100 : flocons très flous. Le premier plan est en plus adouci selon la **Profondeur**, comme s'il était trop près pour être net. |
| **Couleur** | Blanc par défaut. |
| **Opacité (%)** | Opacité des flocons du premier plan. Ceux du fond sont plus pâles. |

### Onglet « Mouvement »

La neige tombe sur **trois plans** : au **premier plan** de gros flocons
rapides et un peu flous, au **plan du milieu** des flocons moyens, à
l'**arrière-plan** de petits flocons pâles et lents. La moitié des flocons
sont au fond, 30 % au milieu et 20 % devant.

**D'où vient l'impression de profondeur.** Un flocon deux fois plus loin
paraît deux fois plus petit, et il tombe aussi deux fois moins vite à l'écran.
C'est cet accord entre taille et vitesse que l'œil lit comme de la profondeur
(la parallaxe). Si les gros et les petits flocons tombent presque à la même
vitesse, l'image paraît plate, même avec des tailles différentes. C'est
pourquoi, par défaut, le greffon calcule lui-même la vitesse de chaque plan à
partir de sa taille.

| Réglage | Rôle |
|---|---|
| **Temps de chute (s)** | Temps mis par un flocon du **premier plan** pour traverser l'image de haut en bas (de 0,5 à 15 s ; 4 s par défaut). Plus il est long, plus la neige est lente. Les plans du fond tombent plus lentement encore. |
| **Profondeur (%)** | Force de l'effet de profondeur. Elle règle ensemble la taille, la vitesse, la pâleur et le flou des plans : à 57 %, les flocons du fond sont 43 % plus petits et tombent 43 % moins vite que ceux de devant. À 0, tous les flocons sont pareils. |
| **Régler chaque plan séparément** | Décochée (par défaut) : les temps de chute des trois plans sont calculés et affichés en grisé. Cochée : vous réglez vous-même le temps de chute de chaque plan, en partant des valeurs affichées. Si le premier plan tombe moins vite que le fond, la ligne d'état prévient que l'effet est inversé. |
| **Premier plan (s)**, **Plan du milieu (s)**, **Arrière-plan (s)** | Temps de chute de chaque plan. Par défaut 4,0 ; 5,1 ; 7,0 s. |
| **Vent** | Négatif : vers la gauche ; positif : vers la droite. À 100, la neige tombe à 45°. |
| **Tourbillon (%)** | Balancement des flocons de gauche à droite. |
| **Répartition** et **🎲 Nouveau tirage** | Place les flocons autrement sans rien changer d'autre. Le même numéro redonne toujours la même neige. |

### Onglet « Animation »

| Réglage | Rôle |
|---|---|
| **Durée d'une image (ms)** | 80 ms donne environ 12 images par seconde. Plus court : chute plus fluide, mais plus d'images. |
| **Fond** | *Image fixe* : la neige tombe sur l'image telle qu'elle s'affiche (calques visibles fusionnés). *Animation existante* : chaque calque est une image de l'animation, et la neige est ajoutée à chacune. Grisé quand l'image n'a qu'un calque. |
| **Neige seulement dans la sélection** | Grisé s'il n'y a pas de sélection. |
| **Lire l'animation à la fin** | Ouvre **Filtres ▸ Animation ▸ Lecture** sur l'image créée. Décochée par défaut : avec beaucoup d'images, la lecture met du temps à s'ouvrir, et l'aperçu de la fenêtre montre déjà l'animation. |

**Le nombre d'images est calculé.** Pour que la boucle s'enchaîne sans saut,
elle doit durer au moins le temps de chute du plan le plus lent. Avec les
réglages par défaut : 7 s, soit 88 images de 80 ms. Une neige plus lente
donne donc une animation plus longue et un fichier plus lourd. Le maximum est
de 240 images ; au-delà, la ligne d'état le dit et la neige tombe un peu plus
vite que demandé.

La ligne sous l'aperçu donne le nombre de flocons, le temps de chute de
chaque plan, la durée de la boucle et le nombre d'images. Elle prévient
aussi quand la chute risque de saccader et quand la quantité a été
plafonnée.

### Modèles fournis

Neige douce · Quelques flocons · Tempête de neige · Gros cristaux de Noël ·
Neige floue de nuit · Vitrine de Noël (mélange). Un modèle ne change ni la
couleur, ni la répartition des flocons, ni le fond. **Réinitialiser** revient
aux réglages d'origine.

### Ajouter de la neige à un GIF animé

Ouvrez le GIF : GIMP en fait une image où chaque calque est une image de
l'animation. Le greffon le reconnaît (extension `.gif`/`.webp`, ou noms de
calques avec `(…ms)`), choisit **Animation existante** et reprend la durée des
images. Le nombre d'images est porté au multiple suivant du nombre d'images
de l'animation (par exemple 88 → 90 pour une animation de 5 images), pour que
les deux boucles retombent ensemble.

## Langue

La fenêtre, les messages et le nom des calques créés sont **en français si
GIMP est en français, et en anglais sinon** (y compris pour toute autre
langue). Le greffon lit la langue que GIMP transmet à ses greffons. Elle se
choisit dans **Édition ▸ Préférences ▸ Interface**, ou dans la fenêtre de
bienvenue, onglet **Personnaliser**, puis on redémarre GIMP. Le nom du menu
et la fenêtre suivent. Pour modifier une animation, le greffon reconnaît ses
calques dans les deux langues.

![Le menu en français et en anglais](captures/gimp-menu-fr.png)

## Ce que le greffon crée

- Une **nouvelle image**, de la taille de l'image d'origine, en RVB.
- Un calque par image de l'animation, nommé
  `Chute de neige : image 01 (80ms) (replace)`. L'image 1 est en bas de la
  pile, comme l'attendent la lecture et l'export GIF de GIMP.
- La dernière image s'enchaîne sans saut avec la première : chaque flocon
  fait un nombre entier de tours pendant la boucle, et son balancement un
  nombre entier d'allers-retours. Pour qu'un plan tombe exactement au temps
  demandé, son trajet passe un peu plus longtemps hors du cadre, et le plan
  reçoit d'autant plus de flocons : la quantité visible ne change pas.
- L'image d'origine n'est pas modifiée : ni calque, ni sélection, ni historique.

## Modifier une animation déjà créée

Relancez **Filtres ▸ Animation ▸ Chute de neige…** sur l'image animée. Le
greffon retrouve ses réglages (ils sont gardés dans l'image, et dans le
fichier XCF si vous l'enregistrez) et l'image d'origine. Après validation, les
images de neige sont **remplacées sur place** :

- les calques que vous avez ajoutés vous-même (un texte « Joyeux Noël »,
  par exemple) restent à leur place ;
- la modification se défait en une seule fois (**Édition ▸ Annuler**).

L'image d'origine doit être encore ouverte, ou enregistrée dans un fichier
qui n'a pas bougé. Sinon le greffon le dit : ouvrez l'image d'origine et
relancez le greffon dessus, les réglages de l'animation y sont repris.

## Réinitialiser

Le bouton **Réinitialiser** revient aux réglages d'origine. Pour effacer aussi
les derniers réglages mémorisés, supprimez le fichier
`chute-de-neige-last.json` du dossier de profil de GIMP
(`%APPDATA%\GIMP\3.0\`, `~/Library/Application Support/GIMP/3.0/` ou
`~/.config/GIMP/3.0/`).

## Utilisation en script

Depuis **Filtres ▸ Développement ▸ Python-Fu ▸ Console** :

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

Les clés de `settings` sont celles de `DEFAULTS` dans
`chute_de_neige_core.py`. Les clés absentes prennent les derniers réglages
utilisés.

Le moteur se lance aussi sans GIMP, avec Python et pycairo. Il écrit une image
PNG par image de l'animation :

```bash
python3 chute_de_neige_core.py photo.png dossier_sortie --modele tempete
```

## Remarques et limites

- Images RVB, niveaux de gris et indexées (un GIF ouvert est indexé). Le
  résultat est toujours en RVB ; l'export GIF le réduit à 256 couleurs.
- Les flocons sont dessinés, pas simulés : ils ne s'accumulent pas au sol et
  ne contournent pas les objets. Pour qu'ils ne tombent que dans le ciel,
  sélectionnez le ciel.
- Les fonds sont gardés en mémoire pendant la création : une animation
  source très longue et très grande demande beaucoup de mémoire.
- Une neige lente demande beaucoup d'images. Sur une grande image, le GIF
  peut peser plusieurs dizaines de Mo : réduisez l'image
  (**Image ▸ Échelle et taille de l'image**) avant de lancer le greffon si
  l'animation est destinée au web.
- La quantité est plafonnée à 6 000 flocons ; la ligne d'état le dit.
- Un GIF ne garde que 256 couleurs et une transparence tout ou rien : les
  bords doux des flocons y perdent un peu. Le WebP animé les garde.
- **Ce qui prend du temps.** Le calcul de la neige est rapide (de l'ordre de
  10 ms par image en 1280 × 724, mesuré hors de GIMP). Avec la version 1.2,
  la création prenait dans GIMP 90 à 175 ms par image : le reste du temps
  part dans l'échange des pixels avec GIMP. La version 1.3 lit et écrit les
  pixels dans le format propre de GIMP pour réduire ce coût. Ensuite : une neige lente donne beaucoup d'images (162 pour un
  arrière-plan qui tombe en 12,9 s), soit environ 450 Mo de calques en
  1280 × 724. La lecture de GIMP et l'export GIF doivent tous les parcourir.
  La ligne d'état prévient au-delà de 100 images. Pour aller plus vite :
  un arrière-plan moins lent, une image plus petite, ou une durée d'image
  plus longue.
- Le greffon allège déjà ce travail : une photo d'un seul calque est lue
  directement, sans copier l'image ; les calques d'une animation source ne
  sont lus que si vous choisissez « Animation existante » ; et les images
  créées n'ont pas de canal de transparence quand le fond n'en a pas (un
  quart de mémoire en moins).
- La durée de chaque étape (démarrage, lecture, fenêtre, création — dont
  calcul, écriture des calques et fenêtre de progression —, affichage) est
  notée dans `chute-de-neige-durees.log`, dans le dossier de
  profil de GIMP (30 dernières utilisations). Joignez-le à un signalement de
  lenteur.
- En cas d'erreur, le détail est écrit dans `chute-de-neige-erreurs.log`, dans
  le dossier de profil de GIMP. Joignez ce fichier à tout signalement.

## Greffons et scripts similaires

Recherche faite le 13 décembre 2026. Aucun greffon de neige animée pour
GIMP 3 n'a été trouvé.

| | Chute de neige (ce greffon) | Animated Snow (fence-post) | Falling snow (JimmyMarco) | Snowflake fall (F. Tiercelin) | G'MIC « Rain & snow » |
|---|---|---|---|---|---|
| Version de GIMP | 3 | 2.8, puis 2.10.14 | 2.10 (Script-Fu) | 2.10 (Python 2) | 2.10 et 3 (G'MIC-Qt) |
| Animation | oui, en boucle | oui | oui, 5 à 50 images | oui, en boucle | non, une seule image |
| Sur une animation existante | oui | — | — | oui | — |
| Aperçu animé avant création | oui | non | non (lecture à la fin) | non | aperçu fixe |
| Forme des flocons | ronds, cristaux | — | une brosse au choix | — | gouttes / traits |
| Limité à la sélection | oui | — | oui | — | — |

Les cases « — » n'ont pas pu être vérifiées. Sources :
[Animated Snow, fence-post](https://art.cleberg.net/post/fence-post/GIMP-Animated-Snowfall-Script-144814233),
[pourquoi il ne marchait plus sous 2.10](https://www.gimp-forum.net/Thread-Snow-effect-Gimp-2-8-or-2-10),
[Falling snow, gimp-forum.net](https://www.gimp-forum.net/Thread-Falling-snow-animated-Scheme-Script-for-Gimp),
[Snowflake fall, forum VCMI](https://forum.vcmi.eu/t/this-script-adds-looping-snow-effect/6118),
[G'MIC-Qt pour GIMP 3](https://gmic.eu/gmic36/).

**En résumé** : les scripts de GIMP 2 reposent sur l'ancienne interface
(Script-Fu de 2.10, ou Python 2 et `gimpfu`, absent de GIMP 3) ; ce greffon
est écrit pour l'interface Python de GIMP 3. G'MIC reste un bon choix pour une
image fixe de pluie ou de neige.

## Organisation du code et tests

```
chute-de-neige/
├── chute-de-neige.py         enregistrement, lecture et écriture des calques, fenêtres
├── chute_de_neige_core.py    flocons, boucle, dessin cairo — aucun import de GIMP
├── tests/
│   ├── faux_gimp.py          doublure de l'API GIMP 3
│   └── test_chute_de_neige.py
├── captures/                 animations produites par le greffon, captures de GIMP
├── LISEZMOI.md  README.md  CHANGELOG.md  LICENSE
```

```bash
python3 -m unittest discover -s tests -t tests
```

```bash
xvfb-run -a python3 -m unittest discover -s tests -t tests
```

La première commande teste le moteur ; la seconde ajoute le greffon (par la
doublure) et la fenêtre, construite pour de bon avec GTK 3 sur un écran
virtuel. Les tests vérifient notamment : la boucle parfaite, l'absence de
saut entre deux images, le temps de chute exact de chaque plan, la vitesse
qui suit la taille (parallaxe), le flou du premier plan, une boucle assez
longue pour le plan le plus lent, la quantité visible indépendante de la
vitesse, la traduction anglaise de chaque texte, le sens du vent, la sélection respectée, l'original
intact, l'ordre et le nom des calques, la modification sur place en une seule
étape d'annulation, l'annulation pendant la création sans rien laisser, et
une étape de finition ratée qui garde l'animation.

Ils ne peuvent pas vérifier que le vrai GIMP se comporte comme la doublure.

## État de vérification

Constat du **19 décembre 2026**, version **1.3** (les essais dans GIMP ont
été faits avec les versions 1.1 et 1.2).

**Essayé dans un vrai GIMP**, par l'auteur, sous **Windows** avec
**GIMP 3.2.6** :

- le greffon apparaît dans **Filtres ▸ Animation** ;
- la fenêtre s'ouvre, et l'aperçu animé montre l'image et la neige (la
  lecture des pixels de l'image fonctionne donc) ;
- en changeant la langue de GIMP, le nom du menu et la fenêtre passent du
  français à l'anglais et inversement ;
- la nouvelle image animée est créée, et la lecture de GIMP s'ouvre dessus,
  lentement quand il y a beaucoup d'images (d'où les changements de la
  version 1.2) ;
- version 1.2, deux essais notés dans le journal des durées : démarrage
  1,1 s, lecture de l'image 0,4 à 0,5 s, fenêtre 1 s, création de 100
  images en 926 × 657 en 9,4 s, de 51 images en 1095 × 806 en 8,9 s.

**Vérifié hors de GIMP** : 75 tests passent (moteur, greffon par une
doublure de l'API de GIMP, fenêtre GTK 3 sous écran virtuel). Chacun des
comportements essentiels a été cassé exprès pour s'assurer que les tests le
voient. Ces tests ne peuvent pas prouver que le vrai GIMP se comporte comme
la doublure.

**Pas encore constaté dans GIMP**, à confirmer :

- les nouveautés de la version 1.3 : lecture des calques aux formats
  `R'G'B' u8` et `R'G'B'A u8` (`has_alpha`), écriture des images opaques au
  format `R'G'B' u8`, et le gain de temps qui en résulte ;
- les réglages gardés dans l'image (parasites d'image) et la modification
  d'une animation déjà créée, y compris quand l'image d'origine a été fermée
  (`Gimp.Image.get_by_id`, `Gimp.file_load`) ;
- l'ouverture automatique de la lecture (`plug-in-animationplay`) ;
- la neige sur un GIF animé ouvert (image **indexée**) ;
- l'export GIF et WebP animé à partir des calques nommés `(80ms) (replace)` ;
- le fonctionnement sous macOS et Linux.

Cette section porte une date et une version parce qu'elle se périmera : à
chaque nouvel essai, remplacez-la par ce qui a été constaté, par qui, sur
quel système et avec quelle version.

## Licence

Copyright © 2026 Miguel

Ce programme est un logiciel libre ; vous pouvez le redistribuer et/ou le
modifier selon les termes de la Licence publique générale GNU (GNU GPL)
publiée par la Free Software Foundation, soit la version 3 de la licence,
soit (à votre choix) toute version ultérieure. C'est la même licence que
GIMP. Ce programme est distribué dans l'espoir qu'il sera utile, mais SANS
AUCUNE GARANTIE, sans même la garantie implicite de QUALITÉ MARCHANDE ou
d'ADÉQUATION À UN USAGE PARTICULIER. Le texte complet de la licence (en
anglais, seule version officielle) se trouve dans le fichier `LICENSE`.

SPDX-License-Identifier: `GPL-3.0-or-later`
