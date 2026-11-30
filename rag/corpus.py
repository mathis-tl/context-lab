import argparse
import itertools
import json
import math
import re
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

# Ce module ne doit jamais importer pdfplumber : il est testé sans le groupe « extract ».

_FOLIO = re.compile(r"[0-9]{1,3}")
_SEUIL_TITRE_CARACTERES = 100
_ECART_TITRE_POINTS = 1.0
_NUMEROTE = re.compile(r"\d{1,2}\. [^\W\d_]")
_CHIFFRES_SEULS = re.compile(r"[0-9][0-9 ]*")

# Titres des Lois 11 à 17, lus dans les lignes de 33 pt des pages de Loi (sonde T7, mesuré).
TITRES_LOIS = {
    11: "Hors-jeu",
    12: "Fautes et incorrections",
    13: "Coups francs",
    14: "Penalty",
    15: "Rentrée de touche",
    16: "Coup de pied de but",
    17: "Corner",
}
_NIVEAU_MAX = 3
# Blanc horizontal au-delà duquel deux caractères voisins sont séparés par un espace.
# 2,2 pt (M1a3 T4) : valeur de la sonde X, la plus haute qui corrige « rouge direct » (p200 i0) ;
# la valeur par défaut de pdfplumber (3,0) la laisse collée. Sert aussi à extract_text_lines.
TOLERANCE_X = 2.2
# Recouvrement horizontal, en part de la largeur du plus étroit des deux caractères, au-delà duquel
# deux caractères de polices différentes sont considérés comme mélangés.
PART_CHEVAUCHEMENT = 0.30
# Écart maximal de ligne d'écriture (pt) entre deux caractères d'une même ligne (M1a5).
TOLERANCE_BASE = 1.0
# Les traits de barré sont les seuls de 1,0 pt de large et de couleur rouge sombre (M1a5, sonde d'Opus).
EPAISSEUR_BARRE = 1.0
COULEUR_BARRE = (0.4, 0.0, 0.0, 0.6)


def parse_folio(mot: str) -> int | None:
    """Lit le numéro de page imprimé dans le mot trouvé dans le coin bas d'une moitié de page.

    Entrée : mot (str), texte brut d'un mot extrait du PDF, par exemple « 117 » ou « Loi ».
    Peut être vide ou contenir des espaces autour.
    Comment : on rogne les espaces ; le mot doit ne contenir que 1 à 3 chiffres, et la
    valeur doit être entre 1 et 999. Le filtre est strict pour ne pas prendre un autre
    texte du pied de page pour un numéro. Exemple : « 117 » -> 117 ; « 12a » -> None.
    Sortie : int (de 1 à 999), ou None si le mot n'est pas un numéro de page.
    Piège : « 007 » est accepté et donne 7 ; « 0 » est refusé.
    """
    s = mot.strip()
    if not _FOLIO.fullmatch(s):
        return None
    n = int(s)
    return n if 1 <= n <= 999 else None


def body_font_size(chars_par_taille: dict[float, int]) -> float | None:
    """Trouve la taille de police du corps du texte, en pesant chaque taille par son nombre de caractères.

    Entrée : chars_par_taille (dict[float, int]) : taille en points (ex. 9.0) vers le nombre
    de caractères écrits dans cette taille. Les nombres sont positifs ou nuls.
    Comment : on garde la taille qui totalise le plus de caractères ; à égalité, la plus
    petite. Exemple : {9.0: 500, 12.0: 40} -> 9.0, car 500 caractères sont en 9 pt contre 40 en 12 pt.
    Sortie : float (la taille retenue), ou None si le dictionnaire est vide.
    Piège : on compte des caractères, pas des lignes : un titre très long pèse davantage.
    """
    if not chars_par_taille:
        return None
    return min(chars_par_taille, key=lambda taille: (-chars_par_taille[taille], taille))


def is_heading(size: float, bold: bool, n_chars: int, body_size: float) -> bool:
    """Dit si une ligne de texte est un titre, à partir de sa taille et de sa graisse.

    Entrée : size (float, en pt) taille dominante de la ligne ; bold (bool) vrai si tous les
    caractères sont en gras ; n_chars (int, positif ou nul) nombre de caractères de la ligne ;
    body_size (float, en pt) taille du corps du texte, issue de body_font_size.
    Comment : une ligne est un titre si elle est d'au moins 1 pt plus grande que le corps,
    ou si elle est entièrement en gras et tient en 100 caractères au plus. Exemple : corps
    à 12 pt, ligne en gras de 40 caractères -> titre ; même ligne de 140 caractères -> corps.
    Sortie : bool.
    Piège : une courte phrase mise en gras dans le corps sera prise pour un titre.
    """
    if size >= body_size + _ECART_TITRE_POINTS:
        return True
    return bold and n_chars <= _SEUIL_TITRE_CARACTERES


