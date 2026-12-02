import json

import pytest

from rag.questions import (
    audit_markdown,
    check_distribution,
    check_questions,
    load_questions,
    max_shared_run,
)

# Corpus de test : deux pages, une ligne par passage.
PAGES = [
    {
        "page": 117,
        "lines": [
            {"text": "Le penalty est tiré à 11 mètres du but.", "level": 0},
            {"text": "Un joueur commet une faute de main", "level": 0},
            {"text": "sur la ligne de but adverse.", "level": 0},
        ],
    },
    {
        "page": 118,
        "lines": [{"text": "Le ballon doit rester immobile au coup franc.", "level": 0}],
    },
]

ANCRE_PENALTY = "Le penalty est tiré à 11 mètres du but."
ANCRE_MAIN = "Un joueur commet une faute de main"
ANCRE_BALLON = "Le ballon doit rester immobile au coup franc."


def _single(id_, ancre, page, question="À quelle distance du but le penalty est-il tiré ?", reponse="Réponse factice."):
    return {
        "id": id_,
        "question": question,
        "type": "single",
        "needs": [{"page": page, "anchor": ancre}],
        "answer": reponse,
    }


def _multi(
    id_,
    ancres_pages,
    question="Quelle faute de main vaut un coup franc, et que doit faire le ballon ?",
    reponse="Réponse factice.",
):
    return {
        "id": id_,
        "question": question,
        "type": "multi",
        "needs": [{"page": p, "anchor": a} for a, p in ancres_pages],
        "answer": reponse,
    }


def _jeu_valide():
    return [
        _single("q01", ANCRE_PENALTY, 117),
        _multi("q02", [(ANCRE_MAIN, 117), (ANCRE_BALLON, 118)]),
    ]


def _problemes_contiennent(problemes, morceau):
    return any(morceau in p for p in problemes)


# load_questions


def test_load_questions_aller_retour(tmp_path):
    chemin = tmp_path / "questions.json"
    questions = _jeu_valide()
    chemin.write_text(json.dumps(questions, ensure_ascii=False), encoding="utf-8")
    assert load_questions(chemin) == questions


def test_load_questions_fichier_absent_donne_une_erreur_claire(tmp_path):
    with pytest.raises(FileNotFoundError, match="introuvable"):
        load_questions(tmp_path / "absent.json")


# max_shared_run


def test_max_shared_run_aucune_suite_commune_donne_zero():
    assert max_shared_run("Combien de joueurs ?", "coup franc direct") == 0


def test_max_shared_run_trois_mots_consecutifs_communs():
    question = "Quelle est la durée du coup franc indirect ?"
    ancre = "le coup franc indirect est accordé"
    assert max_shared_run(question, ancre) == 3


def test_max_shared_run_mots_communs_non_consecutifs_donne_un():
    assert max_shared_run("Un joueur blessé reçoit", "le joueur sort blessé") == 1


# check_questions


def test_check_questions_jeu_valide_renvoie_liste_vide():
    assert check_questions(_jeu_valide(), PAGES) == []


def test_check_questions_identifiant_duplique():
    questions = [_single("q01", ANCRE_PENALTY, 117), _single("q01", ANCRE_MAIN, 117)]
    assert _problemes_contiennent(check_questions(questions, PAGES), "dupliqué")


def test_check_questions_ancre_introuvable():
    ancre = "Ce texte n’existe pas dans le corpus."
    assert _problemes_contiennent(
        check_questions([_single("q01", ancre, 117)], PAGES), "introuvable"
    )


def test_check_questions_ancre_presente_deux_fois():
    pages = PAGES + [{"page": 119, "lines": [{"text": ANCRE_MAIN, "level": 0}]}]
    assert _problemes_contiennent(
        check_questions([_single("q01", ANCRE_MAIN, 117)], pages), "plus d'une fois"
    )


def test_check_questions_ancre_a_cheval_sur_deux_lignes():
    pages = [
        {"page": 117, "lines": [{"text": "Un joueur commet une", "level": 0}, {"text": "faute de main", "level": 0}]},
    ]
    assert _problemes_contiennent(
        check_questions([_single("q01", ANCRE_MAIN, 117)], pages), "à cheval"
    )


@pytest.mark.parametrize("longueur", [24, 61])
def test_check_questions_ancre_hors_de_25_a_60_caracteres(longueur):
    texte_long = " ".join(f"mot{i}" for i in range(20))
    pages = [{"page": 117, "lines": [{"text": texte_long, "level": 0}]}]
    ancre = texte_long[:longueur]
    assert len(ancre) == longueur
    assert _problemes_contiennent(
        check_questions([_single("q01", ancre, 117)], pages), f"{longueur} caractères"
    )


