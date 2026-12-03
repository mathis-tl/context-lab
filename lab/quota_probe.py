"""Sonde de quotas : mesure les en-têtes de quota, les 429 et la latence de deux modèles Gemini.

Usage : python -m lab.quota_probe --max-calls N --out results/quota-probe.json
Ordre d'exécution : plan et budget affichés, refus si le plafond est dépassé, puis GET /models
(identifiants vérifiés), puis 20 appels par modèle vérifié (15 espacés, 5 en rafale).
"""

from __future__ import annotations

import argparse
import difflib
import json
import math
import os
import statistics
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

# Un seul fournisseur pour l'instant (option D). Changer de fournisseur = modifier cette ligne et MODELS.
URL_BASE_FOURNISSEUR = "https://generativelanguage.googleapis.com/v1beta"
NOM_SECRET = "GEMINI_API_KEY"

# Une entrée par modèle. Valeurs : section 7 de docs/stack.md (limites lues dans la console AI Studio).
MODELS = {
    "agent": {
        "role": "agent",
        "identifiant": "gemini-3.1-flash-lite",
        "url_base": URL_BASE_FOURNISSEUR,
        "rpm": 15,
        "rpd": 500,
        "tpm": 250_000,
    },
    "juge": {
        "role": "juge",
        # CANDIDAT NON VERIFIE : l'identifiant exact de Gemma 4 31B n'est pas connu. Le probe le verifie via GET /models.
        "identifiant": "gemma-4-31b-it",
        "url_base": URL_BASE_FOURNISSEUR,
        "rpm": 30,
        "rpd": 14400,
        "tpm": 16000,
    },
}

CALLS_PAR_MODELE = 20
APPELS_ESPACES = 15  # les 5 derniers sont envoyés en rafale, sans pause
MAX_RETRIES_429 = 3
ATTENTE_429_DEFAUT_S = 5.0  # utilisée si la réponse 429 n'a pas de Retry-After exploitable
DUREE_MAX_S = 600  # la sonde s'arrête d'elle-même après 10 minutes
TIMEOUT_HTTP_S = 60
PROMPT = "Réponds uniquement par le mot : ok."
SORTIE_MAX = 16  # max_tokens des appels de génération
# Estimations (non mesurées) : une phrase de consigne, et la sortie au maximum.
ENTREE_ESTIMEE_PAR_APPEL = 40
TOKENS_ESTIMES_PAR_APPEL = ENTREE_ESTIMEE_PAR_APPEL + SORTIE_MAX


@dataclass
class Reponse:
    """Réponse HTTP minimale : code, en-têtes (noms en minuscules) et corps texte.

    Entrée : status (entier, 0 si erreur réseau), en_tetes (dict), corps (texte, "" si absent).
    Sortie : instance immuable utilisée par tout le module.
    """

    status: int
    en_tetes: dict
    corps: str


def pause_secondes(rpm: int) -> int:
    """Calcule la pause entre deux appels espacés à partir de la limite par minute.

    Entrée : rpm, requêtes par minute, entier strictement positif (ex. 15 ou 30).
    Comment : 60 / rpm, arrondi au supérieur. Avec 15 RPM : 60 / 15 = 4 s. Avec 7 RPM : 60 / 7 = 8,57 -> 9 s.
    Sortie : entier de secondes, toujours >= 1.
    Piège : rpm = 0 lève ZeroDivisionError ; une limite non entière est arrondie vers le haut, donc la pause est un peu plus longue que nécessaire.
    """
    return math.ceil(60 / rpm)


def build_plan(models: dict, calls_per_model: int) -> dict:
    """Calcule les appels et les jetons estimés prévus pour chaque modèle, avant tout envoi.

    Entrée : models, dict nom -> configuration (contient « identifiant ») ; calls_per_model, entier >= 0 (20 dans la spec).
    Comment : chaque modèle reçoit calls_per_model appels de génération, dont le coût estimé vaut calls × TOKENS_ESTIMES_PAR_APPEL.
    S'il y a au moins un modèle, l'appel de liste GET /models compte pour 1 appel (sans jetons).
    Exemple : 2 modèles × 20 appels -> 40 générations + 1 liste = 41 appels.
    Sortie : {"par_modele": {nom: {"calls", "estimated_tokens"}}, "appels_liste", "total_calls", "total_estimated_tokens"}. Les jetons sont une ESTIMATION.
    Piège : les nouveaux essais après un 429 (jusqu'à 3 par appel) ne sont pas dans ce total : le plafond est prévu, pas garanti.
    """
    par_modele = {
        nom: {"calls": calls_per_model, "estimated_tokens": calls_per_model * TOKENS_ESTIMES_PAR_APPEL}
        for nom in models
    }
    appels_liste = 1 if models else 0
    total_calls = appels_liste + sum(v["calls"] for v in par_modele.values())
    total_tokens = sum(v["estimated_tokens"] for v in par_modele.values())
    return {
        "par_modele": par_modele,
        "appels_liste": appels_liste,
        "total_calls": total_calls,
        "total_estimated_tokens": total_tokens,
    }


