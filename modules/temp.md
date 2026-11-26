# Gérer la distance de prise de vue

## 1. Le problème

Aujourd'hui, `modules/calcul.py` compare l'**aire en pixels** de chaque pièce à une table de références
(`AIRES_CUIVRE`, `AIRES_DOREE`, ...). Ces références ont été mesurées sur **une seule** distance de prise de vue
(photos 4284×5712, euro-31 à 65).

Si on recule l'appareil, toutes les pièces paraissent plus petites, et la table devient fausse.
C'est pour ça que `dataset/euro-1` à `euro-30` (photos en 1600×900, donc « vues de plus loin ») donnent n'importe quoi.

## 2. L'idée : travailler en millimètres

Les diamètres officiels des pièces sont fixes :

| Pièce | 1c | 2c | 5c | 10c | 20c | 50c | 1€ | 2€ |
|---|---|---|---|---|---|---|---|---|
| Diamètre (mm) | 16,25 | 18,75 | 21,25 | 19,75 | 22,25 | 24,25 | 23,25 | 25,75 |

Avec la distance, seule l'**échelle** change, c'est-à-dire le nombre de pixels par millimètre (px/mm).
Si on estime cette échelle **sur chaque photo**, on peut convertir chaque pièce en mm puis la comparer aux diamètres officiels.

### Vérification sur nos propres références

En convertissant nos aires de référence en diamètres (`d = √(4·aire/π)`), puis en divisant par le diamètre officiel :

| Pièce | Diamètre mesuré | Échelle |
|---|---|---|
| 1c | 347 px | 21,4 px/mm |
| 2c | 392 px | 20,9 px/mm |
| 5c | 435 px | 20,5 px/mm |
| 10c | 410 px | **20,74 px/mm** |
| 20c | 462 px | **20,74 px/mm** |
| 50c | 503 px | **20,74 px/mm** |
| 1€ | 482 px | **20,74 px/mm** |
| 2€ | 530 px | 20,6 px/mm |

Toutes nos pièces sont à la même échelle, à ±3 % près. La méthode tient la route.

### Pourquoi le diamètre plutôt que l'aire ?

- Le diamètre est **proportionnel** à la distance, alors que l'aire varie avec son **carré**. Les calculs sont plus simples.
- `regionprops` le donne directement : `equivalent_diameter_area`.

## 3. Comment on trouve l'échelle sur une photo

**Cas 1 : il y a une pièce bicolore (1€ ou 2€).**
On reconnaît déjà les bicolores **par la couleur seule** (sens centre/anneau dans `labellisation.py`), sans regarder leur taille.
Elles servent donc de règle :

```
échelle = diamètre_px(pièce de 1€) / 23.25      # en px/mm
```

**Cas 2 : pas de bicolore.**
On teste toutes les hypothèses : « cette pièce cuivre vaut 1c », « elle vaut 2c », « cette dorée vaut 10c », etc.
Chaque hypothèse donne une échelle. Avec cette échelle, on classe toutes les pièces et on mesure l'écart moyen.
On garde l'hypothèse qui explique le mieux **l'ensemble** des pièces.

**Cas 3 : c'est ambigu.**
Avec une seule pièce dorée, on ne peut pas savoir si c'est une 10c proche ou une 20c plus loin : les deux images sont identiques.
Le programme le détecte (une autre hypothèse est presque aussi bonne), affiche « ambigu »
et utilise alors l'échelle de notre support photo (`ECHELLE_PAR_DEFAUT = 20.8`).
On garde donc au minimum le comportement d'avant.

**Bonus : rejet des pièces inconnues.**
Si une région s'éloigne de plus de 10 % de toutes les références, on la classe en « inconnue » au lieu de forcer une valeur.
Le README le demande (« rejet si ambigu »), et l'ancien `identifier_piece` renvoyait toujours une valeur.

---

## 4. Les fichiers à modifier

### 4.1 `modules/labellisation.py` : ajouter le diamètre

Dans `mesurer_objets`, ajoutez **une ligne** dans le dictionnaire `tab.append({...})` :

