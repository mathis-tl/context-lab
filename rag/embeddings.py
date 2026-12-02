"""Calcul d'embeddings par fenêtres glissantes, normalisation L2 et cache par empreinte."""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Callable, Sequence
from pathlib import Path

from rag.config import (
    EMBEDDING_CACHE_DIR,
    EMBEDDING_MODEL,
    FAKE_EMBEDDING_DIM,
    WINDOW_OVERLAP,
    WINDOW_TOKENS,
)
from rag.textnorm import normalize_for_match


def normalize(vec: Sequence[float]) -> list[float]:
    """Normalise un vecteur numérique à longueur euclidienne 1.

    Entrée : vec (Sequence[float]), vecteur non vide de nombres flottants.
    Comment : calcule la norme L2 = sqrt(somme des carrés) et divise chaque coordonnée
    par cette norme. Exemple : [3.0, 4.0] -> [0.6, 0.8].
    Sortie : list[float] de même dimension et de norme 1.
    Piège : lève ValueError si le vecteur est vide ou de norme nulle.
    """
    if not vec:
        raise ValueError("Vecteur vide impossible à normaliser.")
    norme = math.sqrt(sum(float(x) * float(x) for x in vec))
    if norme == 0.0:
        raise ValueError("Vecteur nul impossible à normaliser.")
    return [float(x) / norme for x in vec]


def make_windows(
    embed_text: str,
    window_tokens: int = WINDOW_TOKENS,
    overlap: int = WINDOW_OVERLAP,
    tokenize: Callable[[str], list[str]] | None = None,
    detokenize: Callable[[list[str]], str] | None = None,
) -> list[tuple[int, int, str]]:
    """Découpe un texte en fenêtres glissantes de tokens avec chevauchement.

    Entrée : embed_text (str) ; window_tokens (int > 0, défaut 128) ; overlap (int >= 0 et
    < window_tokens, défaut 32) ; tokenize / detokenize (callables optionnels, défaut mots).
    Comment : avance par pas de (window_tokens - overlap). Si le texte tient dans
    window_tokens, renvoie une seule fenêtre ; la dernière fenêtre est bornée à la fin
    du texte. Exemple : 300 tokens, fenêtre 128, chevauchement 32 (pas 96) donne 3 fenêtres
    (0..128), (96..224) et (192..300).
    Sortie : list[tuple[int, int, str]] de (début, fin, texte_fenêtre) ; liste vide si
    embed_text est vide.
    Piège : lève ValueError si window_tokens <= 0, overlap < 0 ou overlap >= window_tokens.
    """
    if window_tokens <= 0 or overlap < 0 or overlap >= window_tokens:
        raise ValueError(f"Paramètres invalides : window_tokens={window_tokens}, overlap={overlap}.")
    tok_fn = tokenize or (lambda s: s.split())
    detok_fn = detokenize or (lambda toks: " ".join(toks))
    tokens = tok_fn(embed_text)
    if not tokens:
        return []
    n = len(tokens)
    if n <= window_tokens:
        return [(0, n, detok_fn(tokens))]
    pas = window_tokens - overlap
    fenetres: list[tuple[int, int, str]] = []
    debut = 0
    while debut < n:
        fin = min(debut + window_tokens, n)
        fenetres.append((debut, fin, detok_fn(tokens[debut:fin])))
        if fin >= n:
            break
        debut += pas
    return fenetres