def test_check_questions_ancre_introuvable_sur_la_page_declaree():
    assert _problemes_contiennent(
        check_questions([_single("q01", ANCRE_PENALTY, 118)], PAGES), "page 118"
    )


def test_check_questions_question_qui_recopie_plus_de_5_mots():
    question = "Le penalty est tiré à 11 mètres du but, combien ?"
    assert _problemes_contiennent(
        check_questions([_single("q01", ANCRE_PENALTY, 117, question=question)], PAGES), "recopie"
    )


def test_check_questions_single_avec_deux_ancres():
    question = {
        "id": "q01",
        "question": "Question factice ?",
        "type": "single",
        "needs": [{"page": 117, "anchor": ANCRE_PENALTY}, {"page": 118, "anchor": ANCRE_BALLON}],
    }
    assert _problemes_contiennent(check_questions([question], PAGES), "single")


def test_check_questions_multi_avec_une_seule_ancre():
    question = _multi("q02", [(ANCRE_MAIN, 117)])
    assert _problemes_contiennent(check_questions([question], PAGES), "multi")


def test_check_questions_multi_avec_deux_ancres_sur_la_meme_page():
    question = _multi("q02", [(ANCRE_PENALTY, 117), (ANCRE_MAIN, 117)])
    assert _problemes_contiennent(check_questions([question], PAGES), "même page")


def test_check_questions_type_inconnu():
    question = _single("q01", ANCRE_PENALTY, 117)
    question["type"] = "autre"
    assert _problemes_contiennent(check_questions([question], PAGES), "type")


# check_questions : réponse attendue (champ answer)


def test_check_questions_reponse_absente():
    question = _single("q01", ANCRE_PENALTY, 117)
    del question["answer"]
    assert check_questions([question], PAGES) == ["q01 : réponse absente"]


def test_check_questions_reponse_qui_nest_pas_une_chaine():
    question = _single("q01", ANCRE_PENALTY, 117, reponse=42)
    assert check_questions([question], PAGES) == ["q01 : réponse absente"]


def test_check_questions_reponse_faite_d_espaces_est_vide():
    question = _single("q01", ANCRE_PENALTY, 117, reponse="   ")
    assert check_questions([question], PAGES) == ["q01 : réponse vide"]


def test_check_questions_reponse_de_401_caracteres_trop_longue():
    question = _single("q01", ANCRE_PENALTY, 117, reponse="a" * 401)
    assert check_questions([question], PAGES) == ["q01 : réponse de plus de 400 caractères"]


def test_check_questions_reponse_de_400_caracteres_acceptee():
    question = _single("q01", ANCRE_PENALTY, 117, reponse="a" * 400)
    assert check_questions([question], PAGES) == []


def test_check_questions_multi_sans_reponse_signale_labsence():
    question = _multi("q02", [(ANCRE_MAIN, 117), (ANCRE_BALLON, 118)])
    del question["answer"]
    assert check_questions([question], PAGES) == ["q02 : réponse absente"]


# audit_markdown

_PAGE_DIX_LIGNES = {
    "page": 130,
    "lines": [{"text": f"Ligne {i} du texte.", "level": 0} for i in range(10)],
}


def _bloc_apres(sortie, entete):
    """Renvoie les lignes de citation qui suivent l'en-tête donné, jusqu'à la première ligne vide."""
    lignes = sortie.split("\n")
    debut = lignes.index(entete) + 1
    bloc = []
    for ligne in lignes[debut:]:
        if not ligne.startswith(">"):
            break
        bloc.append(ligne)
    return bloc


def test_audit_ancre_au_milieu_donne_precedente_ancre_et_trois_suivantes():
    question = _single("q01", "Ligne 5 du texte.", 130)
    bloc = _bloc_apres(audit_markdown([question], [_PAGE_DIX_LIGNES]), "- p130 : « Ligne 5 du texte. »")
    assert bloc == [
        "> Ligne 4 du texte.",
        "> >> Ligne 5 du texte.",
        "> Ligne 6 du texte.",
        "> Ligne 7 du texte.",
        "> Ligne 8 du texte.",
    ]


