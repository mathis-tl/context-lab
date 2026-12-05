"""Charge le jeu de questions de retrieval et vérifie ses règles de forme et de répartition.

Ce module ne fait appeler aucun LLM : il contrôle que chaque ancre se trouve dans le corpus,
qu'elle est assez courte et sur une seule ligne, et que la répartition des questions suit la spec.
"""

import argparse
import json
import re
from pathlib import Path

from rag.chunking import make_chunks
from rag.corpus import load_pages
from rag.textnorm import normalize_for_match

# Bornes des Lois retenues, numéros imprimés inclus (specs/M1a-corpus.md, « Répartition »).
PLAGES_LOIS = {
    11: (117, 122),
    12: (123, 138),
    13: (139, 142),
    14: (143, 150),
    15: (151, 154),
    16: (155, 158),
    17: (159, 161),
}
PLAGE_MODIFICATIONS = (179, 201)
NOMBRE_QUESTIONS = 40
NOMBRE_SINGLE = 25
NOMBRE_MULTI = 15
MIN_PAR_LOI = 3
MIN_MODIFICATIONS = 8
NOMBRE_QUESTIONS_M3 = 30
MIN_PAR_ZONE_M3 = 4
MIN_CHAINED_M3 = 11
ZONES_CORPUS = tuple(str(loi) for loi in PLAGES_LOIS) + ("modifications",)
ANCRE_MIN = 25
ANCRE_MAX = 60
MOTS_RECOPIES_MAX = 5
REPONSE_MAX = 400
CONTEXTE_APRES = 3