```python
        tab.append({
            "piece": i.label,
            "aire (en px)": round(i.area,2),
            "diamètre (en px)": round(i.equivalent_diameter_area, 2),   # <-- AJOUT
            "périmètre(en px)": round(i.perimeter,2),
            "Couleur": couleur,
            })
```

### 4.2 `modules/calcul.py` : remplacer tout le fichier

Version intermédiaire : NumPy là où il simplifie (`np.argmin`, `np.mean`, calcul des écarts d'un coup), boucles `for` lisibles pour le reste, une fonction par idée.
Les diamètres sont rangés dans un seul dictionnaire `DIAMETRES`, par couleur.

```python
import numpy as np

# Diamètres officiels des pièces en euro (en mm), rangés par couleur.
# Dans chaque couleur : valeur de la pièce en centimes -> diamètre.
DIAMETRES = {
    "Cuivre": {1: 16.25, 2: 18.75, 5: 21.25},
    "Dorée": {10: 19.75, 20: 22.25, 50: 24.25},
    "1€": {100: 23.25},
    "2€": {200: 25.75},
}

TOLERANCE = 0.10            # écart maximum accepté avec le diamètre officiel (10 %)
ECHELLE_PAR_DEFAUT = 20.8   # px/mm de notre support photo (mesurée sur euro-31 à 43)
MARGE_AMBIGUITE = 0.015     # deux hypothèses plus proches que ça = on ne sait pas choisir


def references_couleur(couleur):
    """Pièces possibles pour une couleur (toutes si la couleur est inconnue)."""
    if couleur in DIAMETRES:
        return DIAMETRES[couleur]
    toutes = {}
    for references in DIAMETRES.values():
        toutes.update(references)
    return toutes


def piece_la_plus_proche(diametre_mm, couleur):
    """Renvoie la valeur de la pièce la plus proche et l'écart relatif avec elle."""
    references = references_couleur(couleur)
    montants = list(references.keys())
    diametres = np.array(list(references.values()))

    ecarts = np.abs(diametre_mm - diametres) / diametres
    k = np.argmin(ecarts)
    return montants[k], ecarts[k]


def classer_avec_echelle(pieces, echelle):
    """Donne une valeur à chaque pièce pour une échelle donnée (en px/mm)."""
    montants = []
    ecarts = []
    for piece in pieces:
        diametre_mm = piece["diamètre (en px)"] / echelle
        montant, ecart = piece_la_plus_proche(diametre_mm, piece["Couleur"])
        montants.append(montant)
        ecarts.append(ecart)
    return montants, np.array(ecarts)


def echelle_avec_bicolores(pieces):
    """Les 1€ et 2€ sont reconnues par leur couleur seule : elles servent de règle.

    Renvoie None s'il n'y a pas de bicolore sur la photo.
    """
    echelles = []
    for piece in pieces:
        if piece["Couleur"] == "1€":
            echelles.append(piece["diamètre (en px)"] / DIAMETRES["1€"][100])
        elif piece["Couleur"] == "2€":
            echelles.append(piece["diamètre (en px)"] / DIAMETRES["2€"][200])

    if len(echelles) == 0:
        return None
    return np.mean(echelles)


def echelle_par_hypotheses(pieces):
    """Sans bicolore : on teste toutes les hypothèses « cette pièce vaut X »
    et on garde l'échelle qui explique le mieux TOUTES les pièces.

    Renvoie l'échelle et True si le résultat est ambigu.
    """
    hypotheses = []
    for piece in pieces:
        for diametre_officiel in references_couleur(piece["Couleur"]).values():
            echelle = piece["diamètre (en px)"] / diametre_officiel
            montants, ecarts = classer_avec_echelle(pieces, echelle)
            hypotheses.append({"echelle": echelle,
                               "montants": montants,
                               "erreur": np.mean(ecarts)})

    if len(hypotheses) == 0:
        return None, True

    # Meilleure hypothèse = plus petite erreur moyenne.
    erreurs = [h["erreur"] for h in hypotheses]
    meilleure = hypotheses[np.argmin(erreurs)]

    # Ambigu si une AUTRE façon de classer les pièces est presque aussi bonne
    # (ex. une seule pièce dorée : 10c proche ou 20c loin ?).
    ambigu = False
    for h in hypotheses:
        if h["montants"] != meilleure["montants"] and h["erreur"] < meilleure["erreur"] + MARGE_AMBIGUITE:
            ambigu = True

    return meilleure["echelle"], ambigu


def identifier_pieces(pieces):
    """Renvoie (montants, échelle, ambigu). Un montant None = pièce inconnue."""
    # 1) Trouver l'échelle de la photo.
    echelle = echelle_avec_bicolores(pieces)
    ambigu = False
    if echelle is None:
        echelle, ambigu = echelle_par_hypotheses(pieces)
    if ambigu or echelle is None:
        echelle = ECHELLE_PAR_DEFAUT

    # 2) Classer chaque pièce avec cette échelle.
    montants, ecarts = classer_avec_echelle(pieces, echelle)

    # 3) Rejeter les pièces trop loin de toutes les références.
    for k in range(len(montants)):
        if ecarts[k] > TOLERANCE:
            montants[k] = None

    return montants, echelle, ambigu


def calcul_montant(liste):
    return sum(liste)
```

> ⚠️ L'ancienne fonction `identifier_piece` (au singulier) disparaît. Elle est remplacée par `identifier_pieces` (au pluriel),
> qui traite **toutes** les pièces d'un coup, parce que l'échelle dépend de l'ensemble de la photo.
> Il faut donc aussi adapter `interface.py` et `main.ipynb` (ci-dessous).

### 4.3 `interface.py`

**Import** (en haut du fichier), remplacer :

```python
from modules.calcul import identifier_piece, calcul_montant
```

par :

```python
from modules.calcul import identifier_pieces, calcul_montant
```

**Dans `traitement_image`**, remplacer tout le bloc qui va de `pieces = mesurer_objets(...)` jusqu'au `resultat.config(...)` inclus par :

```python
    pieces = mesurer_objets(image_labellisee, image_originale)
    montants, echelle, ambigu = identifier_pieces(pieces)
    liste_montant = [m for m in montants if m is not None]
    lignes = list(zip(pieces, montants))
    montant_total = calcul_montant(liste_montant)
    nombre_inconnues = len(pieces) - len(liste_montant)
    texte_montant = "Montant partiel" if nombre_inconnues else "Montant total"
    if ambigu:
        texte_echelle = f"Échelle par défaut ({echelle:.1f} px/mm, photo ambiguë)"
    else:
        texte_echelle = f"Échelle estimée : {echelle:.1f} px/mm"
    resultat.config(
        text=f"Pièces détectées : {nombre_pieces}    |    "
             f"{texte_montant} : {montant_total / 100:.2f} €    |    "
             f"Pièces inconnues : {nombre_inconnues}    |    {texte_echelle}"
    )
```

`afficher_tableau(lignes)` ne change pas : `lignes` a toujours la forme `(piece, montant)`.

### 4.4 `main.ipynb` : dernière cellule (« colorisation »)

Remplacer le contenu de la cellule par :

```python
from modules.calcul import identifier_pieces, calcul_montant

pieces = mesurer_objets(image_labellisee, image_originale)
montants, echelle, ambigu = identifier_pieces(pieces)

print(f"Échelle : {echelle:.2f} px/mm" + ("  (ambiguë -> échelle par défaut)" if ambigu else ""))
liste_montant = []
for piece, montant in zip(pieces, montants):
    diametre_mm = piece["diamètre (en px)"] / echelle
    if montant is None:
        print(f"Pièce inconnue : diamètre = {diametre_mm:.1f} mm, couleur = {piece['Couleur']}")
    else:
        liste_montant.append(montant)

montant_total = calcul_montant(liste_montant)
nombre_inconnues = len(pieces) - len(liste_montant)
if nombre_inconnues:
    print(f"Montant partiel : {montant_total/100} Euros ({nombre_inconnues} pièce(s) inconnue(s))")
else:
    print(f"Montant total : {montant_total/100} Euros")
```

---

## 5. Résultats des tests

J'ai testé ce code **sans modifier le projet**, à partir des mesures de toutes nos photos de `dataset/`.

### Photos 4284×5712 (euro-31 à 64) : ancien et nouveau code

| Photo | Ancien | Nouveau | Vérifié à l'œil |
|---|---|---|---|
| euro-31 | 3,98 € | 3,98 € | ✅ |
| euro-32 à 40 | identiques | identiques | ✅ (33 vérifiée : 0,77 €) |
| euro-41 | 3,05 € ❌ | 3,00 € + 1 inconnue | Deux pièces de cuivre se touchent et forment un seul objet. L'ancien code en faisait un faux 5c, le nouveau le rejette |
| euro-42 à 53 | identiques | identiques | ✅ |
| **euro-54** | 1,70 € ❌ | **1,60 €** ✅ | 1€ + 50c + 10c. L'ancien code prenait le 10c pour un 20c |
| euro-55 à 57 | identiques | identiques | |
| **euro-58** | 4,18 € ❌ | **3,88 €** ✅ | 2€+1€+50c+20c+10c+5c+2c+1c. L'ancien code prenait le 20c pour un 50c |
| euro-59 | 7,71 € | 7,71 € | ⚠️ 23 pièces serrées : les deux méthodes se trompent sur certaines 10c/20c (voir limites) |
| euro-60 à 65 | identiques | identiques | |

Le dossier `images_test/` (euro-9, euro-50 à 65, « euro-61 copy ») contient des copies de photos de `dataset/` :
on obtient exactement les mêmes résultats. Aucune image n'a planté pendant le traitement.

Le nouveau code n'est donc pas seulement indépendant de la distance : il corrige aussi deux erreurs à distance normale,
parce que l'échelle est réajustée sur chaque photo.

### Distance simulée

En multipliant tous les diamètres par 0,7 (photo plus lointaine) ou par 1,3 (plus proche) :

- **toutes les photos non ambiguës** (16 sur 23 testées) donnent exactement les mêmes pièces qu'à distance normale ✅ ;
- les photos **à une seule pièce** (euro-44 à 49) et euro-32 échouent, ce qui est attendu : sans référence, l'information n'existe pas dans l'image.
  Le programme affiche « ambigu ».

### Photos 1600×900 (euro-1 à 30)

Toujours fausses, avec l'ancien comme avec le nouveau code. Le problème vient de la **segmentation** et non de l'échelle :
on trouve des régions de 5 000 px ou de 74 000 px qui ne sont pas des pièces (ombres, pièces fusionnées).
Il faudrait régler `sigma`, `taille_min` et les rayons d'érosion/dilatation pour cette résolution.

---

## 6. Réglages et limites

- **`TOLERANCE = 0.10`** : à 5 %, le 50c d'euro-49 était rejeté, parce que l'ombre élargit son masque d'environ 9 %.
  À 10 %, les pièces collées d'euro-41 (+14 %) sont toujours rejetées.
- **`ECHELLE_PAR_DEFAUT = 20.8`** : à mesurer à nouveau si vous changez de support ou de téléphone.
- **`taille_min=5000`** (dans `supprimer_petits_objets`) reste un nombre de **pixels fixe**.
  Si on photographie de beaucoup plus loin, de vraies pièces risquent d'être supprimées.
  Piste : le rendre proportionnel à l'image, par exemple `taille_min = int(image.size * 0.0002)`.
- **20c et 50c** ne diffèrent que de 9 % en diamètre. Quand les mesures sont bruitées (ombres, pièces au bord de la photo, beaucoup de pièces), la confusion reste possible (euro-59).
- **Photo de biais** : les pièces deviennent des ellipses. On pourrait utiliser `axis_major_length` au lieu de `equivalent_diameter_area`,
  car le grand axe d'une ellipse reste égal au vrai diamètre.
- **Pièces qui se touchent** : elles forment une seule région, ce que ne règle pas ce changement.
  Elles sont maintenant rejetées (« inconnue ») au lieu d'être comptées faux. Pour les séparer, il faudrait passer par une `watershed` (ligne de partage des eaux).
- **Solution la plus robuste** : poser un objet de taille connue sur le fond (un carré noir de 2 cm, une règle, comme le suggère le README)
  et calculer l'échelle à partir de lui. Ça marche même avec une seule pièce, mais ça impose une contrainte à la prise de vue.
