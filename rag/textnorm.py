import re
import unicodedata

# Caractères à remplacer avant la comparaison : apostrophes typographiques,
# espaces insécables (deviennent des espaces) et traits d'union conditionnels (supprimés).
_TABLE = str.maketrans(
    {
        "’": "'",  # apostrophe typographique
        "‘": "'",  # guillemet simple ouvrant
        "ʼ": "'",  # modificateur apostrophe
        " ": " ",  # espace insécable
        " ": " ",  # espace fine insécable
        "­": None,  # trait d'union conditionnel
    }
)
_BLANCS = re.compile(r"\s+")
_PASSAGES_BARRES = re.compile(r"~~.*?~~", flags=re.DOTALL)
_ESPACES_MULTIPLES = re.compile(r" +")


def normalize_for_match(texte: str) -> str:
    """Donne la forme comparable d'un texte, pour chercher une ancre dans un chunk.

    Entrée : texte (str) quelconque, éventuellement vide. Aucune valeur interdite.
    Comment : 1) normalisation NFC (un e suivi d'un accent combinant devient é) ;
    2) remplacement des apostrophes typographiques par « ' », des espaces insécables
    par un espace, et suppression des traits d'union conditionnels ; 3) passage en
    minuscules (casefold) ; 4) réduction de toute suite de blancs (espaces, tabulations,
    retours à la ligne) à un seul espace, et rognage des bords ; 5) NFC à nouveau.
    Exemple : « L’Arbitre  siffle » -> « l'arbitre siffle ».
    Sortie : str en forme NFC, sans majuscule, sans espace double, sans bord blanc.
    Une chaîne vide ou composée seulement de blancs donne « ».
    Piège : les accents sont conservés (é reste é) : la comparaison reste sensible
    aux accents, seule leur écriture décomposée est unifiée.
    """
    s = unicodedata.normalize("NFC", texte).translate(_TABLE).casefold()
    s = _BLANCS.sub(" ", s).strip()
    return unicodedata.normalize("NFC", s)


def strip_strike_marks(texte: str) -> str:
    """Retire uniquement les marques « ~~ » d'un texte, en gardant le texte barré.

    Entrée : texte (str) quelconque, éventuellement vide. Aucune valeur interdite.
    Comment : remplace chaque occurrence de « ~~ » par une chaîne vide, sans modifier
    les espaces ni les passages qui étaient entre les marques. Exemple :
    « un maximum de ~~six~~ huit peuvent » -> « un maximum de six huit peuvent ».
    Sortie : str sans aucune marque « ~~ ».
    """
    return texte.replace("~~", "")


def drop_struck_text(texte: str) -> str:
    """Retire chaque passage barré « ~~…~~ » entier pour préparer le texte vectorisé.

    Entrée : texte (str) quelconque, éventuellement multiligne ou vide. Aucune valeur interdite.
    Comment : 1) supprime chaque passage « ~~…~~ » (y compris son contenu) ; 2) sur chaque
    ligne séparée par « \\n », réduit les suites d'espaces à une seule et rogne les espaces
    de bord sans toucher aux retours à la ligne. Exemple :
    « un maximum de ~~six~~ huit peuvent » -> « un maximum de huit peuvent ».
    Sortie : str nettoyée pour l'indexation vectorielle ; chaîne vide si tout était barré.
    Piège : suppose que les marques « ~~ » vont par paires ; un « ~~ » orphelin reste tel quel.
    """
    sans_barres = _PASSAGES_BARRES.sub("", texte)
    return "\n".join(
        _ESPACES_MULTIPLES.sub(" ", ligne).strip(" ") for ligne in sans_barres.split("\n")
    )
