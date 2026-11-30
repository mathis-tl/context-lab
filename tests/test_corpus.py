import pytest

from rag.corpus import (
    TITRES_LOIS,
    a_une_lettre,
    audit_corpus_markdown,
    body_font_size,
    chars_to_text,
    cluster_lines,
    espaces_de_ligne,
    fusionner_puces,
    indices_barres,
    is_decor_digits,
    is_heading,
    is_numbered_heading,
    law_title,
    ligne_dans_zone,
    ligne_gardee,
    load_pages,
    overlapping_font_pairs,
    parse_folio,
    rank_heading_styles,
    regrouper_filets,
    regrouper_par_base,
    select_pages,
    split_overlapping_fonts,
    table_to_lines,
    texte_avec_barres,
    write_pages_jsonl,
)

# parse_folio


def test_parse_folio_lit_un_numero():
    assert parse_folio("7") == 7
    assert parse_folio(" 117 ") == 117


def test_parse_folio_rejette_le_non_numerique():
    assert parse_folio("Loi") is None
    assert parse_folio("") is None
    assert parse_folio("12a") is None


def test_parse_folio_hors_de_1_a_999():
    assert parse_folio("1000") is None
    assert parse_folio("0") is None


# body_font_size


def test_body_font_size_taille_la_plus_frequente_ponderee_par_caracteres():
    assert body_font_size({9.0: 500, 12.0: 40}) == 9.0


def test_body_font_size_dictionnaire_vide():
    assert body_font_size({}) is None


def test_body_font_size_ex_aequo_donne_la_plus_petite():
    assert body_font_size({9.0: 100, 12.0: 100}) == 9.0


# is_heading


def test_is_heading_taille_d_au_moins_un_point_de_plus_que_le_corps():
    assert is_heading(size=13.0, bold=False, n_chars=60, body_size=12.0) is True


def test_is_heading_taille_de_moins_d_un_point_de_plus_nest_pas_un_titre():
    assert is_heading(size=12.5, bold=False, n_chars=60, body_size=12.0) is False


def test_is_heading_ligne_entierement_grasse_de_100_caracteres_au_plus():
    assert is_heading(size=12.0, bold=True, n_chars=100, body_size=12.0) is True


def test_is_heading_ligne_grasse_de_140_caracteres_est_du_corps():
    assert is_heading(size=12.0, bold=True, n_chars=140, body_size=12.0) is False


def test_is_heading_ligne_normale_de_taille_egale_est_du_corps():
    assert is_heading(size=12.0, bold=False, n_chars=60, body_size=12.0) is False


# a_une_lettre


def test_a_une_lettre_un_titre_contient_une_lettre():
    assert a_une_lettre("1. Position de hors-jeu") is True
    assert a_une_lettre("Équipe") is True


def test_a_une_lettre_puce_seule_nest_pas_une_lettre():
    assert a_une_lettre("•") is False


def test_a_une_lettre_nombre_seul_ou_vide_nest_pas_une_lettre():
    assert a_une_lettre("1111") is False
    assert a_une_lettre("") is False


# rank_heading_styles


def test_rank_un_style_donne_le_niveau_1():
    assert rank_heading_styles([(14.0, True)]) == {(14.0, True): 1}


def test_rank_deux_styles_donnent_les_niveaux_1_et_2():
    assert rank_heading_styles([(12.0, False), (14.0, True)]) == {
        (14.0, True): 1,
        (12.0, False): 2,
    }


def test_rank_cinq_styles_donnent_1_2_3_3_3():
    styles = [(18.0, True), (16.0, True), (14.0, True), (12.0, True), (10.0, False)]
    assert rank_heading_styles(styles) == {
        (18.0, True): 1,
        (16.0, True): 2,
        (14.0, True): 3,
        (12.0, True): 3,
        (10.0, False): 3,
    }


def test_rank_gras_avant_non_gras_a_taille_egale():
    assert rank_heading_styles([(14.0, False), (14.0, True)]) == {
        (14.0, True): 1,
        (14.0, False): 2,
    }


def test_rank_taille_arrondie_au_demi_point():
    # 14,1 et 13,9 tombent tous deux sur 14,0 : un seul style.
    assert rank_heading_styles([(14.1, True), (13.9, True)]) == {(14.0, True): 1}