def a_une_lettre(texte: str) -> bool:
    """Dit si un texte contient au moins une lettre, ce qui écarte les puces et les nombres seuls.

    Entrée : texte (str), ligne extraite du PDF, éventuellement vide.
    Comment : on cherche un caractère pour lequel str.isalpha() est vrai (accents compris).
    Exemple : « 1. Position de hors-jeu » -> vrai ; « • » -> faux ; « 1111 » -> faux.
    Sortie : bool ; faux pour la chaîne vide.
    Piège : une ligne d'illustration du type « Main » reste vraie : seule la forme du texte
    est testée, pas son sens. Les puces collées à un mot ne sont pas concernées.
    """
    return any(caractere.isalpha() for caractere in texte)


def _arrondi_demi_point(taille: float) -> float:
    """Arrondit une taille au demi-point le plus proche, le demi-point supérieur en cas d'égalité.

    Entrée : taille (float, en pt).
    Comment : on multiplie par 2, on ajoute 0,5, on tronque, puis on divise par 2.
    Exemple : 14,1 -> 14,0 ; 14,3 -> 14,5.
    Sortie : float multiple de 0,5.
    Piège : l'arrondi est volontairement vers le haut sur la moitié exacte (11,25 -> 11,5).
    """
    return math.floor(taille * 2 + 0.5) / 2


def law_title(numero: int) -> str:
    """Donne le titre complet d'une Loi du jeu, tel qu'il figure en tête de sa section.

    Entrée : numero (int) de 11 à 17 inclus ; toute autre valeur lève KeyError.
    Comment : cherche le numéro dans TITRES_LOIS et renvoie « Loi <n> – <titre> », avec un tiret
    demi-cadratin (–). Exemple : law_title(12) renvoie « Loi 12 – Fautes et incorrections ».
    Sortie : str non vide.
    Piège : les numéros hors de 11 à 17 n'ont pas de titre dans TITRES_LOIS. L'erreur est levée
    pour ne pas écrire un titre inventé.
    """
    if numero not in TITRES_LOIS:
        raise KeyError(f"Pas de titre connu pour la Loi {numero} (numéros acceptés : 11 à 17)")
    return f"Loi {numero} – {TITRES_LOIS[numero]}"


def is_numbered_heading(texte: str) -> bool:
    """Dit si une ligne est un intertitre numéroté, comme « 1. Position de hors-jeu ».

    Entrée : texte (str), ligne déjà normalisée (espaces simples, sans espace en bord).
    Comment : la ligne doit commencer par un nombre de 1 ou 2 chiffres, un point, une espace,
    puis une lettre. Exemple : « 12. Fautes » est vrai ; « 9,15 m du ballon » est faux.
    Sortie : bool. Chaîne vide : faux.
    Piège : seul le début du texte compte. Une ligne en gras qui n'est pas un titre mais qui
    commence ainsi (« 1. Un joueur… ») passe aussi au niveau 2.
    """
    return _NUMEROTE.match(texte) is not None


def is_decor_digits(texte: str) -> bool:
    """Dit si une ligne est faite seulement de chiffres et d'espaces, comme un numéro décoratif.

    Entrée : texte (str), ligne déjà normalisée.
    Comment : il faut au moins un chiffre, puis uniquement des chiffres ou des espaces.
    Exemple : « 1111 » est vrai ; « 9,15 » est faux, la virgule est du texte.
    Sortie : bool. Chaîne vide ou espaces seuls : faux.
    Piège : un numéro isolé dans la zone utile serait aussi visé. L'extraction liste les lignes
    supprimées pour contrôle.
    """
    return _CHIFFRES_SEULS.fullmatch(texte) is not None


def ligne_dans_zone(
    top: float, bottom: float, hauteur: float, marge_haut: float, marge_bas: float
) -> bool:
    """Dit si une ligne est dans la zone de corps d'une page, entre les marges haute et basse.

    Entrée : top et bottom (float, pt, ordonnées de la ligne, origine en haut de la page, top < bottom) ;
    hauteur (float, pt, hauteur de la page, positive) ; marge_haut et marge_bas (float, fractions de la
    hauteur entre 0 et 1, avec marge_haut + marge_bas < 1).
    Comment : la ligne est gardée si top >= marge_haut × hauteur et bottom <= (1 − marge_bas) × hauteur.
    La marge haute exclut l'en-tête, la basse exclut le pied de page. Les deux marges sont séparées
    parce que le corps descend plus bas qu'il ne monte (sur une page de 595,3 pt : corps jusqu'à 555 pt,
    pieds de page à 566 pt). Exemple, hauteur 100 pt, marges 0,08 et 0,05 : une ligne de 90 à 94 pt
    est gardée ; de 90 à 96 pt, exclue (pied de page) ; de 5 à 10 pt, exclue (en-tête).
    Sortie : bool.
    Piège : la comparaison est inclusive sur les deux bords : une ligne dont le bas est exactement à
    (1 − marge_bas) × hauteur est gardée. Sur une page de 595,3 pt, la limite basse est 565,5 pt : un
    pied de page à 566 pt est donc exclu, de peu.
    """
    return top >= marge_haut * hauteur and bottom <= (1 - marge_bas) * hauteur


