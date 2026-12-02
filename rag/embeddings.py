"""Calcul d'embeddings par fenêtres glissantes, normalisation L2 et cache par empreinte."""

from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from rag.config import (
    EMBEDDING_CACHE_DIR,
    EMBEDDING_DOC_PREFIX,
    EMBEDDING_MAX_TOKENS,
    EMBEDDING_MODEL,
    EMBEDDING_QUERY_PREFIX,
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
    offsets: Callable[[str], list[tuple[int, int]]] | None = None,
    count: Callable[[str], int] | None = None,
) -> list[tuple[int, int, str]]:
    """Découpe un texte en fenêtres glissantes de tokens avec chevauchement.

    Entrée : embed_text (str) ; window_tokens (int > 0, défaut 128) ; overlap (int >= 0 et
    < fenêtre utile, défaut 32) ; tokenize / detokenize (callables optionnels, défaut mots) ;
    offsets (callable optionnel renvoyant les bornes (début, fin) en caractères des tokens
    sans jetons spéciaux) ; count (callable optionnel comptant les tokens d'une fenêtre,
    jetons spéciaux inclus, pour raccourcir si la retokenisation dépasse window_tokens).
    Comment : en mode offsets (tokens du modèle), réserve 2 places pour les jetons spéciaux
    (fenêtre utile = window_tokens - 2 = 126, pas = 94) et découpe directement embed_text
    par plages de caractères pour garantir un extrait exact. Si count est fourni et dépasse
    window_tokens, raccourcit fin d'un token à la fois tout en interdisant tout trou
    (fin <= debut + pas) ou fenêtre vide. En mode mots (défaut pour FakeEmbedder), avance
    par pas de (window_tokens - overlap).
    Sortie : list[tuple[int, int, str]] de (début, fin, texte_fenêtre) ; liste vide si
    embed_text est vide.
    Piège : lève ValueError si les paramètres sont invalides, si le raccourcissement crée
    un trou ou une fenêtre vide, ou si la borne de sécurité est atteinte.
    """
    if offsets is not None:
        content_window = window_tokens - 2
        if content_window <= 0 or overlap < 0 or overlap >= content_window:
            raise ValueError(
                f"Paramètres invalides : window_tokens={window_tokens}, overlap={overlap}."
            )
        offs = offsets(embed_text)
        if not offs:
            return []
        n = len(offs)
        if n <= content_window and count is None:
            return [(0, n, embed_text[offs[0][0] : offs[-1][1]])]
        pas = content_window - overlap
        fenetres: list[tuple[int, int, str]] = []
        debut = 0
        while debut < n:
            fin = min(debut + content_window, n)
            char_start = offs[debut][0]
            texte_fenetre = embed_text[char_start : offs[fin - 1][1]]
            if count is not None:
                max_steps = fin - debut
                steps = 0
                while count(texte_fenetre) > window_tokens:
                    steps += 1
                    if steps > max_steps:
                        raise ValueError(
                            f"Borne de sécurité atteinte sur la fenêtre [{debut}, {fin})."
                        )
                    fin -= 1
                    if fin <= debut or (fin < n and fin <= debut + pas):
                        raise ValueError(
                            f"Impossible de raccourcir la fenêtre [{debut}, {fin}) "
                            "sans trou ni fenêtre vide."
                        )
                    texte_fenetre = embed_text[char_start : offs[fin - 1][1]]
            fenetres.append((debut, fin, texte_fenetre))
            if fin >= n:
                break
            debut += pas
        return fenetres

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
    fenetres = []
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
        self.query_prefix = ""
        self.doc_prefix = ""

    def embed_queries(self, texts: Sequence[str]) -> list[list[float]]:
        """Préfixe les requêtes avec query_prefix puis appelle embed().

        Entrée : texts (Sequence[str]) de questions.
        Comment : préfixe chaque texte par self.query_prefix puis délègue à embed().
        Sortie : list[list[float]] de vecteurs normalisés.
        """
        return self.embed([f"{self.query_prefix}{t}" for t in texts])

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """Préfixe les documents avec doc_prefix puis appelle embed().

        Entrée : texts (Sequence[str]) de chunks.
        Comment : préfixe chaque texte par self.doc_prefix puis délègue à embed().
        Sortie : list[list[float]] de vecteurs normalisés.
        """
        return self.embed([f"{self.doc_prefix}{t}" for t in texts])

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