def test_rank_liste_vide_donne_un_dictionnaire_vide():
    assert rank_heading_styles([]) == {}


# select_pages


def _pages(debut, fin, sans=()):
    return [{"page": n, "lines": []} for n in range(debut, fin + 1) if n not in sans]


def test_select_pages_garde_les_plages_incluses():
    gardees, manquantes = select_pages(_pages(117, 180), [(117, 119), (179, 180)])
    assert [p["page"] for p in gardees] == [117, 118, 119, 179, 180]
    assert manquantes == []


def test_select_pages_liste_une_page_demandee_et_absente():
    gardees, manquantes = select_pages(_pages(117, 180, sans=(118,)), [(117, 119)])
    assert [p["page"] for p in gardees] == [117, 119]
    assert manquantes == [118]


def test_select_pages_trie_par_numero():
    pages = [{"page": 119, "lines": []}, {"page": 117, "lines": []}, {"page": 118, "lines": []}]
    gardees, _ = select_pages(pages, [(117, 119)])
    assert [p["page"] for p in gardees] == [117, 118, 119]


# write_pages_jsonl et load_pages


def test_aller_retour_identique(tmp_path):
    pages = [
        {"page": 117, "lines": [{"text": "Hors-jeu", "level": 1}, {"text": "Un joueur", "level": 0}]},
        {"page": 118, "lines": []},
    ]
    chemin = tmp_path / "pages.jsonl"
    write_pages_jsonl(pages, chemin)
    assert load_pages(chemin) == pages


def test_une_ligne_par_page_et_accents_sans_echappement(tmp_path):
    pages = [{"page": 117, "lines": [{"text": "arbitre é", "level": 0}]}]
    chemin = tmp_path / "pages.jsonl"
    write_pages_jsonl(pages, chemin)
    texte = chemin.read_text(encoding="utf-8")
    assert len(texte.splitlines()) == 1
    assert "é" in texte
    assert "\\u00e9" not in texte


def test_ligne_vide_ignoree_a_la_lecture(tmp_path):
    chemin = tmp_path / "pages.jsonl"
    chemin.write_text(
        '{"page": 117, "lines": []}\n\n{"page": 118, "lines": []}\n', encoding="utf-8"
    )
    assert [p["page"] for p in load_pages(chemin)] == [117, 118]


# Caractères de test : boîte de 4 pt de large, police Cambria 9 pt par défaut.


def _car(texte, x0, top, size=9.0, police="Cambria"):
    return {
        "text": texte,
        "x0": x0,
        "x1": x0 + 4.0,
        "top": top,
        "size": size,
        "fontname": police,
    }


# cluster_lines (T5)


def test_cluster_lines_entree_vide():
    assert cluster_lines([], 3) == []


def test_cluster_lines_rangees_a_12_points_donnent_deux_lignes():
    assert len(cluster_lines([_car("a", 0, 0), _car("b", 0, 12)], 3)) == 2


def test_cluster_lines_rangees_a_4_points_avec_y_gap_3_donnent_deux_lignes():
    assert len(cluster_lines([_car("a", 0, 0), _car("b", 0, 4)], 3)) == 2


def test_cluster_lines_memes_rangees_avec_y_gap_5_donnent_une_ligne():
    assert len(cluster_lines([_car("a", 0, 0), _car("b", 0, 4)], 5)) == 1


def test_cluster_lines_exposant_fusionne_dans_la_ligne():
    lignes = cluster_lines([_car("a", 0, 0), _car("2", 10, 2, size=6.0)], 3)
    assert len(lignes) == 1
    assert [c["text"] for c in lignes[0]] == ["a", "2"]


def test_cluster_lines_caracteres_dans_le_desordre_tries_par_x0():
    lignes = cluster_lines([_car("c", 20, 0), _car("a", 0, 0), _car("b", 10, 0)], 3)
    assert [c["text"] for c in lignes[0]] == ["a", "b", "c"]


def test_cluster_lines_y_gap_nul_ou_negatif_leve_value_error():
    with pytest.raises(ValueError):
        cluster_lines([_car("a", 0, 0)], 0)
    with pytest.raises(ValueError):
        cluster_lines([_car("a", 0, 0)], -1)