def fusionner_puces(lignes: list[dict]) -> list[dict]:
    """Colle une puce « • » seule à la ligne de texte qui la suit.

    Entrée : lignes (list[dict]) de {"text", "level"}, dans l'ordre de lecture ; peut être vide.
    Comment : dans le PDF, la puce est parfois une ligne à part, séparée de son texte. Pour chaque
    ligne dont le texte vaut exactement « • », on la retire et on préfixe « • » au texte de la ligne
    suivante, qui garde son niveau. Deux puces de suite : la première n'a pas de texte à porter, elle
    reste seule ; seule la seconde est fusionnée avec la ligne qui suit. Exemple : [« • », « texte »]
    devient [« • texte »] ; [« a », « • », « b », « c »] devient [« a », « • b », « c »].
    Sortie : nouvelle liste (l'entrée n'est pas modifiée), avec une ligne de moins par puce fusionnée.
    Piège : une puce en dernière position reste seule. Une puce suivie d'une ligne qui commence déjà
    par « • » donne « • • texte » ; ce cas n'existe pas dans le corpus actuel.
    """
    sortie = []
    i = 0
    while i < len(lignes):
        ligne = lignes[i]
        suivante = lignes[i + 1] if i + 1 < len(lignes) else None
        if ligne["text"] == "•" and suivante is not None and suivante["text"] != "•":
            sortie.append({**suivante, "text": f"• {suivante['text']}"})
            i += 2
        else:
            sortie.append(dict(ligne))
            i += 1
    return sortie


def regrouper_filets(segments: list[dict]) -> list[dict]:
    """Repère le tableau d'une demi-page à partir de ses filets horizontaux fins.

    Entrée : segments (list[dict]) de {"top", "bottom", "x0", "x1", "linewidth"}, en points ; liste
    vide possible.
    Comment : on garde les traits horizontaux (haut et bas à moins de 0,5 pt), de trait strictement
    inférieur à 0,75 pt et de plus de 30 pt de long : les soulignés et barrés de 1,0 pt sont exclus.
    On groupe par ordonnée arrondie au demi-point ; une ordonnée qui porte au moins 2 segments est un
    filet. Il faut au moins 2 filets. Les bornes de colonnes sont les x0 et x1 des segments retenus,
    triés, deux valeurs à moins de 0,5 pt étant fusionnées. Exemple : 3 filets de 2 segments
    (0 à 50, puis 50 à 100) donnent un tableau aux bornes [0, 50, 100], soit 2 colonnes.
    Sortie : list[dict] de {"filets": [y, ...] triés, "bornes": [x, ...] triés} ; [] si aucun tableau.
    Piège : tous les filets de la demi-page forment un seul tableau ; deux tableaux distincts sur la
    même demi-page seraient fusionnés. Un seul filet, même à 2 segments, ne fait pas de tableau.
    """
    retenus = [
        s
        for s in segments
        if abs(s["top"] - s["bottom"]) < 0.5
        and s["linewidth"] < 0.75
        and s["x1"] - s["x0"] > 30
    ]
    par_y: dict[float, list[dict]] = {}
    for s in retenus:
        par_y.setdefault(round(s["top"] * 2) / 2, []).append(s)
    filets = sorted(y for y, v in par_y.items() if len(v) >= 2)
    if len(filets) < 2:
        return []
    xs = sorted({x for y in filets for s in par_y[y] for x in (s["x0"], s["x1"])})
    bornes: list[float] = []
    for x in xs:
        if not bornes or x - bornes[-1] > 0.5:
            bornes.append(x)
    return [{"filets": filets, "bornes": bornes}]


def table_to_lines(rows: list[list[str | None]]) -> list[str]:
    """Transforme les cellules d'un tableau en lignes de texte, cellules séparées par « | ».

    Entrée : rows (list[list[str | None]]) : une liste par ligne du tableau, une chaîne par cellule,
    None pour une cellule vide ; liste vide possible.
    Comment : chaque cellule est ramenée à un texte sur une ligne (retours à la ligne et espaces
    multiples ou de bord réduits à une espace ; None devient « »). Les cellules d'une ligne sont
    jointes par « | ». Une ligne dont toutes les cellules sont vides est ignorée.
    Exemple : [["x\ny", None, "  b  "]] donne ["x y |  | b"].
    Sortie : list[str], une chaîne par ligne non vide, dans l'ordre ; [] si rows est vide.
    Piège : le séparateur « | » n'est pas échappé : un « | » dans le texte d'une cellule serait
    confondu avec une limite de cellule.
    """
    sortie = []
    for ligne in rows:
        cellules = [" ".join((cellule or "").split()) for cellule in ligne]
        if any(cellules):
            sortie.append(" | ".join(cellules))
    return sortie


