"""Synchronise la documentation du dépôt vers le vault Obsidian local en zéro token.

Entrée : chemin du dossier cible dans Obsidian (--vault) et racine du dépôt (--root).
Comment : vérifie que le vault est accessible, régénère les notes de modules Python via
    code_map.py, puis copie docs/STATE.md, docs/PISTES_ABANDONNEES.md, docs/stack.md et
    docs/specs/*.md vers le vault en supprimant les specs supprimées du dépôt.
Sortie : code retour 0 dans tous les cas (ignore proprement si le vault est inaccessible
    dans un sandbox restreint).
Piège : ne touche jamais à Decisions.md ni à Sessions/ dans le vault Obsidian.
"""

import argparse
import sys
from pathlib import Path

ROOT_DEFAUT = Path(__file__).resolve().parent.parent
VAULT_DEFAUT = Path.home() / "Obsidian/Mathis/Projets/context-lab"


def _copier_si_diff(src: Path, dst: Path) -> bool:
    """Copie un fichier texte uniquement si son contenu a changé.

    Entrée : src (Path) fichier source ; dst (Path) fichier destination.
    Comment : compare les octets lus en UTF-8 avant d'écrire pour éviter les réécritures inutiles.
    Sortie : True si dst a été créé ou modifié, False sinon.
    """
    contenu = src.read_text(encoding="utf-8")
    if dst.exists() and dst.read_text(encoding="utf-8") == contenu:
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(contenu, encoding="utf-8")
    return True


def synchroniser_vault(racine: Path, vault: Path) -> int:
    """Met à jour Etat.md, Pistes-Abandonnees.md, Specs/ et Code/ dans le vault Obsidian.

    Entrée : racine (Path) racine du dépôt ; vault (Path) dossier du projet dans Obsidian.
    Comment : vérifie l'accès au dossier parent, appelle code_map pour Code/, copie STATE.md
        et PISTES_ABANDONNEES.md, puis synchronise docs/specs/*.md et docs/stack.md dans Specs/.
    Sortie : nombre de fichiers mis à jour ou supprimés dans le vault.
    Piège : l'import de code_map suppose que scripts/exploration/ existe sous racine.
    """
    try:
        parent = vault.parent
        if not parent.exists():
            print(f"sync_obsidian : dossier parent absent ({parent}), ignoré.")
            return 0
        vault.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        print(f"sync_obsidian : accès vault ignoré ({exc}).")
        return 0

    modifs = 0
    mapping_racine = {
        racine / "docs/STATE.md": vault / "Etat.md",
        racine / "docs/PISTES_ABANDONNEES.md": vault / "Pistes-Abandonnees.md",
    }
    for src, dst in mapping_racine.items():
        if src.is_file() and _copier_si_diff(src, dst):
            modifs += 1

    specs_dir = vault / "Specs"
    specs_dir.mkdir(parents=True, exist_ok=True)
    attendues: set[str] = set()
    sources_specs = list((racine / "docs/specs").glob("*.md"))
    stack_doc = racine / "docs/stack.md"
    if stack_doc.is_file():
        sources_specs.append(stack_doc)
    for src in sources_specs:
        attendues.add(src.name)
        if _copier_si_diff(src, specs_dir / src.name):
            modifs += 1
    for existant in specs_dir.glob("*.md"):
        if existant.name not in attendues:
            existant.unlink()
            modifs += 1

    exploration_dir = str(racine / "scripts/exploration")
    if exploration_dir not in sys.path:
        sys.path.insert(0, exploration_dir)
    import code_map

    dossiers = [d for d in ("agent", "rag", "lab") if (racine / d).is_dir()]
    mods = code_map.collecter(dossiers, racine)
    ecrites, supprimees, _ = code_map.ecrire(code_map.rendre_notes(mods), vault / "Code")
    modifs += len(ecrites) + len(supprimees)
    print(
        f"sync_obsidian : {modifs} fichier(s) synchronisé(s) "
        f"(Code : {len(ecrites)} écrites, {len(supprimees)} supprimées)."
    )
    return modifs


def main() -> None:
    """Point d'entrée CLI pour synchroniser la documentation du dépôt vers Obsidian.

    Entrée : arguments CLI --root et --vault.
    Comment : parse les arguments et appelle synchroniser_vault.
    Sortie : aucune (exit 0).
    """
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=ROOT_DEFAUT)
    ap.add_argument("--vault", type=Path, default=VAULT_DEFAUT)
    args = ap.parse_args()
    synchroniser_vault(args.root.resolve(), args.vault.expanduser())


if __name__ == "__main__":
    main()
