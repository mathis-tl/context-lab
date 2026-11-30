"""Extrait le texte des pages retenues des Lois du Jeu depuis le PDF en pages doubles.

Point d'entrée : uv run --group extract python -m rag.extract_pdf "<PDF>" --out data/corpus/pages.jsonl
Ce module importe pdfplumber : ni les tests ni l'exécution du projet ne l'importent.
"""

import argparse
import math
from collections import Counter
from pathlib import Path

import pdfplumber

from rag.corpus import (
    TOLERANCE_X,
    a_une_lettre,
    body_font_size,
    chars_to_text,
    cle_police_majoritaire,
    espaces_de_ligne,
    fusionner_puces,
    is_decor_digits,
    is_heading,
    is_numbered_heading,
    law_title,
    ligne_dans_zone,
    rank_heading_styles,
    regrouper_filets,
    select_pages,
    split_overlapping_fonts,
    table_to_lines,
    write_pages_jsonl,
)

# Numéros imprimés retenus, bornes incluses (specs/M1a-corpus.md, « Décisions déjà prises »).
PLAGES = [(117, 161), (179, 201)]
# Part de la hauteur de page exclue en haut : en-tête, numéro (M1a3 T2 : 8 %).
MARGE_HAUT = 0.08
# Part de la hauteur de page exclue en bas : pied de page. Plus basse que la marge haute, parce que le
# corps de texte descend jusqu'à 555 pt sur une page de 595,3 pt, et que la marge de 8 % coupait 1 034
# lettres (spec M1a3 T2). Pieds de page à 566 pt : toujours exclus.
MARGE_BAS = 0.05
# Pages des titres de Loi (spec M1a2, T7) : numéro imprimé -> numéro de la Loi.
PAGES_TITRES_LOIS = {117: 11, 123: 12, 139: 13, 143: 14, 151: 15, 155: 16, 159: 17}
# Pages de couverture de Loi (spec M1a2, T7) : leur ligne « Loi » seul est supprimée.
PAGES_COUVERTURE = (122, 138, 142, 150, 154, 158)


def numero_imprime(page_pdf: int, cote: str) -> int:
    """Donne le numéro imprimé d'une moitié de page, selon la règle des pages doubles.

    Entrée : page_pdf (int, à partir de 1), numéro de la page du PDF en paysage ; cote
    (str, "g" pour la moitié gauche, "d" pour la droite).
    Comment : la moitié gauche porte 2k-2 et la droite 2k-1, avec k = page_pdf. Règle vérifiée
    par lecture du coin bas : moitiés 6 et 7 (PDF 4), 117 (PDF 59), 123 (PDF 62), 124 (PDF 63),
    130 et 131 (PDF 66), 182 et 183 (PDF 92). Exemple : page PDF 66, moitié gauche -> 130.
    Sortie : int.
    Piège : la couverture (page PDF 1, en portrait) n'a pas deux moitiés : ne pas l'appeler.
    La lecture du coin peut donner un faux numéro (« 11 » sur PDF 59 gauche, où la page 116
    n'a pas de folio ; « 12 » sur PDF 62 gauche ; « 12 » sur PDF 63 droite, coin doublé) :
    la règle de parité reste la référence, la lecture n'est qu'un contrôle.
    """
    return 2 * page_pdf - 2 if cote == "g" else 2 * page_pdf - 1


def _demi_point(taille: float) -> float:
    """Arrondit une taille au demi-point, le demi-point supérieur en cas d'égalité.

    Entrée : taille (float, en pt).
    Comment : on multiplie par 2, on ajoute 0,5, on tronque, puis on divise par 2 : même règle que
    rag.corpus.rank_heading_styles, pour que les clés de styles correspondent.
    Exemple : 9,2 -> 9,0 ; 9,3 -> 9,5.
    Sortie : float multiple de 0,5.
    Piège : aucun.
    """
    return math.floor(taille * 2 + 0.5) / 2


def _est_gras(nom_police: str) -> bool:
    """Dit si une police est une graisse lourde, d'après son nom.

    Entrée : nom_police (str), par exemple « ZNJBNF+Roag-Regular » ou « IBTYJN+Roag-ExtraBold ».
    Comment : on cherche « bold », « black » ou « heavy » sans tenir compte de la casse, ce qui
    couvre Bold, ExtraBold, Semibold et Black. Exemple : « Roag-UltraLight » -> non gras.
    Sortie : bool.
    Piège : le nom ne dit pas si la graisse est réelle ou simulée ; c'est la seule information disponible.
    """
    nom = nom_police.lower()
    return "bold" in nom or "black" in nom or "heavy" in nom


