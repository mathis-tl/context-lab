"""Tests de lab.quota_probe. Faux transport uniquement : aucun appel réseau, aucune clé réelle."""

import json

from lab import quota_probe as qp

CLE_FACTICE = "CLE-FACTICE-NE-PAS-UTILISER-0123456789"

CORPS_OK = json.dumps(
    {
        "candidates": [],
        "usageMetadata": {"promptTokenCount": 12, "candidatesTokenCount": 2, "totalTokenCount": 14},
    }
)

CONFIG_TEST = {"identifiant": "modele-test", "url_base": "https://exemple.invalid/v1beta", "rpm": 15}

LISTING_COMPLET = {
    "models": [
        {"name": "models/gemini-3.1-flash-lite", "supportedGenerationMethods": ["generateContent", "countTokens"]},
        {"name": "models/gemma-4-31b-it", "supportedGenerationMethods": ["generateContent"]},
    ]
}


def horloge_pas(pas):
    """Horloge simulée : chaque lecture avance le temps de `pas` secondes."""
    temps = [0.0]

    def lire():
        temps[0] += pas
        return temps[0]

    return lire


def envoi_sequence(reponses):
    """Renvoie une par une les réponses données (la dernière se répète), et compte les envois."""
    compte = []

    def envoi():
        compte.append(True)
        return reponses[min(len(compte), len(reponses)) - 1]

    envoi.compte = compte
    return envoi


class FauxAPI:
    """Faux transport : GET renvoie la liste donnée, POST renvoie une génération. Garde la trace des appels."""

    def __init__(self, listing=LISTING_COMPLET, statut_liste=200, corps_liste=None, statut_generation=200):
        self.listing = listing
        self.statut_liste = statut_liste
        self.corps_liste = corps_liste
        self.statut_generation = statut_generation
        self.appels = []

    def __call__(self, methode, url, corps):
        self.appels.append((methode, url))
        if methode == "GET":
            texte = self.corps_liste if self.corps_liste is not None else json.dumps(self.listing)
            return qp.Reponse(self.statut_liste, {}, texte)
        return qp.Reponse(self.statut_generation, {}, CORPS_OK)


def sans_pause(_secondes):
    return None


# --- build_plan ---


def test_build_plan_totaux_exacts():
    plan = qp.build_plan({"agent": CONFIG_TEST, "juge": CONFIG_TEST}, 20)
    assert plan["par_modele"]["agent"]["calls"] == 20
    assert plan["par_modele"]["juge"]["calls"] == 20
    assert plan["total_calls"] == 41  # 40 générations + 1 appel de liste des modèles
    assert plan["total_estimated_tokens"] == 40 * qp.TOKENS_ESTIMES_PAR_APPEL


def test_build_plan_liste_vide_totaux_a_zero():
    plan = qp.build_plan({}, 20)
    assert plan["total_calls"] == 0
    assert plan["total_estimated_tokens"] == 0
    assert plan["par_modele"] == {}


# --- check_budget ---


def test_check_budget_refuse_au_dessus_du_plafond():
    plan = qp.build_plan({"agent": CONFIG_TEST, "juge": CONFIG_TEST}, 20)
    assert qp.check_budget(plan, 40) is False


def test_check_budget_accepte_egal_au_plafond():
    plan = qp.build_plan({"agent": CONFIG_TEST, "juge": CONFIG_TEST}, 20)
    assert qp.check_budget(plan, 41) is True


# --- check_models ---


def test_check_models_identifiant_present():
    resultat = qp.check_models(LISTING_COMPLET, {"juge": {"identifiant": "gemma-4-31b-it"}})
    assert resultat["juge"]["statut"] == "ok"


def test_check_models_identifiant_absent_propose_noms_proches():
    resultat = qp.check_models(LISTING_COMPLET, {"juge": {"identifiant": "gemma-4-31b"}})
    assert resultat["juge"]["statut"] == "introuvable"
    assert "gemma-4-31b-it" in resultat["juge"]["proches"]


def test_check_models_sans_generate_content_refuse():
    listing = {"models": [{"name": "models/text-embedding-x", "supportedGenerationMethods": ["embedContent"]}]}
    resultat = qp.check_models(listing, {"emb": {"identifiant": "text-embedding-x"}})
    assert resultat["emb"]["statut"] == "sans_generate_content"


# --- extract_quota_headers ---


def test_extract_quota_headers_garde_seulement_les_bons():
    entrees = {
        "X-RateLimit-Limit": "15",
        "Retry-After": "4",
        "Content-Type": "application/json",
        "x-goog-request-id": "abc",
        "RATELIMIT-Remaining": "3",
    }
    resultat = qp.extract_quota_headers(entrees)
    assert set(resultat) == {"x-ratelimit-limit", "retry-after", "ratelimit-remaining"}
    assert resultat["retry-after"] == "4"