def check_budget(plan: dict, max_calls: int) -> bool:
    """Décide si le plan respecte le plafond d'appels ; sans appel réseau.

    Entrée : plan, sortie de build_plan ; max_calls, entier >= 0 (50 par défaut).
    Comment : compare plan["total_calls"] à max_calls. Un total égal au plafond est accepté.
    Sortie : True si total_calls <= max_calls, sinon False.
    Piège : ce garde-fou ne regarde pas total_estimated_tokens ; le plafond porte sur les appels seulement.
    """
    return plan["total_calls"] <= max_calls


def check_models(listing: dict, models: dict) -> dict:
    """Vérifie que chaque identifiant configuré existe dans la liste de l'API et supporte generateContent.

    Entrée : listing, corps JSON de GET /models ({"models": [{"name": "models/x", "supportedGenerationMethods": [...]}]}) ;
    models, dict nom -> configuration (« identifiant »).
    Comment : on retire le préfixe « models/ » des noms listés. Un identifiant absent donne « introuvable » et les 3 noms les plus proches (difflib).
    Un identifiant présent sans generateContent donne « sans_generate_content ».
    Sortie : dict nom -> {"statut": "ok" | "introuvable" | "sans_generate_content", "proches": [noms]}.
    Piège : une liste paginée (nextPageToken) peut faire sembler « introuvable » un modèle qui existe sur une autre page ; main le signale en avertissement.
    """
    methodes = {}
    for entree in listing.get("models", []):
        nom = entree.get("name", "").removeprefix("models/")
        methodes[nom] = entree.get("supportedGenerationMethods", [])
    noms_listes = sorted(methodes)
    resultat = {}
    for nom, config in models.items():
        identifiant = config["identifiant"]
        if identifiant not in methodes:
            proches = difflib.get_close_matches(identifiant, noms_listes, n=3, cutoff=0.5)
            resultat[nom] = {"statut": "introuvable", "proches": proches}
        elif "generateContent" not in methodes[identifiant]:
            resultat[nom] = {"statut": "sans_generate_content", "proches": []}
        else:
            resultat[nom] = {"statut": "ok", "proches": []}
    return resultat


def extract_quota_headers(headers: dict) -> dict:
    """Garde les seuls en-têtes liés aux quotas (nom contenant « ratelimit » ou « retry-after »).

    Entrée : headers, dict nom d'en-tête -> valeur texte, dans n'importe quelle casse.
    Comment : on met chaque nom en minuscules et on garde ceux qui contiennent « ratelimit » ou « retry-after ».
    Sortie : dict {nom en minuscules: valeur} ; dict vide si aucun en-tête de quota.
    Piège : les en-têtes de quota de Gemini ne sont pas documentés : une réponse sans en-tête n'est pas une erreur.
    """
    sortie = {}
    for nom, valeur in headers.items():
        minuscule = nom.lower()
        if "ratelimit" in minuscule or "retry-after" in minuscule:
            sortie[minuscule] = valeur
    return sortie


def attente_retry_after(en_tetes: dict) -> float:
    """Lit la pause demandée par le serveur après un 429.

    Entrée : en_tetes, dict de la réponse 429 (nom d'en-tête dans n'importe quelle casse).
    Comment : lit « retry-after » comme nombre de secondes. Si absent, non numérique ou négatif, prend ATTENTE_429_DEFAUT_S.
    Sortie : float, secondes à attendre.
    Piège : Retry-After peut aussi être une date HTTP ; cette fonction ne la lit pas et utilise la valeur par défaut.
    """
    brut = next((valeur for nom, valeur in en_tetes.items() if nom.lower() == "retry-after"), None)
    try:
        valeur = float(brut)
    except (TypeError, ValueError):
        return ATTENTE_429_DEFAUT_S
    return valeur if valeur >= 0 else ATTENTE_429_DEFAUT_S