def detecter_tableaux(page) -> list[dict]:
    """Repère les tableaux d'une demi-page à partir de ses filets horizontaux fins.

    Entrée : page (pdfplumber.Page, demi-page déjà recadrée) ; ses traits sont lus dans page.lines.
    Comment : on transmet les traits à regrouper_filets (filets de trait < 0,75 pt, plus de 30 pt de
    long, au moins 2 filets). Chaque tableau reçoit sa boîte : haut du premier filet, bas du dernier,
    bornes de colonnes en x.
    Sortie : list[dict] de {"top", "bottom", "x0", "x1", "filets", "bornes"} ; [] si aucun tableau.
    Piège : seuls les traits (page.lines) sont lus ; un tableau dessiné en rectangles (page.rects)
    n'est pas vu. Les filets de 1,0 pt, soulignés ou barrés, sont exclus.
    """
    segments = [
        {
            "top": trait["top"],
            "bottom": trait["bottom"],
            "x0": trait["x0"],
            "x1": trait["x1"],
            "linewidth": trait.get("linewidth", 9.0),
        }
        for trait in page.lines
    ]
    return [
        {
            "top": t["filets"][0],
            "bottom": t["filets"][-1],
            "x0": t["bornes"][0],
            "x1": t["bornes"][-1],
            "filets": t["filets"],
            "bornes": t["bornes"],
        }
        for t in regrouper_filets(segments)
    ]


def _lignes_de_tableau(coupe, tableau: dict) -> list[dict]:
    """Construit les lignes de texte d'un tableau, une par bande comprise entre deux filets.

    Entrée : coupe (pdfplumber.Page, demi-page) ; tableau (dict renvoyé par detecter_tableaux).
    Comment : pour chaque bande entre deux filets consécutifs, on prend les mots (extract_words) dont
    le centre est dans la bande et dans la largeur du tableau ; chaque mot va dans la colonne où son
    centre en x tombe (entre deux bornes). Dans une cellule, les mots sont triés par ligne puis par
    x0. table_to_lines produit la ligne « cellule | cellule | … ». Les caractères de la bande sont
    gardés pour la taille et le gras.
    Exemple : un tableau à bornes [40, 150, 261, 371] et une bande avec « Double contact » (x 40 à 120)
    et « Accidentel » (x 160 à 220) donne « Double contact | Accidentel |  ».
    Sortie : list[dict] de {"text", "chars", "top", "bottom", "x0", "x1", "tableau": True} ; une bande
    sans texte est omise.
    Piège : un mot dont le centre tombe pile sur une borne va dans la colonne de droite. Les caractères
    d'un tableau ne doivent pas rester dans le texte courant : _lignes_de_moitie les retire.
    """
    bornes = tableau["bornes"]
    mots = coupe.extract_words()
    caracteres = coupe.chars
    lignes = []
    for haut, bas in zip(tableau["filets"], tableau["filets"][1:]):
        cellules: list[list[dict]] = [[] for _ in range(len(bornes) - 1)]
        for mot in mots:
            cx = (mot["x0"] + mot["x1"]) / 2
            cy = (mot["top"] + mot["bottom"]) / 2
            if haut < cy < bas and bornes[0] <= cx <= bornes[-1]:
                col = min(sum(1 for b in bornes[1:-1] if cx >= b), len(cellules) - 1)
                cellules[col].append(mot)
        rangee = [
            " ".join(m["text"] for m in sorted(c, key=lambda m: (round(m["top"]), m["x0"]))) or None
            for c in cellules
        ]
        textes = table_to_lines([rangee])
        if not textes:
            continue
        chars = [
            c
            for c in caracteres
            if haut < (c["top"] + c["bottom"]) / 2 < bas
            and bornes[0] <= (c["x0"] + c["x1"]) / 2 <= bornes[-1]
        ]
        lignes.append(
            {
                "text": textes[0],
                "chars": chars,
                "top": haut,
                "bottom": bas,
                "x0": bornes[0],
                "x1": bornes[-1],
                "tableau": True,
            }
        )
    return lignes


