"""Génère une carte Obsidian du code Python : une note par module, plus Carte.md.

Lit les dossiers de code, extrait docstrings, fonctions et imports internes avec `ast`,
et écrit des notes Markdown (frontmatter `generated: true`) dans le vault.
Usage : python3 -I scripts/exploration/code_map.py [dossiers...] [--out DIR] [--root DIR] [--check]
"""
import argparse
import ast
import inspect
import re
import sys
from pathlib import Path

CHAMPS = ("Entrée", "Comment", "Sortie", "Piège")
RE_CHAMP = re.compile(r"^(Entrée|Comment|Sortie|Piège)\s*:\s*(.*)$")
SORTIE_DEFAUT = Path.home() / "Obsidian/Mathis/Projets/context-lab/Code"


def analyser_docstring(doc):
    """Découpe une docstring en rôle, texte libre et champs (Entrée, Comment, Sortie, Piège).

    Entrée : doc (str ou None), docstring brute.
    Comment : la première ligne est le rôle ; ensuite chaque ligne « Champ : ... » ouvre un
        champ, les lignes suivantes lui sont rattachées. Ce qui précède le premier champ est le texte libre.
    Sortie : tuple (role, libre, champs) ; role vaut None si pas de docstring, champs est un dict.
    """
    if not doc:
        return None, "", {}
    lignes = inspect.cleandoc(doc).splitlines()
    role = lignes[0].strip() if lignes else ""
    libre, champs, courant = [], {}, None
    for ligne in lignes[1:]:
        m = RE_CHAMP.match(ligne.strip())
        if m:
            courant = m.group(1)
            champs[courant] = [m.group(2)]
        elif courant:
            champs[courant].append(ligne.strip())
        else:
            libre.append(ligne)
    champs = {k: "\n".join(v).strip() for k, v in champs.items()}
    return role, "\n".join(libre).strip(), champs


def signature(noeud):
    """Reconstruit la ligne `def nom(args) -> retour` d'une fonction à partir de l'AST."""
    pre = "async def" if isinstance(noeud, ast.AsyncFunctionDef) else "def"
    ret = f" -> {ast.unparse(noeud.returns)}" if noeud.returns else ""
    return f"{pre} {noeud.name}({ast.unparse(noeud.args)}){ret}"


def fonctions(arbre):
    """Liste (nom_affiché, noeud) des fonctions de niveau module et des méthodes de classes."""
    res = []
    for n in arbre.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            res.append((n.name, n))
        elif isinstance(n, ast.ClassDef):
            for m in n.body:
                if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    res.append((f"{n.name}.{m.name}", m))
    return res


def retenues(arbre):
    """Fonctions à documenter : publiques, plus les privées qui ont une docstring."""
    out = []
    for nom, n in fonctions(arbre):
        publique = not n.name.startswith("_")
        if publique or ast.get_docstring(n):
            out.append((nom, n, publique))
    return out