def rank_heading_styles(styles: Iterable[tuple[float, bool]]) -> dict[tuple[float, bool], int]:
    """Attribue à chaque style de titre un niveau de 1 à 3 (1 = le plus important).

    Entrée : styles (itérable de couples (taille en pt, gras)). La taille est arrondie au
    demi-point (voir _arrondi_demi_point) ; les styles identiques sont fusionnés.
    Comment : on trie par taille décroissante, puis gras avant non-gras à taille égale ; le
    premier style reçoit le niveau 1, le deuxième le niveau 2, et tous les suivants le niveau 3.
    Exemple : (14 pt gras), (12 pt gras), (12 pt normal) -> niveaux 1, 2, 3.
    Sortie : dict {(taille arrondie, gras): niveau} ; dictionnaire vide si l'entrée est vide.
    Piège : le niveau 3 regroupe tous les styles au-delà du troisième ; 13,5 pt et 14 pt
    restent deux styles distincts.
    """
    distincts = {(_arrondi_demi_point(taille), bool(gras)) for taille, gras in styles}
    ordonnes = sorted(distincts, key=lambda style: (-style[0], not style[1]))
    return {style: min(rang, _NIVEAU_MAX) for rang, style in enumerate(ordonnes, start=1)}


def select_pages(
    pages: list[dict], plages: list[tuple[int, int]]
) -> tuple[list[dict], list[int]]:
    """Garde les pages imprimées demandées par des plages, et signale celles qui manquent.

    Entrée : pages (list[dict]) : chaque élément a une clé « page » (int) ; plages
    (list[tuple[int, int]]) : couples (début, fin) inclus, en numéros imprimés.
    Comment : on calcule l'ensemble des numéros demandés (toutes les plages), on garde les
    pages dont le numéro figure dans cet ensemble, triées par numéro ; on compare ensuite
    cet ensemble aux numéros réellement présents. Exemple : plages [(117, 119), (179, 180)]
    sur les pages 117 à 180 -> 5 pages gardées, aucune manquante.
    Sortie : tuple (pages gardées triées par numéro, numéros demandés absents triés).
    Les deux listes sont vides si tout est présent.
    Piège : une plage dont début > fin ne demande aucune page et n'est pas signalée ; une
    page présente deux fois dans l'entrée est gardée deux fois.
    """
    demandees: set[int] = set()
    for debut, fin in plages:
        demandees.update(range(debut, fin + 1))
    presentes = {page["page"] for page in pages}
    gardees = sorted((p for p in pages if p["page"] in demandees), key=lambda p: p["page"])
    manquantes = sorted(demandees - presentes)
    return gardees, manquantes


def write_pages_jsonl(pages: list[dict], chemin: str | Path) -> None:
    """Écrit les pages dans un fichier JSONL : une ligne JSON par page, dans l'ordre reçu.

    Entrée : pages (list[dict]) au format {"page": int, "lines": [{"text": str, "level": int}]} ;
    chemin (str ou Path) du fichier à créer ou à écraser.
    Comment : chaque page est sérialisée sur une seule ligne avec ensure_ascii=False, pour que
    les accents restent lisibles ; le fichier est encodé en UTF-8.
    Sortie : None.
    Piège : le fichier existant est écrasé sans avertissement, et le dossier parent doit exister.
    """
    with Path(chemin).open("w", encoding="utf-8") as f:
        f.writelines(json.dumps(page, ensure_ascii=False) + "\n" for page in pages)


def load_pages(chemin: str | Path) -> list[dict]:
    """Relit un fichier JSONL écrit par write_pages_jsonl.

    Entrée : chemin (str ou Path) d'un fichier UTF-8 existant, avec une page JSON par ligne.
    Comment : on lit ligne par ligne, on ignore les lignes vides (ou faites seulement de
    blancs), et on décode chaque autre ligne en dict. Exemple : la ligne
    {"page": 117, "lines": []} devient {"page": 117, "lines": []}.
    Sortie : list[dict] dans l'ordre du fichier ; liste vide si le fichier ne contient que des lignes vides.
    Piège : un fichier absent lève FileNotFoundError ; une ligne mal formée lève
    json.JSONDecodeError, elle n'est pas ignorée, pour qu'un corpus abîmé se remarque.
    """
    pages: list[dict] = []
    with Path(chemin).open(encoding="utf-8") as f:
        for ligne in f:
            if ligne.strip():
                pages.append(json.loads(ligne))
    return pages


