"""Labellisation des régions connectées d'un masque binaire."""

import numpy as np
from skimage.measure import label
from skimage import measure
from skimage.color import rgb2hsv, rgb2lab


def labelliser_objets(image, connectivite=1):
    return label(image, connectivity=connectivite)


def compter_objets(image_labellisee):
    return int(np.max(image_labellisee))

def mesurer_objets(image_labellisee,image_originale):
    """Mesure les objets et estime leur couleur par teinte et saturation."""
    data = measure.regionprops(image_labellisee)
    image_HSV = rgb2hsv(image_originale)
    image_lab = rgb2lab(image_originale)
    tab=[]
    for i in data:
        lignes = i.coords[:,0]
        colonnes = i.coords[:,1]
        pixels_hsv = image_HSV[lignes, colonnes]
        teinte_degres = np.median(pixels_hsv[:, 0]) * 360

        # Comparer le centre et un anneau à l'intérieur du masque.
        cy, cx = i.centroid
        distances = np.hypot(lignes - cy, colonnes - cx)
        rayon = np.sqrt(i.area / np.pi)
        centre = distances < 0.55 * rayon
        bord = (distances > 0.75 * rayon) & (distances < 0.90 * rayon)

        # b* (espace Lab) = axe bleu/jaune : l'or est jaune (b* élevé),
        # l'argent est neutre (b* proche de 0). Plus fiable que la saturation
        # quand la pièce est ternie ou que l'argent reflète du bleu.
        diff_saturation = 0.0
        diff_b = 0.0
        if np.any(centre) and np.any(bord):
            diff_saturation = (np.median(pixels_hsv[centre, 1])
                               - np.median(pixels_hsv[bord, 1]))
            pixels_b = image_lab[lignes, colonnes, 2]
            diff_b = np.median(pixels_b[centre]) - np.median(pixels_b[bord])

        # Signe de la différence centre - anneau :
        #   1€ : centre argent, anneau doré  -> négatif
        #   2€ : centre doré, anneau argent  -> positif
        if diff_b < -5 and diff_saturation < -0.1:
            couleur = "1€"
        elif diff_b > 4 and diff_saturation > 0:
            couleur = "2€"
        elif teinte_degres <30:
            couleur="Cuivre"
        else:
            couleur = "Dorée"
        tab.append({
           
            
            "piece": i.label,
            "aire (en px)": round(i.area,2),
            "diamètre (en px)": round(i.equivalent_diameter_area, 2),
            "périmètre(en px)": round(i.perimeter,2),
            "Couleur": couleur,
            })
    return tab
