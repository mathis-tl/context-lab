from rag.textnorm import normalize_for_match


def test_casse_egalisee():
    assert normalize_for_match("Le Coup Franc") == normalize_for_match("le coup franc")
    assert normalize_for_match("ARBITRE") == "arbitre"


def test_apostrophe_typographique_egale_apostrophe_droite():
    assert normalize_for_match("l’arbitre") == normalize_for_match("l'arbitre")
    assert normalize_for_match("l’arbitre") == "l'arbitre"


def test_espace_insecable_devient_espace():
    assert normalize_for_match("coup franc") == "coup franc"


def test_fine_insecable_devient_espace():
    assert normalize_for_match("10 m") == "10 m"


def test_espaces_et_retours_a_la_ligne_reduits_a_un_espace():
    assert normalize_for_match("un   coup\n\nfranc\t!") == "un coup franc !"


def test_trait_d_union_conditionnel_supprime():
    assert normalize_for_match("in­fraction") == "infraction"


def test_accents_conserves_forme_nfc():
    assert normalize_for_match("arbitre é") == "arbitre é"
    # e suivi d'un accent combinant (NFD) doit devenir le caractère précomposé (NFC)
    assert normalize_for_match("é") == "é"


def test_chaine_vide():
    assert normalize_for_match("") == ""


def test_espaces_de_debut_et_fin_rognes():
    assert normalize_for_match("  Un coup franc  ") == "un coup franc"