def _lignes_de_moitie(page, cote: str) -> list[dict]:
    """Découpe une moitié de page en lignes de texte, de haut en bas.

    Entrée : page (pdfplumber.Page, en paysage) ; cote (str, "g" ou "d").
    Comment : on ne garde que les caractères entièrement situés dans la moitié, on les regroupe
    en lignes (extract_text_lines, avec x_tolerance = TOLERANCE_X = 2,2 pt), puis on écarte les lignes hors de la zone de corps
    (ligne_dans_zone : haut sous MARGE_HAUT = 8 % de la hauteur, bas au-delà de 1 − MARGE_BAS = 95 %)
    et les lignes vides. Le tri se fait par position verticale.
    Puis, pour chaque ligne restante où deux polices se recouvrent horizontalement, on la sépare
    en lignes par police (_separer_polices) : le corps du texte d'abord, l'autre police juste après.
    Les espaces du PDF ne sont pas dans les caractères d'une ligne : la séparation les rattache par
    position (espaces_de_ligne), sinon les mots se collent.
    Exemple : sur une page de 595,3 pt de haut (mesure des pages doubles), la limite haute est à
    47,6 pt et la basse à 565,5 pt : une ligne dont le haut est à 30 pt est écartée ; une ligne de
    543 à 555 pt (corps) est gardée ; une ligne de 556 à 566 pt (pied de page) est écartée.
    Sortie : liste de lignes (clés « text », « chars », « top », « bottom », « x0 », « x1 ») ; les lignes
    séparées se suivent dans l'ordre de la page.
    Piège : hors tableaux, chaque moitié est lue de haut en bas. Les tableaux (filets fins, voir
    detecter_tableaux) sont lus par bande entre deux filets : leurs caractères sortent du texte courant.
    La séparation ne traite que le recouvrement entre polices : un mélange d'une autre cause n'est
    pas corrigé (voir le rapport de T5).
    La police du corps est la plus fréquente de la moitié, pas une valeur fixée à l'avance.
    """
    w, h = float(page.width), float(page.height)
    x0, x1 = (0.0, w / 2) if cote == "g" else (w / 2, w)
    coupe = page.within_bbox((x0, 0, x1, h))
    tableaux = detecter_tableaux(coupe)

    def dans_tableau(objet: dict) -> bool:
        cx = (objet["x0"] + objet["x1"]) / 2
        cy = (objet["top"] + objet["bottom"]) / 2
        return any(t["x0"] <= cx <= t["x1"] and t["top"] < cy < t["bottom"] for t in tableaux)

    texte = coupe.filter(
        lambda objet: not (objet.get("object_type") == "char" and dans_tableau(objet))
    )
    lignes = texte.extract_text_lines(return_chars=True, x_tolerance=TOLERANCE_X)
    gardees = sorted(
        (
            ligne
            for ligne in lignes
            if ligne_dans_zone(ligne["top"], ligne["bottom"], h, MARGE_HAUT, MARGE_BAS)
            and ligne["text"].strip()
        ),
        key=lambda ligne: (ligne["top"], ligne["x0"]),
    )
    corps = cle_police_majoritaire(
        [c for ligne in gardees for c in _caracteres_utiles(ligne["chars"])]
    )
    blancs = [c for c in texte.chars if not c["text"].strip()]
    resultat = [
        nouvelle
        for ligne in gardees
        for nouvelle in _separer_polices(ligne, corps, blancs)
    ]
    # Les lignes de tableau s'insèrent à leur position verticale ; l'ordre du texte courant ne change pas.
    for tl in (ligne for t in tableaux for ligne in _lignes_de_tableau(coupe, t)):
        idx = next(
            (i for i, ligne in enumerate(resultat) if ligne["top"] > tl["top"]), len(resultat)
        )
        resultat.insert(idx, tl)
    return resultat