def call_with_retry(send: Callable[[], Reponse], max_retries: int, sleep: Callable[[float], None]) -> dict:
    """Exécute un appel, et le refait après chaque 429, au plus max_retries fois.

    Entrée : send, fonction sans argument qui fait UNE tentative et renvoie une Reponse ; max_retries, entier >= 0 (3) ;
    sleep, fonction qui attend un nombre de secondes (injectée pour les tests).
    Comment : à chaque 429, on note le compte, puis on attend Retry-After (ou la valeur par défaut) et on réessaie.
    Après le dernier 429 autorisé, l'appel est marqué « echec_429 ».
    Avec max_retries = 3, un appel fait au plus 1 + 3 = 4 tentatives.
    Sortie : dict {"statut": "ok" | "echec_429" | "erreur_http" | "erreur_reseau", "essais", "nb_429", "reponse": Reponse}.
    Piège : statut 0 (erreur réseau) ne se réessaie pas ; les 429 se comptent même quand l'appel finit en succès.
    """
    nb_429 = 0
    essais = 0
    while True:
        essais += 1
        reponse = send()
        if reponse.status == 429:
            nb_429 += 1
            if essais > max_retries:
                return {"statut": "echec_429", "essais": essais, "nb_429": nb_429, "reponse": reponse}
            sleep(attente_retry_after(reponse.en_tetes))
            continue
        if reponse.status == 0:
            statut = "erreur_reseau"
        elif 200 <= reponse.status < 300:
            statut = "ok"
        else:
            statut = "erreur_http"
        return {"statut": statut, "essais": essais, "nb_429": nb_429, "reponse": reponse}


def extract_tokens(corps: str) -> dict | None:
    """Lit les compteurs de jetons renvoyés par l'API dans usageMetadata.

    Entrée : corps, texte JSON brut d'une réponse de génération.
    Comment : on lit usageMetadata ; promptTokenCount -> « entree », candidatesTokenCount -> « sortie »,
    totalTokenCount -> « total », et thoughtsTokenCount -> « raisonnement » s'il existe.
    Sortie : dict des compteurs présents, ou None si le JSON est illisible ou sans usageMetadata.
    Piège : un modèle sans raisonnement n'envoie pas thoughtsTokenCount : la clé est alors absente, ce n'est pas une erreur.
    """
    try:
        donnees = json.loads(corps)
    except (TypeError, ValueError):
        return None
    usage = donnees.get("usageMetadata") if isinstance(donnees, dict) else None
    if not isinstance(usage, dict):
        return None
    correspondances = {
        "promptTokenCount": "entree",
        "candidatesTokenCount": "sortie",
        "totalTokenCount": "total",
        "thoughtsTokenCount": "raisonnement",
    }
    return {cle: usage[brut] for brut, cle in correspondances.items() if brut in usage}


def _un_appel(
    send: Callable[[str, str, bytes | None], Reponse],
    url: str,
    corps: bytes,
    sleep: Callable[[float], None],
    clock: Callable[[], float],
    rang: int,
    phase: str,
) -> dict:
    """Mesure un appel de génération (avec ses 429) et renvoie sa fiche.

    Entrée : send, transport ("POST", url, corps) -> Reponse ; url et corps, déjà construits ; sleep et clock, injectés ;
    rang, numéro de l'appel (1 à 20) ; phase, « espacee » ou « rafale ».
    Comment : la latence mesure la dernière tentative HTTP (pas les pauses de réessai). Les jetons ne sont lus que si le statut est 200.
    Sortie : dict {rang, phase, statut, code_http, essais, nb_429, latence_ms, en_tetes_quota, lisible, tokens}.
    lisible vaut True ou False pour un 200 ; None pour une réponse d'erreur.
    Piège : aucun corps de réponse n'est conservé, pour ne rien écrire qui puisse contenir un secret.
    """
    derniere = {"ms": 0.0}

    def tentative() -> Reponse:
        debut = clock()
        reponse = send("POST", url, corps)
        derniere["ms"] = (clock() - debut) * 1000
        return reponse

    issue = call_with_retry(tentative, MAX_RETRIES_429, sleep)
    reponse = issue["reponse"]
    tokens = extract_tokens(reponse.corps) if reponse.status == 200 else None
    return {
        "rang": rang,
        "phase": phase,
        "statut": issue["statut"],
        "code_http": reponse.status,
        "essais": issue["essais"],
        "nb_429": issue["nb_429"],
        "latence_ms": round(derniere["ms"], 1),
        "en_tetes_quota": extract_quota_headers(reponse.en_tetes),
        "lisible": (tokens is not None) if reponse.status == 200 else None,
        "tokens": tokens,
    }