class ModelTokenizer:
    """Découpeur réel du modèle d'embeddings sans troncature ni remplissage."""

    def __init__(self, tokenizer_or_path: str | Path | Any) -> None:
        """Charge une copie du tokenizer HuggingFace sans troncature ni remplissage.

        Entrée : tokenizer_or_path (str | Path vers tokenizer.json, ou objet Tokenizer).
        Comment : charge depuis le fichier ou clone via to_str() pour ne jamais muter
        le tokenizer interne de fastembed, puis appelle no_truncation() et no_padding().
        Sortie : instance ModelTokenizer prête à compter et fournir les offsets.
        Piège : lève ImportError si le paquet tokenizers est absent.
        """
        if isinstance(tokenizer_or_path, str | Path):
            from tokenizers import Tokenizer

            self.path: Path | None = Path(tokenizer_or_path)
            tok = Tokenizer.from_file(str(tokenizer_or_path))
            tok.no_truncation()
            tok.no_padding()
            self._tok = tok
        elif hasattr(tokenizer_or_path, "to_str"):
            from tokenizers import Tokenizer

            self.path = None
            tok = Tokenizer.from_str(tokenizer_or_path.to_str())
            tok.no_truncation()
            tok.no_padding()
            self._tok = tok
        else:
            self.path = None
            self._tok = tokenizer_or_path

    @classmethod
    def from_fastembed(cls, embedder: FastembedEmbedder) -> ModelTokenizer:
        """Construit ModelTokenizer depuis le cache ou l'objet TextEmbedding de fastembed.

        Entrée : embedder (FastembedEmbedder déjà initialisé).
        Comment : cherche tokenizer.json dans embedder.cache_dir (en privilégiant le nom
        du modèle), sinon clone le tokenizer interne de TextEmbedding via to_str().
        Sortie : ModelTokenizer sans troncature ni remplissage.
        Piège : lève FileNotFoundError si aucun tokenizer n'est trouvé.
        """
        cache_dir = getattr(embedder, "cache_dir", None)
        if cache_dir is not None:
            paths = sorted(Path(cache_dir).rglob("tokenizer.json"))
            if paths:
                short_name = embedder.model_name.split("/")[-1].lower()
                for p in paths:
                    if short_name in str(p).lower():
                        return cls(p)
                return cls(paths[0])
        inner_tok = getattr(getattr(embedder._model, "model", None), "tokenizer", None)
        if inner_tok is not None:
            return cls(inner_tok)
        raise FileNotFoundError(
            f"Impossible de trouver tokenizer.json pour {embedder.model_name} dans {cache_dir}."
        )

    def offsets(self, text: str) -> list[tuple[int, int]]:
        """Renvoie les bornes en caractères de chaque token sans jetons spéciaux.

        Entrée : text (str).
        Comment : encode avec add_special_tokens=False et lit enc.offsets.
        Sortie : list[tuple[int, int]] des plages (début, fin) dans text.
        """
        enc = self._tok.encode(text, add_special_tokens=False)
        return list(enc.offsets)

    def tokenize(self, text: str) -> list[str]:
        """Découpe un texte en tokens du modèle sans jetons spéciaux.

        Entrée : text (str).
        Comment : encode avec add_special_tokens=False et lit enc.tokens.
        Sortie : list[str] des tokens du modèle.
        """
        enc = self._tok.encode(text, add_special_tokens=False)
        return list(enc.tokens)

    def count_tokens(self, text: str, add_special_tokens: bool = False) -> int:
        """Compte le nombre de tokens du modèle pour un texte donné.

        Entrée : text (str) ; add_special_tokens (bool, défaut False).
        Comment : encode text et renvoie la longueur de enc.ids sans troncature.
        Sortie : int >= 0.
        """
        enc = self._tok.encode(text, add_special_tokens=add_special_tokens)
        return len(enc.ids)