def test_audit_ancre_en_premiere_ligne_pas_de_precedente():
    question = _single("q01", "Ligne 0 du texte.", 130)
    bloc = _bloc_apres(audit_markdown([question], [_PAGE_DIX_LIGNES]), "- p130 : « Ligne 0 du texte. »")
    assert bloc == [
        "> >> Ligne 0 du texte.",
        "> Ligne 1 du texte.",
        "> Ligne 2 du texte.",
        "> Ligne 3 du texte.",
    ]


def test_audit_ancre_en_derniere_ligne_pas_de_suivante():
    question = _single("q01", "Ligne 9 du texte.", 130)
    bloc = _bloc_apres(audit_markdown([question], [_PAGE_DIX_LIGNES]), "- p130 : « Ligne 9 du texte. »")
    assert bloc == ["> Ligne 8 du texte.", "> >> Ligne 9 du texte."]


def test_audit_ancre_introuvable_leve_valueerror_avec_identifiant():
    question = _single("q07", "Ce texte ne figure pas sur la page.", 130)
    with pytest.raises(ValueError, match="q07"):
        audit_markdown([question], [_PAGE_DIX_LIGNES])


def test_audit_question_multi_donne_deux_blocs():
    question = _multi("q02", [(ANCRE_MAIN, 117), (ANCRE_BALLON, 118)])
    sortie = audit_markdown([question], PAGES)
    assert sortie.count("- p") == 2
    assert "## q02 (multi)" in sortie
    assert "- p117 : « Un joueur commet une faute de main »" in sortie
    assert "- p118 : « Le ballon doit rester immobile au coup franc. »" in sortie


def test_audit_entete_question_reponse_et_type():
    question = _single("q01", ANCRE_PENALTY, 117, reponse="Onze mètres.")
    sortie = audit_markdown([question], PAGES)
    assert "## q01 (single)" in sortie
    assert "**Réponse attendue :** Onze mètres." in sortie


def test_audit_est_deterministe():
    questions = _jeu_valide()
    assert audit_markdown(questions, PAGES) == audit_markdown(questions, PAGES)


# check_distribution

_PAGES_SINGLE = [
    118, 119, 121,  # Loi 11
    124, 128, 133,  # Loi 12
    139, 140, 142,  # Loi 13
    143, 146, 149,  # Loi 14
    151, 152, 153,  # Loi 15
    155, 157, 158,  # Loi 16
    159, 160, 161,  # Loi 17
    180, 185, 190, 195,  # modifications
]
_PAIRES_MULTI = [
    (119, 146), (121, 158), (127, 182), (141, 186), (150, 192),
    (157, 199), (124, 160), (143, 155), (147, 161), (126, 153),
    (139, 158), (120, 149), (128, 151), (136, 156), (144, 160),
]


def _jeu_conforme():
    questions = [
        {
            "id": f"q{i:02d}",
            "question": "Question factice ?",
            "type": "single",
            "needs": [{"page": page, "anchor": "ancre factice"}],
        }
        for i, page in enumerate(_PAGES_SINGLE, start=1)
    ]
    for j, (p1, p2) in enumerate(_PAIRES_MULTI, start=len(_PAGES_SINGLE) + 1):
        questions.append(
            {
                "id": f"q{j:02d}",
                "question": "Question factice ?",
                "type": "multi",
                "needs": [{"page": p1, "anchor": "ancre factice"}, {"page": p2, "anchor": "ancre factice"}],
            }
        )
    return questions


def test_check_distribution_jeu_conforme_renvoie_liste_vide():
    assert check_distribution(_jeu_conforme()) == []


def test_check_distribution_nombre_de_questions_different_de_40():
    questions = _jeu_conforme()[:-1]
    assert _problemes_contiennent(check_distribution(questions), "40")


def test_check_distribution_mauvais_nombre_de_single():
    questions = _jeu_conforme()
    questions[-1]["type"] = "single"
    questions[-1]["needs"] = questions[-1]["needs"][:1]
    assert _problemes_contiennent(check_distribution(questions), "single")


def test_check_distribution_une_loi_sous_le_minimum():
    questions = [q for q in _jeu_conforme() if not any(139 <= n["page"] <= 142 for n in q["needs"])]
    assert _problemes_contiennent(check_distribution(questions), "Loi 13")


def test_check_distribution_moins_de_8_questions_dans_les_modifications():
    questions = _jeu_conforme()
    for q in questions:
        for n in q["needs"]:
            if 179 <= n["page"] <= 201:
                n["page"] = 118
                break
        else:
            continue
        break
    assert _problemes_contiennent(check_distribution(questions), "179")
