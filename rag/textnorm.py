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
