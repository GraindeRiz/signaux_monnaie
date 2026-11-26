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