# overlapping_font_pairs et split_overlapping_fonts (T5, branche B)


def test_chevauchement_deux_polices_superposees_comptent():
    chars = [_car("V", 54, 0.0), _car("M", 54, 0.9, police="Roag-Bold")]
    assert overlapping_font_pairs(chars) >= 1


def test_chevauchement_une_seule_police_donne_zero():
    assert overlapping_font_pairs([_car("a", 0, 0), _car("b", 4, 0)]) == 0


def test_chevauchement_mot_gras_suivi_sans_recouvrement_donne_zero():
    chars = [_car("a", 0, 0), _car("B", 4, 0, police="Roag-Bold"), _car("c", 8, 0)]
    assert overlapping_font_pairs(chars) == 0


def test_split_sans_chevauchement_renvoie_la_ligne_intacte():
    chars = [_car("a", 0, 0), _car("B", 4, 0, police="Roag-Bold"), _car("c", 8, 0)]
    assert split_overlapping_fonts(chars, ("Cambria", 9.0)) == [chars]


def test_split_chevauchement_corps_d_abord_puis_l_autre_police():
    chars = [
        _car("V", 54, 0.0),
        _car("M", 54, 0.9, size=8.6, police="Roag-Bold"),
        _car("o", 58, 0.0),
    ]
    groupes = split_overlapping_fonts(chars, ("Cambria", 9.0))
    assert [[c["text"] for c in g] for g in groupes] == [["V", "o"], ["M"]]


def test_split_entree_vide_donne_liste_vide():
    assert split_overlapping_fonts([], ("Cambria", 9.0)) == []


def test_split_espace_reste_dans_le_groupe_de_sa_police():
    chars = [
        _car("V", 54, 0.0),
        _car("M", 54, 0.9, police="Roag-Bold"),
        _car("o", 58, 0.0),
        _car(" ", 62, 0.0),
        _car("x", 66, 0.0),
    ]
    groupes = split_overlapping_fonts(chars, ("Cambria", 9.0))
    assert [chars_to_text(g) for g in groupes] == ["Vo x", "M"]


# chars_to_text (T5, branche B)


def test_chars_to_text_espace_au_dela_de_x_tolerance():
    chars = [_car("A", 0, 0), _car("B", 4, 0), _car("C", 12, 0)]
    assert chars_to_text(chars) == "AB C"


def test_chars_to_text_trie_par_x0_et_entree_vide():
    assert chars_to_text([]) == ""
    assert chars_to_text([_car("b", 4, 0), _car("a", 0, 0)]) == "ab"


def test_chars_to_text_deux_mots_a_2_33_pt_d_ecart_sont_separes():
    # Mots collés en p200 i0 : un blanc de 2,33 pt sépare deux mots (T4, x_tolerance 2,2).
    chars = [_car("a", 0, 0), _car("b", 4, 0), _car("c", 10.33, 0)]
    assert chars_to_text(chars) == "ab c"


# espaces_de_ligne (T5, branche B)


def test_espaces_de_ligne_garde_le_blanc_au_centre_de_la_bande():
    ligne = {"top": 10.0, "bottom": 20.0, "x0": 0.0, "x1": 50.0}
    blancs = [
        {"text": " ", "top": 11.0, "bottom": 19.0, "x0": 20.0, "x1": 22.0},
        {"text": " ", "top": 25.0, "bottom": 33.0, "x0": 20.0, "x1": 22.0},
    ]
    assert espaces_de_ligne(ligne, blancs) == [blancs[0]]


def test_espaces_de_ligne_ecarte_le_blanc_hors_de_la_largeur():
    ligne = {"top": 10.0, "bottom": 20.0, "x0": 0.0, "x1": 50.0}
    blancs = [{"text": " ", "top": 11.0, "bottom": 19.0, "x0": 60.0, "x1": 62.0}]
    assert espaces_de_ligne(ligne, blancs) == []


def test_chars_to_text_pas_d_espace_double_avec_un_blanc_present():
    chars = [_car("A", 0, 0), _car(" ", 10, 0), _car("B", 12, 0)]
    assert chars_to_text(chars) == "A B"