def _separer_polices(
    ligne: dict, corps: tuple[str, float] | None, blancs: list[dict]
) -> list[dict]:
    """Sépare une ligne où deux polices se recouvrent en plusieurs lignes, le corps d'abord.

    Entrée : ligne (dict pdfplumber avec « chars », « top », « bottom », « x0 », « x1 ») ; corps
    (tuple (str, float) ou None) : clé de police du corps de la moitié, par exemple ("Cambria", 9.0) ;
    blancs (list[dict]) : caractères blancs de la moitié, qui ne sont pas dans « chars ».
    Comment : on rattache à la ligne les blancs de sa bande (espaces_de_ligne), puis
    split_overlapping_fonts répartit les caractères par police ; un blanc suit le caractère qui le
    précède, ce qui garde l'espace entre les mots. Si la ligne ne donne qu'un groupe, elle est
    renvoyée telle quelle. Sinon chaque groupe devient une ligne (text reconstitué par chars_to_text ;
    top, bottom, x0, x1 calculés sur ses caractères).
    Exemple : la ligne « VMoaiirn » (V en Cambria, M en Roag-Bold, qui se recouvrent) donne une ligne
    « Voir également... » en Cambria, puis une ligne « M... » en gras.
    Sortie : list[dict] ; la ligne d'origine seule, ou les lignes séparées dans l'ordre voulu.
    Piège : si corps vaut None, la ligne est renvoyée intacte. Un caractère isolé d'une autre police
    peut devenir une ligne de un caractère.
    """
    if corps is None:
        return [ligne]
    espaces = espaces_de_ligne(ligne, blancs)
    groupes = split_overlapping_fonts(ligne["chars"] + espaces, corps)
    if len(groupes) <= 1:
        return [ligne]
    return [
        {
            "text": chars_to_text(groupe),
            "chars": groupe,
            "top": min(c["top"] for c in groupe),
            "bottom": max(c["bottom"] for c in groupe),
            "x0": min(c["x0"] for c in groupe),
            "x1": max(c["x1"] for c in groupe),
        }
        for groupe in groupes
    ]


def _caracteres_utiles(chars: list[dict]) -> list[dict]:
    """Garde les caractères qui ne sont pas des espaces.

    Entrée : chars (list[dict]) caractères pdfplumber, avec la clé « text ».
    Comment : on écarte les caractères dont le texte est vide ou ne contient que des blancs.
    Exemple : [{"text": "A"}, {"text": " "}] -> [{"text": "A"}].
    Sortie : list[dict], éventuellement vide.
    Piège : aucun.
    """
    return [c for c in chars if c["text"].strip()]