def test_extract_quota_headers_aucun_en_tete_donne_dictionnaire_vide():
    assert qp.extract_quota_headers({"Content-Type": "application/json"}) == {}


# --- call_with_retry ---


def test_call_with_retry_429_puis_200():
    envoi = envoi_sequence([qp.Reponse(429, {}, ""), qp.Reponse(200, {}, CORPS_OK)])
    sommeil = []
    resultat = qp.call_with_retry(envoi, 3, sommeil.append)
    assert resultat["statut"] == "ok"
    assert resultat["essais"] == 2
    assert resultat["nb_429"] == 1


def test_call_with_retry_429_sur_tous_les_essais_echec_429():
    envoi = envoi_sequence([qp.Reponse(429, {}, "")])
    resultat = qp.call_with_retry(envoi, 3, sans_pause)
    assert resultat["statut"] == "echec_429"
    assert resultat["nb_429"] == 4
    assert resultat["essais"] == 4


def test_call_with_retry_respecte_retry_after():
    envoi = envoi_sequence(
        [qp.Reponse(429, {"Retry-After": "7"}, ""), qp.Reponse(200, {}, CORPS_OK)]
    )
    sommeil = []
    qp.call_with_retry(envoi, 3, sommeil.append)
    assert sommeil == [7.0]


# --- pause et run_model ---


def test_pause_secondes_arrondie_au_superieur():
    assert qp.pause_secondes(15) == 4
    assert qp.pause_secondes(30) == 2
    assert qp.pause_secondes(7) == 9  # 60 / 7 = 8,57 -> 9


def test_run_model_20_mesures_15_pauses_puis_rafale():
    appels = []

    def envoi(methode, url, corps):
        appels.append(url)
        return qp.Reponse(200, {}, CORPS_OK)

    pauses = []
    resultat = qp.run_model("agent", CONFIG_TEST, envoi, pauses.append, horloge_pas(0.01))
    assert len(resultat["appels"]) == 20
    assert len(appels) == 20
    assert pauses == [4] * 15
    phases = [a["phase"] for a in resultat["appels"]]
    assert phases == ["espacee"] * 15 + ["rafale"] * 5


def test_run_model_reponse_illisible_ne_s_arrete_pas():
    def envoi(methode, url, corps):
        return qp.Reponse(200, {}, "pas du json")

    resultat = qp.run_model("agent", CONFIG_TEST, envoi, sans_pause, horloge_pas(0.01))
    assert len(resultat["appels"]) == 20
    assert all(a["lisible"] is False for a in resultat["appels"])


def test_run_model_limite_de_temps_arrete_les_appels():
    envoyes = []

    def envoi(methode, url, corps):
        envoyes.append(url)
        return qp.Reponse(200, {}, CORPS_OK)

    resultat = qp.run_model("agent", CONFIG_TEST, envoi, sans_pause, horloge_pas(1.0), limite=5.0)
    statuts = [a["statut"] for a in resultat["appels"]]
    assert "non_executee_delai" in statuts
    assert len(envoyes) < 20
    assert len(envoyes) + statuts.count("non_executee_delai") == 20


# --- render_summary ---


def test_render_summary_sans_429_et_sans_en_tete_le_dit():
    def envoi(methode, url, corps):
        return qp.Reponse(200, {}, CORPS_OK)

    resultat = qp.run_model("agent", CONFIG_TEST, envoi, sans_pause, horloge_pas(0.01))
    texte = qp.render_summary(
        {"liste": {"statut": "ok", "code_http": 200}, "modeles": {"agent": resultat}, "avertissements": []}
    )
    assert "Aucun 429" in texte
    assert "aucun en-tête de quota reçu" in texte


def test_render_summary_identifiant_introuvable():
    texte = qp.render_summary(
        {
            "liste": {"statut": "ok", "code_http": 200},
            "modeles": {
                "juge": {
                    "modele": "juge",
                    "identifiant": "gemma-4-31b",
                    "statut": "identifiant introuvable",
                    "proches": ["gemma-4-31b-it"],
                    "appels": [],
                }
            },
            "avertissements": [],
        }
    )
    assert "identifiant introuvable" in texte
    assert "gemma-4-31b-it" in texte


# --- main : budget, identifiants, secrets ---