def cluster_lines(chars: list[dict], y_gap: float) -> list[list[dict]]:
    """Regroupe des caractères en lignes d'après la proximité verticale de leur haut.

    Entrée : chars (list[dict]), caractères avec au moins les clés text, x0, x1, top, size ;
    y_gap (float, en points, strictement positif) : écart maximal de « top » par rapport au
    premier caractère de la ligne courante pour rester dans la même ligne.
    Comment : on trie par top ; un caractère ouvre une nouvelle ligne si son top dépasse celui
    du premier caractère de la ligne courante de plus de y_gap ; chaque ligne est ensuite triée
    par x0. Exemple : tops 0 et 4 avec y_gap 3 donnent 2 lignes ; avec y_gap 5, une seule ligne.
    Sortie : list[list[dict]], une liste de caractères par ligne ; liste vide si chars est vide.
    Piège : l'ancrage est le premier caractère de la ligne, pas le dernier : une suite de caractères
    qui descend peu à peu peut se couper en deux lignes. Lève ValueError si y_gap <= 0.
    """
    if y_gap <= 0:
        raise ValueError("y_gap doit être strictement positif")
    lignes: list[list[dict]] = []
    ancrage = 0.0
    for caractere in sorted(chars, key=lambda c: c["top"]):
        if not lignes or caractere["top"] - ancrage > y_gap:
            lignes.append([])
            ancrage = caractere["top"]
        lignes[-1].append(caractere)
    return [sorted(ligne, key=lambda c: c["x0"]) for ligne in lignes]


def cle_police(caractere: dict) -> tuple[str, float]:
    """Donne la clé de police d'un caractère : nom sans préfixe de sous-ensemble, et taille arrondie.

    Entrée : caractere (dict) avec fontname (str, par exemple « ABCDEF+Cambria-Bold ») et size
    (float, en pt, positif).
    Comment : on garde ce qui suit le dernier « + » du nom, qui retire le préfixe du sous-ensemble
    embarqué dans le PDF, puis on arrondit la taille au dixième de point.
    Exemple : {"fontname": "ABCDEF+Cambria", "size": 9.04} -> ("Cambria", 9.0).
    Sortie : tuple (str, float).
    Piège : deux sous-ensembles d'une même police ont la même clé, ce qui est voulu ; le nom
    « Cambria-Bold » reste une autre police que « Cambria ».
    """
    return (caractere["fontname"].split("+")[-1], round(caractere["size"], 1))


def cle_police_majoritaire(chars: list[dict]) -> tuple[str, float] | None:
    """Donne la clé de police la plus fréquente parmi des caractères : la police du corps du texte.

    Entrée : chars (list[dict]) caractères avec fontname et size ; peut être vide.
    Comment : on compte la clé de chaque caractère (cle_police) et on prend la plus fréquente.
    Sur une demi-page des Lois du Jeu, c'est Cambria 9 pt.
    Exemple : trois caractères Cambria 9 pt et un Roag-Bold 9 pt donnent ("Cambria", 9.0).
    Sortie : tuple (str, float), ou None si chars est vide.
    Piège : en cas d'égalité, c'est la clé rencontrée en premier qui gagne ; une demi-page où le gras
    domine donnerait une fausse police de corps.
    """
    compte = Counter(cle_police(caractere) for caractere in chars)
    if not compte:
        return None
    return compte.most_common(1)[0][0]


def overlapping_font_pairs(chars: list[dict]) -> int:
    """Compte les paires de caractères voisines, de polices différentes, qui se chevauchent.

    Entrée : chars (list[dict]) caractères d'une ligne, avec text, x0, x1, fontname et size.
    Comment : on écarte les blancs, on trie par x0 ; pour chaque paire consécutive de clés de police
    différentes, on mesure le recouvrement horizontal. La paire compte si ce recouvrement dépasse
    30 % de la largeur du plus étroit des deux caractères.
    Exemple : « V » (Cambria, x 54 à 58) et « M » (Roag-Bold, x 54 à 58) se recouvrent sur 4 pt,
    soit plus de 1,2 pt : une paire.
    Sortie : int >= 0 ; 0 si la ligne n'a qu'une police ou si ses polices se suivent sans se recouvrir.
    Piège : un mot en gras au milieu d'une phrase ne recouvre pas ses voisins et n'est pas compté.
    Un exposant qui recouvre fortement son voisin est compté aussi : le rapport liste les lignes
    réellement séparées.
    """
    tries = sorted((c for c in chars if c["text"].strip()), key=lambda c: c["x0"])
    n = 0
    for a, b in itertools.pairwise(tries):
        if cle_police(a) == cle_police(b):
            continue
        recouvrement = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])
        plus_etroit = min(a["x1"] - a["x0"], b["x1"] - b["x0"])
        if plus_etroit > 0 and recouvrement > PART_CHEVAUCHEMENT * plus_etroit:
            n += 1
    return n