def extraire(
    chemin_pdf: str | Path, plages: list[tuple[int, int]] = PLAGES
) -> tuple[list[dict], list[int], Counter, list[tuple[int, int, str, str]]]:
    """Extrait les pages retenues avec un niveau de titre pour chaque ligne.

    Entrée : chemin_pdf (str ou Path) du PDF en pages doubles ; plages (list[tuple[int, int]])
    de numéros imprimés, bornes incluses.
    Comment : 1) pour chaque page PDF en paysage, on calcule le numéro de chaque moitié et on
    ne lit que celles qui sont dans les plages ; 2) on découpe chaque moitié en lignes ; 3) on
    donne à chaque ligne sa taille dominante (au demi-point) et son gras ; 4) la taille du corps
    est la plus fréquente sur toutes les lignes lues ; 5) une ligne est un titre si is_heading est
    vrai et si elle contient une lettre (a_une_lettre : écarte les puces seules et les nombres) ;
    6) rank_heading_styles donne le niveau de chaque style de titre, en tenant compte des titres
    de Loi en 33 pt ; 7) on retire les lignes de couverture (PAGES_COUVERTURE), les titres de Loi
    en 33 pt non gras (PAGES_TITRES_LOIS) et les lignes de chiffres seuls (is_decor_digits), puis
    on met en tête de chaque page de Loi une seule ligne law_title, niveau 1 ; 8) une ligne grasse
    qui vérifie is_numbered_heading passe au niveau 2. Le classement de l'étape 6 se fait avant les
    retraits, pour que les niveaux des autres styles ne se décalent pas. Exemple : un style de
    14 pt gras, plus grand que le corps, reçoit le niveau 1 s'il est le plus grand du document.
    Sortie : tuple (pages gardées triées par numéro, numéros demandés absents, compteur
    {(taille, gras, niveau): nombre de lignes de sortie}, lignes retirées [(page, indice, texte,
    motif)] où l'indice est la position dans la page d'origine). Chaque page : {"page": int,
    "lines": [{"text", "level"}]}.
    Piège : une moitié sans ligne lisible reste dans la sortie avec "lines": []. Les numéros
    sont calculés, pas lus : select_pages signale tout numéro absent de la liste construite.
    Le titre de Loi est une ligne fabriquée : elle est comptée sous le style du titre remplacé
    (33,0 pt, non gras, niveau 1).
    """
    lues: list[tuple[int, list[dict]]] = []
    with pdfplumber.open(chemin_pdf) as pdf:
        for num_pdf, page in enumerate(pdf.pages, start=1):
            if page.width <= page.height:
                continue
            for cote in ("g", "d"):
                num = numero_imprime(num_pdf, cote)
                if any(debut <= num <= fin for debut, fin in plages):
                    lues.append((num, _lignes_de_moitie(page, cote)))

    lignes_info: list[tuple[int, str, float, bool, int, bool]] = []
    compte_tailles: Counter = Counter()
    for num, lignes in lues:
        for ligne in lignes:
            utiles = _caracteres_utiles(ligne["chars"])
            if not utiles:
                continue
            for c in utiles:
                compte_tailles[_demi_point(c["size"])] += 1
            taille = Counter(_demi_point(c["size"]) for c in utiles).most_common(1)[0][0]
            gras = all(_est_gras(c["fontname"]) for c in utiles)
            texte = " ".join(ligne["text"].split())
            tableau = bool(ligne.get("tableau"))
            lignes_info.append((num, texte, taille, gras, len(utiles), tableau))

    corps = body_font_size(compte_tailles)
    titres = [
        (taille, gras)
        for _, texte, taille, gras, n, tableau in lignes_info
        if not tableau and is_heading(taille, gras, n, corps) and a_une_lettre(texte)
    ]
    niveaux = rank_heading_styles(titres)

    par_page: dict[int, list[dict]] = {num: [] for num, _ in lues}
    styles: Counter = Counter()
    retirees: list[tuple[int, int, str, str]] = []
    indices: Counter = Counter()
    for num, texte, taille, gras, n, tableau in lignes_info:
        indice = indices[num]
        indices[num] += 1
        if num in PAGES_COUVERTURE:
            retirees.append((num, indice, texte, "couverture de Loi"))
            continue
        if num in PAGES_TITRES_LOIS and taille == 33.0 and not gras:
            retirees.append((num, indice, texte, "titre de Loi"))
            continue
        if is_decor_digits(texte):
            retirees.append((num, indice, texte, "chiffres décoratifs"))
            continue
        if not tableau and is_heading(taille, gras, n, corps) and a_une_lettre(texte):
            niveau = niveaux[(taille, gras)]
        else:
            niveau = 0
        if gras and not tableau and is_numbered_heading(texte):
            niveau = 2
        par_page[num].append({"text": texte, "level": niveau})
        styles[(taille, gras, niveau)] += 1

    for num, loi in PAGES_TITRES_LOIS.items():
        if num in par_page:
            par_page[num].insert(0, {"text": law_title(loi), "level": 1})
            styles[(33.0, False, 1)] += 1

    pages = [
        {"page": num, "lines": fusionner_puces(par_page[num])} for num in sorted(par_page)
    ]
    gardees, manquantes = select_pages(pages, plages)
    return gardees, manquantes, styles, retirees


def main() -> None:
    """Lance l'extraction en ligne de commande et écrit le fichier JSONL.

    Entrée : argument positionnel « pdf » (chemin du PDF), option --out (chemin du JSONL à écrire).
    Comment : appelle extraire, écrit les pages gardées avec write_pages_jsonl, puis affiche le nombre
    de pages écrites et la liste des numéros absents.
    Sortie : None ; effets : écriture du fichier et affichage sur la sortie standard.
    Piège : le fichier de sortie est écrasé sans avertissement.
    """
    parser = argparse.ArgumentParser(description="Extrait les pages retenues des Lois du Jeu.")
    parser.add_argument("pdf", help="chemin du PDF en pages doubles")
    parser.add_argument("--out", required=True, type=Path, help="fichier JSONL à écrire")
    args = parser.parse_args()

    gardees, manquantes, _, retirees = extraire(args.pdf)
    write_pages_jsonl(gardees, args.out)
    print(f"pages écrites : {len(gardees)}")
    print(f"numéros demandés absents : {manquantes}")
    print(f"lignes retirées : {len(retirees)}")
    for num, indice, texte, motif in retirees:
        print(f"  p{num} [{indice}] {motif} : {texte}")


if __name__ == "__main__":
    main()
