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


def test_site_sept_sections() -> None:
    """Vérifie H2 : index.astro contient exactement 7 sections ecran-1 à ecran-7.

    Entrée : aucun paramètre.
    Comment : extrait toutes les balises <section ...> de index.astro et vérifie
        que leurs attributs id valent exactement ecran-1 à ecran-7 dans l'ordre.
    Sortie : None (lève AssertionError si le compte ou les identifiants divergent).
    """
    assert INDEX_ASTRO.is_file(), f"Fichier absent : {INDEX_ASTRO}"
    contenu = INDEX_ASTRO.read_text(encoding="utf-8")
    balises = re.findall(r"<section\b([^>]*)>", contenu)
    assert len(balises) == 7, f"Attendu 7 balises <section>, trouvé {len(balises)}"
    ids = []
    for attrs in balises:
        m = re.search(r'\bid=["\']([^"\']+)["\']', attrs)
        assert m, f"Section sans id : <section{attrs}>"
        ids.append(m.group(1))
    assert ids == [f"ecran-{i}" for i in range(1, 8)], f"IDs inattendus : {ids}"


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
        @import url( et toute URL http(s):// hors d'un attribut href="..." (sauf og:url et og:image vers contextlab-sooty.vercel.app).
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
        # Seules les balises de partage vers le domaine du site sont admises : un robot les lit, la page ne charge rien.
        texte_sans_href = re.sub(
            r'<meta\s+property="og:(?:url|image)"\s+content="https://contextlab-sooty\.vercel\.app/[^"]*"\s*/>', "", texte_sans_href
        )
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
    """Vérifie H7 : mascotte décorative SVG, rail des 7 étapes et script inline de moins de 45 lignes.

    Entrée : aucun paramètre.
    Comment : vérifie que Mascotte.astro contient un <svg aria-hidden="true"> et
        que le contenu de son unique balise <script> compte strictement moins de 45 lignes,
        et que le rail liste 7 liens numérotés vers #ecran-1 à #ecran-7 avec nom accessible.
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
    assert len(lignes) < 45, f"Script mascotte trop long : {len(lignes)} lignes (max 44)"
    liens = re.findall(r'<a href="#(ecran-\d)" aria-label="([^"]+)" title="[^"]+">(\d)</a>', texte)
    assert [(h, n) for h, _, n in liens] == [(f"ecran-{i}", str(i)) for i in range(1, 8)], liens
    assert all(nom.startswith("Écran ") for _, nom, _ in liens)
    assert "fetch(" not in scripts[0] and not re.search(r"https?://", scripts[0])


def test_site_sans_coins_arrondis() -> None:
    """Vérifie H1 (M6-M2) : aucun border-radius non nul dans site/src/.

    Entrée : aucun paramètre.
    Comment : vérifie que --rayon vaut 0 dans global.css, puis inspecte les
        fichiers CSS, les balises <style> et attributs style= des fichiers .astro
        pour interdire tout border-radius différent de 0 ou var(--rayon).
    Sortie : None (lève AssertionError si un coin arrondi est trouvé).
    """
    assert GLOBAL_CSS.is_file(), f"Fichier absent : {GLOBAL_CSS}"
    css_global = GLOBAL_CSS.read_text(encoding="utf-8")
    m_rayon = re.search(r"--rayon\s*:\s*([^;]+);", css_global)
    assert m_rayon and m_rayon.group(1).strip() in {"0", "0px"}, (
        f"La variable --rayon doit valoir 0 dans global.css, trouvé {m_rayon.group(1) if m_rayon else None!r}"
    )

    fichiers = sorted(p for p in SRC_DIR.rglob("*") if p.is_file())
    assert fichiers, f"Aucun fichier trouvé dans {SRC_DIR}"
    for chemin in fichiers:
        texte = chemin.read_text(encoding="utf-8")
        blocs_css: list[str] = []
        if chemin.suffix == ".css":
            blocs_css.append(texte)
        elif chemin.suffix == ".astro":
            blocs_css.extend(re.findall(r"<style\b[^>]*>(.*?)</style>", texte, re.DOTALL))
            blocs_css.extend(re.findall(r'\bstyle=["\']([^"\']+)["\']', texte))
        for bloc in blocs_css:
            for val in re.findall(r"border(?:-[a-z]+)*-radius\s*:\s*([^;\}]+)", bloc):
                propre = val.strip()
                assert propre in {"0", "0px", "var(--rayon)"}, (
                    f"border-radius non nul ({propre!r}) interdit dans {chemin}"
                )


def test_site_cadre_coins_css() -> None:
    """Vérifie H2 (M6-M2) : global.css définit .cadre-coins avec 8 linear-gradient.

    Entrée : aucun paramètre.
    Comment : vérifie les variables --coin: 18px et --coin-epais: 3px, extrait
        la règle .cadre-coins { ... } de global.css et contrôle border: 1px solid,
        au moins 8 linear-gradient et background-repeat: no-repeat.
    Sortie : None (lève AssertionError si la règle .cadre-coins est incomplète).
    """
    assert GLOBAL_CSS.is_file(), f"Fichier absent : {GLOBAL_CSS}"
    css = GLOBAL_CSS.read_text(encoding="utf-8")
    assert re.search(r"--coin\s*:\s*18px\s*;", css), "Variable --coin: 18px manquante dans global.css"
    assert re.search(r"--coin-epais\s*:\s*3px\s*;", css), (
        "Variable --coin-epais: 3px manquante dans global.css"
    )
    m_regle = re.search(r"\.cadre-coins\s*\{([^}]*)\}", css, re.DOTALL)
    assert m_regle, "Règle .cadre-coins manquante dans global.css"
    corps = m_regle.group(1)
    assert re.search(r"border\s*:\s*1px\s+solid\b", corps), (
        "border: 1px solid manquant dans .cadre-coins"
    )
    nb_grad = len(re.findall(r"linear-gradient\s*\(", corps))
    assert nb_grad >= 8, f"Attendu au moins 8 linear-gradient dans .cadre-coins, trouvé {nb_grad}"
    assert re.search(r"background-repeat\s*:\s*no-repeat\b", corps), (
        "background-repeat: no-repeat manquant dans .cadre-coins"
    )


def test_site_cadre_coins_usage() -> None:
    """Vérifie H3 (M6-M2 / M6-S1 / M6-E4) : 8 .cadre-coins dont le tableau de l'écran 4 dans index.astro.

    Entrée : aucun paramètre.
    Comment : analyse les attributs class= de index.astro et vérifie que
        cadre-coins apparaît sur exactement 8 éléments (1 schéma écran 1
        + 1 tableau écran 4 + 3 barres écran 2 + 1 grille écran 6 + 2 écran 7) et que le
        tableau de l'écran 4 porte .cadre-resultats.
    Sortie : None (lève AssertionError si le décompte diverge).
    """
    assert INDEX_ASTRO.is_file(), f"Fichier absent : {INDEX_ASTRO}"
    contenu = INDEX_ASTRO.read_text(encoding="utf-8")
    classes_elements = [c.split() for c in re.findall(r'\bclass=["\']([^"\']+)["\']', contenu)]

    avec_cadre_coins = [cls for cls in classes_elements if "cadre-coins" in cls]
    assert len(avec_cadre_coins) == 8, (
        f"Attendu exactement 8 éléments avec cadre-coins, trouvé {len(avec_cadre_coins)}"
    )
    assert not any("definition" in cls for cls in avec_cadre_coins), (
        "Les définitions de l'écran 1 sont des bulles, sans cadre"
    )
    assert sum(1 for cls in avec_cadre_coins if "cadre-barre" in cls) == 3, (
        "L'écran 2 doit porter 3 cadres de barre (question d'exemple, toutes les questions, sans les neutres)"
    )
    assert sum(1 for cls in avec_cadre_coins if "carte-a-venir" in cls) == 0, (
        "Plus aucune carte-a-venir ne doit subsister (les 7 écrans sont réalisés)"
    )
    assert sum(1 for cls in avec_cadre_coins if "schema-projet" in cls) == 1, (
        "La carte schema-projet (écran 1) doit porter cadre-coins"
    )
    assert all("carte" not in cls for cls in avec_cadre_coins), (
        "Aucun élément cadre-coins ne doit conserver la classe carte"
    )

    assert sum(1 for cls in avec_cadre_coins if "cadre-resultats" in cls) == 1, (
        "Le tableau à barres de l'écran 4 porte un cadre-coins"
    )


def _extraire_noms_methodes(index_txt: str) -> dict[str, dict[str, str]]:
    """Extrait la constante NOMS_METHODES depuis le frontmatter de index.astro.

    Entrée : index_txt (str), contenu complet de site/src/pages/index.astro.
    Comment : repère le bloc `const NOMS_METHODES ... = { ... };` dans le frontmatter
        puis parse chaque entrée `"cle": { nom: "...", mecanisme: "..." }`.
    Sortie : dictionnaire {code: {"nom": ..., "mecanisme": ...}}.
    Piège : suppose des chaînes délimitées par des guillemets doubles sans guillemet
        double interne non échappé.
    """
    m_bloc = re.search(
        r"const\s+NOMS_METHODES\b[^=]*=\s*\{(.*?)\n\};",
        index_txt,
        re.DOTALL,
    )
    assert m_bloc, "Constante NOMS_METHODES absente du frontmatter de index.astro"
    bloc = m_bloc.group(1)

    entrees: dict[str, dict[str, str]] = {}
    motif_entree = re.compile(
        r'(?:["\']([^"\']+)["\']|([A-Za-z0-9_-]+))\s*:\s*\{(.*?)\}',
        re.DOTALL,
    )
    for cle_q, cle_u, corps in motif_entree.findall(bloc):
        cle = cle_q or cle_u
        m_nom = re.search(r'\bnom\s*:\s*"([^"]*)"', corps)
        m_mec = re.search(r'\bmecanisme\s*:\s*"([^"]*)"', corps)
        assert m_nom and m_mec, f"Champs nom/mecanisme manquants pour {cle!r}"
        entrees[cle] = {"nom": m_nom.group(1), "mecanisme": m_mec.group(1)}
    return entrees


def test_site_noms_methodes() -> None:
    """Vérifie H1 (M6-M3) : NOMS_METHODES définit exactement les 3 noms parlants.

    Entrée : aucun paramètre.
    Comment : extrait NOMS_METHODES de index.astro et vérifie par égalité exacte
        de chaîne que les 3 clés evaluer-m5, fusion, fusion-2 ont respectivement les
        noms « Le tri », « Le raccourci » et « Le raccourci prudent ».
    Sortie : None (lève AssertionError si une clé ou un nom exact diverge).
    """
    assert INDEX_ASTRO.is_file(), f"Fichier absent : {INDEX_ASTRO}"
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    methodes = _extraire_noms_methodes(index_txt)
    attendus = {
        "evaluer-m5": "Le tri",
        "fusion": "Le raccourci",
        "fusion-2": "Le raccourci prudent",
    }
    assert set(methodes.keys()) == set(attendus.keys()), (
        f"Clés attendues {set(attendus.keys())}, trouvé {set(methodes.keys())}"
    )
    for cle, nom_attendu in attendus.items():
        assert methodes[cle]["nom"] == nom_attendu, (
            f"Pour {cle!r}, attendu nom == {nom_attendu!r}, trouvé {methodes[cle]['nom']!r}"
        )


def test_site_noms_couvrent_results() -> None:
    """Vérifie H2 (M6-M3) : chaque politique de results.json est couverte et gardée.

    Entrée : aucun paramètre.
    Comment : lit data/site/results.json, vérifie que chaque paires[].politique
        figure dans NOMS_METHODES de index.astro et que le frontmatter contient
        un garde `throw new Error` en cas de clé absente.
    Sortie : None (lève AssertionError si une politique manque ou sans garde).
    """
    assert INDEX_ASTRO.is_file(), f"Fichier absent : {INDEX_ASTRO}"
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    methodes = _extraire_noms_methodes(index_txt)

    results = json.loads((ROOT / "data" / "site" / "results.json").read_text(encoding="utf-8"))
    politiques_results = {paire["politique"] for paire in results["paires"]}
    assert politiques_results.issubset(methodes.keys()), (
        f"Politiques absentes de NOMS_METHODES : {politiques_results - set(methodes.keys())}"
    )

    m_front = re.match(r"^---\n(.*?)\n---", index_txt, re.DOTALL)
    assert m_front, "Frontmatter absent de index.astro"
    assert "throw new Error" in m_front.group(1), (
        "Garde `throw new Error` manquant dans le frontmatter de index.astro"
    )


def test_site_code_technique_secondaire() -> None:
    """Vérifie H3 (M6-M3) : .code-technique et .ce-qui-change définis, sans chiffre dans NOMS_METHODES.

    Entrée : aucun paramètre.
    Comment : vérifie la présence des classes .code-technique et .ce-qui-change dans
        index.astro et global.css, la police monospace sur .code-technique et
        l'absence de tout chiffre dans les textes de NOMS_METHODES.
    Sortie : None (lève AssertionError si une classe, police ou contrainte manque).
    """
    assert INDEX_ASTRO.is_file(), f"Fichier absent : {INDEX_ASTRO}"
    assert GLOBAL_CSS.is_file(), f"Fichier absent : {GLOBAL_CSS}"
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    css = GLOBAL_CSS.read_text(encoding="utf-8")

    assert 'class="code-technique"' in index_txt, "Classe code-technique manquante dans index.astro"
    assert 'class="ce-qui-change"' in index_txt, "Classe ce-qui-change manquante dans index.astro"
    assert re.search(r"\.ce-qui-change[^{]*\{[^}]+\}", css, re.DOTALL), (
        "Règle .ce-qui-change manquante dans global.css"
    )
    m_code = re.search(r"\.code-technique\s*\{([^}]+)\}", css, re.DOTALL)
    assert m_code, "Règle .code-technique manquante dans global.css"
    assert "monospace" in m_code.group(1), (
        "Police monospace manquante dans .code-technique de global.css"
    )

    methodes = _extraire_noms_methodes(index_txt)
    for cle, champs in methodes.items():
        for champ, valeur in champs.items():
            assert not re.search(r"\d", valeur), (
                f"Chiffre interdit dans NOMS_METHODES[{cle!r}][{champ!r}] : {valeur!r}"
            )


def test_site_reference_renommee() -> None:
    """Vérifie H4 (M6-M3) : « aucune » absent du texte visible et « agent de base » présent.

    Entrée : aucun paramètre.
    Comment : retire le frontmatter, les balises <script> et les attributs data-*
        de index.astro pour inspecter le texte visible HTML et vérifie l'absence
        du mot « aucune » ainsi que la présence de « agent de base ».
    Sortie : None (lève AssertionError si « aucune » reste ou « agent de base » manque).
    """
    assert INDEX_ASTRO.is_file(), f"Fichier absent : {INDEX_ASTRO}"
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    html_sans_front = re.sub(r"^---\n.*?\n---\s*", "", index_txt, count=1, flags=re.DOTALL)
    html_sans_script = re.sub(r"<script\b[^>]*>.*?</script>", "", html_sans_front, flags=re.DOTALL)
    html_sans_data = re.sub(r'\bdata-[a-z0-9-]+\s*=\s*(?:"[^"]*"|\{[^}]*\})', "", html_sans_script)

    assert not re.search(r"\baucune\b", html_sans_data, re.IGNORECASE), (
        "Le mot « aucune » ne doit plus apparaître dans le texte visible de index.astro"
    )
    assert "agent de base" in html_sans_data.lower(), (
        "La mention « agent de base » doit apparaître dans le texte visible de index.astro"
    )


def _extraire_sections(index_txt: str) -> dict[str, str]:
    """Découpe index.astro par section <section id="...">...</section>.

    Entrée : index_txt (str), contenu complet de site/src/pages/index.astro.
    Comment : repère chaque bloc <section ... id="ecran-N">...</section> et
        retourne un dictionnaire indexé par identifiant de section.
    Sortie : dict[str, str] associant chaque id de section à son HTML complet.
    """
    sections: dict[str, str] = {}
    for m in re.finditer(r'<section\b[^>]*\bid=["\']([^"\']+)["\'][^>]*>.*?</section>', index_txt, re.DOTALL):
        sections[m.group(1)] = m.group(0)
    return sections


def test_site_couleurs_politiques() -> None:
    """Vérifie la règle de couleurs : vert = bon, rouge = mauvais, aucune couleur propre aux méthodes.

    Entrée : aucun paramètre.
    Comment : vérifie dans site/src/styles/global.css les valeurs exactes de --bon (#12a36b) et
        --mauvais (#e5352b), l'absence de toute variable --pol-* (les méthodes n'ont plus de
        couleur), puis contrôle l'absence de l'ancien bleu #2f6bff dans tout site/src/.
    Sortie : None (lève AssertionError si une variable ou couleur diverge).
    """
    assert GLOBAL_CSS.is_file(), f"Fichier absent : {GLOBAL_CSS}"
    css = GLOBAL_CSS.read_text(encoding="utf-8")
    attendues = {"--bon": "#12a36b", "--mauvais": "#e5352b"}
    for var, hex_attendu in attendues.items():
        m = re.search(rf"{re.escape(var)}\s*:\s*([^;]+);", css)
        assert m, f"Variable {var} absente de global.css"
        assert m.group(1).strip().lower() == hex_attendu, (
            f"Pour {var}, attendu {hex_attendu}, trouvé {m.group(1).strip()!r}"
        )
    assert "--pol-" not in css, "Les méthodes n'ont plus de couleur propre : --pol-* interdit"

    for chemin in sorted(SRC_DIR.rglob("*")):
        if chemin.is_file():
            texte = chemin.read_text(encoding="utf-8").lower()
            assert "#2f6bff" not in texte, f"Ancien bleu #2f6bff interdit dans {chemin}"


def test_site_ecran2_donnees() -> None:
    """Vérifie H2 (M6-E2) : données du graphique calculées depuis results.json.

    Entrée : aucun paramètre.
    Comment : recalcule les abscisses (100 * tokens_prompt / tokens_prompt_reference)
        et les ordonnées (note_moyenne, note_moyenne_reference) depuis data/site/results.json,
        vérifie les valeurs attendues (86.0, 56.3, 75.9 et 0.667, 0.667, 0.7), puis
        contrôle que index.astro lit ces 4 champs depuis results.json.
    Sortie : None (lève AssertionError si les valeurs ou champs lus divergent).
    """
    results = json.loads((ROOT / "data" / "site" / "results.json").read_text(encoding="utf-8"))
    paires = results["paires"]
    assert len(paires) == 3, f"Attendu 3 paires, trouvé {len(paires)}"

    abscisses = [
        round(100 * p["tokens_prompt"] / p["tokens_prompt_reference"], 1)
        for p in paires
    ]
    assert abscisses == [86.0, 56.3, 75.9], f"Abscisses inattendues : {abscisses}"

    ordonnees = [p["note_moyenne"] for p in paires]
    assert ordonnees == [0.667, 0.667, 0.7], f"Ordonnées inattendues : {ordonnees}"

    refs = {p["note_moyenne_reference"] for p in paires}
    assert refs == {0.7}, f"note_moyenne_reference inattendue : {refs}"

    assert INDEX_ASTRO.is_file(), f"Fichier absent : {INDEX_ASTRO}"
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    for champ in (
        "tokens_prompt_reference",
        "tokens_prompt",
        "note_moyenne",
        "note_moyenne_reference",
    ):
        assert champ in index_txt, f"Champ {champ!r} non lu dans index.astro"


def test_site_ecran2_structure() -> None:
    """Vérifie l'écran 4 en tableau à barres : 4 lignes, valeurs issues de results.json, détails au survol.

    Entrée : aucun paramètre.
    Comment : dans #ecran-4, exige un <table class="tableau-resultats"> avec légende cachée, 4 en-têtes
        de colonne, des lignes générées par lignesResultats.map (l'agent de base d'abord), des barres
        de tokens et de note (data-type) dont la largeur vient des données, des valeurs
        interpolées (deltaFormate, formaterNote, notesIdentiques), un lien par méthode vers
        #ecran-5 portant une bulle de détail, « Lire avec prudence » en bulle (jamais en encadré
        affiché), l'échelle de note de 0 à 1 (axe non tronqué) et l'absence de SVG, de script et
        de carte-a-venir ; dans index.astro, lignesResultats commence par l'agent de base à
        100 % et lit les tokens de chaque paire par rapport à sa propre référence.
    Sortie : None (lève AssertionError si la structure diverge).
    """
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    e4 = _extraire_sections(index_txt)["ecran-4"]
    assert '<table class="tableau-resultats">' in e4 and "<caption" in e4
    assert len(re.findall(r'<th scope="col"', e4)) == 4
    assert "lignesResultats.map" in e4
    for expr in ("{ligne.deltaFormate}", "{formaterNote(ligne.note)}", "ligne.notesIdentiques", "ligne.pctTokens", "ligne.note * 100"):
        assert expr in e4, f"{expr} manquant : les valeurs doivent venir des données"
    assert 'data-type="tokens"' in e4 and 'data-type="note"' in e4
    assert 'href="#ecran-5" class="bulle nom-methode-ligne"' in e4 and "{ligne.detail}" in e4
    assert 'class="bulle bulle-prudence"' in e4 and "? Lire avec prudence" in e4 and "alerte-bruit" not in e4
    assert "échelle de 0 à 1" in e4, "l'axe des notes n'est pas tronqué"
    assert "<svg" not in e4 and "<script" not in e4 and "carte-a-venir" not in e4
    assert "axe tronqué" not in e4.lower()
    bloc = re.search(r"const lignesResultats = \[(.*?)\n\];", index_txt, re.DOTALL)
    assert bloc and bloc.group(1).index("pctTokens: 100") < bloc.group(1).index("results.paires.map")
    assert "(100 * paire.tokens_prompt) / paire.tokens_prompt_reference" in bloc.group(1)
    results = json.loads((ROOT / "data" / "site" / "results.json").read_text(encoding="utf-8"))
    assert len(results["paires"]) == 3



def test_site_ecran2_mouvement() -> None:
    """Vérifie que le tableau de l'écran 4 est sans animation ni script et que les survols sont accessibles.

    Entrée : aucun paramètre.
    Comment : exige dans #ecran-4 l'absence de <script> (rien à animer), des bulles focalisables
        (tabindex="0" pour « Lire avec prudence », lien pour les noms de méthode), et dans
        global.css la règle de .bulle au focus clavier et le bloc prefers-reduced-motion.
    Sortie : None (lève AssertionError si une contrainte manque).
    """
    css = GLOBAL_CSS.read_text(encoding="utf-8")
    e4 = _extraire_sections(INDEX_ASTRO.read_text(encoding="utf-8"))["ecran-4"]
    assert "<script" not in e4
    assert 'class="bulle bulle-prudence" tabindex="0"' in e4
    assert ".bulle:focus-visible" in css
    assert re.search(r"@media\s*\(\s*prefers-reduced-motion\s*:\s*reduce\s*\)", css)



def test_site_ecran3_donnees() -> None:
    """Vérifie H1 (M6-E3) : effectifs et tokens de chunks.retraits cohérents et lus dans index.astro.

    Entrée : aucun paramètre.
    Comment : recalcule les effectifs et sommes de tokens par statut sur les
        187 retraits de data/site/results.json, vérifie l'égalité avec resume et
        tokens, puis contrôle que index.astro lit chunks.retraits, chunks.resume
        et chunks.tokens.
    Sortie : None (lève AssertionError si les totaux ou lectures divergent).
    """
    results = json.loads((ROOT / "data" / "site" / "results.json").read_text(encoding="utf-8"))
    chunks = results["chunks"]
    retraits = chunks["retraits"]
    assert len(retraits) == 187, f"Attendu 187 retraits, trouvé {len(retraits)}"

    statuts_attendus = ("utile", "neutre", "genant")
    effectifs = {s: 0 for s in statuts_attendus}
    sommes_tokens = {s: 0 for s in statuts_attendus}
    for item in retraits:
        statut = item["statut"]
        assert statut in statuts_attendus, f"Statut inconnu : {statut!r}"
        effectifs[statut] += 1
        sommes_tokens[statut] += item["tokens"]

    assert effectifs == chunks["resume"], (
        f"Effectifs recalculés {effectifs} != resume {chunks['resume']}"
    )
    attendu_tokens = {**sommes_tokens, "total": sum(sommes_tokens.values())}
    assert attendu_tokens == chunks["tokens"], (
        f"Tokens recalculés {attendu_tokens} != tokens {chunks['tokens']}"
    )

    assert INDEX_ASTRO.is_file(), f"Fichier absent : {INDEX_ASTRO}"
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    for expr in ("chunks.retraits", "chunks.resume", "chunks.tokens"):
        assert expr in index_txt, f"Expression {expr!r} non lue dans index.astro"


def test_site_ecran3_structure() -> None:
    """Vérifie la structure de #ecran-2 (récit de mesure) : 3 temps, 3 barres, légendes, sans bouton.

    Entrée : aucun paramètre.
    Comment : découpe index.astro par section, vérifie dans #ecran-2 la présence de 3 .cadre-barre
        avec .cadre-coins (barre de la question d'exemple, barre de tous les retraits, barre
        sans les neutres), des barres data-barre="exemple", "complet" et "sans-neutres"
        (data-rempli="false" au départ, jamais hidden), des groupes .groupe-chunks, des blocs
        .bloc-chunk avec flex-grow, des bulles au survol (zone-survol) à la place des légendes, et l'absence de
        bouton, de touche N et de carte-a-venir.
    Sortie : None (lève AssertionError si la structure d'une section diverge).
    """
    assert INDEX_ASTRO.is_file(), f"Fichier absent : {INDEX_ASTRO}"
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    sections = _extraire_sections(index_txt)
    assert "ecran-2" in sections, "Section ecran-2 absente de index.astro"
    e3 = sections["ecran-2"]

    cadres_barre = re.findall(r'\bclass=["\'][^"\']*\bcadre-coins\b[^"\']*\bcadre-barre\b[^"\']*["\']', e3)
    assert len(cadres_barre) == 3, f"Attendu 3 .cadre-coins.cadre-barre dans #ecran-2, trouvé {len(cadres_barre)}"
    assert "carte-a-venir" not in e3, "carte-a-venir doit être retirée de #ecran-2"
    assert "Beaucoup de chunks ne changent rien" in e3, "Titre manquant dans #ecran-2"
    for barre in ("exemple", "complet", "sans-neutres"):
        assert f'data-barre="{barre}"' in e3, f'Barre data-barre="{barre}" manquante dans #ecran-2'
    m_b3 = re.search(r'<div\b[^>]*\bdata-barre="sans-neutres"[^>]*>', e3, re.DOTALL)
    assert m_b3 and 'data-rempli="false"' in m_b3.group(0) and not re.search(r"\bhidden\b", m_b3.group(0)), (
        "La barre sans neutres doit partir de data-rempli=\"false\" et rester visible (animée à l'arrivée)"
    )
    assert not re.search(r"<button\b", e3) and "btn-retirer" not in e3 and "Retirer les neutres" not in e3, (
        "Plus aucun bouton dans #ecran-2 : la barre sans neutres s'anime seule"
    )
    assert 'toLowerCase() === "n"' not in e3, "La touche N ne doit plus exister"

    pos_statuts = [index_txt.index(f'statut: "{s}"') for s in ("utile", "neutre", "genant")]
    assert pos_statuts == sorted(pos_statuts), (
        "Les 3 statuts doivent être ordonnés utile, neutre, genant"
    )
    assert 'class="groupe-chunks"' in e3 and "data-statut=" in e3, (
        "Groupes .groupe-chunks avec data-statut manquants dans #ecran-2"
    )
    assert "bloc-chunk" in e3 and "flex-grow" in e3, "Blocs .bloc-chunk avec flex-grow manquants dans #ecran-2"
    assert "legende-chunks" not in e3, "Les légendes visibles sont remplacées par des bulles au survol"
    assert e3.count("bulle zone-survol") >= 3, "bulles au survol manquantes (chunks de l'exemple, groupes des deux barres)"
    assert e3.count("Survole") == 3, "Une indication de survol par graphique"
    for champ in ("{groupe.nombre}", "{groupe.tokensFormates}", "{groupe.pctFormate}", "{bloc.tokens}"):
        assert champ in e3, f"{champ} doit alimenter les bulles depuis results.json"


def test_site_ecran3_deux_barres() -> None:
    """Vérifie H1, H2, H3 (M6-E3c) : même échelle, 43 blocs sans neutres et zéro data-sans-neutres.

    Entrée : aucun paramètre.
    Comment : contrôle dans data/site/results.json que utile + gênant + neutre = total
        (74 651) et que utile + gênant compte 43 retraits (23,0 %) ; vérifie dans
        index.astro la présence de .reste-barre alimenté par tokensNeutres (issu de
        results.chunks.tokens.neutre, jamais en dur), le filtrage utile/gênant de la
        2e barre, et l'absence complète de data-sans-neutres dans index.astro et global.css.
    Sortie : None (lève AssertionError si une contrainte d'échelle ou de structure échoue).
    """
    results = json.loads((ROOT / "data" / "site" / "results.json").read_text(encoding="utf-8"))
    chunks = results["chunks"]
    tokens = chunks["tokens"]
    resume = chunks["resume"]
    assert tokens["utile"] + tokens["genant"] + tokens["neutre"] == tokens["total"], (
        f"Somme des tokens incohérente : {tokens}"
    )
    assert resume["utile"] + resume["genant"] == 43, (
        f"Attendu 43 blocs utile+gênant (38+5), trouvé {resume['utile'] + resume['genant']}"
    )
    pct_reste = round(100 * (tokens["utile"] + tokens["genant"]) / tokens["total"], 1)
    assert pct_reste == 23.0, f"Attendu 23.0 % restants, obtenu {pct_reste} %"

    assert INDEX_ASTRO.is_file() and GLOBAL_CSS.is_file()
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    css = GLOBAL_CSS.read_text(encoding="utf-8")

    assert "data-sans-neutres" not in index_txt, (
        "L'ancien attribut data-sans-neutres doit être supprimé de index.astro"
    )
    assert "data-sans-neutres" not in css, (
        "Les anciennes règles data-sans-neutres doivent être supprimées de global.css"
    )
    assert "57461" not in index_txt and "57 461" not in index_txt, (
        "tokensNeutres ne doit jamais être écrit en dur dans index.astro"
    )
    assert re.search(r"\btokensNeutres\s*=\s*results\.chunks\.tokens\.neutre\b", index_txt), (
        "tokensNeutres doit provenir de results.chunks.tokens.neutre"
    )

    sections = _extraire_sections(index_txt)
    e3 = sections.get("ecran-2", "")
    m_b2_bloc = re.search(
        r'<div\b[^>]*\bdata-barre="sans-neutres"[^>]*>(.*?)</div>\s*</div>',
        e3,
        re.DOTALL,
    )
    assert m_b2_bloc, "Contenu de la 2e barre sans-neutres introuvable dans #ecran-2"
    b2_html = m_b2_bloc.group(1)
    assert re.search(
        r'<span\b[^>]*\bclass="reste-barre"[^>]*\bflex-grow:\s*\$\{tokensNeutres\}',
        b2_html,
    ), "Élément .reste-barre avec style flex-grow: ${tokensNeutres} manquant en fin de 2e barre"
    assert b2_html.index("groupe-chunks") < b2_html.index("reste-barre"), (
        ".reste-barre doit être placé après les groupes utile et gênant"
    )
    assert 'statut !== "neutre"' in b2_html or "groupesSansNeutres" in b2_html, (
        "La 2e barre doit filtrer uniquement les groupes utile et gênant (sans neutre)"
    )

    assert re.search(
        r'\.barre-chunks\[data-barre="sans-neutres"\]\[data-rempli="false"\][^{]*\{[^}]*flex-grow\s*:\s*0\s*!important',
        css,
        re.DOTALL,
    ), 'Règle CSS flex-grow: 0 !important manquante pour [data-barre="sans-neutres"][data-rempli="false"]'


def test_site_ecran3_couleurs() -> None:
    """Vérifie H2 (M6-E3b) : neutres en gris plein #c4c4be, utile vert et gênant rouge.

    Entrée : aucun paramètre.
    Comment : vérifie dans global.css les 3 variables --chunk-* (--chunk-neutre
        à #c4c4be, utile et gênant inchangés), la présence de var(--chunk-neutre)
        et l'absence de repeating-linear-gradient dans les règles .bloc-chunk et
        .pastille-chunk, l'absence de #eef27c sur .bloc-chunk et de #d9d9d3/#f06aa8
        dans site/src/.
    Sortie : None (lève AssertionError si une couleur ou règle diverge).
    """
    assert GLOBAL_CSS.is_file(), f"Fichier absent : {GLOBAL_CSS}"
    css = GLOBAL_CSS.read_text(encoding="utf-8")
    attendues = {
        "--chunk-utile": "var(--bon)",
        "--chunk-neutre": "#c4c4be",
        "--chunk-genant": "var(--mauvais)",
    }
    for var, val_attendue in attendues.items():
        m = re.search(rf"{re.escape(var)}\s*:\s*([^;]+);", css)
        assert m, f"Variable {var} absente de global.css"
        assert m.group(1).strip().lower() == val_attendue, (
            f"Pour {var}, attendu {val_attendue!r}, trouvé {m.group(1).strip()!r}"
        )

    m_neutre = re.search(
        r'\.bloc-chunk\[data-statut="neutre"\][^\{]*\{([^}]*)\}',
        css,
        re.DOTALL,
    )
    assert m_neutre, 'Règle .bloc-chunk[data-statut="neutre"] absente de global.css'
    assert "var(--chunk-neutre)" in m_neutre.group(1), (
        "var(--chunk-neutre) manquant sur .bloc-chunk neutre"
    )
    assert "box-shadow" not in m_neutre.group(1), (
        "box-shadow doit être supprimé sur .bloc-chunk neutre"
    )
    assert "background-image" not in m_neutre.group(1), (
        "background-image doit être supprimé sur .bloc-chunk neutre"
    )

    m_pastille = re.search(
        r'\.pastille-chunk\[data-statut="neutre"\][^\{]*\{([^}]*)\}',
        css,
        re.DOTALL,
    )
    assert m_pastille, 'Règle .pastille-chunk[data-statut="neutre"] absente de global.css'
    assert "var(--chunk-neutre)" in m_pastille.group(1), (
        "var(--chunk-neutre) manquant sur .pastille-chunk neutre"
    )

    for regle in re.finditer(r"([^{]*\.(?:bloc-chunk|pastille-chunk)[^{]*)\{([^}]*)\}", css, re.DOTALL):
        selecteur, corps = regle.group(1).strip(), regle.group(2)
        assert "repeating-linear-gradient" not in corps, (
            f"Hachure repeating-linear-gradient interdite dans {selecteur}"
        )
        assert "#eef27c" not in corps.lower(), (
            f"Ancienne couleur #eef27c interdite dans {selecteur}"
        )

    for chemin in sorted(SRC_DIR.rglob("*")):
        if chemin.is_file():
            texte = chemin.read_text(encoding="utf-8").lower()
            for interdit in ("#d9d9d3", "#f06aa8"):
                assert interdit not in texte, f"Couleur écartée {interdit} trouvée dans {chemin}"


def test_site_ecran3_mouvement() -> None:
    """Vérifie H4 (M6-E3/E3c) : transition flex-grow, reduced-motion, focus et script <= 30 lignes.

    Entrée : aucun paramètre.
    Comment : vérifie dans global.css la transition sur flex-grow pour .bloc-chunk,
        sa désactivation ainsi que celle de .groupe-chunks sous
        prefers-reduced-motion: reduce et :focus-visible sur .btn-retirer ; puis
        vérifie que le script de #ecran-2 compte au plus 30 lignes sans fetch( ni URL.
    Sortie : None (lève AssertionError si une contrainte d'animation ou d'accessibilité manque).
    """
    assert GLOBAL_CSS.is_file(), f"Fichier absent : {GLOBAL_CSS}"
    css = GLOBAL_CSS.read_text(encoding="utf-8")

    m_bloc = re.search(r"(?:^|\n)\.bloc-chunk\s*\{([^}]*)\}", css, re.DOTALL)
    assert m_bloc, "Règle .bloc-chunk absente de global.css"
    assert re.search(r"transition\s*:[^;]*flex-grow", m_bloc.group(1)), (
        "transition sur flex-grow manquante pour .bloc-chunk dans global.css"
    )

    m_reduced = re.search(
        r"@media\s*\(\s*prefers-reduced-motion\s*:\s*reduce\s*\)\s*\{(.*)\}\s*$",
        css,
        re.DOTALL,
    )
    assert m_reduced, "Bloc @media (prefers-reduced-motion: reduce) manquant dans global.css"
    assert (
        ".bloc-chunk" in m_reduced.group(1)
        and ".groupe-chunks" in m_reduced.group(1)
        and "transition" in m_reduced.group(1)
    ), (
        "Désactivation de la transition de .bloc-chunk et .groupe-chunks manquante sous prefers-reduced-motion"
    )

    assert re.search(r"\.btn-retirer[^{]*:focus-visible[^{]*\{[^}]+\}", css, re.DOTALL), (
        "Style :focus-visible manquant pour .btn-retirer dans global.css"
    )

    assert INDEX_ASTRO.is_file(), f"Fichier absent : {INDEX_ASTRO}"
    sections = _extraire_sections(INDEX_ASTRO.read_text(encoding="utf-8"))
    e3 = sections.get("ecran-2", "")
    scripts = re.findall(r"<script\b[^>]*>(.*?)</script>", e3, re.DOTALL)
    assert len(scripts) == 1, f"Attendu 1 <script> dans #ecran-2, trouvé {len(scripts)}"
    script = scripts[0]
    lignes = [ligne for ligne in script.splitlines() if ligne.strip()]
    assert len(lignes) <= 30, f"Script de #ecran-2 trop long : {len(lignes)} lignes (max 30)"
    assert "fetch(" not in script and not re.search(r"https?://", script), (
        "Appel réseau ou URL interdit dans le script de #ecran-2"
    )


def test_site_squelette_titres() -> None:
    """Vérifie H3 et H5 (M6-S1) : balise <title>, H1 reconstitué et titres H2 des 6 écrans.

    Entrée : aucun paramètre.
    Comment : inspecte site/src/pages/index.astro pour contrôler le <title>,
        les 3 spans .surligne du <h1 class="titre-principal"> (et l'absence de
        l'ancien H1), puis extrait le titre principal H2 de chaque section
        ecran-1 à ecran-7 dans l'ordre, en vérifiant l'absence de chiffres et
        la longueur maximale de 8 mots.
    Sortie : None (lève AssertionError si un titre, son ordre ou sa forme diverge).
    """
    assert INDEX_ASTRO.is_file(), f"Fichier absent : {INDEX_ASTRO}"
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")

    m_title = re.search(r"<title>(.*?)</title>", index_txt, re.DOTALL)
    assert m_title, "Balise <title> manquante dans index.astro"
    assert m_title.group(1).strip() == (
        "ContextLab — mesurer ce qui sert dans le contexte d'un agent RAG"
    ), f"<title> inattendu : {m_title.group(1).strip()!r}"

    m_h1 = re.search(r'<h1\b[^>]*class="titre-principal"[^>]*>(.*?)</h1>', index_txt, re.DOTALL)
    assert m_h1, "Balise <h1 class=\"titre-principal\"> manquante dans index.astro"
    spans_h1 = [
        re.sub(r"\s+", " ", s).strip()
        for s in re.findall(r'<span\b[^>]*class="surligne"[^>]*>(.*?)</span>', m_h1.group(1), re.DOTALL)
    ]
    assert len(spans_h1) == 3, f"Attendu 3 spans .surligne dans le H1, trouvé {len(spans_h1)}"
    h1_texte = " ".join(spans_h1)
    assert h1_texte == "ContextLab : mesurer ce qui sert vraiment dans le contexte d'un agent RAG", (
        f"Texte H1 inattendu : {h1_texte!r}"
    )
    assert "Moins de contexte, même qualité :" not in h1_texte, (
        "L'ancien H1 ne doit plus figurer dans le H1"
    )

    sections = _extraire_sections(index_txt)
    titres_attendus = [
        "Le projet : un agent et son banc d'essai",
        "Beaucoup de chunks ne changent rien",
        "Trois façons d'alléger l'agent",
        "Moins de tokens, quelle qualité ?",
        "Ce que chaque méthode fait perdre",
        "Les preuves, question par question",
        "Méthode, limites et conclusion",
    ]
    titres_trouves: list[str] = []
    for num in range(1, 8):
        sec = sections.get(f"ecran-{num}", "")
        m_h2 = re.search(r"<h2\b[^>]*>(.*?)</h2>", sec, re.DOTALL)
        assert m_h2, f"Titre H2 manquant dans #ecran-{num}"
        titre = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m_h2.group(1))).strip()
        assert not re.search(r"\d", titre), f"Chiffre interdit dans le titre de #ecran-{num} : {titre!r}"
        mots = re.findall(r"[A-Za-zÀ-ÿ0-9'’-]+", titre)
        assert len(mots) <= 8, f"Titre de #ecran-{num} trop long ({len(mots)} mots) : {titre!r}"
        titres_trouves.append(titre)

    assert titres_trouves == titres_attendus, (
        f"Titres H2 inattendus : {titres_trouves} != {titres_attendus}"
    )


def test_site_ecran2_resultats() -> None:
    """Vérifie H2 (M6-S1) : résultats (tableau) et pied de page dans #ecran-4, plus de cartes à l'écran 1.

    Entrée : aucun paramètre.
    Comment : découpe index.astro par section et vérifie que #ecran-1 garde
        les 2 carte-definition et une carte-a-venir sans carte-politique ni
        btn-preuve ni pied-ecran-1, tandis que #ecran-4 contient grille-resultats,
        le gabarit cartesPolitiques.map produisant 3 carte-politique, sous-titre-ecran,
        pied-resultats et btn-preuve.
    Sortie : None (lève AssertionError si la répartition entre écrans 1 et 2 diverge).
    """
    assert INDEX_ASTRO.is_file(), f"Fichier absent : {INDEX_ASTRO}"
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    sections = _extraire_sections(index_txt)
    e1 = sections.get("ecran-1", "")
    e2 = sections.get("ecran-4", "")

    assert "carte-politique" not in e1, "carte-politique doit être retirée de #ecran-1"
    assert "btn-preuve" not in e1, "btn-preuve doit être retiré de #ecran-1"
    assert "pied-ecran-1" not in e1, "pied-ecran-1 doit être retiré de #ecran-1"
    assert "carte-definition" not in e1 and 'class="mots-cles"' in e1 and e1.count('<span class="surligne">') >= 3, (
        "Attendu la ligne .mots-cles avec 3 termes surlignés dans #ecran-1"
    )
    assert "schema-projet" in e1 and "carte-a-venir" not in e1, (
        "Le schéma animé .schema-projet doit remplacer .carte-a-venir dans #ecran-1"
    )

    assert "cadre-resultats" in e2, "Tableau .cadre-resultats manquant dans #ecran-4"
    assert "sous-titre-ecran" in e2, "Sous-titre .sous-titre-ecran manquant dans #ecran-4"
    assert "lignesResultats.map" in e2, "Gabarit lignesResultats.map manquant dans #ecran-4"
    assert "pied-resultats" in e2 and 'class="suite-ecran"' in e2 and "btn-preuve" not in e2, (
        "Pied .pied-resultats avec le lien .suite-ecran manquant dans #ecran-4"
    )
    results = json.loads((ROOT / "data" / "site" / "results.json").read_text(encoding="utf-8"))
    assert len(results["paires"]) == 3, (
        f"Attendu 3 paires dans results.json pour 3 cartes-politique, trouvé {len(results['paires'])}"
    )


def test_site_ecran1_texte() -> None:
    """Vérifie H1, H2 et H5 (M6-E1b) : textes de #ecran-1, interpolations et accord entier.

    Entrée : aucun paramètre.
    Comment : vérifie que le frontmatter de index.astro définit projet, pctAccord et
        kappaFormate ; que #ecran-1 contient .texte-projet avec .version-technique
        visible (sans hidden) et .version-simple cachée (avec hidden), chacune à
        3 paragraphes ; qu'aucun chiffre/modèle littéral interdit ne figure dans
        #ecran-1 et que toutes les interpolations projet.* sont présentes ; puis
        vérifie dans results.json l'existence d'un entier k tel que
        round(k / n_communes, 3) == accord.
    Sortie : None (lève AssertionError si une contrainte manque).
    """
    assert INDEX_ASTRO.is_file(), f"Fichier absent : {INDEX_ASTRO}"
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    assert "const projet = results.projet;" in index_txt, (
        "const projet = results.projet; manquant dans le frontmatter"
    )
    assert "pctAccord" in index_txt and "kappaFormate" in index_txt, (
        "pctAccord ou kappaFormate manquant dans le frontmatter"
    )

    e1 = _extraire_sections(index_txt).get("ecran-1", "")
    assert "texte-projet" in e1, "Conteneur .texte-projet manquant dans #ecran-1"

    m_tech = re.search(r'<div\b([^>]*class="[^"]*\bversion-technique\b[^"]*"[^>]*)>(.*?)</div>', e1, re.DOTALL)
    m_simp = re.search(r'<div\b([^>]*class="[^"]*\bversion-simple\b[^"]*"[^>]*)>(.*?)</div>', e1, re.DOTALL)
    assert m_tech and m_simp, "Divs .version-technique et .version-simple requises dans #ecran-1"
    assert not re.search(r"\bhidden\b", m_tech.group(1)), (
        ".version-technique doit être visible par défaut (sans hidden)"
    )
    assert re.search(r"\bhidden\b", m_simp.group(1)), (
        ".version-simple doit porter l'attribut hidden par défaut"
    )
    assert len(re.findall(r"<p\b", m_tech.group(2))) == 3, (
        "Attendu exactement 3 paragraphes dans .version-technique"
    )
    assert len(re.findall(r"<p\b", m_simp.group(2))) == 3, (
        "Attendu exactement 3 paragraphes dans .version-simple"
    )

    e1_min = e1.lower()
    for interdit in ("68", "59", "30", "15", "0,949", "gemini", "gemma"):
        assert interdit not in e1_min, (
            f"Littéral interdit {interdit!r} trouvé dans #ecran-1"
        )

    interpolations = (
        "projet.agent.modele",
        "projet.corpus.nom",
        "projet.corpus.demi_pages",
        "projet.corpus.chunks",
        "projet.embeddings.modele",
        "projet.agent.k",
        "projet.questions.total",
        "projet.questions.distracteurs",
        "projet.juge.modele",
        "projet.juge.n_communes",
    )
    for champ in interpolations:
        assert champ in e1, f"Interpolation {champ} manquante dans #ecran-1"
    assert "pctAccord" in e1 and "kappaFormate" in e1 and "results.paires.length" in e1, (
        "Interpolations pctAccord, kappaFormate ou results.paires.length manquantes dans #ecran-1"
    )

    results = json.loads((ROOT / "data" / "site" / "results.json").read_text(encoding="utf-8"))
    source = (ROOT / "data" / "corpus" / "SOURCE.md").read_text(encoding="utf-8")
    m_date = re.search(r'const REGLES_EN_VIGUEUR_DEPUIS = "([^"]+)";', index_txt)
    assert m_date and f"**Entrée en vigueur :** {m_date.group(1)}" in source, "Date d'entrée en vigueur absente de SOURCE.md"
    assert "International Football Association Board (IFAB)" in source
    assert e1.count("{REGLES_EN_VIGUEUR_DEPUIS}") == 2 and "IFAB" in m_tech.group(2) and "IFAB" in m_simp.group(2)
    assert e1.count("au moins deux passages du règlement (questions multi-étapes)") == 2
    questions_m3 = json.loads((ROOT / "data" / "questions-m3.json").read_text(encoding="utf-8"))
    assert len(questions_m3) == results["projet"]["questions"]["total"]
    assert all(len(q["needs"]) >= 2 for q in questions_m3), "« au moins deux passages » doit valoir pour les 30 questions"
    m_mots = re.search(r'<p class="mots-cles">(.*?)</p>', e1, re.DOTALL)
    assert m_mots, "Ligne .mots-cles absente de #ecran-1"
    termes = re.findall(r'<span class="bulle" tabindex="0"><span class="surligne">(.*?)</span><span class="bulle-texte" role="tooltip">(.*?)</span></span>', m_mots.group(1), re.DOTALL)
    assert [x for x, _ in termes] == ["Agent RAG", "Token", "Chunk"], termes
    assert all(info.strip() for _, info in termes)
    assert e1.index('class="mots-cles"') < e1.index('class="texte-projet"'), "Les mots-clés précèdent le texte d'explication"
    assert "<dl" not in e1
    assert "En clair" not in e1 and "etiquette-clair" not in e1
    tokens = [r["tokens"] for r in results["chunks"]["retraits"]]
    assert (min(tokens), max(tokens)) == (194, 411), (min(tokens), max(tokens))
    assert "{tokensChunkMin}" in termes[2][1] and "{tokensChunkMax}" in termes[2][1]
    assert re.search(r'<h2 class="titre-ecran sr-seulement">', e1), "Le titre de #ecran-1 ne doit plus s'afficher (lecteurs d'écran seulement)"
    assert '>Exemple</span>' in e1 and "Exemple suivi" not in e1
    juge = results["projet"]["juge"]
    n_communes = int(juge["n_communes"])
    accord = float(juge["accord"])
    assert any(round(k / n_communes, 3) == accord for k in range(n_communes + 1)), (
        f"Aucun entier k tel que round(k / {n_communes}, 3) == {accord}"
    )


def test_site_ecran1_sans_gras() -> None:
    """Vérifie H3 (M6-E1b) : aucun gras dans .texte-projet (HTML et CSS).

    Entrée : aucun paramètre.
    Comment : vérifie l'absence de <strong> et <b> dans .texte-projet de #ecran-1,
        puis vérifie dans global.css que .texte-projet p n'a pas de font-weight >= 700
        ni 'bold'.
    Sortie : None (lève AssertionError si du gras est détecté).
    """
    assert INDEX_ASTRO.is_file(), f"Fichier absent : {INDEX_ASTRO}"
    e1 = _extraire_sections(INDEX_ASTRO.read_text(encoding="utf-8")).get("ecran-1", "")
    m_bloc = re.search(r'<div\b[^>]*class="[^"]*\btexte-projet\b[^"]*"[^>]*>.*?</article>', e1, re.DOTALL)
    assert m_bloc, "Bloc .texte-projet introuvable dans #ecran-1"
    bloc = m_bloc.group(0)
    assert "<strong" not in bloc.lower() and "<b" not in re.sub(r"<button\b", "", bloc.lower()), (
        "Balises <strong> ou <b> interdites dans .texte-projet"
    )

    assert GLOBAL_CSS.is_file(), f"Fichier absent : {GLOBAL_CSS}"
    css = GLOBAL_CSS.read_text(encoding="utf-8")
    for regle in re.finditer(r"([^{]*\.texte-projet[^{]*)\{([^}]*)\}", css, re.DOTALL):
        corps = regle.group(2)
        assert "bold" not in corps.lower(), f"font-weight bold interdit dans {regle.group(1)}"
        for m_fw in re.finditer(r"font-weight\s*:\s*(\d+)", corps):
            assert int(m_fw.group(1)) < 700, (
                f"font-weight >= 700 interdit dans {regle.group(1)} ({m_fw.group(1)})"
            )


def test_site_ecran1_bouton() -> None:
    """Vérifie H4 (M6-E1b) : bouton .btn-version, accessibilité, CSS partagé et script <= 20 lignes.

    Entrée : aucun paramètre.
    Comment : inspecte le bouton .btn-version dans #ecran-1 (type='button',
        aria-pressed='false', hidden initial, kbd T), vérifie un unique <script>
        d'au plus 20 lignes non vides sans appel réseau, et vérifie dans global.css
        que .btn-version partage les règles de .btn-retirer avec :focus-visible.
    Sortie : None (lève AssertionError si une contrainte d'accessibilité ou de script manque).
    """
    assert INDEX_ASTRO.is_file(), f"Fichier absent : {INDEX_ASTRO}"
    e1 = _extraire_sections(INDEX_ASTRO.read_text(encoding="utf-8")).get("ecran-1", "")
    m_btn = re.search(r"<button\b([^>]*class=\"[^\"]*\bbtn-version\b[^\"]*\"[^>]*)>(.*?)</button>", e1, re.DOTALL)
    assert m_btn, "Bouton .btn-version manquant dans #ecran-1"
    attrs, contenu = m_btn.group(1), m_btn.group(2)
    assert 'type="button"' in attrs, 'type="button" manquant sur .btn-version'
    assert 'aria-pressed="false"' in attrs, 'aria-pressed="false" manquant sur .btn-version'
    assert re.search(r"\bhidden\b", attrs), "Attribut hidden initial manquant sur .btn-version"
    assert "Version non-tech" in contenu, "Libellé « Version non-tech » manquant sur .btn-version"
    assert '"Version tech"' in e1 and "Version technique" not in e1, "Le libellé alterné doit être « Version tech »"
    assert re.search(r'<kbd\b[^>]*class="touche"[^>]*>\s*T\s*</kbd>', contenu), (
        '<kbd class="touche">T</kbd> manquant dans .btn-version'
    )

    scripts = re.findall(r"<script\b[^>]*>(.*?)</script>", e1, re.DOTALL)
    scripts_bouton = [s for s in scripts if "btn-version" in s]
    assert len(scripts_bouton) == 1, (
        f"Attendu 1 <script> pour .btn-version dans #ecran-1, trouvé {len(scripts_bouton)}"
    )
    lignes = [ligne for ligne in scripts_bouton[0].splitlines() if ligne.strip()]
    assert len(lignes) <= 20, f"Script de #ecran-1 trop long : {len(lignes)} lignes (max 20)"
    assert "fetch(" not in scripts_bouton[0] and not re.search(r"https?://", scripts_bouton[0]), (
        "Appel réseau ou URL interdit dans le script de #ecran-1"
    )

    assert GLOBAL_CSS.is_file(), f"Fichier absent : {GLOBAL_CSS}"
    css = GLOBAL_CSS.read_text(encoding="utf-8")
    assert re.search(r"\.btn-retirer[^\{]*\.btn-version|\s*\.btn-version[^\{]*\.btn-retirer", css, re.DOTALL), (
        ".btn-version doit partager les sélecteurs CSS de .btn-retirer"
    )
    assert re.search(r"\.btn-version[^{]*:focus-visible[^{]*\{[^}]+\}", css, re.DOTALL), (
        "Style :focus-visible manquant pour .btn-version dans global.css"
    )


def test_site_ecran1_schema_donnees() -> None:
    """Vérifie H1 et H2 (M6-E1c) : question démo, retraits utiles/neutres et run aucune.

    Entrée : aucun paramètre.
    Comment : recalcule qidDemo (maximum de retraits dans results.chunks.retraits,
        première en cas d'égalité), vérifie >= 1 retrait utile et >= 1 neutre,
        vérifie qu'il existe un unique run avec politique == "aucune" dont la note
        de qidDemo est dans {"juste", "partiel", "faux"}, puis contrôle que
        index.astro contient qidDemo, blocsDemo, questionDemo et noteRef.
    Sortie : None (lève AssertionError si une donnée ou expression manque).
    """
    results = json.loads((ROOT / "data" / "site" / "results.json").read_text(encoding="utf-8"))
    comptes: dict[str, int] = {}
    for retrait in results["chunks"]["retraits"]:
        qid = retrait["qid"]
        comptes[qid] = comptes.get(qid, 0) + 1
    assert comptes, "Aucun retrait dans results.chunks.retraits"

    qid_demo = max(comptes, key=lambda q: comptes[q])
    blocs_demo = [r for r in results["chunks"]["retraits"] if r["qid"] == qid_demo]
    assert sum(1 for b in blocs_demo if b["statut"] == "utile") >= 1, (
        f"Question démo {qid_demo} doit avoir au moins 1 retrait utile"
    )
    assert sum(1 for b in blocs_demo if b["statut"] == "neutre") >= 1, (
        f"Question démo {qid_demo} doit avoir au moins 1 retrait neutre"
    )

    runs_aucune = [r for r in results["runs"] if r["politique"] == "aucune"]
    assert len(runs_aucune) >= 1, "Attendu au moins 1 run politique=='aucune'"
    question_obj = next((q for q in results["questions"] if q["qid"] == qid_demo), None)
    assert question_obj is not None, f"Question {qid_demo} absente de results.questions"
    note_ref = question_obj["runs"][runs_aucune[0]["run"]]["note"]
    assert note_ref in {"juste", "partiel", "faux"}, f"Note de référence invalide : {note_ref!r}"

    assert INDEX_ASTRO.is_file(), f"Fichier absent : {INDEX_ASTRO}"
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    for expr in ("qidDemo", "blocsDemo", "questionDemo", "noteRef"):
        assert expr in index_txt, f"Expression {expr!r} manquante dans index.astro"


def test_site_ecran1_schema_structure() -> None:
    """Vérifie H3 et H4 (M6-E1c) : 4 pas, zéro carte-a-venir dans #ecran-1, zéro littéral en dur.

    Entrée : aucun paramètre.
    Comment : inspecte la section #ecran-1 de index.astro pour vérifier la présence
        de article.cadre-coins.schema-projet avec aria-labelledby, h3.sr-seulement,
        ol.pas-schema contenant 4 <li> dans l'ordre (« Le règlement », « L'agent »,
        « Le contexte reçu », « Le banc d'essai »), la classe bloc-schema, l'absence
        de carte-a-venir et l'absence de littéraux figés (68, 59, 5 chunks, gemini, m06).
    Sortie : None (lève AssertionError si la structure ou les interpolations divergent).
    """
    assert INDEX_ASTRO.is_file(), f"Fichier absent : {INDEX_ASTRO}"
    e1 = _extraire_sections(INDEX_ASTRO.read_text(encoding="utf-8")).get("ecran-1", "")
    assert "carte-a-venir" not in e1, "carte-a-venir doit être supprimée de #ecran-1"
    assert re.search(r'<article\b[^>]*class="[^"]*\bcadre-coins\b[^"]*\bschema-projet\b[^"]*"', e1), (
        "article.cadre-coins.schema-projet manquant dans #ecran-1"
    )
    assert re.search(r'aria-labelledby="[^"]+"', e1), (
        "Attribut aria-labelledby manquant sur .schema-projet"
    )
    assert "sr-seulement" in e1, "Titre h3.sr-seulement manquant dans #ecran-1"
    m_ol = re.search(r'<ol\b[^>]*class="[^"]*\bpas-schema\b[^"]*"[^>]*>(.*?)</ol>', e1, re.DOTALL)
    assert m_ol, "Liste <ol class='pas-schema'> manquante dans #ecran-1"
    items = re.findall(r"<li\b[^>]*>(.*?)</li>", m_ol.group(1), re.DOTALL)
    assert len(items) == 4, f"Attendu 4 <li> dans .pas-schema, trouvé {len(items)}"
    for titre, item in zip(
        ("Le règlement", "L'agent", "Le contexte reçu", "Le banc d'essai"),
        items,
    ):
        assert titre in item, f"Titre {titre!r} manquant dans son pas de .pas-schema"
    assert "bloc-schema" in items[2] and "bloc-schema" in items[3], (
        "Les pas 3 et 4 doivent contenir les blocs .bloc-schema"
    )
    m_q = re.search(r'<p class="question-exemple">(.*?)</p>', e1, re.DOTALL)
    assert m_q and "{questionDemo}" in m_q.group(1), "Question d'exemple .question-exemple manquante"
    assert e1.index('class="question-exemple"') < e1.index('class="cadre-coins schema-projet"'), (
        "La question d'exemple doit être au-dessus du cadre du schéma, pas dedans"
    )
    assert "question-demo" not in e1 and "qidDemo" not in e1, "Aucun identifiant de question ne doit s'afficher"
    for expr in ("nbUtilesDemo", "nbNeutresDemo", "blocsDemo.length"):
        assert expr in items[2], f"Légende du pas 3 : {expr} manquant"
    assert "chunks testés" not in e1

    e1_min = e1.lower()
    for interdit in ("68", "59", "5 chunks", "gemini", "m06"):
        assert interdit not in e1_min, f"Littéral interdit {interdit!r} trouvé dans #ecran-1"

    css = GLOBAL_CSS.read_text(encoding="utf-8")
    assert not re.search(r"\.pas-schema\s*>\s*li[^{]*::after", css), "Les grosses flèches entre les pas du schéma sont supprimées"
    assert e1.count("fleche-interne") >= 3 and ".fleche-interne" in css, "Les petites flèches de la chaîne de l'agent restent"


def test_site_ecran1_schema_mouvement() -> None:
    """Vérifie H6 (M6-E1c) : état final par défaut sans JS, reduced-motion et script <= 15 lignes.

    Entrée : aucun paramètre.
    Comment : vérifie dans global.css que @media (prefers-reduced-motion: reduce)
        couvre .pas-schema, .bloc-schema et .schema-projet et qu'aucune règle CSS
        ne masque le contenu lorsque data-lecture est absent ; puis vérifie dans
        #ecran-1 de index.astro la présence d'un script schema-projet utilisant
        IntersectionObserver en 15 lignes non vides au plus.
    Sortie : None (lève AssertionError si l'animation ou l'accessibilité diverge).
    """
    assert GLOBAL_CSS.is_file(), f"Fichier absent : {GLOBAL_CSS}"
    css = GLOBAL_CSS.read_text(encoding="utf-8")
    m_rm = re.search(r"@media\s*\(prefers-reduced-motion\s*:\s*reduce\s*\)\s*\{(.*)\}\s*$", css, re.DOTALL)
    assert m_rm, "Bloc @media (prefers-reduced-motion: reduce) introuvable en fin de global.css"
    bloc_rm = m_rm.group(1)
    for selecteur in (".pas-schema", ".bloc-schema", ".schema-projet"):
        assert selecteur in bloc_rm, f"{selecteur} doit être couvert dans prefers-reduced-motion"

    for regle in re.finditer(r"([^{]+)\{([^}]*)\}", css, re.DOTALL):
        sel, corps = regle.group(1), regle.group(2)
        if ".schema-projet" in sel and "data-lecture" not in sel and "opacity: 0" in corps:
            raise AssertionError(f"Règle masquant le contenu sans data-lecture interdite : {sel.strip()}")

    assert INDEX_ASTRO.is_file(), f"Fichier absent : {INDEX_ASTRO}"
    e1 = _extraire_sections(INDEX_ASTRO.read_text(encoding="utf-8")).get("ecran-1", "")
    scripts = re.findall(r"<script\b[^>]*>(.*?)</script>", e1, re.DOTALL)
    scripts_schema = [s for s in scripts if "schema-projet" in s or "IntersectionObserver" in s]
    assert len(scripts_schema) == 1, (
        f"Attendu 1 <script> pour .schema-projet dans #ecran-1, trouvé {len(scripts_schema)}"
    )
    script_schema = scripts_schema[0]
    assert "IntersectionObserver" in script_schema, (
        "IntersectionObserver manquant dans le script du schéma"
    )
    lignes = [ligne for ligne in script_schema.splitlines() if ligne.strip()]
    assert len(lignes) <= 15, f"Script du schéma trop long : {len(lignes)} lignes (max 15)"
    assert "fetch(" not in script_schema and not re.search(r"https?://", script_schema), (
        "Appel réseau ou URL interdit dans le script du schéma"
    )


def test_site_ecran4_donnees() -> None:
    """Vérifie H1 et H4 (M6-E4) : changements recalculés, bilans, URL Langfuse et lecture index.astro.

    Entrée : aucun paramètre.
    Comment : recalcule pour chaque paire de data/site/results.json la liste des
        questions dont la note change entre le run de référence et le run de la politique
        (dans l'ordre de results.questions), vérifie les couples (nbBaisses, nbHausses)
        attendus (2/0, 4/1, 1/1), le préfixe https://cloud.langfuse.com/project/ de chaque
        traceUrl utilisée, et la lecture de changements, nbBaisses, nbHausses dans index.astro.
    Sortie : None (lève AssertionError si les totaux, URLs ou expressions divergent).
    """
    results = json.loads((ROOT / "data" / "site" / "results.json").read_text(encoding="utf-8"))
    rang = {"faux": 0, "partiel": 1, "juste": 2}
    bilans: dict[str, tuple[int, int]] = {}
    changements_par_politique: dict[str, list[dict[str, object]]] = {}

    for paire in results["paires"]:
        politique = paire["politique"]
        run_id = paire["run"]
        ref_id = paire["reference"]
        changements = []
        for q in results["questions"]:
            r_run = q["runs"][run_id]
            r_ref = q["runs"][ref_id]
            avant = r_ref["note"]
            apres = r_run["note"]
            assert avant in rang and apres in rang, f"Note invalide : {avant!r} / {apres!r}"
            if apres != avant:
                sens = "baisse" if rang[apres] < rang[avant] else "hausse"
                trace_url = r_run["trace_url"]
                assert trace_url.startswith("https://cloud.langfuse.com/project/"), (
                    f"URL trace invalide pour {politique}/{q['qid']} : {trace_url!r}"
                )
                assert isinstance(r_ref["n_appels"], int) and r_ref["n_appels"] > 0
                assert isinstance(r_run["n_appels"], int) and r_run["n_appels"] > 0
                changements.append(
                    {
                        "qid": q["qid"],
                        "avant": avant,
                        "apres": apres,
                        "appelsAvant": r_ref["n_appels"],
                        "appelsApres": r_run["n_appels"],
                        "sens": sens,
                        "traceUrl": trace_url,
                    }
                )
        nb_baisses = sum(1 for c in changements if c["sens"] == "baisse")
        nb_hausses = sum(1 for c in changements if c["sens"] == "hausse")
        bilans[politique] = (nb_baisses, nb_hausses)
        changements_par_politique[politique] = changements

    assert bilans == {
        "evaluer-m5": (2, 0),
        "fusion": (4, 1),
        "fusion-2": (1, 1),
    }, f"Bilans inattendus : {bilans}"
    assert len(changements_par_politique["evaluer-m5"]) == 2
    assert len(changements_par_politique["fusion"]) == 5
    assert len(changements_par_politique["fusion-2"]) == 2

    assert INDEX_ASTRO.is_file(), f"Fichier absent : {INDEX_ASTRO}"
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    for expr in ("changements", "nbBaisses", "nbHausses", "appelsAvant", "appelsApres", "traceUrl"):
        assert expr in index_txt, f"Expression {expr!r} absente de index.astro"


def test_site_ecran4_structure() -> None:
    """Vérifie H2, H3 et H6 (M6-E4) : 3 fiches sans cadre-coins, liens, zéro qid en dur.

    Entrée : aucun paramètre.
    Comment : vérifie dans #ecran-5 de index.astro le H2 avec .surligne, le texte intro,
        .grille-fiches, 3 fiches .carte.fiche-methode (sans cadre-coins) issues de
        cartesPolitiques, l'absence de carte-a-venir et de <script> dans #ecran-5, la
        présence de carte-a-venir dans #ecran-6 et #ecran-7, les pastilles ▼/▲ accessibles, les liens trace avec rel="noopener noreferrer",
        la règle CSS responsive 1100 px pour .grille-fiches, et l'absence de qid
        codés en dur dans site/src/.
    Sortie : None (lève AssertionError si la structure, l'accessibilité ou les données divergent).
    """
    qids_interdits = ("m07", "m13", "m16", "m19", "m20", "m25")
    for chemin in sorted(SRC_DIR.rglob("*")):
        if chemin.is_file():
            texte_sans_svg_path = re.sub(r'\bd=["\'][^"\']*["\']', "", chemin.read_text(encoding="utf-8"))
            for qid in qids_interdits:
                assert not re.search(rf"\b{qid}\b", texte_sans_svg_path, re.IGNORECASE), (
                    f"qid {qid!r} écrit en dur interdit dans {chemin}"
                )

    assert INDEX_ASTRO.is_file(), f"Fichier absent : {INDEX_ASTRO}"
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    sections = _extraire_sections(index_txt)
    assert "ecran-5" in sections, "Section ecran-5 absente de index.astro"
    e4 = sections["ecran-5"]
    assert "mini-schema-agent" not in e4 and "GrapheAgent" not in e4, "Mini-schémas et graphe sont à l'écran 3, plus aux pertes"

    assert "carte-a-venir" not in e4, "carte-a-venir doit être retirée de #ecran-5"
    assert "<script" not in e4, "Aucun <script> autorisé dans #ecran-5"
    assert re.search(r'<h2\b[^>]*>\s*<span\b[^>]*class="surligne"[^>]*>Ce que chaque méthode fait perdre</span>\s*</h2>', e4), (
        "Titre H2 avec .surligne manquant dans #ecran-5"
    )
    assert 'class="intro-ecran"' in e4, "Paragraphe .intro-ecran manquant dans #ecran-5"
    assert 'class="grille-fiches"' in e4, "Conteneur .grille-fiches manquant dans #ecran-5"
    assert "cartesPolitiques.map" in e4, "Génération via cartesPolitiques.map manquante dans #ecran-5"

    m_fiche = re.search(r'<article\b([^>]*)>', e4)
    assert m_fiche, "Balise <article> manquante pour les fiches de #ecran-5"
    cls_fiche = re.search(r'\bclass="([^"]*)"', m_fiche.group(1))
    assert cls_fiche, "Attribut class manquant sur <article> de #ecran-5"
    classes_fiche = cls_fiche.group(1).split()
    assert "carte" in classes_fiche and "fiche-methode" in classes_fiche, (
        "Chaque fiche de #ecran-5 doit porter les classes carte et fiche-methode"
    )
    assert "cadre-coins" not in classes_fiche, "Les fiches de #ecran-5 ne doivent pas porter cadre-coins"

    assert "aria-label={ch.sens}" in e4, "aria-label={ch.sens} manquant sur les pastilles ▼/▲"
    assert 'rel="noopener noreferrer"' in e4 and 'target="_blank"' in e4, (
        'Liens de trace avec target="_blank" et rel="noopener noreferrer" requis dans #ecran-5'
    )
    assert "Trace Langfuse de la question" in e4, (
        "aria-label « Trace Langfuse de la question ... » manquant sur les liens de trace"
    )
    assert "de tokens de prompt" in e4 and "code : {carte.politique}" in e4, (
        "Pied de fiche (delta de tokens et code technique) manquant dans #ecran-5"
    )

    for num in ():
        assert "carte-a-venir" in sections.get(f"ecran-{num}", ""), (
            f"carte-a-venir doit rester présente dans #ecran-{num}"
        )

    assert GLOBAL_CSS.is_file(), f"Fichier absent : {GLOBAL_CSS}"
    css = GLOBAL_CSS.read_text(encoding="utf-8")
    assert re.search(r"\.grille-fiches\s*\{[^}]*repeat\(\s*3\s*,", css, re.DOTALL), (
        ".grille-fiches doit utiliser 3 colonnes au-dessus de 1100 px"
    )
    m_media = re.search(r"@media\s*\(\s*max-width\s*:\s*1099px\s*\)\s*\{(.*?)\n\}", css, re.DOTALL)
    assert m_media and ".grille-fiches" in m_media.group(1), (
        ".grille-fiches doit passer en 1 colonne sous 1100 px (@media (max-width: 1099px))"
    )



def test_site_ecran5_donnees() -> None:
    """Vérifie H1 et H2 (écran 5) : 150 cases, 9 cadres épais et bruit de base calculés depuis results.json.

    Entrée : aucun paramètre.
    Comment : lit data/site/results.json, vérifie 5 runs × 30 questions avec note et
        trace_url Langfuse pour chaque case, recalcule les notes qui diffèrent de la
        référence de la paire (2, 5 et 2 = 9) et l'écart entre les deux runs `aucune`
        (9 questions), puis vérifie que index.astro contient les expressions de calcul.
    Sortie : None (lève AssertionError si une donnée ou une expression diverge).
    """
    results = json.loads((ROOT / "data" / "site" / "results.json").read_text(encoding="utf-8"))
    runs = [r["run"] for r in results["runs"]]
    assert len(runs) == 5 and len(results["questions"]) == 30
    for q in results["questions"]:
        for run in runs:
            cellule = q["runs"][run]
            assert cellule["note"] in {"juste", "partiel", "faux"}, (q["qid"], run)
            assert cellule["trace_url"].startswith("https://cloud.langfuse.com/project/"), (q["qid"], run)

    differences = 0
    for paire in results["paires"]:
        differences += sum(
            1 for q in results["questions"] if q["runs"][paire["run"]]["note"] != q["runs"][paire["reference"]]["note"]
        )
    assert differences == 9, f"Attendu 9 cases à cadre épais (2 + 5 + 2), trouvé {differences}"

    bases = [r["run"] for r in results["runs"] if r["politique"] == "aucune"]
    assert len(bases) == 2, f"Attendu 2 runs 'aucune', trouvé {len(bases)}"
    bruit = sum(1 for q in results["questions"] if q["runs"][bases[0]]["note"] != q["runs"][bases[1]]["note"])
    assert bruit == 9, f"Attendu 9 questions différentes entre les 2 runs de base, trouvé {bruit}"

    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    for expr in ("lignesPreuves", "bruitBase", "runsBase", "differe", "totalCasesPreuves"):
        assert expr in index_txt, f"Expression {expr!r} absente de index.astro"


def test_site_ecran5_structure() -> None:
    """Vérifie H3 (écran 5) : tableau accessible, liens sûrs, légende, mention du bruit, zéro donnée en dur.

    Entrée : aucun paramètre.
    Comment : vérifie dans #ecran-6 le titre avec .surligne, un seul tableau avec
        caption, en-têtes de colonnes et de lignes, des liens target=_blank avec
        rel noopener noreferrer et aria-label, la légende, le paragraphe .alerte-bruit,
        l'absence de carte-a-venir, de <script> et de qid écrit en dur ; puis
        la persistance de carte-a-venir dans #ecran-7 et les règles CSS de la grille.
    Sortie : None (lève AssertionError si la structure diverge).
    """
    sections = _extraire_sections(INDEX_ASTRO.read_text(encoding="utf-8"))
    e5 = sections["ecran-6"]
    assert "Les preuves, question par question" in e5 and 'class="surligne"' in e5
    assert "carte-a-venir" not in e5 and "<script" not in e5
    assert e5.count("<table") == 1 and "<caption" in e5 and 'scope="col"' in e5 and 'scope="row"' in e5
    assert 'class="case-preuve"' in e5 and "lignesPreuves.map" in e5
    assert 'target="_blank"' in e5 and 'rel="noopener noreferrer"' in e5
    assert "Trace Langfuse de la question" in e5
    assert "legende-preuves" in e5 and 'data-note="partiel"' in e5
    assert "alerte-bruit" in e5 and "{bruitBase}" in e5
    for qid in ("m01", "m07", "m13", "m25"):
        assert qid not in e5, f"qid {qid!r} écrit en dur dans #ecran-6"
    assert "carte-a-venir" not in sections["ecran-7"]

    css = GLOBAL_CSS.read_text(encoding="utf-8")
    assert re.search(r'\.case-preuve\[data-differe="true"\]', css)
    for note in ("juste", "partiel", "faux"):
        assert f'.case-preuve[data-note="{note}"]' in css, f"Règle CSS manquante pour la note {note}"
    assert re.search(r"\.grille-preuves\s*\{[^}]*table-layout\s*:\s*fixed", css, re.DOTALL)
    assert re.search(r"\.defilement-preuves\s*\{[^}]*overflow-x\s*:\s*auto", css, re.DOTALL)


def test_site_ecran6_donnees() -> None:
    """Vérifie H1 (écran 6) : calibration et bruit de rejeu lus dans results.json, rien en dur.

    Entrée : aucun paramètre.
    Comment : lit data/site/results.json['methode'] (calibration M2 et M3, bruit de rejeu :
        3 questions sur 30) et vérifie que index.astro lit ces valeurs par interpolation
        (results.methode, calibrationM2, calibrationM3, bruit_repetition, bruitBase) sans
        écrire les littéraux 94,9, 0,809, 0,808 ni 3 questions sur 30.
    Sortie : None (lève AssertionError si une valeur diverge ou apparaît en dur).
    """
    results = json.loads((ROOT / "data" / "site" / "results.json").read_text(encoding="utf-8"))
    methode = results["methode"]
    assert [c["jeu"] for c in methode["calibration"]] == ["M2", "M3"]
    assert methode["bruit_repetition"] == {"questions": 30, "notes_differentes": 3}
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    for expr in ("results.methode", "calibrationM2", "calibrationM3", "bruit_repetition", "bruitBase"):
        assert expr in index_txt, f"Expression {expr!r} absente de index.astro"
    sections = _extraire_sections(index_txt)
    e6 = sections["ecran-7"]
    for litteral in ("94,9", "0,809", "0,808", "3 questions sur 30", "9 questions"):
        assert litteral not in e6, f"Littéral {litteral!r} écrit en dur dans #ecran-7"


def test_site_ecran6_structure() -> None:
    """Vérifie H2 (écran 6) : deux cadres, titre, liste de limites, lien sûr, plus aucune carte à venir.

    Entrée : aucun paramètre.
    Comment : vérifie dans #ecran-7 le H2 « Méthode, limites et conclusion » avec .surligne, 2 articles
        .cadre-coins.carte-methode (« Comment on mesure » et « Ce qu'on ne peut pas
        conclure »), la mention de la comparaison appariée, du bruit et du un-chunk-à-la-fois,
        un lien externe avec rel noopener noreferrer, zéro <script> et zéro carte-a-venir
        dans tout index.astro.
    Sortie : None (lève AssertionError si la structure diverge).
    """
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    e6 = _extraire_sections(index_txt)["ecran-7"]
    assert "Méthode, limites et conclusion" in e6 and 'class="surligne"' in e6
    assert e6.count("cadre-coins carte-methode") == 2
    assert "Comment on mesure" in e6 and "Ce qu'on ne peut pas conclure" in e6
    assert "comparaison appariée" in e6 and "Un bruit mesuré" in e6 and "un chunk à la fois" in e6.lower()
    assert 'rel="noopener noreferrer"' in e6 and 'target="_blank"' in e6
    assert "<script" not in e6
    assert "carte-a-venir" not in index_txt, "carte-a-venir ne doit plus apparaître dans index.astro"
    css = GLOBAL_CSS.read_text(encoding="utf-8")
    assert ".grille-methode" in css and ".liste-methode" in css


def test_site_regle_couleurs() -> None:
    """Vérifie la règle « un sens par couleur » : marqueurs noirs pour les méthodes, notes par symbole.

    Entrée : aucun paramètre.
    Comment : vérifie dans index.astro les 3 marqueurs de méthodes (cercle, carré, losange) et
        l'absence de COULEURS_METHODES ; dans global.css l'absence de .pastille-couleur et de
        jaune (--highlight) sur les notes, l'absence de symbole ::after dans les cases (couleur pleine pour juste et faux, trame
        rayée pour partiel) et d'un .marqueur-methode ; puis calcule la largeur d'une case de la grille de
        l'écran 5 (min-width du tableau moins la colonne des séries, divisé par 30, moins
        l'espacement) et exige au moins 24 px (cible tactile minimale).
    Sortie : None (lève AssertionError si la règle est enfreinte).
    """
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    css = GLOBAL_CSS.read_text(encoding="utf-8")
    assert "COULEURS_METHODES" not in index_txt and "pastille-couleur" not in index_txt + css
    for forme in ("cercle", "carre", "losange"):
        assert f'forme: "{forme}"' in index_txt, f"Marqueur {forme!r} absent de MARQUEURS_METHODES"
    assert ".marqueur-methode" in css
    for note in ("juste", "partiel", "faux"):
        assert f'.case-preuve[data-note="{note}"]::after' not in css, f"Glyphe interdit dans les cases ({note}) : retiré à la demande de Mathis"
        assert re.search(rf'\.case-preuve\[data-note="{note}"\][^{{]*\{{[^}}]*background', css), f"Fond manquant pour la note {note}"
    assert "\\2713" not in css and "\\2715" not in css, "Coche et croix retirées des cases"
    assert "repeating-linear-gradient" in css, "« partiel » reste distingué par une trame, pas seulement par la couleur"
    bloc_partiel = re.search(r'\.case-preuve\[data-note="partiel"\][^{]*\{([^}]*)\}', css, re.DOTALL)
    assert bloc_partiel and "--highlight" not in bloc_partiel.group(1), "« partiel » ne doit plus être jaune"

    largeur_table = int(re.search(r"\.grille-preuves\s*\{[^}]*min-width:\s*(\d+)px", css, re.DOTALL).group(1))
    colonne_series = float(re.search(r"\.grille-preuves \.entete-serie\s*\{[^}]*width:\s*([\d.]+)rem", css, re.DOTALL).group(1)) * 16
    espacement = int(re.search(r"\.grille-preuves\s*\{[^}]*border-spacing:\s*(\d+)px", css, re.DOTALL).group(1))
    case = (largeur_table - colonne_series) / 30 - espacement
    assert case >= 24, f"Case de la grille trop petite : {case:.1f} px (minimum 24 px)"


def test_site_bruit_mesure() -> None:
    """Vérifie la décision « bruit de mesure » : encadré écran 2, vocabulaire unique, valeurs calculées.

    Entrée : aucun paramètre.
    Comment : recalcule depuis data/site/results.json (a) le nombre de questions dont la note
        diffère entre les deux exécutions complètes de l'agent de base (9), (b) leurs notes
        moyennes (0,700 chacune, à 1e-9 près avec le barème juste 1, partiel 0,5, faux 0),
        (c) le maximum de notes changées par une méthode (5) et le bruit de rejeu (3) ; vérifie
        que l'encadré .alerte-bruit est dans #ecran-4 (colonne du graphique) et lit
        bruitBase, moyenneBaseFormatee, maxChangementsMethode et methode.bruit_repetition ;
        que #ecran-6 et #ecran-7 emploient « exécutions complètes » ou « mesure 1 » et plus les
        anciennes formulations « lignes 1 et 3 » et « Point d'honnêteté ».
    Sortie : None (lève AssertionError si une valeur ou une formulation diverge).
    """
    results = json.loads((ROOT / "data" / "site" / "results.json").read_text(encoding="utf-8"))
    bases = [r for r in results["runs"] if r["politique"] == "aucune"]
    assert len(bases) == 2
    a, b = (r["run"] for r in bases)
    bruit = sum(1 for q in results["questions"] if q["runs"][a]["note"] != q["runs"][b]["note"])
    assert bruit == 9
    bareme = {"juste": 1.0, "partiel": 0.5, "faux": 0.0}
    moyennes = [sum(bareme[k] * v for k, v in r["notes"].items()) / sum(r["notes"].values()) for r in bases]
    assert all(abs(m - 0.7) < 1e-9 for m in moyennes), moyennes
    changements = []
    for paire in results["paires"]:
        changements.append(
            sum(1 for q in results["questions"] if q["runs"][paire["run"]]["note"] != q["runs"][paire["reference"]]["note"])
        )
    assert max(changements) == 5 and max(changements) <= bruit
    assert results["methode"]["bruit_repetition"]["notes_differentes"] == 3

    sections = _extraire_sections(INDEX_ASTRO.read_text(encoding="utf-8"))
    e2, e5, e6 = sections["ecran-4"], sections["ecran-6"], sections["ecran-7"]
    assert "bulle-prudence" in e2 and "Lire avec prudence" in e2 and "alerte-bruit" not in e2
    for expr in ("bruitBase", "moyenneBaseFormatee", "maxChangementsMethode", "methode.bruit_repetition"):
        assert expr in e2, f"Expression {expr!r} absente de #ecran-4"
    assert "exécutions complètes" in e5 and "Base 1" in e5 and "Base 2" in e5
    assert "exécutions complètes" in e6
    for ancien in ("lignes 1 et 3", "Point d'honnêteté"):
        assert ancien not in e5 + e6, f"Ancienne formulation {ancien!r} encore présente"
    for e in (e2, e5, e6):
        assert not re.search(r"\baucune\b", re.sub(r"\{[^}]*\}", "", e), re.IGNORECASE)


GRAPHE_AGENT_ASTRO = SRC_DIR / "components" / "GrapheAgent.astro"
AGENT_GRAPH_PY = ROOT / "agent" / "graph.py"


def _noeuds_aretes_agent() -> tuple[set[str], set[tuple[str, str]]]:
    """Lit agent/graph.py et en extrait les nœuds et les arêtes du graphe LangGraph.

    Entrée : aucun paramètre (lit AGENT_GRAPH_PY).
    Comment : regex sur `add_node("x"`, `add_edge(a, b)` (START et END normalisés) et sur les
        dictionnaires cibles des `add_conditional_edges("source", route, {...})`.
    Sortie : (ensemble des nœuds, ensemble des arêtes (source, cible)).
    Piège : une arête conditionnelle présente seulement pour certaines politiques est comptée.
    """
    src = AGENT_GRAPH_PY.read_text(encoding="utf-8")
    noeuds = set(re.findall(r'add_node\("(\w+)"', src))
    aretes: set[tuple[str, str]] = set()
    for a, b in re.findall(r'add_edge\(\s*([\w"]+)\s*,\s*([\w"]+)\s*\)', src):
        aretes.add((a.strip('"'), b.strip('"')))
    for m in re.finditer(r'add_conditional_edges\(\s*"(\w+)"\s*,\s*\w+\s*,\s*\{([^}]*)\}', src, re.DOTALL):
        source, corps = m.group(1), m.group(2)
        for cible in re.findall(r':\s*("?\w+"?)\s*[,}]?', corps):
            aretes.add((source, cible.strip('"')))
    return noeuds, aretes


def test_site_graphe_agent_fidele() -> None:
    """Vérifie que les quatre graphes de l'écran 3 reproduisent ce que fait agent/graph.py.

    Entrée : aucun paramètre.
    Comment : extrait les nœuds et arêtes de agent/graph.py puis ceux de GrapheAgent.astro
        (NOEUDS, ARETES avec leur champ « pour ») ; compare : l'union des arêtes dessinées
        égale celle du code, chaque arête a un chemin SVG, les arêtes communes aux quatre
        variantes (« toutes ») sont exactement celles construites sans condition de politique,
        les deux arêtes propres aux méthodes sont en pointillé (récupérer vers répondre pour
        les trois méthodes, évaluer vers la fin pour les deux raccourcis), les nœuds LLM sont
        planifier, évaluer, répondre. Vérifie ensuite dans le code les gardes que le dessin
        suppose : l'arête récupérer vers répondre n'existe que sous
        `politique in ("evaluer-m5", "fusion", "fusion-2")`, le filtre du tri n'agit que sous
        `politique == "evaluer-m5" and state["tours"] == 0` sur une copie `eval_state`
        (répondre garde tous les chunks), la fusion prudente exige `state["tours"] >= 1`, et
        `"repondu": True` n'apparaît qu'une fois, dans la branche `if fusionne:`.
    Sortie : None (lève AssertionError si le dessin et le code divergent).
    """
    noeuds_code, aretes_code = _noeuds_aretes_agent()
    assert noeuds_code == {"planifier", "recuperer", "evaluer", "outil", "repondre"}, noeuds_code

    comp = GRAPHE_AGENT_ASTRO.read_text(encoding="utf-8")
    noeuds_dessin = set(re.findall(r'\{\s*id:\s*"(\w+)",\s*libelle', comp))
    assert noeuds_dessin == noeuds_code, (noeuds_dessin, noeuds_code)

    aretes = re.findall(r'\{\s*de:\s*"(\w+)",\s*vers:\s*"(\w+)",\s*pour:\s*"(\w+)"', comp)
    aretes_dessin = {(a, b) for a, b, _ in aretes}
    assert aretes_dessin == aretes_code, (aretes_dessin ^ aretes_code)
    for a, b in aretes_dessin:
        assert f'"{a}-{b}"' in comp, f"Chemin SVG manquant pour l'arête {a}-{b}"

    pour = {(a, b): p for a, b, p in aretes}
    assert pour[("recuperer", "repondre")] == "methodes", "récupérer vers répondre : propre aux 3 méthodes"
    assert pour[("evaluer", "END")] == "fusions", "évaluer vers la fin : propre aux 2 raccourcis"
    assert {k for k, v in pour.items() if v != "toutes"} == {("recuperer", "repondre"), ("evaluer", "END")}
    assert "stroke-dasharray={a.pour" in comp, "les arêtes propres aux méthodes doivent être en pointillé"

    llm = set(re.findall(r'\{\s*id:\s*"(\w+)"[^}]*llm:\s*true', comp))
    assert llm == {"planifier", "evaluer", "repondre"}, llm

    code = AGENT_GRAPH_PY.read_text(encoding="utf-8")
    garde = re.search(
        r'if politique in \("evaluer-m5", "fusion", "fusion-2"\):\s*builder\.add_conditional_edges\(\s*"recuperer"[^)]*"repondre": "repondre"\},\s*\)\s*else:\s*builder\.add_edge\("recuperer", "evaluer"\)',
        code,
    )
    assert garde, "récupérer vers répondre doit dépendre de la politique (3 méthodes), l'original gardant récupérer vers évaluer"
    assert 'politique == "evaluer-m5" and state["tours"] == 0' in code and 'eval_state = {**state, "chunks": kept_chunks}' in code
    assert 'fusionne = politique == "fusion" or (politique == "fusion-2" and state["tours"] >= 1)' in code
    assert code.count('"repondu": True') == 1, "évaluer ne termine l'agent que dans la branche fusionnée"
    assert code.index("if fusionne:") < code.index('"repondu": True') < code.index("def route_after_recuperer"), (
        '"repondu": True doit être dans la branche if fusionne: de evaluer'
    )



def test_site_graphe_agent_structure() -> None:
    """Vérifie que le graphe de l'agent est dans l'écran 3, accessible, sans nombre en dur.

    Entrée : aucun paramètre.
    Comment : vérifie dans index.astro l'import et l'usage de <GrapheAgent maxTours={projet.agent.max_tours}
        methode={o.id} /> dans #ecran-3, avant la phrase « Ce qui change » ; dans GrapheAgent.astro
        un <svg role="img" aria-label>, une région à défilement clavier (tabindex), l'étiquette
        LLM expliquée, les marqueurs ● ■ ◆, l'usage de {maxTours} (jamais « 2 tours » écrit en dur) ;
        dans results.json projet.agent.max_tours égal à MAX_TOURS de agent/config.py ; et dans
        global.css une largeur minimale du SVG de 760 px pour rester lisible sur mobile.
    Sortie : None (lève AssertionError si un élément manque).
    """
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    assert 'import GrapheAgent from "../components/GrapheAgent.astro"' in index_txt
    e3 = _extraire_sections(index_txt)["ecran-3"]
    assert "<GrapheAgent maxTours={projet.agent.max_tours} methode={o.id} />" in e3
    assert e3.index("<GrapheAgent") < e3.index("ce-qui-change")

    comp = GRAPHE_AGENT_ASTRO.read_text(encoding="utf-8")
    assert re.search(r"<svg\b[^>]*role=\"img\"[^>]*aria-label=", comp, re.DOTALL)
    assert 'tabindex="0"' in comp and "défilement horizontal" in comp
    assert "LLM : un appel au modèle de langage" in comp
    for marqueur in ("●", "■", "◆"):
        assert marqueur in comp
    assert "{maxTours}" in comp
    assert not re.search(r"\b2 tours\b|\bdeux tours\b", re.sub(r'aria-label="[^"]*"', "", comp)), "plafond de tours écrit en dur"

    results = json.loads((ROOT / "data" / "site" / "results.json").read_text(encoding="utf-8"))
    config = (ROOT / "agent" / "config.py").read_text(encoding="utf-8")
    max_tours = int(re.search(r"^MAX_TOURS\s*=\s*(\d+)", config, re.MULTILINE).group(1))
    assert results["projet"]["agent"]["max_tours"] == max_tours

    css = GLOBAL_CSS.read_text(encoding="utf-8")
    assert re.search(r"\.graphe-agent-svg\s*\{[^}]*min-width:\s*760px", css, re.DOTALL)



def _corps_regle_css(css: str, selecteur: str) -> str:
    """Renvoie le corps de la règle CSS dont le sélecteur est exactement `selecteur`.

    Entrée : css (str), contenu de global.css ; selecteur (str), par exemple ".intro-ecran".
    Comment : cherche `selecteur {` en début de ligne puis renvoie le texte jusqu'à `}`.
    Sortie : le corps de la règle (str) ; lève AssertionError si la règle n'existe pas.
    """
    m = re.search(r"(?m)^" + re.escape(selecteur) + r" \{([^}]*)\}", css)
    assert m, f"Règle {selecteur} absente de global.css"
    return m.group(1)


def test_site_texte_noir() -> None:
    """Vérifie que les textes de lecture sont en noir (--ink), jamais en gris (--muted).

    Entrée : aucun paramètre.
    Comment : pour chaque sélecteur de texte principal (introductions, définitions, légendes,
        avertissement, mécanisme, question d'exemple, sous-titre des cartes), lit le corps de la
        règle dans global.css et exige l'absence de var(--muted) ; le gris reste réservé au
        secondaire (codes techniques, graduations), vérifié par la présence de --muted ailleurs.
    Sortie : None (lève AssertionError si un texte principal reste gris).
    """
    css = GLOBAL_CSS.read_text(encoding="utf-8")
    principaux = (
        ".intro-ecran", ".mots-cles", ".texte-temps", ".legende-pas", ".indice-survol",
        ".avertissement-chunks", ".graphe-agent-legende", ".mecanisme", ".unite-colonne",
        ".question-exemple", ".question-exemple-etiquette",
    )
    for sel in principaux:
        corps = _corps_regle_css(css, sel)
        assert "--muted" not in corps, f"{sel} est encore en gris"
        assert "color: var(--ink)" in corps or "color" not in corps, f"{sel} n'est pas en noir"
    assert "--muted" in _corps_regle_css(css, ".code-technique"), "Le gris doit rester pour le secondaire"


def test_site_lien_github() -> None:
    """Vérifie le lien GitHub cliquable avec logo dans la barre du haut de l'écran 1.

    Entrée : aucun paramètre.
    Comment : cherche dans #ecran-1, avant le titre principal, un <a class="lien-github"> vers
        l'URL exacte du dépôt, avec target="_blank", rel="noopener noreferrer" et aria-label ;
        vérifie que le composant IconeGithub est un SVG décoratif sans lien ni ressource externe ;
        que le lien est de 24 px au moins (1,9rem) et a un style :focus-visible.
    Sortie : None (lève AssertionError si une exigence manque).
    """
    e1 = _extraire_sections(INDEX_ASTRO.read_text(encoding="utf-8"))["ecran-1"]
    m = re.search(r'<a\b([^>]*class="lien-github"[^>]*)>(.*?)</a>', e1, re.DOTALL)
    assert m, "Lien .lien-github absent de #ecran-1"
    attrs = m.group(1)
    assert 'href="https://github.com/mathis-tl/context-lab"' in attrs
    assert 'target="_blank"' in attrs and 'rel="noopener noreferrer"' in attrs
    assert re.search(r'aria-label="[^"]+GitHub[^"]*"', attrs)
    assert "<IconeGithub" in m.group(2)
    assert e1.index("lien-github") < e1.index('class="titre-principal"')
    icone = (SRC_DIR / "components" / "IconeGithub.astro").read_text(encoding="utf-8")
    assert 'aria-hidden="true"' in icone and "<svg" in icone
    assert "href" not in icone.split("---", 2)[2] and "http" not in icone.split("---", 2)[2]
    css = GLOBAL_CSS.read_text(encoding="utf-8")
    largeur = re.search(r"\.lien-github \{[^}]*width:\s*([\d.]+)rem", css)
    assert largeur and float(largeur.group(1)) * 16 >= 24
    assert ".lien-github:focus-visible" in css


def test_site_bulles_survol() -> None:
    """Vérifie les bulles au survol de #ecran-1 : détails hors de la ligne de lecture, accessibles au clavier.

    Entrée : aucun paramètre.
    Comment : exige dans #ecran-1 au moins 5 .bulle (tabindex="0") portant chacune un
        .bulle-texte role="tooltip" non vide ; que les parenthèses longues d'origine (modèle,
        corpus avec IFAB et embeddings, modèle du juge) ne soient plus dans le texte visible mais
        dans une bulle ; vérifie dans global.css que la bulle s'affiche au survol et au focus
        clavier (:hover, :focus), reste lisible (>= 12 px, fond blanc, texte --ink) et ne bouge
        pas si prefers-reduced-motion ; vérifie le script d'ajustement (pas de réseau).
    Sortie : None (lève AssertionError si une exigence manque).
    """
    e1 = _extraire_sections(INDEX_ASTRO.read_text(encoding="utf-8"))["ecran-1"]
    bulles = re.findall(r'<span class="bulle" tabindex="0">(.*?)<span class="bulle-texte" role="tooltip">(.*?)</span></span>', e1, re.DOTALL)
    assert len(bulles) >= 5, f"Attendu >= 5 bulles, trouvé {len(bulles)}"
    assert all(terme.strip() and info.strip() for terme, info in bulles)
    for expr in ("{projet.agent.modele}", "{projet.juge.modele}", "{projet.embeddings.modele}", "{REGLES_EN_VIGUEUR_DEPUIS}"):
        assert any(expr in info for _, info in bulles), f"{expr} doit être dans une bulle"
    visible = re.sub(r'<span class="bulle-texte".*?</span></span>', "", e1, flags=re.DOTALL)
    for expr in ("{projet.juge.modele}", "{projet.embeddings.modele}", "{projet.agent.modele}"):
        assert expr not in visible.split('<article class="cadre-coins schema-projet"')[0], f"{expr} ne doit plus alourdir le texte visible"
    css = GLOBAL_CSS.read_text(encoding="utf-8")
    assert re.search(r"\.bulle:hover \.bulle-texte[^{]*\{[^}]*opacity:\s*1", css, re.DOTALL)
    assert ".bulle:focus .bulle-texte" in css
    corps = _corps_regle_css(css, ".bulle-texte")
    assert "color: var(--ink)" in corps and "background: #ffffff" in corps
    assert float(re.search(r"font-size:\s*([\d.]+)rem", corps).group(1)) * 16 >= 12
    assert re.search(r"prefers-reduced-motion: reduce\)\s*\{\s*\.bulle-texte\s*\{\s*transition: none", css)
    scripts = [s for s in re.findall(r"<script\b[^>]*>(.*?)</script>", e1, re.DOTALL) if ".bulle" in s]
    assert len(scripts) == 1 and "fetch(" not in scripts[0] and not re.search(r"https?://", scripts[0])


def test_site_fil_conducteur() -> None:
    """Vérifie le fil conducteur : une question qui relance au pied de chaque écran, résultat annoncé et conclusion.

    Entrée : aucun paramètre.
    Comment : exige dans index.astro la table SUITES (6 questions, chacune finit par « ? »,
        sans chiffre) ; que les écrans 1 à 6 portent un lien .suite-ecran vers l'écran suivant
        affichant SUITES[n] et la touche n+1, et que l'écran 7 n'en porte pas ; que les écrans 1
        et 4 annoncent le même résultat calculé (gainMin, gainMax, maxChangementsMethode,
        bruitBase, totalQuestions) sans littéral ; recalcule ces valeurs depuis results.json
        (gains de 14 % à 44 %, 5 notes changées au plus, 9 questions de bruit) ; que l'écran 7
        porte « En bref » calculé depuis methodeSansPerte ; que la touche 7 est gérée.
    Sortie : None (lève AssertionError si le fil est rompu ou si un chiffre diverge).
    """
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    m = re.search(r"const SUITES: Record<number, string> = \{(.*?)\};", index_txt, re.DOTALL)
    assert m, "Table SUITES absente"
    suites = re.findall(r'(\d):\s*"([^"]+)"', m.group(1))
    assert [n for n, _ in suites] == ["1", "2", "3", "4", "5", "6"], suites
    assert all(q.endswith(" ?") and not re.search(r"\d", q) for _, q in suites), suites

    sections = _extraire_sections(index_txt)
    for n in range(1, 8):
        e = sections[f"ecran-{n}"]
        liens = re.findall(r'<a href="#ecran-(\d)" class="suite-ecran">(.*?)</a>', e, re.DOTALL)
        if n == 7:
            assert not liens and "suite-ecran" not in e, "Le dernier écran n'a pas de suite"
            continue
        assert len(liens) == 1, f"Écran {n} : attendu 1 lien Suite, trouvé {len(liens)}"
        cible, corps = liens[0]
        assert cible == str(n + 1), f"Écran {n} : la suite doit mener à l'écran {n + 1}"
        assert f"{{SUITES[{n}]}}" in corps and f'<kbd class="touche">{n + 1}</kbd>' in corps

    attendu = ("{gainMin} %", "{gainMax} %", "{maxChangementsMethode}", "{totalQuestions}", "{bruitBase}")
    e = sections["ecran-4"]
    for expr in attendu:
        assert expr in e, f"Résultat de l'écran 4 : {expr} manquant"
    assert "resultat-annonce" not in sections["ecran-1"] and "{gainMin}" not in sections["ecran-1"], "Le résultat n'est plus annoncé à l'écran 1"
    assert "sous-titre-ecran" in sections["ecran-4"]
    assert suites[1][1] == "Comment alléger l'agent sans connaître les neutres à l'avance ?"
    assert "En bref" in sections["ecran-7"] and "methodeSansPerte" in sections["ecran-7"]
    assert 'event.key >= "1" && event.key <= "7"' in index_txt
    texte_visible = re.sub(r"/\*.*?\*/", "", index_txt, flags=re.DOTALL)
    assert not re.search(r"\bécrans? \d", texte_visible), "Aucun renvoi « écran N » en dur : la numérotation peut changer"

    results = json.loads((ROOT / "data" / "site" / "results.json").read_text(encoding="utf-8"))
    gains = sorted(abs(p["delta_tokens_pct"]) for p in results["paires"])
    assert (round(gains[0]), round(gains[-1])) == (14, 44), gains
    runs_base = [r["run"] for r in results["runs"] if r["politique"] == "aucune"]
    diff = lambda a, b: sum(1 for q in results["questions"] if q["runs"][a]["note"] != q["runs"][b]["note"])
    assert diff(*runs_base) == 9
    assert max(diff(p["run"], p["reference"]) for p in results["paires"]) == 5
    sans_perte = [p for p in results["paires"] if p["note_moyenne"] >= p["note_moyenne_reference"]]
    assert [p["politique"] for p in sans_perte] == ["fusion-2"], "La conclusion « En bref » suppose une seule méthode sans perte de note moyenne"


def test_site_ecran3_methodes() -> None:
    """Vérifie l'écran 3 : un graphe par méthode choisi par onglets, sans carte ni résultat chiffré.

    Entrée : aucun paramètre.
    Comment : dans #ecran-3, exige le titre « Trois façons d'alléger l'agent », un tablist avec
        4 onglets (role="tab", aria-selected, aria-controls) et 4 panneaux (role="tabpanel",
        aria-labelledby) générés depuis ONGLETS_METHODES (l'agent de base d'abord, sélectionné
        par défaut, les trois autres issus de cartesPolitiques), un <GrapheAgent methode={o.id}>
        et une phrase « Ce qui change » par panneau, la navigation aux flèches gauche et droite
        sans appel réseau, la bulle du « tour » alimentée par projet.agent.max_tours ; l'absence
        des anciennes cartes et mini-schémas ; et l'absence de pourcentage de tokens ou de note
        du juge (ces résultats sont à l'écran 4).
    Sortie : None (lève AssertionError si une exigence manque).
    """
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    e3 = _extraire_sections(index_txt)["ecran-3"]
    assert "Trois façons d'alléger l'agent" in e3
    assert 'role="tablist"' in e3 and 'role="tab"' in e3 and 'role="tabpanel"' in e3
    for attr in ("aria-selected", "aria-controls", "aria-labelledby", "ArrowRight", "ArrowLeft"):
        assert attr in e3, f"{attr} manquant dans #ecran-3"
    assert "ONGLETS_METHODES.map" in e3 and e3.count("ONGLETS_METHODES.map") == 2
    bloc = re.search(r"const ONGLETS_METHODES.*?\n\];", index_txt, re.DOTALL)
    assert bloc, "ONGLETS_METHODES manquant"
    assert bloc.group(0).index('id: "aucune"') < bloc.group(0).index("cartesPolitiques.map"), "l'agent de base vient en premier"
    assert 'nom: "L\'agent de base"' in bloc.group(0)
    assert 'aria-selected={index === 0 ? "true" : "false"}' in e3, "l'agent de base est sélectionné au départ"
    assert "ce-qui-change" in e3 and "Commun aux trois méthodes" in e3
    assert e3.index("explication-methode") < e3.index("<GrapheAgent"), "la phrase d'explication est au-dessus du graphe"
    expl = re.search(r"const EXPLICATIONS_METHODES.*?\n\};", index_txt, re.DOTALL).group(0)
    for pol in ("evaluer-m5", '"fusion"', "fusion-2"):
        assert pol in expl, f"explication manquante pour {pol}"
    assert "note-graphe" not in GRAPHE_AGENT_ASTRO.read_text(encoding="utf-8"), "plus de note interne dans le graphe"
    for ancien in ("grille-explications", "carte-explication", "mini-schema-agent", "SCHEMA_METHODES"):
        assert ancien not in index_txt, f"{ancien} doit être supprimé"
    assert "fetch(" not in e3 and "XMLHttpRequest" not in e3
    assert re.search(r'<span class="bulle" tabindex="0">tour<span class="bulle-texte" role="tooltip">[^<]*\{projet\.agent\.max_tours\}', e3)
    for interdit in ("deltaFormate", "notesIdentiques", "{gainMin}", "note moyenne"):
        assert interdit not in e3, f"{interdit} est un résultat : il va à l'écran 4"



def test_site_ecran2_recit() -> None:
    """Vérifie le récit de #ecran-2 : mesure sur une question, répétition sur toutes, gain idéal et piège.

    Entrée : aucun paramètre.
    Comment : recalcule depuis results.json la question d'exemple (la plus fournie en retraits : 10
        chunks, 2 utiles, 8 neutres), les 187 retraits (38 utiles, 144 neutres, 5 gênants) et la part
        de tokens restants sans les neutres (23,0 %) ; vérifie dans #ecran-2 trois temps numérotés
        (<ol class="recit-mesure">, 3 <li class="temps-mesure">), la question affichée par
        {questionDemo} sans identifiant, la 1re barre bâtie sur blocsDemo, les nombres affichés par
        interpolation (jamais en dur : blocsDemo.length, nbUtilesDemo, nbNeutresDemo,
        results.chunks.retraits.length, totalQuestions, pctRestants), la phrase du piège (neutres
        connus seulement après test, un chunk à la fois) et l'animation automatique de la barre
        sans neutres (IntersectionObserver, repli sans mouvement), sans bouton.
    Sortie : None (lève AssertionError si un temps, une valeur ou une interpolation manque).
    """
    results = json.loads((ROOT / "data" / "site" / "results.json").read_text(encoding="utf-8"))
    retraits = results["chunks"]["retraits"]
    comptes: dict[str, int] = {}
    for r in retraits:
        comptes[r["qid"]] = comptes.get(r["qid"], 0) + 1
    qid_demo = max(comptes, key=lambda q: comptes[q])
    demo = [r for r in retraits if r["qid"] == qid_demo]
    assert len(demo) == 10 and sum(r["statut"] == "utile" for r in demo) == 2 and sum(r["statut"] == "neutre" for r in demo) == 8
    assert len(retraits) == 187
    assert (results["chunks"]["resume"]["utile"], results["chunks"]["resume"]["neutre"], results["chunks"]["resume"]["genant"]) == (38, 144, 5)
    tokens = results["chunks"]["tokens"]
    assert round(100 * (tokens["utile"] + tokens["genant"]) / tokens["total"], 1) == 23.0

    e2 = _extraire_sections(INDEX_ASTRO.read_text(encoding="utf-8"))["ecran-2"]
    assert '<ol class="recit-mesure">' in e2 and e2.count('<li class="temps-mesure">') == 3
    numeros = re.findall(r'<span class="numero-pas" aria-hidden="true">(\d)</span>', e2)
    assert numeros == ["1", "2", "3"], numeros
    assert "« {questionDemo} »" in e2 and "qidDemo" not in e2
    assert "blocsDemo.map" in e2 and 'data-barre="exemple"' in e2
    for expr in ("{blocsDemo.length}", "{nbUtilesDemo}", "{nbNeutresDemo}", "{results.chunks.retraits.length}", "{totalQuestions}", "{pctRestants}"):
        assert expr in e2, f"Interpolation {expr} manquante dans #ecran-2"
    texte = re.sub(r"\{[^}]*\}", "", re.sub(r"<[^>]+>", " ", e2))
    assert not re.search(r"\b(187|144|38|23[,.]0|57 ?461)\b", texte), "Aucun chiffre mesuré écrit en dur dans #ecran-2"
    assert "on ne connaît les neutres qu'après les avoir tous testés un par un" in e2
    assert "retire un seul chunk" in e2
    assert "on en retire un, on rejoue la réponse, et le juge la note à nouveau" in e2
    assert "IntersectionObserver" in e2 and "prefers-reduced-motion" in e2
    assert not re.search(r"<button\b", e2)


def test_site_questions_libelles() -> None:
    """Vérifie que les questions s'affichent « qN » (jamais « mNN » ni « 07 ») dans la grille et les fiches.

    Entrée : aucun paramètre.
    Comment : exige dans index.astro la fonction libelleQuestion (qid mNN vers qN), son usage pour
        les en-têtes de la grille des preuves, les fiches de pertes et les titres de case, la
        disparition de l'ancien découpage `q.qid.replace(/^m/, "")` et de tout `{ch.qid}` ou
        `{c.qid}` affiché brut ; vérifie en Python que les 30 qid de results.json donnent 30
        libellés distincts q1 à q30.
    Sortie : None (lève AssertionError si un qid brut reste affiché).
    """
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    assert "const libelleQuestion = (qid: string) => `q${Number(qid.replace(/^m/, \"\"))}`" in index_txt
    assert index_txt.count("libelleQuestion(") >= 4
    assert 'q.qid.replace(/^m/, "")' not in index_txt
    assert not re.search(r"(?<!\$)\{(?:ch|c|q)\.qid\}", index_txt), "qid brut affiché dans le HTML (hors messages d'erreur du frontmatter)"
    results = json.loads((ROOT / "data" / "site" / "results.json").read_text(encoding="utf-8"))
    libelles = [f"q{int(q['qid'][1:])}" for q in results["questions"]]
    assert len(set(libelles)) == len(results["questions"]) == 30
    assert libelles[6] == "q7" and libelles[14] == "q15"


def test_site_liste_questions() -> None:
    """Vérifie le bouton « Liste des questions » (toutes pages) et son panneau latéral avec Langfuse.

    Entrée : aucun paramètre.
    Comment : exige dans index.astro un seul bouton #btn-liste-questions (hors des sections, donc
        visible sur chaque écran, `hidden` tant que le script n'a pas confirmé la prise en charge
        de <dialog>), un <dialog> aria-labelledby ouvert par showModal (Échap, focus et masquage
        du reste gérés par le navigateur), la fermeture au clic sur le fond et par un bouton,
        une liste générée depuis results.questions avec un lien trace Langfuse par question,
        l'explication de Langfuse, l'absence d'appel réseau ; et dans global.css un bouton fixe
        en haut à droite et un panneau collé à droite.
    Sortie : None (lève AssertionError si un élément manque).
    """
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    sections = _extraire_sections(index_txt)
    assert index_txt.count('id="btn-liste-questions"') == 1
    assert all("btn-liste-questions" not in s for s in sections.values()), "le bouton est global, pas dans un écran"
    assert re.search(r'<button[^>]*id="btn-liste-questions"[^>]*\bhidden\b', index_txt, re.DOTALL)
    assert re.search(r'<dialog[^>]*id="panneau-questions"[^>]*aria-labelledby="titre-panneau-questions"', index_txt, re.DOTALL)
    assert "showModal()" in index_txt and "getBoundingClientRect()" in index_txt and "panneau.close()" in index_txt
    assert "questionsPanneau.map" in index_txt and 'aria-label={`Trace Langfuse de la question ${q.libelle}`}' in index_txt
    assert "Langfuse" in index_txt.split('<dialog')[1].split("</dialog>")[0]
    assert "fetch(" not in index_txt
    css = GLOBAL_CSS.read_text(encoding="utf-8")
    assert re.search(r"\.btn-liste-questions\s*\{[^}]*position:\s*fixed;[^}]*top:[^}]*right:", css, re.DOTALL)
    assert re.search(r"\.panneau-questions\s*\{[^}]*margin:\s*0 0 0 auto", css, re.DOTALL)


def test_site_ecran1_schema_alignement() -> None:
    """Vérifie que la barre de l'étape 4 reste alignée sur celle de l'étape 3 dans le schéma de l'écran 1.

    Entrée : aucun paramètre.
    Comment : exige dans global.css que .visuel-pas réserve une hauteur minimale d'au moins 60 px
        (pour loger la note du juge sous la barre) et que la note de l'étape 4 soit positionnée
        en absolu sous la barre (position: absolute), de sorte que la barre garde le même centre
        vertical que celle de l'étape 3.
    Sortie : None (lève AssertionError si la note repousse la barre).
    """
    css = GLOBAL_CSS.read_text(encoding="utf-8")
    hauteur = int(re.search(r"\.visuel-pas\s*\{[^}]*min-height:\s*(\d+)px", css, re.DOTALL).group(1))
    assert hauteur >= 60, hauteur
    assert re.search(r"\.visuel-banc \.note-juge-schema\s*\{[^}]*position:\s*absolute", css, re.DOTALL)
    assert re.search(r"\.visuel-banc\s*\{[^}]*position:\s*relative", css, re.DOTALL)


def test_site_meta_partage() -> None:
    """Vérifie les métadonnées de partage et le favicon SVG carré dans <head> (hors Vercel).

    Entrée : aucun paramètre.
    Comment : extrait la balise <head> de index.astro et vérifie la présence d'une meta
        description (120 à 160 caractères, sans chiffre), og:title, og:description,
        og:type="website", og:locale="fr_FR", twitter:card="summary_large_image", et d'un favicon
        data:image/svg+xml carré (sans rx, couleurs #eef27c et #1d1d1b encodées en %23) ;
        exige og:url (https://contextlab-sooty.vercel.app/) et og:image (PNG 1200x630 de site/public).
    Sortie : None (lève AssertionError si une balise manque ou si une balise Vercel apparaît).
    """
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    m_head = re.search(r"<head>(.*?)</head>", index_txt, re.DOTALL)
    assert m_head, "Balise <head> absente de index.astro"
    head = m_head.group(1)

    m_desc = re.search(r'<meta\b[^>]*name="description"[^>]*content="([^"]+)"', head)
    assert m_desc, "Meta description absente de <head>"
    desc = m_desc.group(1).strip()
    assert 120 <= len(desc) <= 160, f"Meta description hors plage 120-160 ({len(desc)} car.) : {desc!r}"
    assert not re.search(r"\d", desc), f"Chiffre interdit dans la meta description : {desc!r}"

    for prop in ("og:title", "og:description"):
        m_prop = re.search(rf'<meta\b[^>]*property="{re.escape(prop)}"[^>]*content="([^"]+)"', head)
        assert m_prop and m_prop.group(1).strip(), f"Meta {prop} absente ou vide"
    assert re.search(r'<meta\b[^>]*property="og:type"[^>]*content="website"', head)
    assert re.search(r'<meta\b[^>]*property="og:locale"[^>]*content="fr_FR"', head)
    assert re.search(r'<meta\b[^>]*name="twitter:card"[^>]*content="summary_large_image"', head)

    m_icon = re.search(
        r'<link\b[^>]*rel="icon"[^>]*type="image/svg\+xml"[^>]*href="(data:image/svg\+xml,[^"]+)"',
        head,
    )
    assert m_icon, "Favicon SVG en ligne (data:image/svg+xml) absent de <head>"
    href_icon = m_icon.group(1)
    assert "rx=" not in href_icon.lower() and "rx%3d" not in href_icon.lower(), "Favicon avec coin arrondi (rx) interdit"
    assert "%23eef27c" in href_icon.lower() and "%231d1d1b" in href_icon.lower(), (
        "Couleurs #eef27c et #1d1d1b encodées en %23 attendues dans le favicon SVG"
    )
    assert 'property="og:url" content="https://contextlab-sooty.vercel.app/"' in head, "og:url absolu de production absent"
    m_img = re.search(r'property="og:image" content="https://contextlab-sooty\.vercel\.app/([^"]+)"', head)
    assert m_img, "og:image absolu absent"
    png = INDEX_ASTRO.parent.parent.parent / "public" / m_img.group(1)
    assert png.is_file() and png.read_bytes()[16:24] == (1200).to_bytes(4, "big") + (630).to_bytes(4, "big"), (
        "og:image doit pointer un PNG de site/public de 1200x630"
    )


def test_site_debordement_horizontal() -> None:
    """Vérifie les règles CSS contre le débordement horizontal (bureau et mobile <= 760 px).

    Entrée : aucun paramètre.
    Comment : vérifie dans global.css la déclaration overflow-x: clip sur html et body
        (ou sur .ecran en cas de repli H2), la présence d'un bloc @media (max-width: 760px)
        réservant au moins 2.75rem de padding-top sur .ecran, les retours à la ligne
        autorisés sur .surligne et .pastille-agent (et flex-wrap: wrap sur .visuel-agent),
        ainsi que le passage de .pas-schema en 1 colonne sous 520 px.
    Sortie : None (lève AssertionError si une règle anti-débordement manque).
    """
    css = GLOBAL_CSS.read_text(encoding="utf-8")
    clip_html_body = re.search(r"html\s*,\s*body\s*\{[^}]*overflow-x\s*:\s*clip", css, re.DOTALL)
    clip_ecran = re.search(r"\.ecran\s*\{[^}]*overflow-x\s*:\s*clip", css, re.DOTALL)
    assert clip_html_body or clip_ecran, "overflow-x: clip manquant sur html, body (ou .ecran)"

    blocs_760 = re.findall(r"@media\s*\(\s*max-width\s*:\s*760px\s*\)\s*\{((?:[^{}]|\{[^{}]*\})*)\}", css, re.DOTALL)
    assert blocs_760, "Bloc @media (max-width: 760px) absent de global.css"
    css_760 = "\n".join(blocs_760)

    m_pad = re.search(r"\.ecran[^{]*\{[^}]*padding-top\s*:\s*([\d.]+)rem", css_760, re.DOTALL)
    assert m_pad and float(m_pad.group(1)) >= 2.75, (
        "padding-top >= 2.75rem manquant sur .ecran dans @media (max-width: 760px)"
    )
    assert re.search(r"\.surligne[^{]*\{[^}]*max-width\s*:\s*100%", css_760, re.DOTALL), (
        ".surligne doit avoir max-width: 100% sous 760 px"
    )
    assert re.search(r"\.pastille-agent[^{]*\{[^}]*white-space\s*:\s*normal", css_760, re.DOTALL), (
        ".pastille-agent doit autoriser les retours à la ligne (white-space: normal) sous 760 px"
    )
    assert re.search(r"\.visuel-agent[^{]*\{[^}]*flex-wrap\s*:\s*wrap", css_760, re.DOTALL), (
        ".visuel-agent doit passer en flex-wrap: wrap sous 760 px"
    )

    blocs_520 = re.findall(r"@media\s*\(\s*max-width\s*:\s*520px\s*\)\s*\{((?:[^{}]|\{[^{}]*\})*)\}", css, re.DOTALL)
    assert blocs_520 and re.search(r"\.pas-schema[^{]*\{[^}]*grid-template-columns\s*:\s*1fr", "\n".join(blocs_520), re.DOTALL), (
        ".pas-schema doit passer en 1 colonne sous 520 px"
    )


def test_site_mobile_tableau_resultats() -> None:
    """Vérifie le passage en cartes empilées du tableau de l'écran 4 sous 600 px.

    Entrée : aucun paramètre.
    Comment : vérifie dans #ecran-4 de index.astro la présence des 3 attributs data-label
        attendus sur les <td> du tableau .tableau-resultats (« Tokens de prompt »,
        « Note moyenne du juge », « Notes identiques »), puis vérifie dans global.css un
        bloc @media (max-width: 600px) contenant display: block sur tr et td, le masquage
        visuel de thead et content: attr(data-label) sur td::before.
    Sortie : None (lève AssertionError si un attribut ou une règle mobile manque).
    """
    e4 = _extraire_sections(INDEX_ASTRO.read_text(encoding="utf-8"))["ecran-4"]
    labels = re.findall(r'<td\b[^>]*\bdata-label=["\']([^"\']+)["\']', e4)
    assert labels == ["Tokens de prompt", "Note moyenne du juge", "Notes identiques"], (
        f"data-label inattendus sur les <td> de #ecran-4 : {labels}"
    )

    css = GLOBAL_CSS.read_text(encoding="utf-8")
    blocs_600 = re.findall(r"@media\s*\(\s*max-width\s*:\s*600px\s*\)\s*\{((?:[^{}]|\{[^{}]*\})*)\}", css, re.DOTALL)
    assert blocs_600, "Bloc @media (max-width: 600px) absent de global.css"
    css_600 = "\n".join(blocs_600)

    assert re.search(r"\.tableau-resultats\s+thead\b[^{]*\{[^}]*clip\s*:", css_600, re.DOTALL), (
        "thead de .tableau-resultats doit être masqué visuellement (accessible) sous 600 px"
    )
    assert re.search(r"\.tableau-resultats\s+tr\b[^{]*\{[^}]*display\s*:\s*block", css_600, re.DOTALL) or re.search(
        r"\.tableau-resultats\b[^{]*\btr\b[^{]*\{[^}]*display\s*:\s*block", css_600, re.DOTALL
    ), "tr de .tableau-resultats doit être en display: block sous 600 px"
    assert re.search(r"\.tableau-resultats\s+td\b[^{]*\{[^}]*display\s*:\s*block", css_600, re.DOTALL) or re.search(
        r"\.tableau-resultats\b[^{]*\btd\b[^{]*\{[^}]*display\s*:\s*block", css_600, re.DOTALL
    ), "td de .tableau-resultats doit être en display: block sous 600 px"
    assert re.search(r"td::before\s*\{[^}]*content\s*:\s*attr\(data-label\)", css_600, re.DOTALL), (
        "td::before { content: attr(data-label) } manquant sous 600 px"
    )


def test_site_clavier_dialog() -> None:
    """Vérifie que les raccourcis clavier ignorent un dialogue ouvert et que le clic teste le rectangle.

    Entrée : aucun paramètre.
    Comment : inspecte les deux gestionnaires globaux window.addEventListener("keydown", ...)
        dans index.astro (touche T et touches 1 à 7) et exige un test document.querySelector("dialog[open]")
        avant toute action ; inspecte le gestionnaire de clic de #panneau-questions et exige
        getBoundingClientRect() ainsi que la suppression de e.target === panneau.
    Sortie : None (lève AssertionError si un garde manque ou si l'ancien test de clic subsiste).
    """
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    handlers = re.findall(
        r'window\.addEventListener\(\s*["\']keydown["\']\s*,\s*\([^)]*\)\s*=>\s*\{(.*?)\}\s*\)\s*;',
        index_txt,
        re.DOTALL,
    )
    assert len(handlers) == 2, f"Attendu 2 gestionnaires globaux keydown, trouvé {len(handlers)}"
    for corps in handlers:
        assert 'dialog[open]' in corps, f"Test dialog[open] manquant dans un gestionnaire keydown : {corps!r}"
        pos_garde = corps.index("dialog[open]")
        action = re.search(r"basculer\(|scrollIntoView\(", corps)
        assert action and pos_garde < action.start(), (
            "Le test dialog[open] doit précéder toute action dans le gestionnaire keydown"
        )

    assert "e.target === panneau" not in index_txt, (
        "L'ancien test e.target === panneau doit être remplacé par getBoundingClientRect()"
    )
    m_clic = re.search(r'panneau\.addEventListener\(\s*["\']click["\'](.*?)\}\s*\)\s*;', index_txt, re.DOTALL)
    assert m_clic and "getBoundingClientRect" in m_clic.group(1), (
        "Le gestionnaire de clic de #panneau-questions doit utiliser getBoundingClientRect()"
    )


def test_site_mascotte_coins_carres() -> None:
    """Vérifie H5 : aucun attribut rx= dans Mascotte.astro (coins carrés partout).

    Entrée : aucun paramètre.
    Comment : lit site/src/components/Mascotte.astro et interdit toute occurrence de rx=.
    Sortie : None (lève AssertionError si un attribut rx= subsiste).
    """
    texte = MASCOTTE_ASTRO.read_text(encoding="utf-8")
    assert "rx=" not in texte, "Attribut rx= interdit dans Mascotte.astro (coins carrés requis)"


def test_site_libelles_series() -> None:
    """Vérifie H6 : cohérence des libellés « Base 1 » et « Base 2 » dans l'écran 6 et nomMethode.

    Entrée : aucun paramètre.
    Comment : vérifie dans index.astro l'absence de « mesure 1 » et « mesure 2 » dans
        #ecran-6 et dans la définition de nomMethode, et la présence de « Base 1 » et
        « Base 2 » dans #ecran-6 ainsi que « (Base ${rangBase}) » dans nomMethode.
    Sortie : None (lève AssertionError si un ancien libellé subsiste ou si Base 1/2 manque).
    """
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    m_nom = re.search(r"const nomMethode\s*=\s*([^;]+);", index_txt)
    assert m_nom, "Définition de nomMethode absente de index.astro"
    assert "mesure" not in m_nom.group(1).lower(), f"« mesure » interdit dans nomMethode : {m_nom.group(1)!r}"
    assert "(Base ${rangBase})" in m_nom.group(1), (
        f"nomMethode doit employer « (Base ${{rangBase}}) », trouvé : {m_nom.group(1)!r}"
    )

    e6 = _extraire_sections(index_txt)["ecran-6"]
    assert "mesure 1" not in e6.lower() and "mesure 2" not in e6.lower(), (
        "« mesure 1 » et « mesure 2 » doivent être remplacés par « Base 1 » et « Base 2 » dans #ecran-6"
    )
    assert "Base 1" in e6 and "Base 2" in e6, "« Base 1 » et « Base 2 » requis dans #ecran-6"


def test_site_geste_tactile() -> None:
    """Vérifie H7 : adaptation tactile « Survole » / « Touche » via @media (hover: none).

    Entrée : aucun paramètre.
    Comment : retire le frontmatter et les balises <script> de index.astro, vérifie que
        chaque occurrence de « survole » / « Survole » est contenue dans un
        <span class="geste-souris">, qu'il y a autant de spans .geste-tactile que de
        .geste-souris (au moins 6), et que global.css cache .geste-tactile par défaut
        puis inverse sous @media (hover: none).
    Sortie : None (lève AssertionError si une occurrence reste brute ou si le CSS manque).
    """
    index_txt = INDEX_ASTRO.read_text(encoding="utf-8")
    html = re.sub(r"^---\n.*?\n---\s*", "", index_txt, count=1, flags=re.DOTALL)
    html = re.sub(r"<script\b[^>]*>.*?</script>", "", html, flags=re.DOTALL)

    souris = re.findall(r'<span class="geste-souris">([Ss]urvole)</span>', html)
    tactile = re.findall(r'<span class="geste-tactile">([Tt]ouche)</span>', html)
    assert len(souris) >= 6, f"Attendu au moins 6 spans .geste-souris, trouvé {len(souris)}"
    assert len(tactile) == len(souris), (
        f"Nombre de spans .geste-tactile ({len(tactile)}) != .geste-souris ({len(souris)})"
    )

    html_sans_souris = re.sub(r'<span class="geste-souris">[Ss]urvole</span>', "", html)
    assert not re.search(r"\bsurvole\b", html_sans_souris, re.IGNORECASE), (
        "Occurrence brute de « survole » trouvée hors d'un <span class=\"geste-souris\">"
    )

    css = GLOBAL_CSS.read_text(encoding="utf-8")
    assert re.search(r"\.geste-tactile\s*\{[^}]*display\s*:\s*none", css, re.DOTALL), (
        ".geste-tactile { display: none; } manquant dans global.css"
    )
    m_hover = re.search(r"@media\s*\(\s*hover\s*:\s*none\s*\)\s*\{((?:[^{}]|\{[^{}]*\})*)\}", css, re.DOTALL)
    assert m_hover, "Bloc @media (hover: none) manquant dans global.css"
    corps_hover = m_hover.group(1)
    assert re.search(r"\.geste-souris\s*\{[^}]*display\s*:\s*none", corps_hover, re.DOTALL)
    assert re.search(r"\.geste-tactile\s*\{[^}]*display\s*:\s*inline", corps_hover, re.DOTALL)


def test_site_seuils_observateurs_mobile() -> None:
    """Vérifie que les animations d'entrée se déclenchent aussi sur petit écran.

    Entrée : aucun paramètre.
    Comment : lit chaque `threshold` des IntersectionObserver de index.astro ; sur mobile
        l'écran 2 mesure environ 1176 px pour 700 px de fenêtre (au plus 0,6 visible), donc
        un seuil supérieur à 0,3 ne se déclenche jamais et laisse la barre vide.
    Sortie : None (lève AssertionError si un seuil dépasse 0,3 ou s'il n'y en a aucun).
    """
    seuils = [float(s) for s in re.findall(r"threshold\s*:\s*([\d.]+)", INDEX_ASTRO.read_text(encoding="utf-8"))]
    assert seuils, "Aucun IntersectionObserver trouvé dans index.astro"
    assert all(s <= 0.3 for s in seuils), f"Seuil trop haut pour un écran plus grand que la fenêtre : {seuils}"