def test_main_refus_de_budget_aucun_appel(tmp_path):
    faux = FauxAPI()
    code = qp.main(
        ["--max-calls", "10", "--out", str(tmp_path / "q.json")],
        send=faux,
        sleep=sans_pause,
        clock=horloge_pas(0.01),
        env={"GEMINI_API_KEY": CLE_FACTICE},
    )
    assert code == 2
    assert faux.appels == []


def test_main_identifiant_introuvable_pas_d_appel_de_generation(tmp_path):
    listing = {"models": [{"name": "models/gemini-3.1-flash-lite", "supportedGenerationMethods": ["generateContent"]}]}
    faux = FauxAPI(listing=listing)
    sortie = tmp_path / "q.json"
    code = qp.main(
        ["--out", str(sortie)],
        send=faux,
        sleep=sans_pause,
        clock=horloge_pas(0.01),
        env={"GEMINI_API_KEY": CLE_FACTICE},
    )
    generations = [url for methode, url in faux.appels if methode == "POST"]
    assert len(generations) == 20
    assert all("gemma" not in url for url in generations)
    assert code == 0
    donnees = json.loads(sortie.read_text(encoding="utf-8"))
    assert donnees["modeles"]["juge"]["statut"] == "identifiant introuvable"


def test_aucune_valeur_de_secret_dans_les_sorties(tmp_path, capsys):
    resume = tmp_path / "resume.md"
    env = {"GEMINI_API_KEY": CLE_FACTICE, "GITHUB_STEP_SUMMARY": str(resume)}

    # Cas 1 : la liste renvoie une erreur qui recopie la clé dans son texte.
    sortie1 = tmp_path / "q1.json"
    faux1 = FauxAPI(statut_liste=403, corps_liste=f"erreur : clé {CLE_FACTICE} refusée")
    code1 = qp.main(["--out", str(sortie1)], send=faux1, sleep=sans_pause, clock=horloge_pas(0.01), env=env)
    assert code1 == 1
    assert [m for m, _ in faux1.appels] == ["GET"]  # aucune génération après une liste en échec

    # Cas 2 : tout se passe bien.
    sortie2 = tmp_path / "q2.json"
    faux2 = FauxAPI()
    qp.main(["--out", str(sortie2)], send=faux2, sleep=sans_pause, clock=horloge_pas(0.01), env=env)

    sorties = capsys.readouterr()
    textes = [sorties.out, sorties.err, resume.read_text(encoding="utf-8")]
    for chemin in (sortie1, sortie2):
        textes.append(chemin.read_text(encoding="utf-8"))
    for texte in textes:
        assert CLE_FACTICE not in texte


def test_transport_reel_envoie_la_cle_et_ne_la_recopie_pas(tmp_path, monkeypatch, capsys):
    import io
    import urllib.error

    vus = []

    def faux_urlopen(requete, timeout):
        vus.append(requete.get_header("X-goog-api-key"))
        corps_erreur = io.BytesIO(f"erreur : clé {CLE_FACTICE} refusée".encode())
        raise urllib.error.HTTPError(requete.full_url, 403, "Forbidden", {}, corps_erreur)

    monkeypatch.setattr(qp.urllib.request, "urlopen", faux_urlopen)
    resume = tmp_path / "resume.md"
    sortie = tmp_path / "q.json"
    code = qp.main(
        ["--out", str(sortie)],
        sleep=sans_pause,
        clock=horloge_pas(0.01),
        env={"GEMINI_API_KEY": CLE_FACTICE, "GITHUB_STEP_SUMMARY": str(resume)},
    )
    assert vus == [CLE_FACTICE]  # la clé part dans l'en-tête, et nulle part ailleurs
    assert code == 1
    sorties = capsys.readouterr()
    for texte in (sorties.out, sorties.err, resume.read_text(encoding="utf-8"), sortie.read_text(encoding="utf-8")):
        assert CLE_FACTICE not in texte


def test_transport_masque_la_cle_dans_le_corps_d_erreur():
    """H2 : transport_gemini lit le corps d'erreur HTTP, masque la clé et tronque à 300 caractères."""
    import http.server
    import threading

    corps_brut = (f"erreur serveur : clé {CLE_FACTICE} invalide. " + ("z" * 400)).encode("utf-8")

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            self.rfile.read(length)
            self.send_response(503)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(corps_brut)

        def log_message(self, format, *args):
            return

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        send = qp.transport_gemini(CLE_FACTICE)
        rep = send("POST", f"http://127.0.0.1:{port}/v1beta/models/m:generateContent", b"{}")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)

    assert rep.status == 503
    assert CLE_FACTICE not in rep.corps
    assert "***" in rep.corps
    assert len(rep.corps) <= 300