class FakeEmbedder:
    """Embedder déterministe sans réseau ni PyTorch pour les tests et le local."""

    def __init__(self, dim: int = FAKE_EMBEDDING_DIM) -> None:
        """Initialise l'embedder factice avec une dimension fixe (défaut 16).

        Entrée : dim (int > 0, défaut FAKE_EMBEDDING_DIM = 16).
        Comment : stocke la dimension cible ; aucun modèle externe n'est chargé.
        Sortie : instance FakeEmbedder prête à vectoriser.
        """
        if dim <= 0:
            raise ValueError("dim doit être strictement positif.")
        self.dim = dim
        self.model_name = "fake-embedder"
        self.version = "1"

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Calcule des vecteurs déterministes et normalisés par hachage de mots.

        Entrée : texts (Sequence[str]) de chaînes à vectoriser.
        Comment : projette chaque mot normalisé (et son signe) dans un vecteur de taille
        dim via blake2b, puis normalise à longueur 1 (repli sur le texte complet si nul).
        Deux textes partageant des mots obtiennent une similarité cosinus positive.
        Sortie : list[list[float]] de vecteurs de longueur 1.
        """
        resultat: list[list[float]] = []
        for texte in texts:
            vec = [0.0] * self.dim
            mots = normalize_for_match(texte).split()
            for mot in mots:
                digest = hashlib.blake2b(mot.encode("utf-8"), digest_size=8).digest()
                idx = int.from_bytes(digest[:4], "little") % self.dim
                signe = 1.0 if (digest[4] & 1) == 0 else -1.0
                vec[idx] += signe
            if all(x == 0.0 for x in vec):
                digest = hashlib.blake2b(texte.encode("utf-8"), digest_size=8).digest()
                vec[int.from_bytes(digest[:4], "little") % self.dim] = 1.0
            resultat.append(normalize(vec))
        return resultat


class FastembedEmbedder:
    """Wrapper léger autour de fastembed (importé uniquement à l'instanciation)."""

    def __init__(
        self,
        model_name: str = EMBEDDING_MODEL,
        cache_dir: str | Path = EMBEDDING_CACHE_DIR,
    ) -> None:
        """Charge le modèle ONNX fastembed (à utiliser uniquement dans GitHub Actions).

        Entrée : model_name (str, défaut EMBEDDING_MODEL) ; cache_dir (str | Path).
        Comment : importe fastembed.TextEmbedding dans le constructeur pour éviter toute
        dépendance locale hors Actions, puis initialise le modèle avec cache_dir.
        Sortie : instance FastembedEmbedder prête à appeler embed().
        Piège : lève ImportError si le groupe optionnel « embed » n'est pas installé.
        """
        import fastembed
        from fastembed import TextEmbedding

        self.model_name = model_name
        self.version = getattr(fastembed, "__version__", "unknown")
        self._model = TextEmbedding(model_name=model_name, cache_dir=str(cache_dir))

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Vectorise une séquence de textes via fastembed et normalise chaque vecteur.

        Entrée : texts (Sequence[str]) de fenêtres ou requêtes.
        Comment : appelle self._model.embed(list(texts)) puis normalise chaque vecteur à
        longueur 1. Exemple : 64 fenêtres -> 64 vecteurs de 384 dimensions.
        Sortie : list[list[float]] de vecteurs normalisés.
        """
        if not texts:
            return []
        return [normalize(v.tolist()) for v in self._model.embed(list(texts))]


def make_fingerprint(
    model_name: str,
    fastembed_version: str,
    window_tokens: int,
    overlap: int,
    text: str,
) -> str:
    """Calcule l'empreinte SHA-256 d'une fenêtre pour indexer le cache de vecteurs.

    Entrée : model_name (str) ; fastembed_version (str) ; window_tokens (int) ;
    overlap (int) ; text (str, contenu de la fenêtre).
    Comment : sérialise le tuple en JSON UTF-8 canonique puis applique SHA-256.
    Sortie : str hexadécimale de 64 caractères.
    """
    payload = json.dumps(
        [model_name, fastembed_version, window_tokens, overlap, text],
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def embed_in_batches(
    texts: Sequence[str],
    embedder: FakeEmbedder | FastembedEmbedder,
    batch_size: int = 64,
    cache: dict[str, list[float]] | None = None,
    window_tokens: int = WINDOW_TOKENS,
    overlap: int = WINDOW_OVERLAP,
) -> tuple[list[list[float]], dict[str, int]]:
    """Vectorise des textes par lots en réutilisant un cache indexé par empreinte.

    Entrée : texts (Sequence[str]) ; embedder ; batch_size (int > 0, défaut 64) ;
    cache (dict[str, list[float]] optionnel, modifié sur place) ; window_tokens et overlap.
    Comment : 1) calcule l'empreinte de chaque texte ; 2) sépare les empreintes déjà en
    cache des textes manquants (dédupliqués) ; 3) appelle embedder.embed par lots de
    batch_size uniquement sur les manquants ; 4) remplit le cache et restitue l'ordre.
    Exemple : relancer sans changement donne computed=0, cached=len(texts).
    Sortie : tuple (vecteurs, {"computed": int, "cached": int}).
    Piège : lève ValueError si batch_size <= 0.
    """
    if batch_size <= 0:
        raise ValueError("batch_size doit être strictement positif.")
    memo = cache if cache is not None else {}
    model_name = getattr(embedder, "model_name", EMBEDDING_MODEL)
    version = getattr(embedder, "version", "unknown")

    keys = [make_fingerprint(model_name, version, window_tokens, overlap, t) for t in texts]
    missing_pairs: list[tuple[str, str]] = []
    seen_missing: set[str] = set()
    cached_count = 0

    for key, text in zip(keys, texts, strict=True):
        if key in memo or key in seen_missing:
            cached_count += 1
        else:
            seen_missing.add(key)
            missing_pairs.append((key, text))

    for i in range(0, len(missing_pairs), batch_size):
        lot = missing_pairs[i : i + batch_size]
        vecs = embedder.embed([t for _, t in lot])
        for (key, _), vec in zip(lot, vecs, strict=True):
            memo[key] = vec

    return [memo[k] for k in keys], {"computed": len(missing_pairs), "cached": cached_count}


def load_vector_cache(path: Path) -> dict[str, list[float]]:
    """Charge un cache de vecteurs depuis un fichier JSON sur disque.

    Entrée : path (Path) du fichier JSON.
    Comment : renvoie un dictionnaire vide si le fichier n'existe pas encore.
    Sortie : dict[str, list[float]] indexé par empreinte.
    """
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_vector_cache(path: Path, cache: dict[str, list[float]]) -> None:
    """Enregistre le cache de vecteurs au format JSON sur disque.

    Entrée : path (Path) cible ; cache (dict[str, list[float]]).
    Comment : crée les répertoires parents si besoin puis écrit le JSON.
    Sortie : None.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cache), encoding="utf-8")
