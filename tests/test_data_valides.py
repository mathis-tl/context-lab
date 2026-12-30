"""Vérifie que le corpus et le jeu de questions versionnés respectent les règles de la spec M1a.

Les deux tests lisent les fichiers réels de data/ : ils échouent si une ancre n'est plus dans le
corpus ou si la répartition du jeu s'écarte de la spec. Aucun appel réseau, aucun LLM.
"""

from pathlib import Path

import pytest

from rag.chunking import make_chunks
from rag.corpus import TITRES_LOIS, is_decor_digits, is_numbered_heading, load_pages
from rag.eval_retrieval import chunk_hits_anchor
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


# M1a5 : extraction par ligne d'écriture et passages barrés.


def test_corpus_contient_les_passages_barres_a_deux_pres():
    # 42 traits de barré mesurés dans le PDF (sonde M1a5). L'extraction en donne 44 : un passage barré
    # coupé par un caractère non barré (ex. p. 187 « repris » puis « , pour autant… ») compte pour deux,
    # et un point isolé barré (p. 188, p. 198) fait un passage de plus.
    n = sum(ligne["text"].count("~~") // 2 for _, ligne in _lignes_du_corpus())
    assert 40 <= n <= 44


def test_aucune_ligne_ne_vaut_une_puce_seule():
    assert [(num, l["text"]) for num, l in _lignes_du_corpus() if l["text"].strip() == "•"] == []


def test_les_fins_de_phrase_du_bas_de_page_sont_presentes():
    pages = {p["page"]: " ".join(ligne["text"] for ligne in p["lines"]) for p in load_pages(RACINE / "data" / "corpus" / "pages.jsonl")}
    assert "a stoppé le jeu ;" in pages[131]
    assert "de réparation)." in pages[132]
    assert "de but." in pages[139]


def test_les_55_ancres_sont_trouvees_sans_les_marques_de_barre():
    pages = load_pages(RACINE / "data" / "corpus" / "pages.jsonl")
    sans_marques = [
        {**p, "lines": [{**l, "text": l["text"].replace("~~", "")} for l in p["lines"]]} for p in pages
    ]
    questions = load_questions(RACINE / "data" / "questions.json")
    assert sum(len(q["needs"]) for q in questions) == 55
    assert check_questions(questions, sans_marques) == []


def test_completude_par_page_a_2_pour_cent_contre_le_pdf():
    # Compare les lettres du PDF (zone de corps, ligne d'écriture) aux lettres du corpus, page par page.
    # Exige pdfplumber (groupe « extract ») et le PDF hors dépôt : sinon le test est ignoré.
    pdfplumber = pytest.importorskip("pdfplumber")
    pdf_chemin = Path.home() / "Downloads" / "Lois du Jeu 2026_27_pages doubles.pdf"
    if not pdf_chemin.exists():
        pytest.skip("PDF source absent")
    from rag.corpus import base_du_caractere
    from rag.extract_pdf import (
        MARGE_BAS,
        MARGE_HAUT,
        PAGES_COUVERTURE,
        PAGES_TITRES_LOIS,
        PLAGES,
        numero_imprime,
    )

    corpus = {p["page"]: p for p in load_pages(RACINE / "data" / "corpus" / "pages.jsonl")}
    ecarts = {}
    with pdfplumber.open(pdf_chemin) as pdf:
        for n, page in enumerate(pdf.pages, start=1):
            if page.width <= page.height:
                continue
            h = float(page.height)
            for cote, (x0, x1) in (("g", (0, page.width / 2)), ("d", (page.width / 2, page.width))):
                num = numero_imprime(n, cote)
                if num in PAGES_COUVERTURE or not any(a <= num <= b for a, b in PLAGES):
                    continue
                chars = page.within_bbox((x0, 0, x1, h)).chars
                attendu = sum(
                    1 for c in chars
                    if c["text"].isalpha() and c["top"] >= MARGE_HAUT * h and base_du_caractere(c, h) <= (1 - MARGE_BAS) * h
                )
                texte = "".join(l["text"] for l in corpus[num]["lines"]).replace("~~", "")
                lu = sum(1 for c in texte if c.isalpha()) - (3 if num in PAGES_TITRES_LOIS else 0)  # « Loi » fabriqué
                ecarts[num] = abs(lu - attendu) / max(attendu, 1)
    assert ecarts and max(ecarts.values()) <= 0.02, max(ecarts.items(), key=lambda kv: kv[1])


def test_ancres_barre_presentes_dans_les_chunks():
    """Chaque ancre du test « texte barré » existe dans un chunk fixed-1600 de la bonne page."""
    chunks = make_chunks(load_pages(RACINE / "data" / "corpus" / "pages.jsonl"), "fixed-1600")
    questions = load_questions(RACINE / "data" / "questions-barre.json")
    assert [q["id"] for q in questions] == [f"b{i:02d}" for i in range(1, 8)]
    for q in questions:
        for need in q["needs"]:
            assert any(
                c["page_start"] <= need["page"] <= c["page_end"]
                and chunk_hits_anchor(c["text"], need["anchor"])
                for c in chunks
            ), q["id"]
