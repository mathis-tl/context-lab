"""Tests de structure et contraintes du site statique Astro (M6-M1)."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = ROOT / "site"
SRC_DIR = SITE_DIR / "src"
GLOBAL_CSS = SRC_DIR / "styles" / "global.css"
INDEX_ASTRO = SRC_DIR / "pages" / "index.astro"
MASCOTTE_ASTRO = SRC_DIR / "components" / "Mascotte.astro"
ASTRO_CONFIG = SITE_DIR / "astro.config.mjs"


def _fichiers_sources_site() -> list[Path]:
    """Liste tous les fichiers présents dans site/src/ ainsi que site/astro.config.mjs.

    Entrée : aucun paramètre.
    Comment : parcourt récursivement site/src/ et ajoute astro.config.mjs s'il existe.
    Sortie : liste triée de Path des fichiers existants.
    """
    fichiers = sorted(p for p in SRC_DIR.rglob("*") if p.is_file()) if SRC_DIR.is_dir() else []
    if ASTRO_CONFIG.is_file():
        fichiers.append(ASTRO_CONFIG)
    return fichiers


def test_site_scroll_snap() -> None:
    """Vérifie H1 : accroche verticale au scroll et hauteur plein écran dans global.css.

    Entrée : aucun paramètre.
    Comment : vérifie que global.css déclare scroll-snap-type: y mandatory,
        scroll-snap-align: start et min-height: 100svh pour les sections.
    Sortie : None (lève AssertionError si une règle manque).
    """
    assert GLOBAL_CSS.is_file(), f"Fichier absent : {GLOBAL_CSS}"
    css = GLOBAL_CSS.read_text(encoding="utf-8")
    assert re.search(r"scroll-snap-type\s*:\s*y\s+mandatory", css), (
        "scroll-snap-type: y mandatory manquant dans global.css"
    )
    assert re.search(r"scroll-snap-align\s*:\s*start", css), (
        "scroll-snap-align: start manquant dans global.css"
    )
    assert re.search(r"min-height\s*:\s*100svh", css), (
        "min-height: 100svh manquant dans global.css"
    )


def test_site_six_sections() -> None:
    """Vérifie H2 : index.astro contient exactement 6 sections ecran-1 à ecran-6.

    Entrée : aucun paramètre.
    Comment : extrait toutes les balises <section ...> de index.astro et vérifie
        que leurs attributs id valent exactement ecran-1 à ecran-6 dans l'ordre.
    Sortie : None (lève AssertionError si le compte ou les identifiants divergent).
    """
    assert INDEX_ASTRO.is_file(), f"Fichier absent : {INDEX_ASTRO}"
    contenu = INDEX_ASTRO.read_text(encoding="utf-8")
    balises = re.findall(r"<section\b([^>]*)>", contenu)
    assert len(balises) == 6, f"Attendu 6 balises <section>, trouvé {len(balises)}"
    ids = []
    for attrs in balises:
        m = re.search(r'\bid=["\']([^"\']+)["\']', attrs)
        assert m, f"Section sans id : <section{attrs}>"
        ids.append(m.group(1))
    assert ids == [f"ecran-{i}" for i in range(1, 7)], f"IDs inattendus : {ids}"


def test_site_reduced_motion() -> None:
    """Vérifie H3 : global.css gère prefers-reduced-motion: reduce.

    Entrée : aucun paramètre.
    Comment : vérifie la présence du média prefers-reduced-motion: reduce et
        du réglage scroll-behavior: auto dans global.css.
    Sortie : None (lève AssertionError si absent).
    """
    assert GLOBAL_CSS.is_file(), f"Fichier absent : {GLOBAL_CSS}"
    css = GLOBAL_CSS.read_text(encoding="utf-8")
    assert re.search(r"prefers-reduced-motion\s*:\s*reduce", css), (
        "prefers-reduced-motion: reduce manquant dans global.css"
    )
    assert re.search(r"scroll-behavior\s*:\s*auto", css), (
        "scroll-behavior: auto manquant pour prefers-reduced-motion dans global.css"
    )


def test_site_sans_appel_externe() -> None:
    """Vérifie H4 : zéro appel réseau à l'exécution et zéro ressource CSS/JS externe.

    Entrée : aucun paramètre.
    Comment : parcourt tous les fichiers de site/src/ et site/astro.config.mjs et
        interdit fetch(, XMLHttpRequest, axios, WebSocket, <link rel="stylesheet">,
        @import url( et toute URL http(s):// hors d'un attribut href="...".
    Sortie : None (lève AssertionError dès qu'un motif interdit est trouvé).
    """
    fichiers = _fichiers_sources_site()
    assert len(fichiers) >= 4, f"Fichiers sources insuffisants : {fichiers}"

    interdits = ("fetch(", "XMLHttpRequest", "axios", "WebSocket")
    for chemin in fichiers:
        texte = chemin.read_text(encoding="utf-8")
        for motif in interdits:
            assert motif not in texte, f"Motif réseau interdit {motif!r} dans {chemin}"
        assert not re.search(r"<link\b[^>]*rel=[\"']stylesheet[\"']", texte, re.IGNORECASE), (
            f"Balise <link rel='stylesheet'> interdite dans {chemin}"
        )
        assert not re.search(r"@import\s+url\(", texte, re.IGNORECASE), (
            f"@import url( interdit dans {chemin}"
        )
        texte_sans_href = re.sub(r'\bhref\s*=\s*["\']https?://[^"\']*["\']', "", texte)
        assert not re.search(r"https?://", texte_sans_href), (
            f"URL http(s):// hors attribut href trouvée dans {chemin}"
        )


def test_site_chiffres_depuis_results() -> None:
    """Vérifie H5 : les chiffres viennent de data/site/results.json, jamais écrits en dur.

    Entrée : aucun paramètre.
    Comment : vérifie que index.astro importe data/site/results.json et qu'aucun
        fichier de site/src/ ne contient les littéraux chiffrés figés des résultats.
    Sortie : None (lève AssertionError si l'import manque ou si un littéral est présent).
    """
    assert INDEX_ASTRO.is_file(), f"Fichier absent : {INDEX_ASTRO}"
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    assert re.search(r"""import\s+\w+\s+from\s+["'][^"']*data/site/results\.json["']""", index_txt), (
        "Import de data/site/results.json manquant dans index.astro"
    )

    litteraux_interdits = ("43,7", "43.7", "14,0", "14.0", "24,1", "24.1", "28/30", "25/30")
    for chemin in sorted(SRC_DIR.rglob("*")):
        if not chemin.is_file():
            continue
        texte = chemin.read_text(encoding="utf-8")
        for lit in litteraux_interdits:
            assert lit not in texte, f"Chiffre écrit en dur {lit!r} interdit dans {chemin}"


def test_site_dependances() -> None:
    """Vérifie H6 : dépendance unique astro==7.5.2, package-lock.json présent et .gitignore à jour.

    Entrée : aucun paramètre.
    Comment : inspecte site/package.json, vérifie la présence de site/package-lock.json
        et la présence de node_modules/, site/dist/ et site/.astro/ dans .gitignore.
    Sortie : None (lève AssertionError si une contrainte d'empaquetage échoue).
    """
    pkg_path = SITE_DIR / "package.json"
    lock_path = SITE_DIR / "package-lock.json"
    gitignore_path = ROOT / ".gitignore"

    assert pkg_path.is_file(), f"Fichier absent : {pkg_path}"
    assert lock_path.is_file() and lock_path.stat().st_size > 0, (
        f"Lockfile absent ou vide : {lock_path}"
    )

    pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
    assert pkg.get("type") == "module", 'package.json doit avoir "type": "module"'
    deps = pkg.get("dependencies", {})
    assert deps == {"astro": "7.5.2"}, f"Dépendances attendues {{'astro': '7.5.2'}}, obtenu {deps}"
    assert not pkg.get("devDependencies"), "Aucune devDependency autorisée dans site/package.json"
    scripts = pkg.get("scripts", {})
    for nom in ("dev", "build", "preview"):
        assert nom in scripts, f"Script {nom!r} manquant dans site/package.json"

    gitignore_lines = {line.strip() for line in gitignore_path.read_text(encoding="utf-8").splitlines()}
    for entree in ("node_modules/", "site/dist/", "site/.astro/"):
        assert entree in gitignore_lines, f"Entrée {entree!r} manquante dans .gitignore"


def test_site_mascotte() -> None:
    """Vérifie H7 : mascotte décorative SVG et script inline de moins de 30 lignes.

    Entrée : aucun paramètre.
    Comment : vérifie que Mascotte.astro contient un <svg aria-hidden="true"> et
        que le contenu de son unique balise <script> compte strictement moins de 30 lignes.
    Sortie : None (lève AssertionError si l'accessibilité ou la taille échoue).
    """
    assert MASCOTTE_ASTRO.is_file(), f"Fichier absent : {MASCOTTE_ASTRO}"
    texte = MASCOTTE_ASTRO.read_text(encoding="utf-8")
    assert re.search(r'<svg\b[^>]*aria-hidden=["\']true["\']', texte), (
        'Balise <svg aria-hidden="true"> manquante dans Mascotte.astro'
    )
    scripts = re.findall(r"<script\b[^>]*>(.*?)</script>", texte, re.DOTALL)
    assert len(scripts) == 1, f"Attendu 1 bloc <script> dans Mascotte.astro, trouvé {len(scripts)}"
    lignes = [ligne for ligne in scripts[0].splitlines() if ligne.strip()]
    assert len(lignes) < 30, f"Script mascotte trop long : {len(lignes)} lignes (max 29)"