def run_model(
    name: str,
    config: dict,
    send: Callable[[str, str, bytes | None], Reponse],
    sleep: Callable[[float], None],
    clock: Callable[[], float],
    limite: float | None = None,
) -> dict:
    """Envoie les 20 appels d'un modèle : 15 espacés (pause selon le RPM), puis 5 en rafale.

    Entrée : name, nom du modèle (« agent » ou « juge ») ; config, entrée de MODELS (identifiant, url_base, rpm) ;
    send, transport ; sleep et clock, injectés ; limite, instant absolu de clock() au-delà duquel on n'envoie plus rien (None = pas de limite).
    Comment : chaque appel espacé est suivi d'une pause de pause_secondes(rpm). Les appels de rafale n'ont aucune pause.
    Si la limite de temps est atteinte, les appels restants sont notés « non_executee_delai » et ne partent pas.
    Sortie : {"modele", "identifiant", "statut": "execute", "appels": [20 fiches de _un_appel ou de non-exécution]}.
    Piège : les pauses de réessai après 429 ne sont pas bornées par la limite : une Retry-After très longue peut dépasser les 10 minutes.
    """
    url = f"{config['url_base']}/models/{config['identifiant']}:generateContent"
    corps = json.dumps(
        {
            "contents": [{"parts": [{"text": PROMPT}]}],
            "generationConfig": {"maxOutputTokens": SORTIE_MAX},
        },
        ensure_ascii=False,
    ).encode("utf-8")
    pause = pause_secondes(config["rpm"])
    appels = []
    for rang in range(1, CALLS_PAR_MODELE + 1):
        phase = "espacee" if rang <= APPELS_ESPACES else "rafale"
        if limite is not None and clock() >= limite:
            appels.append({"rang": rang, "phase": phase, "statut": "non_executee_delai"})
            continue
        appels.append(_un_appel(send, url, corps, sleep, clock, rang, phase))
        if phase == "espacee":
            sleep(pause)
    return {"modele": name, "identifiant": config["identifiant"], "statut": "execute", "appels": appels}


def _mediane_et_max(valeurs: list[float]) -> str:
    """Formate la médiane et le maximum d'une liste de latences, ou « aucune mesure »."""
    if not valeurs:
        return "aucune mesure"
    return f"médiane {statistics.median(valeurs):.1f} ms, maximale {max(valeurs):.1f} ms"


def render_summary(results: dict) -> str:
    """Rédige le résumé Markdown destiné à $GITHUB_STEP_SUMMARY.

    Entrée : results, dict {"liste": {"statut", "code_http"}, "modeles": {nom: résultat de run_model ou statut d'exclusion},
    "avertissements": [texte], "arret_delai": bool (facultatif)}.
    Comment : pour chaque modèle exécuté, on compte les appels, les 429, les échecs 429, les réponses illisibles, la latence (médiane et maximale) et les en-têtes de quota vus.
    Un modèle non exécuté affiche son statut et ses noms proches, avec 0 appel.
    Sortie : texte Markdown, une section par modèle.
    Piège : le texte n'a jamais de valeur de clé : seules les fiches de mesure sont lues.
    """
    liste = results["liste"]
    lignes = [
        "## Quota probe (M0b)",
        "",
        f"Appel de liste des modèles : {liste['statut']} (HTTP {liste.get('code_http', 'n/a')}).",
    ]
    for avertissement in results.get("avertissements", []):
        lignes.append(f"Avertissement : {avertissement}")
    if results.get("arret_delai"):
        lignes.append("Arrêt : limite de 10 minutes atteinte, appels restants non envoyés.")
    for nom, modele in results["modeles"].items():
        lignes += ["", f"### {nom} : `{modele['identifiant']}`", ""]
        if modele["statut"] != "execute":
            lignes.append(f"Statut : {modele['statut']}. 0 appel envoyé.")
            if modele.get("proches"):
                lignes.append(f"Noms proches dans la liste : {', '.join(modele['proches'])}.")
            continue
        appels = modele["appels"]
        envoyes = [a for a in appels if a["statut"] != "non_executee_delai"]
        tentatives = sum(a["essais"] for a in envoyes)
        nb_429 = sum(a["nb_429"] for a in appels)
        echecs = sum(1 for a in appels if a["statut"] == "echec_429")
        illisibles = sum(1 for a in appels if a["lisible"] is False)
        latences = [a["latence_ms"] for a in envoyes if a["code_http"] != 0]
        en_tetes = sorted({cle for a in appels for cle in a["en_tetes_quota"]})
        lignes += [
            f"- Appels : {len(envoyes)} sur {len(appels)} prévus ; tentatives HTTP : {tentatives}.",
            f"- 429 reçus : {nb_429}." if nb_429 else "- Aucun 429 reçu.",
            f"- Appels en échec 429 (après les réessais) : {echecs}.",
            f"- Réponses illisibles : {illisibles}.",
            f"- Latence : {_mediane_et_max(latences)}.",
            (
                f"- En-têtes de quota vus : {', '.join(en_tetes)}."
                if en_tetes
                else "- En-têtes de quota vus : aucun en-tête de quota reçu."
            ),
        ]
    return "\n".join(lignes) + "\n"