# law_title, TITRES_LOIS (T7)


def test_titres_lois_couvre_les_lois_11_a_17():
    assert set(TITRES_LOIS) == set(range(11, 18))


def test_law_title_formate_avec_tiret_demi_cadratin():
    assert law_title(11) == "Loi 11 – Hors-jeu"
    assert law_title(12) == "Loi 12 – Fautes et incorrections"


def test_law_title_hors_de_11_a_17_leve_key_error_en_francais():
    for numero in (10, 18):
        with pytest.raises(KeyError, match="11 à 17"):
            law_title(numero)


# is_numbered_heading et is_decor_digits (T7)


def test_is_numbered_heading_un_ou_deux_chiffres_puis_point_puis_lettre():
    assert is_numbered_heading("1. Position de hors-jeu") is True
    assert is_numbered_heading("12. Fautes") is True


def test_is_numbered_heading_refuse_mesures_et_formes_voisines():
    assert is_numbered_heading("1.5 m") is False
    assert is_numbered_heading("9,15 m du ballon") is False
    assert is_numbered_heading(". Position") is False
    assert is_numbered_heading("") is False
    assert is_numbered_heading("• 1. a") is False


def test_is_decor_digits_chiffres_et_espaces_seuls():
    assert is_decor_digits("11") is True
    assert is_decor_digits("1111") is True
    assert is_decor_digits("1 2") is True


def test_is_decor_digits_refuse_texte_virgule_et_vide():
    assert is_decor_digits("12 m") is False
    assert is_decor_digits("9,15") is False
    assert is_decor_digits("") is False
    assert is_decor_digits("   ") is False


# audit_corpus_markdown (T8)


def test_audit_corpus_numerote_les_lignes_avec_leur_niveau_entre_crochets():
    pages = [
        {
            "page": 117,
            "lines": [
                {"text": "Loi 11 – Hors-jeu", "level": 1},
                {"text": "Un joueur est en position de hors-jeu.", "level": 0},
            ],
        },
    ]
    texte = audit_corpus_markdown(pages, (117,))
    assert "## Page 117\n\n1. [1] Loi 11 – Hors-jeu\n2. [0] Un joueur est en position de hors-jeu.\n" in texte


def test_audit_corpus_page_demandee_absente_leve_value_error():
    with pytest.raises(ValueError, match="page 999 absente"):
        audit_corpus_markdown([{"page": 117, "lines": []}], (999,))


# ligne_dans_zone (M1a3, T2) : marges 8 % en haut, 5 % en bas, comme MARGE_HAUT et MARGE_BAS.


def test_ligne_dans_zone_bas_a_94_pour_cent_est_gardee():
    assert ligne_dans_zone(90.0, 94.0, 100.0, 0.08, 0.05)


def test_ligne_dans_zone_bas_a_96_pour_cent_est_exclue():
    assert not ligne_dans_zone(90.0, 96.0, 100.0, 0.08, 0.05)


def test_ligne_dans_zone_haut_a_5_pour_cent_est_exclue():
    assert not ligne_dans_zone(5.0, 10.0, 100.0, 0.08, 0.05)


def test_ligne_dans_zone_bas_exactement_a_95_pour_cent_est_gardee():
    assert ligne_dans_zone(90.0, 95.0, 100.0, 0.08, 0.05)


def test_ligne_dans_zone_haut_exactement_a_8_pour_cent_est_gardee():
    assert ligne_dans_zone(8.0, 12.0, 100.0, 0.08, 0.05)


def test_ligne_dans_zone_corps_a_555_pt_sur_page_de_595_pt_est_gardee():
    assert ligne_dans_zone(543.0, 555.0, 595.3, 0.08, 0.05)


def test_ligne_dans_zone_pied_de_page_a_566_pt_sur_page_de_595_pt_est_exclu():
    assert not ligne_dans_zone(556.0, 566.0, 595.3, 0.08, 0.05)


# fusionner_puces (T5) : une puce seule est collée à la ligne suivante.


def _l(texte, niveau=0):
    return {"text": texte, "level": niveau}


def test_puce_seule_suivie_de_texte_est_fusionnee():
    assert fusionner_puces([_l("•"), _l("texte")]) == [_l("• texte")]