def split_overlapping_fonts(chars: list[dict], corps: tuple[str, float]) -> list[list[dict]]:
    """Sépare une ligne mélangée en groupes par police : le corps du texte d'abord, les autres ensuite.

    Entrée : chars (list[dict]) caractères d'une ligne, blancs compris ; corps (tuple (str, float)),
    clé de police du corps, par exemple ("Cambria", 9.0).
    Comment : si overlapping_font_pairs(chars) vaut 0, la ligne est renvoyée intacte, en un seul
    groupe. Sinon on fait un groupe par clé de police : celui du corps en premier, puis les autres
    dans l'ordre de leur premier caractère en x. Chaque caractère, blanc compris, va dans le groupe
    de sa propre police : un espace du corps reste dans le corps. Chaque groupe est trié par x0.
    Exemple : « V » et « o » (Cambria 9) puis « M » (Roag-Bold 8,6) qui se recouvrent donnent
    [[V, o], [M]].
    Sortie : list[list[dict]] ; liste vide si chars est vide, sinon au moins un groupe.
    Piège : la ligne entière est séparée dès qu'une paire se recouvre, y compris un mot en gras
    qui ne recouvre rien et se trouve sur la même ligne.
    """
    if not chars:
        return []
    if overlapping_font_pairs(chars) == 0:
        return [chars]
    groupes: dict[tuple[str, float], list[dict]] = {}
    for caractere in sorted(chars, key=lambda c: c["x0"]):
        groupes.setdefault(cle_police(caractere), []).append(caractere)
    ordre = sorted(groupes, key=lambda k: (k != corps, groupes[k][0]["x0"]))
    return [groupes[k] for k in ordre]


def espaces_de_ligne(ligne: dict, blancs: list[dict]) -> list[dict]:
    """Garde les caractères blancs (espaces réels du PDF) qui appartiennent à une ligne.

    Entrée : ligne (dict avec top, bottom, x0, x1) ; blancs (list[dict]) caractères blancs de la
    moitié de page, avec top, bottom, x0 et x1.
    Comment : pdfplumber ne renvoie pas les blancs dans les caractères d'une ligne, mais il s'en
    sert pour poser les espaces entre les mots. On rattache donc à la ligne les blancs dont le centre
    vertical est à moins d'une demi-hauteur de ligne du centre de la ligne, et dont le x0 tombe dans
    la largeur de la ligne. Exemple : une ligne de 10 à 20 pt (centre 15, demi-hauteur 5) garde un
    blanc de 11 à 19 pt, et écarte un blanc de 25 à 33 pt.
    Sortie : list[dict], éventuellement vide.
    Piège : une ligne qui mélange deux polices de tailles différentes a une bande plus haute ; les
    blancs d'une ligne voisine ne sont pas rattachés tant que les lignes sont espacées de plus d'une
    hauteur de ligne.
    """
    centre = (ligne["top"] + ligne["bottom"]) / 2
    demi_hauteur = (ligne["bottom"] - ligne["top"]) / 2
    return [
        blanc
        for blanc in blancs
        if abs((blanc["top"] + blanc["bottom"]) / 2 - centre) <= demi_hauteur
        and ligne["x0"] <= blanc["x0"] <= ligne["x1"]
    ]


def chars_to_text(chars: list[dict]) -> str:
    """Reconstitue le texte d'une suite de caractères, avec un espace là où le blanc est large.

    Entrée : chars (list[dict]) caractères avec text, x0 et x1, blancs compris ; peut être vide.
    Comment : on trie par x0 ; entre deux caractères voisins on insère un espace si le blanc
    (x0 du suivant moins x1 du précédent) dépasse TOLERANCE_X, soit 2,2 pt (M1a3 T4).
    Un blanc déjà présent dans la suite n'est pas doublé. Exemple : A (0 à 4), B (4 à 8),
    C (12 à 16) donnent « AB C ».
    Sortie : str ; chaîne vide si chars est vide.
    Piège : ne reproduit pas tout le calcul de pdfplumber (ni tolérance verticale, ni saut de ligne) :
    sert seulement aux groupes issus d'une séparation par police. Les espaces réels du PDF doivent
    donc être passés avec les caractères, sans quoi les mots se collent.
    """
    if not chars:
        return ""
    tries = sorted(chars, key=lambda c: c["x0"])
    morceaux = [tries[0]["text"]]
    for precedent, suivant in itertools.pairwise(tries):
        blanc_present = not precedent["text"].strip() or not suivant["text"].strip()
        if not blanc_present and suivant["x0"] - precedent["x1"] > TOLERANCE_X:
            morceaux.append(" ")
        morceaux.append(suivant["text"])
    return "".join(morceaux)


def base_du_caractere(caractere: dict, hauteur: float) -> float:
    """Donne la ligne d'écriture d'un caractère, mesurée depuis le haut de la page.

    Entrée : caractere (dict pdfplumber avec « matrix », 6 nombres) ; hauteur (float, pt, hauteur
    de la page, positive).
    Comment : le sixième nombre de la matrice est l'ordonnée de la ligne d'écriture depuis le bas ;
    on la renverse : hauteur − matrix[5]. Contrairement à « top », elle ne dépend pas de la police.
    Exemple : page de 595,3 pt, matrix[5] = 495,3 -> 100,0.
    Sortie : float (pt, origine en haut).
    Piège : KeyError si le caractère n'a pas de « matrix ».
    """
    return hauteur - caractere["matrix"][5]