class FastembedEmbedder:
    """Wrapper léger autour de fastembed (importé uniquement à l'instanciation)."""

    def __init__(
        self,
        model_name: str = EMBEDDING_MODEL,
        cache_dir: str | Path = EMBEDDING_CACHE_DIR,
        max_tokens: int = EMBEDDING_MAX_TOKENS,
        query_prefix: str = EMBEDDING_QUERY_PREFIX,
        doc_prefix: str = EMBEDDING_DOC_PREFIX,
    ) -> None:
        """Charge le modèle ONNX fastembed (à utiliser uniquement dans GitHub Actions).

        Entrée : model_name (str, défaut EMBEDDING_MODEL) ; cache_dir (str | Path) ;
        max_tokens (int > 0, défaut EMBEDDING_MAX_TOKENS) ; query_prefix (str, défaut
        EMBEDDING_QUERY_PREFIX) ; doc_prefix (str, défaut EMBEDDING_DOC_PREFIX).
        Comment : importe fastembed.TextEmbedding dans le constructeur pour éviter toute
        dépendance locale hors Actions, initialise le modèle et charge ModelTokenizer.
        Sortie : instance FastembedEmbedder prête à appeler embed().
        Piège : lève ImportError si le groupe optionnel « embed » n'est pas installé.
        """
        import fastembed
        from fastembed import TextEmbedding

        self.model_name = model_name
        self.cache_dir = Path(cache_dir)
        self.version = getattr(fastembed, "__version__", "unknown")
        self.max_tokens = max_tokens
        self.query_prefix = query_prefix
        self.doc_prefix = doc_prefix
        self._model = TextEmbedding(model_name=model_name, cache_dir=str(cache_dir))
        self._tokenizer = ModelTokenizer.from_fastembed(self)

    def embed_queries(self, texts: Sequence[str]) -> list[list[float]]:
        """Préfixe les requêtes avec query_prefix puis vectorise via embed().

        Entrée : texts (Sequence[str]) de questions.
        Comment : ajoute self.query_prefix devant chaque question puis appelle embed(),
        qui vérifie la borne max_tokens avec préfixe et jetons spéciaux inclus.
        Sortie : list[list[float]] de vecteurs normalisés.
        """
        return self.embed([f"{self.query_prefix}{t}" for t in texts])

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """Préfixe les documents avec doc_prefix puis vectorise via embed().

        Entrée : texts (Sequence[str]) de chunks.
        Comment : ajoute self.doc_prefix devant chaque chunk puis appelle embed(),
        qui vérifie la borne max_tokens avec préfixe et jetons spéciaux inclus.
        Sortie : list[list[float]] de vecteurs normalisés.
        """
        return self.embed([f"{self.doc_prefix}{t}" for t in texts])

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Vectorise une séquence de textes via fastembed et normalise chaque vecteur.

        Entrée : texts (Sequence[str]) de fenêtres ou requêtes.
        Comment : vérifie d'abord qu'aucun texte ne dépasse max_tokens (jetons spéciaux
        inclus), appelle self._model.embed(list(texts)) puis normalise à longueur 1.
        Sortie : list[list[float]] de vecteurs normalisés.
        Piège : lève ValueError si un texte dépasse max_tokens (avec le compte exact).
        """
        if not texts:
            return []
        for text in texts:
            n_tokens = self._tokenizer.count_tokens(text, add_special_tokens=True)
            if n_tokens > self.max_tokens:
                raise ValueError(
                    f"Texte trop long pour {self.model_name} : {n_tokens} tokens > {self.max_tokens}."
                )
        return [normalize(v.tolist()) for v in self._model.embed(list(texts))]


class DeadlineReached(Exception):
    """Exception levée lorsque l'échéance d'un run d'embeddings est dépassée."""