def load_questions(chemin: str | Path) -> list[dict]:
    """Lit le fichier JSON des questions et renvoie la liste telle qu'elle est écrite.

    Entrée : chemin (str ou Path) d'un fichier UTF-8 contenant une liste JSON de questions.
    Comment : on ouvre le fichier et on le décode avec json.load, sans transformer son contenu.
    Exemple : un fichier contenant [{"id": "q01", ...}] donne une liste d'un dictionnaire.
    Sortie : list[dict] ; liste vide si le fichier contient [].
    Piège : un fichier absent lève FileNotFoundError avec un message en français qui donne le chemin.
    """
    try:
        with Path(chemin).open(encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Fichier de questions introuvable : {chemin}") from exc


def _mots(texte: str) -> list[str]:
    """Découpe un texte en mots comparables : normalisation, puis suites de caractères alphanumériques.

    Entrée : texte (str), question ou ancre, éventuellement vide.
    Comment : on applique normalize_for_match (casse, apostrophes, espaces), puis on garde chaque
    suite de lettres et de chiffres ; le tiret, la virgule et le point séparent les mots.
    Exemple : « L’arbitre, à 11 m. » -> ["l", "arbitre", "à", "11", "m"].
    Sortie : list[str], vide si le texte n'a aucun caractère alphanumérique.
    Piège : le souligné n'est pas alphanumérique ici ; il sépare les mots.
    """
    return re.findall(r"[^\W_]+", normalize_for_match(texte))


def max_shared_run(question: str, ancre: str) -> int:
    """Donne la plus longue suite de mots consécutifs que la question et l'ancre ont en commun.

    Entrée : question (str) et ancre (str), en français ; chacune peut être vide.
    Comment : on découpe les deux textes avec _mots, puis on essaie chaque couple de positions
    (i dans la question, j dans l'ancre) et on compte combien de mots suivants sont égaux.
    Exemple : question « quelle est la durée du coup franc indirect » et ancre « le coup franc
    indirect est accordé » : la suite « coup franc indirect » vaut 3.
    Sortie : int positif ou nul ; 0 si aucun mot n'est commun.
    Piège : des mots communs mais dans un ordre différent ne comptent que pour 1 chacun.
    """
    a = _mots(question)
    b = _mots(ancre)
    meilleur = 0
    for i in range(len(a)):
        for j in range(len(b)):
            k = 0
            while i + k < len(a) and j + k < len(b) and a[i + k] == b[j + k]:
                k += 1
            meilleur = max(meilleur, k)
    return meilleur


def _lignes_normalisees(pages: list[dict]) -> dict[int, list[str]]:
    """Associe à chaque page la forme normalisée de chacune de ses lignes.

    Entrée : pages (list[dict]) au format de pages.jsonl : {"page": int, "lines": [{"text": str}]}.
    Comment : pour chaque page, on applique normalize_for_match au texte de chaque ligne.
    Exemple : une page dont la ligne est « L’arbitre » donne la liste ["l'arbitre"].
    Sortie : dict {numéro de page: liste de chaînes normalisées}.
    Piège : une même page présente deux fois écrase la première entrée.
    """
    return {page["page"]: [normalize_for_match(ligne["text"]) for ligne in page["lines"]] for page in pages}


def _problemes_ancre(
    qid: str, question: str, need: dict, lignes: dict[int, list[str]]
) -> list[str]:
    """Liste les règles d'ancre violées par une ancre d'une question.

    Entrée : qid (str) identifiant de la question ; question (str) texte de la question ;
    need (dict) {"page": int, "anchor": str} ; lignes (dict) sortie de _lignes_normalisees.
    Comment : on vérifie dans l'ordre la longueur (25 à 60 caractères), le nombre de lignes du
    corpus qui contiennent l'ancre (une seule attendue), puis sa présence sur la page déclarée.
    Si l'ancre n'est dans aucune ligne mais se retrouve en joignant les lignes d'une page, elle
    est à cheval sur deux lignes. Enfin, on vérifie que la question ne recopie pas trop de mots.
    Exemple : une ancre de 24 caractères donne « ancre de 24 caractères ».
    Sortie : list[str] de messages en français, vide si l'ancre respecte toutes les règles.
    Piège : une ancre vide est présente dans chaque ligne : elle donne « présente plus d'une fois » (et le
    problème de longueur), jamais « introuvable » ; la recopie est mesurée sur la forme normalisée.
    """
    problemes = []
    ancre = need["anchor"].strip()
    page = need["page"]
    if not ANCRE_MIN <= len(ancre) <= ANCRE_MAX:
        problemes.append(f"{qid} : ancre de {len(ancre)} caractères ({ANCRE_MIN} à {ANCRE_MAX} attendus)")
    forme = normalize_for_match(ancre)
    occurrences = [num for num, texte in lignes.items() for ligne in texte if forme in ligne]
    if not occurrences:
        a_cheval = any(forme in " ".join(texte) for texte in lignes.values())
        if a_cheval:
            problemes.append(f"{qid} : ancre à cheval sur deux lignes")
        else:
            problemes.append(f"{qid} : ancre introuvable dans le corpus")
    elif len(occurrences) > 1:
        problemes.append(f"{qid} : ancre présente plus d'une fois dans le corpus")
    elif not any(forme in ligne for ligne in lignes.get(page, [])):
        problemes.append(f"{qid} : ancre introuvable sur la page {page}")
    recopie = max_shared_run(question, ancre)
    if recopie > MOTS_RECOPIES_MAX:
        problemes.append(f"{qid} : la question recopie {recopie} mots consécutifs de son ancre")
    return problemes


def _problemes_reponse(qid: str, reponse: object) -> list[str]:
    """Vérifie que la réponse attendue d'une question est une chaîne non vide et assez courte.

    Entrée : qid (str) identifiant de la question ; reponse (object) valeur du champ « answer »,
    ou None si le champ manque.
    Comment : une valeur qui n'est pas une chaîne (absente, nombre, null) donne « réponse absente » ;
    sinon on enlève les espaces des bords : vide donne « réponse vide », plus de REPONSE_MAX
    caractères donne « réponse de plus de 400 caractères ».
    Exemple : "   " donne ["q01 : réponse vide"] ; une chaîne de 401 caractères donne le message de longueur.
    Sortie : list[str], au plus un message ; liste vide si la réponse est acceptable.
    Piège : la longueur est mesurée après strip ; les espaces de bord ne comptent pas.
    """
    if not isinstance(reponse, str):
        return [f"{qid} : réponse absente"]
    texte = reponse.strip()
    if not texte:
        return [f"{qid} : réponse vide"]
    if len(texte) > REPONSE_MAX:
        return [f"{qid} : réponse de plus de {REPONSE_MAX} caractères"]
    return []


def check_questions(questions: list[dict], pages: list[dict]) -> list[str]:
    """Vérifie chaque question contre les règles d'ancre, de réponse et de forme, et renvoie les problèmes.

    Entrée : questions (list[dict]) au format de questions.json : {"id", "question", "type",
    "needs": [{"page", "anchor"}], "answer"} ; pages (list[dict]) au format de pages.jsonl.
    Comment : 1) on signale les identifiants en double ; 2) par question, on vérifie le type
    (single : 1 ancre ; multi : 2 ou 3 ancres sur des pages différentes) ; 3) on contrôle la
    réponse attendue avec _problemes_reponse ; 4) on contrôle chaque ancre avec _problemes_ancre.
    Exemple : deux questions « q01 » donnent un problème « identifiant dupliqué ».
    Sortie : list[str] de messages en français ; liste vide si le jeu respecte les règles.
    Piège : les règles de répartition (nombre de questions par Loi) relèvent de check_distribution.
    """
    problemes = []
    ids = [q["id"] for q in questions]
    for identifiant in sorted({i for i in ids if ids.count(i) > 1}):
        problemes.append(f"identifiant dupliqué : {identifiant}")
    lignes = _lignes_normalisees(pages)
    for q in questions:
        qid = q["id"]
        needs = q["needs"]
        if q["type"] == "single":
            if len(needs) != 1:
                problemes.append(f"{qid} : single doit avoir une seule ancre (il y en a {len(needs)})")
        elif q["type"] == "multi":
            if not 2 <= len(needs) <= 3:
                problemes.append(f"{qid} : multi doit avoir 2 ou 3 ancres (il y en a {len(needs)})")
            pages_ancres = [n["page"] for n in needs]
            if len(set(pages_ancres)) < len(pages_ancres):
                problemes.append(f"{qid} : multi avec deux ancres sur la même page")
        else:
            problemes.append(f"{qid} : type inconnu « {q['type']} »")
        problemes += _problemes_reponse(qid, q.get("answer"))
        for need in needs:
            problemes += _problemes_ancre(qid, q["question"], need, lignes)
    return problemes


def check_distribution(questions: list[dict]) -> list[str]:
    """Vérifie la répartition du jeu : nombre total, single et multi, questions par Loi, modifications.

    Entrée : questions (list[dict]) au format de questions.json.
    Comment : on compte les questions, puis les types single et multi ; pour chaque Loi de
    PLAGES_LOIS, on compte les questions qui ont au moins une ancre dans sa plage (une question
    compte une seule fois par Loi) ; enfin on compte les questions avec une ancre dans 179 à 201.
    Exemple : 39 questions au lieu de 40 donne « 39 questions au lieu de 40 ».
    Sortie : list[str] de messages en français ; liste vide si la répartition est conforme.
    Piège : une question multi dont les deux ancres sont dans la même Loi ne compte qu'une fois
    pour cette Loi.
    """
    problemes = []
    if len(questions) != NOMBRE_QUESTIONS:
        problemes.append(f"{len(questions)} questions au lieu de {NOMBRE_QUESTIONS}")
    nb_single = sum(1 for q in questions if q["type"] == "single")
    nb_multi = sum(1 for q in questions if q["type"] == "multi")
    if nb_single != NOMBRE_SINGLE:
        problemes.append(f"{nb_single} questions single au lieu de {NOMBRE_SINGLE}")
    if nb_multi != NOMBRE_MULTI:
        problemes.append(f"{nb_multi} questions multi au lieu de {NOMBRE_MULTI}")
    for loi, (debut, fin) in PLAGES_LOIS.items():
        nb = sum(1 for q in questions if any(debut <= n["page"] <= fin for n in q["needs"]))
        if nb < MIN_PAR_LOI:
            problemes.append(f"Loi {loi} : {nb} question(s), au moins {MIN_PAR_LOI} attendues")
    debut, fin = PLAGE_MODIFICATIONS
    nb_mod = sum(1 for q in questions if any(debut <= n["page"] <= fin for n in q["needs"]))
    if nb_mod < MIN_MODIFICATIONS:
        problemes.append(
            f"{nb_mod} questions avec une ancre dans les pages {debut} à {fin}, "
            f"au moins {MIN_MODIFICATIONS} attendues"
        )
    return problemes


def zone_of_page(page: int) -> str:
    """Associe un numéro de page imprimé du corpus à sa zone (Loi 11 à 17 ou modifications).

    Entrée : page (int), numéro de page imprimé du PDF IFAB (117 à 161 ou 179 à 201).
    Comment : parcourt PLAGES_LOIS pour tester si page tombe dans une Loi (renvoie "11" à "17"),
    sinon teste PLAGE_MODIFICATIONS (renvoie "modifications"). Exemple : 117 -> "11", 185 -> "modifications".
    Sortie : str parmi "11", "12", "13", "14", "15", "16", "17" ou "modifications".
    Piège : lève ValueError si le numéro de page est hors du corpus retenu (ex. 170).
    """
    for loi, (debut, fin) in PLAGES_LOIS.items():
        if debut <= page <= fin:
            return str(loi)
    debut_mod, fin_mod = PLAGE_MODIFICATIONS
    if debut_mod <= page <= fin_mod:
        return "modifications"
    raise ValueError(f"Page {page} hors du corpus retenu.")


def check_distribution_m3(
    questions: list[dict],
    existing_path: str | Path = "data/questions.json",
    pages_path: str | Path = "data/corpus/pages.jsonl",
) -> list[str]:
    """Vérifie la répartition et les contraintes spécifiques du jeu M3d1a (30 questions multi-étapes).

    Entrée : questions (list[dict]) au format de questions-m3.json ; existing_path (str ou Path,
    défaut "data/questions.json") chemin du jeu M1 dont aucune ancre ne doit être réutilisée ;
    pages_path (str ou Path, défaut "data/corpus/pages.jsonl") pour valider les chunk_id de
    distractor_exclude contre les chunks fixed-1600.
    Comment : 1) vérifie le total (30), le type "multi" pour toutes et l'ordre exact des ids m01..m30 ;
    2) contrôle pour chaque question au moins 2 zones distinctes parmi ses ancres ;
    3) vérifie que chacune des 8 zones (Lois 11..17 et modifications) apparaît dans au moins 4 questions ;
    4) vérifie l'absence d'ancre partagée (forme normalisée) avec existing_path ;
    5) contrôle que le champ "distractor" est présent exactement sur les 15 ids pairs (m02..m30) ;
    6) vérifie "chained" (booléen sur les 30, au moins 11 à True), "etapes" (présent si et seulement
    si chained, même longueur que needs, chaque entrée commence par « p.<page> : ») et
    "distractor_exclude" (si présent, liste de chunk_id fixed-1600 existants).
    Exemple : une étape qui cite p.999 alors que le need est en p.119 donne un message citant l'id.
    Sortie : list[str] de messages en français ; liste vide si toutes les règles sont respectées.
    Piège : lève FileNotFoundError si existing_path (ou pages_path si distractor_exclude est utilisé)
    est absent.
    """
    problemes: list[str] = []
    if len(questions) != NOMBRE_QUESTIONS_M3:
        problemes.append(f"{len(questions)} questions au lieu de {NOMBRE_QUESTIONS_M3}")

    attendus_ids = [f"m{i:02d}" for i in range(1, NOMBRE_QUESTIONS_M3 + 1)]
    ids_reels = [q.get("id") for q in questions]
    if ids_reels != attendus_ids:
        problemes.append("les identifiants ne sont pas m01 à m30 dans l'ordre exact")

    non_multi = [q.get("id", "?") for q in questions if q.get("type") != "multi"]
    if non_multi:
        problemes.append(f"questions non multi : {', '.join(non_multi)}")

    ancres_existantes = {
        normalize_for_match(need["anchor"])
        for q in load_questions(existing_path)
        for need in q["needs"]
    }

    chunks_valides: set[str] | None = None
    if any("distractor_exclude" in q for q in questions):
        chunks_valides = {c["id"] for c in make_chunks(load_pages(pages_path), "fixed-1600")}

    compteur_zones = {zone: 0 for zone in ZONES_CORPUS}
    nb_chained = 0
    for q in questions:
        qid = q.get("id", "?")
        needs = q.get("needs", [])
        zones_q: set[str] = set()
        for need in needs:
            try:
                zones_q.add(zone_of_page(need["page"]))
            except ValueError as exc:
                problemes.append(f"{qid} : {exc}")
            if normalize_for_match(need["anchor"]) in ancres_existantes:
                problemes.append(f"{qid} : ancre partagée avec {existing_path}")

        if len(zones_q) < 2:
            problemes.append(f"{qid} : moins de 2 zones distinctes ({sorted(zones_q)})")
        for zone in zones_q:
            compteur_zones[zone] += 1

        if isinstance(qid, str) and len(qid) == 3 and qid.startswith("m") and qid[1:].isdigit():
            est_paire = int(qid[1:]) % 2 == 0
            a_distracteur = "distractor" in q
            if est_paire and not a_distracteur:
                problemes.append(f"{qid} : champ distractor absent sur une question paire")
            elif not est_paire and a_distracteur:
                problemes.append(f"{qid} : champ distractor interdit sur une question impaire")

        chained = q.get("chained")
        if not isinstance(chained, bool):
            problemes.append(f"{qid} : champ chained absent ou non booléen")
        elif chained:
            nb_chained += 1
            etapes = q.get("etapes")
            if not isinstance(etapes, list):
                problemes.append(f"{qid} : champ etapes absent ou non liste sur une question enchaînée")
            elif len(etapes) != len(needs):
                problemes.append(
                    f"{qid} : etapes a {len(etapes)} élément(s) au lieu de {len(needs)}"
                )
            else:
                for etape, need in zip(etapes, needs, strict=True):
                    prefixe = f"p.{need['page']} :"
                    if not isinstance(etape, str) or not etape.startswith(prefixe):
                        problemes.append(
                            f"{qid} : étape mal formée (préfixe « {prefixe} » attendu)"
                        )
        elif "etapes" in q:
            problemes.append(f"{qid} : champ etapes interdit sur une question non enchaînée")

        if "distractor_exclude" in q:
            exclus = q["distractor_exclude"]
            if not isinstance(exclus, list) or not all(isinstance(cid, str) for cid in exclus):
                problemes.append(f"{qid} : distractor_exclude doit être une liste de chunk_id")
            elif chunks_valides is not None:
                inconnus = [cid for cid in exclus if cid not in chunks_valides]
                if inconnus:
                    problemes.append(
                        f"{qid} : distractor_exclude contient des chunk_id inconnus ({', '.join(inconnus)})"
                    )

    if nb_chained < MIN_CHAINED_M3:
        problemes.append(
            f"{nb_chained} question(s) enchaînée(s), au moins {MIN_CHAINED_M3} attendues"
        )

    for zone in ZONES_CORPUS:
        if compteur_zones[zone] < MIN_PAR_ZONE_M3:
            problemes.append(
                f"zone {zone} : {compteur_zones[zone]} question(s), au moins {MIN_PAR_ZONE_M3} attendues"
            )

    return problemes


def _bloc_ancre(qid: str, need: dict, lignes_par_page: dict[int, list[dict]]) -> list[str]:
    """Construit le bloc de citation Markdown autour de la ligne qui contient l'ancre.

    Entrée : qid (str) identifiant de la question ; need (dict) {"page": int, "anchor": str} ;
    lignes_par_page (dict) {numéro de page: liste de lignes au format pages.jsonl, {"text": str}}.
    Comment : on cherche sur la page déclarée les lignes dont la forme normalisée contient
    l'ancre normalisée, exactement une attendue. On garde la ligne précédente (si elle existe),
    la ligne de l'ancre préfixée par « >> », et au plus CONTEXTE_APRES lignes suivantes ; chaque
    ligne reçoit le préfixe « > ». Pour une ancre en ligne 5 d'une page longue : 5 lignes, la 2e
    marquée.
    Exemple : ancre sur la première ligne d'une page donne 4 lignes (pas de précédente).
    Sortie : list[str] de lignes Markdown, entre 2 et 5 lignes selon la position de l'ancre.
    Piège : une ancre absente de la page déclarée, ou présente sur deux lignes de cette page, lève
    ValueError avec l'identifiant : l'audit ne doit jamais montrer un contexte qui n'est pas le bon.
    """
    page = need["page"]
    if page not in lignes_par_page:
        raise ValueError(f"{qid} : page {page} absente du corpus")
    lignes = lignes_par_page[page]
    forme = normalize_for_match(need["anchor"].strip())
    indices = [i for i, ligne in enumerate(lignes) if forme in normalize_for_match(ligne["text"])]
    if not indices:
        raise ValueError(f"{qid} : ancre introuvable sur la page {page}")
    if len(indices) > 1:
        raise ValueError(f"{qid} : ancre présente sur plusieurs lignes de la page {page}")
    i = indices[0]
    bloc = []
    if i > 0:
        bloc.append(f"> {lignes[i - 1]['text']}")
    bloc.append(f"> >> {lignes[i]['text']}")
    for ligne in lignes[i + 1 : i + 1 + CONTEXTE_APRES]:
        bloc.append(f"> {ligne['text']}")
    return bloc


def audit_markdown(questions: list[dict], pages: list[dict]) -> str:
    """Produit le texte Markdown de relecture : une section par question, avec le contexte de chaque ancre.

    Entrée : questions (list[dict]) au format de questions.json, avec « answer » ; pages (list[dict])
    au format de pages.jsonl.
    Comment : pour chaque question, on écrit « ## qNN (type) », la question, la réponse attendue,
    puis pour chaque ancre « - p<page> : « <ancre> » » suivi du bloc de _bloc_ancre. Le résultat ne
    dépend que de ses entrées : deux appels donnent le même texte.
    Exemple : une question single dont l'ancre est en ligne 5 d'une page donne une section avec
    5 lignes de citation.
    Sortie : str en UTF-8 (Markdown), terminé par un saut de ligne ; chaîne d'en-tête seule si la
    liste de questions est vide.
    Piège : KeyError si une question n'a pas de champ « answer » ; ValueError si une ancre n'est
    pas trouvée sur sa page (voir _bloc_ancre). Lancer check_questions avant, pour le voir clairement.
    """
    lignes_par_page = {page["page"]: page["lines"] for page in pages}
    sections = [
        "# Relecture des questions",
        "Fichier généré par `python -m rag.questions --audit` : ne pas le modifier à la main.",
    ]
    for q in questions:
        bloc = [f"## {q['id']} ({q['type']})", "", q["question"], "", f"**Réponse attendue :** {q['answer']}", ""]
        for need in q["needs"]:
            bloc.append(f"- p{need['page']} : « {need['anchor']} »")
            bloc += _bloc_ancre(q["id"], need, lignes_par_page)
            bloc.append("")
        sections.append("\n".join(bloc).rstrip("\n"))
    return "\n\n".join(sections) + "\n"


def main() -> None:
    """Point d'entrée : écrit le fichier de relecture des questions (uv run python -m rag.questions --audit ...).

    Entrée : arguments de la ligne de commande : --audit (chemin du Markdown à écrire, obligatoire),
    --questions (défaut data/questions.json), --pages (défaut data/corpus/pages.jsonl).
    Comment : charge les questions et les pages, produit le texte avec audit_markdown, l'écrit en UTF-8.
    Sortie : aucune valeur ; écrit le fichier et affiche le nombre de questions écrites.
    Piège : le fichier est écrit même si check_questions signale des problèmes ; lancer le check séparément.
    """
    parser = argparse.ArgumentParser(description="Écrit le fichier de relecture des questions.")
    parser.add_argument("--audit", required=True, help="fichier Markdown à écrire")
    parser.add_argument("--questions", default="data/questions.json", help="fichier des questions")
    parser.add_argument("--pages", default="data/corpus/pages.jsonl", help="fichier du corpus (pages.jsonl)")
    args = parser.parse_args()
    questions = load_questions(args.questions)
    pages = load_pages(args.pages)
    Path(args.audit).write_text(audit_markdown(questions, pages), encoding="utf-8")
    print(f"{len(questions)} questions écrites dans {args.audit}")


if __name__ == "__main__":
    main()