def _en_tetes_minuscules(en_tetes) -> dict:
    """Convertit les en-têtes d'une réponse urllib en dict aux noms en minuscules."""
    return {nom.lower(): valeur for nom, valeur in en_tetes.items()}


def transport_gemini(cle: str) -> Callable[[str, str, bytes | None], Reponse]:
    """Construit le transport HTTP réel (urllib) ; la clé ne sort jamais de cette fonction.

    Entrée : cle, valeur du secret GEMINI_API_KEY (chaîne non vide ; jamais affichée ni journalisée).
    Comment : chaque appel envoie la clé dans l'en-tête x-goog-api-key, avec un délai de 60 s.
    Une erreur HTTP devient une Reponse avec son code et son corps lu en UTF-8 (remplacement des
    octets invalides), toute occurrence de la clé masquée par « *** » puis tronqué à 300 caractères.
    Une erreur réseau devient statut 0.
    Sortie : fonction send(methode, url, corps) -> Reponse.
    Piège : le corps d'erreur est tronqué à 300 caractères ; ne jamais lever la restriction de masquage.
    """

    def envoyer(methode: str, url: str, corps: bytes | None) -> Reponse:
        requete = urllib.request.Request(
            url,
            data=corps,
            method=methode,
            headers={"x-goog-api-key": cle, "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(requete, timeout=TIMEOUT_HTTP_S) as reponse:
                texte = reponse.read().decode("utf-8", errors="replace")
                return Reponse(reponse.status, _en_tetes_minuscules(reponse.headers), texte)
        except urllib.error.HTTPError as erreur:
            brut = erreur.read().decode("utf-8", errors="replace")
            if cle:
                brut = brut.replace(cle, "***")
            return Reponse(erreur.code, _en_tetes_minuscules(erreur.headers), brut[:300])
        except OSError:
            return Reponse(0, {}, "")

    return envoyer


def _lire_arguments(argv: list[str] | None) -> argparse.Namespace:
    """Lit les options de la ligne de commande.

    Entrée : argv, liste d'arguments (None = sys.argv).
    Comment : --max-calls (défaut 50) plafonne le nombre d'appels prévus ; --out (défaut results/quota-probe.json) reçoit le JSON.
    Sortie : Namespace avec max_calls et out.
    Piège : un --max-calls négatif n'est pas refusé ici ; il fait échouer check_budget.
    """
    analyseur = argparse.ArgumentParser(description="Sonde de quotas Gemini (M0b).")
    analyseur.add_argument("--max-calls", type=int, default=50, help="plafond d'appels prévus (défaut 50)")
    analyseur.add_argument("--out", default="results/quota-probe.json", help="fichier JSON des mesures")
    return analyseur.parse_args(argv)


def _ecrire_sorties(resultats: dict, sortie: str, env: dict) -> None:
    """Écrit le JSON des mesures, puis le résumé (GITHUB_STEP_SUMMARY ou sortie standard).

    Entrée : resultats, dict de main ; sortie, chemin du JSON ; env, environnement (pour GITHUB_STEP_SUMMARY).
    Comment : crée le dossier parent du JSON, écrit le JSON en UTF-8, puis ajoute le résumé au fichier GITHUB_STEP_SUMMARY s'il existe, sinon l'affiche.
    Sortie : rien (effets de bord : fichiers, affichage).
    Piège : le JSON ne contient aucune valeur de clé ni aucun corps de réponse.
    """
    chemin = Path(sortie)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(resultats, ensure_ascii=False, indent=2), encoding="utf-8")
    texte = render_summary(resultats)
    resume = env.get("GITHUB_STEP_SUMMARY")
    if resume:
        with open(resume, "a", encoding="utf-8") as fichier:
            fichier.write(texte)
    else:
        print(texte)


def main(argv=None, *, send=None, sleep=time.sleep, clock=time.monotonic, env=None) -> int:
    """Point d'entrée : budget, vérification des identifiants, mesures, écriture des sorties.

    Entrée : argv, arguments de ligne de commande ; send, transport (None = transport Gemini réel, qui exige GEMINI_API_KEY) ;
    sleep et clock, injectés pour les tests ; env, environnement (None = os.environ).
    Comment : 1) affiche le plan avec la mention « estimation » ; 2) refuse (code 2, aucun appel) si le total dépasse --max-calls ;
    3) GET /models ; si la liste échoue, aucun appel de génération (code 1) ; 4) run_model pour chaque identifiant trouvé, les autres sont notés sans appel ;
    5) écrit JSON et résumé. Code 0 quand la sonde est allée au bout (même avec des 429).
    Sortie : code de sortie entier (0 réussite, 1 liste en échec ou clé absente, 2 budget refusé).
    Piège : la limite de 10 minutes est comptée depuis le début de main ; les pauses de réessai peuvent la dépasser.
    """
    args = _lire_arguments(argv)
    env = os.environ if env is None else env
    plan = build_plan(MODELS, CALLS_PAR_MODELE)

    print("Plan (jetons = ESTIMATION, non mesurés) :")
    for nom, info in plan["par_modele"].items():
        print(f"  {nom} : {info['calls']} appels, {info['estimated_tokens']} jetons estimés")
    print(f"  appel de liste GET /models : {plan['appels_liste']}")
    print(f"  total : {plan['total_calls']} appels prévus (plafond {args.max_calls})")
    if not check_budget(plan, args.max_calls):
        print("Refus : le total dépasse --max-calls. Aucun appel envoyé.")
        return 2

    if send is None:
        cle = env.get(NOM_SECRET)
        if not cle:
            print(f"Secret {NOM_SECRET} absent de l'environnement. Aucun appel envoyé.")
            return 1
        send = transport_gemini(cle)

    limite = clock() + DUREE_MAX_S
    resultats = {"plan": plan, "liste": {}, "modeles": {}, "avertissements": [], "arret_delai": False}

    reponse = send("GET", f"{URL_BASE_FOURNISSEUR}/models?pageSize=1000", None)
    listing = None
    if reponse.status == 200:
        try:
            listing = json.loads(reponse.corps)
        except ValueError:
            listing = None
    if listing is None:
        resultats["liste"] = {"statut": "erreur", "code_http": reponse.status}
        for nom, config in MODELS.items():
            resultats["modeles"][nom] = {
                "modele": nom,
                "identifiant": config["identifiant"],
                "statut": "non vérifié (liste en échec)",
                "proches": [],
                "appels": [],
            }
        _ecrire_sorties(resultats, args.out, env)
        print("Liste des modèles en échec : aucun appel de génération envoyé.")
        return 1

    resultats["liste"] = {"statut": "ok", "code_http": reponse.status}
    if listing.get("nextPageToken"):
        resultats["avertissements"].append("liste paginée : un identifiant absent peut exister sur une autre page.")

    verifications = check_models(listing, MODELS)
    libelles = {"introuvable": "identifiant introuvable", "sans_generate_content": "generateContent non supporté"}
    for nom, config in MODELS.items():
        verification = verifications[nom]
        if verification["statut"] != "ok":
            resultats["modeles"][nom] = {
                "modele": nom,
                "identifiant": config["identifiant"],
                "statut": libelles[verification["statut"]],
                "proches": verification["proches"],
                "appels": [],
            }
            continue
        modele = run_model(nom, config, send, sleep, clock, limite)
        if any(a["statut"] == "non_executee_delai" for a in modele["appels"]):
            resultats["arret_delai"] = True
        resultats["modeles"][nom] = modele

    _ecrire_sorties(resultats, args.out, env)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