def regrouper_par_base(
    chars: list[dict], hauteur: float, tolerance: float = TOLERANCE_BASE
) -> list[list[dict]]:
    """Regroupe des caractères en lignes selon leur ligne d'écriture, puis les trie de gauche à droite.

    Entrée : chars (list[dict]) caractères avec « matrix » et « x0 » ; hauteur (float, pt, de la page) ;
    tolerance (float, pt, strictement positive) : écart maximal de base avec le premier caractère de la ligne.
    Comment : on trie par base ; un caractère ouvre une nouvelle ligne si sa base dépasse celle du
    premier caractère de la ligne courante de plus de tolerance ; chaque ligne est triée par x0.
    Exemple : un Cambria (top 88) et un Cambria-Bold (top 107,5) de même base 100 font une seule ligne.
    Sortie : list[list[dict]] de haut en bas ; [] si chars est vide.
    Piège : une moitié de page à deux colonnes verticales alignées donnerait une ligne mélangée ;
    l'appelant fournit déjà une seule colonne. ValueError si tolerance <= 0.
    """
    if tolerance <= 0:
        raise ValueError("tolerance doit être strictement positive")
    lignes: list[list[dict]] = []
    ancrage = 0.0
    for caractere in sorted(chars, key=lambda c: base_du_caractere(c, hauteur)):
        base = base_du_caractere(caractere, hauteur)
        if not lignes or base - ancrage > tolerance:
            lignes.append([])
            ancrage = base
        lignes[-1].append(caractere)
    return [sorted(ligne, key=lambda c: c["x0"]) for ligne in lignes]


def indices_barres(traits: list[dict], chars: list[dict], hauteur: float) -> set[int]:
    """Repère les caractères barrés par un trait rouge sombre de 1,0 pt.

    Entrée : traits (list[dict] avec x0, x1, top, bottom, linewidth, stroking_color) ; chars
    (list[dict] avec x0, x1, size, matrix) ; hauteur (float, pt, de la page).
    Comment : on ne garde que les traits horizontaux (top et bottom à moins de 0,5 pt), de largeur
    EPAISSEUR_BARRE et de couleur COULEUR_BARRE. Un caractère est barré si le centre de sa boîte en x
    est sous le trait et si 0,5 < base − y du trait < 0,6 × taille : le trait traverse les lettres.
    Un trait sur la ligne d'écriture (écart de −2,5 à 0,5 pt) est un souligné, pas un barré.
    Exemple : base 100, taille 9 pt, trait à y = 96 : écart 4 -> barré (limite 5,4) ; trait à y = 101,5 : souligné.
    Sortie : set[int] des positions dans chars ; vide si aucun trait ne convient.
    Piège : un trait de 1,0 pt de cette couleur qui ne serait pas un barré (filet décoratif) le serait quand même.
    """
    retenus = [
        t
        for t in traits
        if abs(t["top"] - t["bottom"]) < 0.5
        and t.get("linewidth") == EPAISSEUR_BARRE
        and tuple(round(v, 2) for v in (t.get("stroking_color") or ())) == COULEUR_BARRE
    ]
    barres: set[int] = set()
    for i, c in enumerate(chars):
        centre = (c["x0"] + c["x1"]) / 2
        base = base_du_caractere(c, hauteur)
        for t in retenus:
            if t["x0"] <= centre <= t["x1"] and 0.5 < base - t["top"] < 0.6 * c["size"]:
                barres.add(i)
                break
    return barres


def texte_avec_barres(chars: list[dict]) -> str:
    """Reconstitue le texte d'une ligne en entourant chaque suite de caractères barrés par « ~~ ».

    Entrée : chars (list[dict]) caractères d'une ligne, blancs compris, avec text, x0, x1 ; la clé
    booléenne « barre » (absente = faux) marque les caractères barrés ; peut être vide.
    Comment : on suit chars_to_text (espace insérée si le blanc dépasse TOLERANCE_X, sans doubler un
    blanc présent) ; une espace insérée est barrée si ses deux voisins le sont. Chaque suite barrée est
    entourée de « ~~ », les espaces de bord sortent des marques, une suite vide est omise.
    Exemple : a, espace, b (barré), espace (barré), c (barré), espace, d donne « a ~~b c~~ d ».
    Sortie : str ; chaîne vide si chars est vide.
    Piège : une suite barrée faite seulement d'espaces ne laisse aucune marque.
    """
    if not chars:
        return ""
    tries = sorted(chars, key=lambda c: c["x0"])
    elements: list[tuple[str, bool]] = [(tries[0]["text"], bool(tries[0].get("barre")))]
    for precedent, suivant in itertools.pairwise(tries):
        blanc_present = not precedent["text"].strip() or not suivant["text"].strip()
        if not blanc_present and suivant["x0"] - precedent["x1"] > TOLERANCE_X:
            elements.append((" ", bool(precedent.get("barre")) and bool(suivant.get("barre"))))
        elements.append((suivant["text"], bool(suivant.get("barre"))))
    morceaux: list[str] = []
    i = 0
    while i < len(elements):
        if not elements[i][1]:
            morceaux.append(elements[i][0])
            i += 1
            continue
        j = i
        while j < len(elements) and elements[j][1]:
            j += 1
        suite = "".join(t for t, _ in elements[i:j])
        coeur = suite.strip()
        if coeur:
            debut = suite[: len(suite) - len(suite.lstrip())]
            fin = suite[len(suite.rstrip()) :]
            morceaux.append(f"{debut}~~{coeur}~~{fin}")
        else:
            morceaux.append(suite)
        i = j
    return "".join(morceaux)