def make_fingerprint(
    model_name: str,
    fastembed_version: str,
    max_tokens: int,
    overlap: int,
    text: str,
    prefix: str = "",
) -> str:
    """Calcule l'empreinte SHA-256 d'un texte pour indexer le cache de vecteurs.

    Entrée : model_name (str) ; fastembed_version (str) ; max_tokens (int) ;
    overlap (int) ; text (str, contenu du texte) ; prefix (str, défaut "").
    Comment : sérialise le tuple en JSON UTF-8 canonique puis applique SHA-256.
    Sortie : str hexadécimale de 64 caractères.
    """
    payload = json.dumps(
        [model_name, fastembed_version, max_tokens, overlap, prefix, text],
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
    prefix: str = "",
    embed_fn: Callable[[Sequence[str]], list[list[float]]] | None = None,
    on_batch: Callable[[dict[str, list[float]]], None] | None = None,
    deadline: float | None = None,
    clock: Callable[[], float] | None = None,
) -> tuple[list[list[float]], dict[str, int]]:
    """Vectorise des textes par lots en réutilisant un cache indexé par empreinte.

    Entrée : texts (Sequence[str]) ; embedder ; batch_size (int > 0, défaut 64) ;
    cache (dict[str, list[float]] optionnel, modifié sur place) ; window_tokens et overlap ;
    prefix (str optionnel inclus dans l'empreinte de cache) ; embed_fn (callable optionnel,
    défaut embedder.embed) ; on_batch (callable optionnel appelé après chaque lot avec le
    cache à jour) ; deadline (float optionnel en secondes monotonic()) ; clock (horloge
    injectable pour les tests, défaut time.monotonic).
    Comment : 1) calcule l'empreinte de chaque texte (préfixe inclus) ; 2) sépare les
    empreintes déjà en cache des textes manquants (dédupliqués) ; 3) avant chaque lot,
    vérifie si deadline est atteinte (lève DeadlineReached sans perdre les lots déjà
    sauvés via on_batch) ; 4) appelle embed_fn par lots de batch_size sur les manquants,
    met à jour cache puis appelle on_batch(cache) ; 5) restitue l'ordre.
    Exemple : relancer sans changement donne computed=0, cached=len(texts).
    Sortie : tuple (vecteurs, {"computed": int, "cached": int}).
    Piège : lève ValueError si batch_size <= 0 ; lève DeadlineReached si l'échéance est
    dépassée avant un lot (les lots déjà terminés restent dans cache et sur disque).
    """
    if batch_size <= 0:
        raise ValueError("batch_size doit être strictement positif.")
    memo = cache if cache is not None else {}
    model_name = getattr(embedder, "model_name", EMBEDDING_MODEL)
    version = getattr(embedder, "version", "unknown")
    fn = embed_fn if embed_fn is not None else embedder.embed
    clk = clock if clock is not None else time.monotonic

    keys = [
        make_fingerprint(model_name, version, window_tokens, overlap, t, prefix=prefix)
        for t in texts
    ]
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
        if deadline is not None and clk() >= deadline:
            raise DeadlineReached(
                f"Échéance atteinte après {i} textes calculés sur {len(missing_pairs)}."
            )
        lot = missing_pairs[i : i + batch_size]
        vecs = fn([t for _, t in lot])
        for (key, _), vec in zip(lot, vecs, strict=True):
            memo[key] = vec
        if on_batch is not None:
            on_batch(memo)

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
    """Enregistre le cache de vecteurs de façon atomique au format JSON sur disque.

    Entrée : path (Path) cible ; cache (dict[str, list[float]]).
    Comment : crée les répertoires parents, écrit dans un fichier temporaire dans le même
    dossier puis remplace la cible par os.replace ; nettoie le temporaire en cas d'échec.
    Sortie : None.
    Piège : lève toute erreur d'écriture ou de sérialisation sans altérer le fichier existant.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(cache, handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
