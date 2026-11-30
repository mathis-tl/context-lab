"""Vérifie que le corpus et le jeu de questions versionnés respectent les règles de la spec M1a.

Les deux tests lisent les fichiers réels de data/ : ils échouent si une ancre n'est plus dans le
corpus ou si la répartition du jeu s'écarte de la spec. Aucun appel réseau, aucun LLM.
"""

from pathlib import Path

from rag.corpus import TITRES_LOIS, is_decor_digits, is_numbered_heading, load_pages
from rag.questions import check_distribution, check_questions, load_questions

RACINE = Path(__file__).resolve().parents[1]

# Pages des titres de Loi (T7) : numéro imprimé -> titre attendu, littéral pour ne pas dépendre du code.
TITRES_ATTENDUS = {
    117: "Loi 11 – Hors-jeu",
    123: "Loi 12 – Fautes et incorrections",
    139: "Loi 13 – Coups francs",
    143: "Loi 14 – Penalty",
    151: "Loi 15 – Rentrée de touche",
    155: "Loi 16 – Coup de pied de but",
    159: "Loi 17 – Corner",
}
# Pages de couverture de Loi (T7) : elles restent présentes, sans ligne.
PAGES_COUVERTURE = (122, 138, 142, 150, 154, 158)


def test_chaque_ancre_est_conforme_au_corpus():
    pages = load_pages(RACINE / "data" / "corpus" / "pages.jsonl")
    questions = load_questions(RACINE / "data" / "questions.json")
    assert check_questions(questions, pages) == []


def test_la_repartition_du_jeu_est_conforme():
    questions = load_questions(RACINE / "data" / "questions.json")
    assert check_distribution(questions) == []


def test_les_40_questions_ont_une_reponse_attendue():
    questions = load_questions(RACINE / "data" / "questions.json")
    assert len(questions) == 40
    assert all(isinstance(q.get("answer"), str) and q["answer"].strip() for q in questions)


# Réponses corrigées en M1a3 (T1) : chaînes exactes, littérales, pour ne pas dépendre du fichier.
REPONSES_CORRIGEES_M1A3 = {
    "q08": "À l’endroit où l’infraction a été commise, sauf pour les cas d’exception que la Loi énumère.",
    "q29": (
        "À l’endroit où l’infraction a été commise (sauf pour les cas d’exception que la Loi énumère). "
        "Un adversaire qui empêche délibérément l’exécution doit être averti pour avoir retardé la reprise du jeu."
    ),
    "q30": (
        "Pour éviter que l’exécution des coups de pied de but soit retardée. Pour un corner : dans la surface "
        "de coin la plus proche de l’endroit où le ballon a franchi la ligne de but, ou du côté le plus proche "
        "de l’endroit où se situait le gardien au moment où l’infraction a été signalée."
    ),
}


def test_les_trois_reponses_corrigees_en_m1a3_sont_exactes():
    par_id = {q["id"]: q["answer"] for q in load_questions(RACINE / "data" / "questions.json")}
    for qid, attendue in REPONSES_CORRIGEES_M1A3.items():
        assert par_id[qid] == attendue, qid


def _lignes_du_corpus():
    """Renvoie toutes les lignes du corpus, avec leur numéro de page, dans l'ordre du fichier.

    Entrée : aucune (lit data/corpus/pages.jsonl).
    Comment : charge les pages avec load_pages puis aplatit « lines ».
    Sortie : list[tuple[int, dict]] où le dict a les clés « text » et « level ».
    Piège : le gras n'est pas stocké dans pages.jsonl : le test ne peut pas le vérifier.
    """
    return [
        (page["page"], ligne)
        for page in load_pages(RACINE / "data" / "corpus" / "pages.jsonl")
        for ligne in page["lines"]
    ]


def test_sept_titres_de_loi_sont_les_seules_lignes_de_niveau_1():
    niveau_1 = [(num, ligne["text"]) for num, ligne in _lignes_du_corpus() if ligne["level"] == 1]
    assert sorted(niveau_1) == sorted(TITRES_ATTENDUS.items())


def test_chaque_titre_de_loi_est_la_premiere_ligne_de_sa_page():
    pages = {p["page"]: p for p in load_pages(RACINE / "data" / "corpus" / "pages.jsonl")}
    for num, titre in TITRES_ATTENDUS.items():
        assert pages[num]["lines"][0] == {"text": titre, "level": 1}, num


def test_les_couvertures_de_loi_ont_zero_ligne():
    pages = {p["page"]: p for p in load_pages(RACINE / "data" / "corpus" / "pages.jsonl")}
    for num in PAGES_COUVERTURE:
        assert pages[num]["lines"] == [], num


def test_aucune_ligne_ne_vaut_loi_seul():
    assert [num for num, ligne in _lignes_du_corpus() if ligne["text"] == "Loi"] == []


def test_aucune_ligne_de_chiffres_seuls():
    assert [(num, ligne["text"]) for num, ligne in _lignes_du_corpus() if is_decor_digits(ligne["text"])] == []


def test_les_intertitres_numerotes_ne_restent_pas_au_niveau_3():
    # Le gras n'est pas dans pages.jsonl : on vérifie que toute ligne numérotée a quitté le niveau 3
    # (règle : gras et numérotée -> niveau 2). Les numérotées non grasses ne sont pas testables ici.
    niveau_3 = [
        (num, ligne["text"]) for num, ligne in _lignes_du_corpus()
        if is_numbered_heading(ligne["text"]) and ligne["level"] == 3
    ]
    assert niveau_3 == []


def test_titres_lois_couvre_les_lois_11_a_17():
    assert set(range(11, 18)) <= set(TITRES_LOIS)


def test_p124_voir_egalement_et_main_sont_deux_lignes_separees():
    # Le corps « Voir également… » et le titre « Main » sont dans la même bande verticale du PDF :
    # ils doivent sortir comme deux lignes distinctes, sans être collés.
    pages = {p["page"]: p for p in load_pages(RACINE / "data" / "corpus" / "pages.jsonl")}
    textes = [ligne["text"] for ligne in pages[124]["lines"]]
    assert "Voir également les infractions de la Loi 3." in textes
    assert "Main" in textes