def nom_dotted(chemin, racine):
    """Nom de module pointé (rag/chunking.py -> rag.chunking ; rag/__init__.py -> rag)."""
    parts = list(chemin.relative_to(racine).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def imports_internes(arbre, dotted, est_paquet, connus):
    """Noms pointés des modules du projet importés par ce module (résout les imports relatifs)."""
    trouves = set()
    base = dotted.split(".") if est_paquet else dotted.split(".")[:-1]
    for n in ast.walk(arbre):
        if isinstance(n, ast.Import):
            cibles = [a.name for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            if n.level:
                pref = base[: len(base) - (n.level - 1)] if n.level > 1 else base
                mod = ".".join(pref + ([n.module] if n.module else []))
            else:
                mod = n.module or ""
            cibles = [mod] + [f"{mod}.{a.name}" if mod else a.name for a in n.names]
        else:
            continue
        for c in cibles:
            if c in connus:
                trouves.add(c)
    return trouves


def champs_texte(champs, avec_piege=True):
    """Met en forme les champs d'une docstring, `(manquant)` si Entrée, Comment ou Sortie absent."""
    blocs = []
    for c in CHAMPS:
        if c == "Piège" and (not avec_piege or c not in champs):
            continue
        val = champs.get(c) or "(manquant)"
        blocs.append(f"{c} : " + val.replace("\n", "  \n"))
    return "\n\n".join(blocs)


def collecter(dossiers, racine):
    """Parcourt les dossiers et renvoie la liste des modules avec leurs données extraites."""
    mods = []
    for d in dossiers:
        for f in sorted((racine / d).rglob("*.py")):
            arbre = ast.parse(f.read_text(encoding="utf-8"), filename=str(f))
            role, libre, _ = analyser_docstring(ast.get_docstring(arbre, clean=False))
            mods.append({
                "chemin": f, "rel": f.relative_to(racine).as_posix(), "arbre": arbre,
                "dotted": nom_dotted(f, racine), "paquet": f.name == "__init__.py",
                "role": role, "libre": libre, "dossier": f.relative_to(racine).parts[0],
            })
    stems = [m["chemin"].stem for m in mods]
    for m in mods:  # nom de note : stem, préfixé du dossier parent en cas de doublon
        s = m["chemin"].stem
        m["note"] = s if stems.count(s) == 1 else f"{m['chemin'].parent.name}.{s}"
    return mods


def verifier(mods):
    """Liste les fonctions publiques sans docstring ou sans champ Comment."""
    pb = []
    for m in mods:
        for nom, n, publique in retenues(m["arbre"]):
            if not publique:
                continue
            _, _, champs = analyser_docstring(ast.get_docstring(n, clean=False))
            if not ast.get_docstring(n):
                pb.append(f"{m['rel']}:{n.lineno} {nom} : docstring manquante")
            elif not champs.get("Comment"):
                pb.append(f"{m['rel']}:{n.lineno} {nom} : champ Comment manquant")
    return pb


def rendre_notes(mods):
    """Construit {nom_de_fichier: contenu} pour chaque module et pour Carte.md."""
    par_dotted = {m["dotted"]: m for m in mods}
    imp = {m["note"]: sorted(
        {par_dotted[c]["note"] for c in imports_internes(m["arbre"], m["dotted"], m["paquet"], par_dotted)
         if par_dotted[c]["note"] != m["note"]}) for m in mods}
    inverse = {m["note"]: sorted(k for k, v in imp.items() if m["note"] in v) for m in mods}
    notes = {}
    for m in mods:
        l = ["---", "generated: true", f"path: {m['rel']}", "type: module", "---", "",
             f"# {m['note']}", "", "## Rôle", "", m["role"] or "(docstring manquante)"]
        if m["libre"]:
            l += ["", m["libre"]]
        liens = lambda ns: "\n".join(f"- [[{n}]]" for n in ns) or "(aucun)"
        l += ["", "## Importe", "", liens(imp[m["note"]]), "", "## Importé par", "", liens(inverse[m["note"]])]
        for nom, n, _ in retenues(m["arbre"]):
            role, libre, champs = analyser_docstring(ast.get_docstring(n, clean=False))
            l += ["", f"## {nom}", "", f"`{signature(n)}`", "", role or "(docstring manquante)"]
            if libre:
                l += ["", libre]
            l += ["", champs_texte(champs)]
        notes[f"{m['note']}.md"] = "\n".join(l).rstrip() + "\n"
    carte = ["---", "generated: true", "type: index", "---", "", "# Carte du code"]
    for d in sorted({m["dossier"] for m in mods}):
        carte += ["", f"## {d}", ""]
        carte += [f"- [[{m['note']}]] : {m['role'] or '(docstring manquante)'}"
                  for m in sorted(mods, key=lambda x: x["note"]) if m["dossier"] == d]
    notes["Carte.md"] = "\n".join(carte) + "\n"
    return notes


def est_generee(chemin):
    """Vrai si la note commence par un frontmatter contenant `generated: true`."""
    try:
        tete = chemin.read_text(encoding="utf-8").split("---")
    except OSError:
        return False
    return len(tete) > 2 and tete[0] == "" and re.search(r"^generated: true$", tete[1], re.M) is not None


def ecrire(notes, sortie):
    """Écrit les notes modifiées, supprime les notes générées orphelines, épargne les notes manuelles.

    Sortie : (écrites, supprimées, ignorées) comme listes de noms de fichiers.
    """
    sortie.mkdir(parents=True, exist_ok=True)
    ecrites, supprimees, ignorees = [], [], []
    for nom, contenu in notes.items():
        p = sortie / nom
        if p.exists() and not est_generee(p):
            ignorees.append(nom)  # note manuelle homonyme : jamais écrasée
        elif not p.exists() or p.read_text(encoding="utf-8") != contenu:
            p.write_text(contenu, encoding="utf-8")
            ecrites.append(nom)
    for p in sortie.glob("*.md"):
        if p.name not in notes and est_generee(p):
            p.unlink()
            supprimees.append(p.name)
    return ecrites, supprimees, ignorees


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("dossiers", nargs="*", default=["agent", "rag", "lab"])
    ap.add_argument("--out", type=Path, default=SORTIE_DEFAUT)
    ap.add_argument("--root", type=Path, default=Path.cwd())
    ap.add_argument("--check", action="store_true", help="liste les manques, n'écrit rien, exit 1 s'il y en a")
    a = ap.parse_args()
    racine = a.root.resolve()
    mods = collecter([d for d in a.dossiers if (racine / d).is_dir()], racine)
    if a.check:
        pb = verifier(mods)
        print("\n".join(pb) if pb else "OK : aucune fonction publique à corriger")
        sys.exit(1 if pb else 0)
    e, s, i = ecrire(rendre_notes(mods), a.out.expanduser())
    print(f"{len(mods)} modules ; écrites {len(e)}, supprimées {len(s)}, ignorées (manuelles) {len(i)}")


if __name__ == "__main__":
    main()