def test_puce_au_milieu_est_fusionnee_avec_la_suivante():
    assert fusionner_puces([_l("a"), _l("•"), _l("b"), _l("c")]) == [_l("a"), _l("• b"), _l("c")]


def test_puce_en_derniere_position_est_conservee():
    assert fusionner_puces([_l("a"), _l("•")]) == [_l("a"), _l("•")]


def test_deux_puces_de_suite_la_premiere_reste_seule():
    # La première puce n'a pas de texte à porter : elle reste seule, la seconde porte le texte suivant.
    assert fusionner_puces([_l("•"), _l("•"), _l("b")]) == [_l("•"), _l("• b")]


def test_aucune_puce_liste_identique():
    lignes = [_l("a", 1), _l("b", 2)]
    assert fusionner_puces(lignes) == lignes


def test_liste_vide_donne_liste_vide():
    assert fusionner_puces([]) == []


def test_puce_deja_complete_est_inchangee():
    assert fusionner_puces([_l("• texte")]) == [_l("• texte")]


def test_la_ligne_fusionnee_prend_le_niveau_de_la_suivante():
    assert fusionner_puces([_l("•", 0), _l("texte", 3)]) == [_l("• texte", 3)]


# regrouper_filets (T6) : un tableau = au moins 2 positions verticales portant chacune 2 segments fins et longs.


def _filet(top, x0, x1, lw=0.5):
    return {"top": top, "bottom": top, "x0": x0, "x1": x1, "linewidth": lw}


def test_trois_filets_de_deux_segments_font_un_tableau_de_deux_colonnes():
    segs = [_filet(t, x0, x1) for t in (10, 20, 30) for x0, x1 in ((0, 50), (50, 100))]
    tableaux = regrouper_filets(segs)
    assert len(tableaux) == 1
    assert len(tableaux[0]["filets"]) == 3
    assert tableaux[0]["bornes"] == [0, 50, 100]


def test_un_seul_filet_de_deux_segments_ne_fait_pas_de_tableau():
    assert regrouper_filets([_filet(10, 0, 50), _filet(10, 50, 100)]) == []


def test_filets_de_un_point_zero_pt_sont_ignores():
    segs = [_filet(t, x0, x1, lw=1.0) for t in (10, 20, 30) for x0, x1 in ((0, 50), (50, 100))]
    assert regrouper_filets(segs) == []


def test_segments_de_moins_de_trente_pt_sont_ignores():
    segs = [_filet(t, x0, x1) for t in (10, 20, 30) for x0, x1 in ((0, 20), (20, 40))]
    assert regrouper_filets(segs) == []


def test_aucun_trait_donne_liste_vide():
    assert regrouper_filets([]) == []


# table_to_lines (T6) : une ligne de tableau = cellules jointes par « | ».


def test_table_to_lines_joint_les_cellules_par_barre_verticale():
    assert table_to_lines([["a", "b"], ["c", "d"]]) == ["a | b", "c | d"]


def test_table_to_lines_remplace_le_retour_a_la_ligne_par_une_espace():
    assert table_to_lines([["x\ny", "z"]]) == ["x y | z"]


def test_table_to_lines_cellule_vide_garde_son_separateur():
    assert table_to_lines([["a", None, "b"]]) == ["a |  | b"]


def test_table_to_lines_ignore_la_ligne_entierement_vide():
    assert table_to_lines([["", None], ["a", "b"]]) == ["a | b"]


def test_table_to_lines_entree_vide_donne_liste_vide():
    assert table_to_lines([]) == []


def test_table_to_lines_nettoie_espaces_multiples_et_en_bord():
    assert table_to_lines([["  a   b ", " c"]]) == ["a b | c"]


# M1a5 : lignes par ligne d'écriture (base) et passages barrés.

H_PAGE = 595.3


def _cm(texte, x0, base, taille=9.0, police="Cambria", top=None, **extra):
    """Fabrique un caractère pdfplumber minimal dont la ligne d'écriture est `base` (origine en haut)."""
    return {
        "text": texte,
        "x0": x0,
        "x1": x0 + 5.0,
        "top": base - 10.0 if top is None else top,
        "bottom": base + 3.0,
        "size": taille,
        "fontname": police,
        "matrix": (1, 0, 0, 1, x0, H_PAGE - base),
        **extra,
    }