def ligne_gardee(ligne: dict, hauteur: float, marge_haut: float, marge_bas: float) -> bool:
    """Dit si une ligne est dans la zone de corps, le bas étant jugé sur la ligne d'écriture.

    Entrée : ligne (dict avec « top » et « base », pt, origine en haut) ; hauteur (float, pt) ;
    marge_haut et marge_bas (float, fractions de la hauteur), comme ligne_dans_zone.
    Comment : appelle ligne_dans_zone avec la base à la place du bas de la boîte : le bas d'une boîte
    dépend de la police et dépassait 95 % pour des lignes du corps (p. 131, 132, 139, 179).
    Exemple : page de 595,3 pt, base 552, bas de boîte 574 -> gardée.
    Sortie : bool.
    Piège : un pied de page dont la base serait sous 565,5 pt passerait ; à contrôler à l'extraction.
    """
    return ligne_dans_zone(ligne["top"], ligne["base"], hauteur, marge_haut, marge_bas)


# Pages relues par Mathis contre le PDF (spec M1a2, T8) : numéros imprimés, dans cet ordre.
PAGES_RELECTURE = (117, 123, 124, 131, 139, 144, 147, 148, 156, 182, 198, 199, 200)


def audit_corpus_markdown(pages: list[dict], numeros: tuple[int, ...] = PAGES_RELECTURE) -> str:
    """Produit le Markdown de relecture du corpus : une section par page demandée, lignes numérotées.

    Entrée : pages (list[dict]) au format de pages.jsonl (clés « page » et « lines », chaque ligne
    avec « text » et « level ») ; numeros (tuple[int, ...]) : numéros imprimés des pages à écrire,
    dans l'ordre voulu.
    Comment : pour chaque numéro, on écrit « ## Page <n> », puis une ligne par texte, numérotée à
    partir de 1, avec le niveau entre crochets : « 3. [2] 1. Position de hors-jeu ». Une page sans
    ligne reçoit « Aucune ligne. ». Le résultat ne dépend que des entrées : deux appels donnent le même texte.
    Exemple : une page dont la première ligne est un titre de niveau 1 donne « 1. [1] Loi 11 – Hors-jeu ».
    Sortie : str en UTF-8 (Markdown), terminé par un saut de ligne.
    Piège : ValueError si un numéro demandé n'est pas dans pages : une relecture incomplète ne doit
    pas passer pour complète.
    """
    par_numero = {page["page"]: page["lines"] for page in pages}
    sections = [
        "# Relecture du corpus",
        "Fichier généré par `python -m rag.corpus --audit` : ne pas le modifier à la main.",
    ]
    for numero in numeros:
        if numero not in par_numero:
            raise ValueError(f"page {numero} absente du corpus")
        lignes = [
            f"{indice}. [{ligne['level']}] {ligne['text']}"
            for indice, ligne in enumerate(par_numero[numero], start=1)
        ]
        corps = lignes if lignes else ["Aucune ligne."]
        sections.append("\n".join([f"## Page {numero}", "", *corps]))
    return "\n\n".join(sections) + "\n"


def main(argv: list[str] | None = None) -> None:
    """Point d'entrée : écrit la relecture du corpus (uv run python -m rag.corpus --audit ...).

    Entrée : arguments de la ligne de commande : --audit (chemin du Markdown à écrire, obligatoire),
    --pages (défaut data/corpus/pages.jsonl). argv (list[str] ou None) remplace sys.argv pour les tests.
    Comment : charge le corpus avec load_pages, produit le texte avec audit_corpus_markdown pour
    PAGES_RELECTURE, puis l'écrit en UTF-8.
    Sortie : aucune valeur ; écrit le fichier et affiche le nombre de pages écrites.
    Piège : si une page de PAGES_RELECTURE manque dans le corpus, ValueError est levée et rien n'est
    écrit.
    """
    parser = argparse.ArgumentParser(description="Écrit la relecture du corpus, page par page.")
    parser.add_argument("--audit", required=True, type=Path, help="fichier Markdown à écrire")
    parser.add_argument("--pages", default="data/corpus/pages.jsonl", type=Path, help="fichier pages.jsonl")
    args = parser.parse_args(argv)
    texte = audit_corpus_markdown(load_pages(args.pages))
    args.audit.write_text(texte, encoding="utf-8")
    print(f"{len(PAGES_RELECTURE)} pages écrites dans {args.audit}")


if __name__ == "__main__":
    main()