def _trait(y, x0, x1, largeur=1.0, couleur=(0.4, 0.0, 0.0, 0.6)):
    return {
        "x0": x0,
        "x1": x1,
        "top": y,
        "bottom": y,
        "linewidth": largeur,
        "stroking_color": couleur,
    }


def test_deux_polices_sur_la_meme_base_font_une_seule_ligne():
    a = _cm("a", 10, 100.0, police="Cambria", top=88.0)
    b = _cm("B", 20, 100.0, police="Cambria-Bold", top=107.5)
    lignes = regrouper_par_base([b, a], H_PAGE)
    assert len(lignes) == 1
    assert [c["text"] for c in lignes[0]] == ["a", "B"]


def test_deux_bases_eloignees_font_deux_lignes_de_haut_en_bas():
    haut = _cm("x", 10, 100.0)
    bas = _cm("y", 10, 112.0)
    lignes = regrouper_par_base([bas, haut], H_PAGE)
    assert [[c["text"] for c in ligne] for ligne in lignes] == [["x"], ["y"]]


def test_regrouper_par_base_liste_vide():
    assert regrouper_par_base([], H_PAGE) == []


def test_trait_au_milieu_des_lettres_est_un_barre():
    chars = [_cm("a", 10, 100.0), _cm("b", 15, 100.0)]
    assert indices_barres([_trait(96.0, 9.0, 21.0)], chars, H_PAGE) == {0, 1}


def test_trait_sur_la_ligne_d_ecriture_est_un_souligne():
    chars = [_cm("a", 10, 100.0)]
    assert indices_barres([_trait(101.5, 9.0, 21.0)], chars, H_PAGE) == set()
    assert indices_barres([_trait(100.0, 9.0, 21.0)], chars, H_PAGE) == set()


def test_trait_d_une_autre_couleur_ou_epaisseur_est_ignore():
    chars = [_cm("a", 10, 100.0)]
    assert indices_barres([_trait(96.0, 9.0, 21.0, couleur=(0, 0, 0, 1))], chars, H_PAGE) == set()
    assert indices_barres([_trait(96.0, 9.0, 21.0, largeur=0.5)], chars, H_PAGE) == set()


def test_trait_qui_ne_recouvre_pas_horizontalement_est_ignore():
    chars = [_cm("a", 10, 100.0), _cm("b", 40, 100.0)]
    assert indices_barres([_trait(96.0, 9.0, 16.0)], chars, H_PAGE) == {0}


def test_texte_avec_barres_entoure_la_suite_barree():
    chars = [
        _cm("a", 0, 100.0),
        _cm(" ", 5, 100.0),
        _cm("b", 10, 100.0, barre=True),
        _cm(" ", 15, 100.0, barre=True),
        _cm("c", 20, 100.0, barre=True),
        _cm(" ", 25, 100.0, barre=True),
        _cm("d", 30, 100.0),
    ]
    assert texte_avec_barres(chars) == "a ~~b c~~ d"


def test_texte_avec_barres_sans_barre_est_le_texte_simple():
    assert texte_avec_barres([_cm("a", 0, 100.0), _cm("b", 5, 100.0)]) == "ab"


def test_texte_avec_barres_espace_barre_en_bord_sort_des_marques():
    chars = [_cm("a", 0, 100.0, barre=True), _cm(" ", 5, 100.0, barre=True), _cm("b", 10, 100.0)]
    assert texte_avec_barres(chars) == "~~a~~ b"


def test_texte_avec_barres_jamais_de_marque_vide():
    chars = [_cm("a", 0, 100.0), _cm(" ", 5, 100.0, barre=True), _cm("b", 10, 100.0)]
    assert "~~" not in texte_avec_barres(chars)


def test_ligne_gardee_utilise_la_base_et_non_le_bas():
    ligne = {"top": 543.0, "bottom": 574.0, "base": 552.0}
    assert ligne_gardee(ligne, 595.3, 0.08, 0.05)
    assert not ligne_gardee({**ligne, "base": 570.0}, 595.3, 0.08, 0.05)
