#!/bin/bash
# Garde-fou : bloque la lecture intégrale de gros fichiers de données ou de docs/archive/.
# Ne bloque jamais par erreur : tout cas illisible ou ambigu => exit 0.
MSG="BLOQUÉ : docs/archive/ et Mathis.md sont interdits de lecture. Pour les gros fichiers de données (>15 Ko), utilise une sonde puis un script Python local (max 20 lignes), voir CLAUDE.md."
input=$(cat)
parsed=$(printf '%s' "$input" | python3 -c '
import sys, json
try:
    d = json.load(sys.stdin)
    t = d.get("tool_name", "")
    i = d.get("tool_input", {}) or {}
    print(t)
    print(i.get("file_path", "") if t == "Read" else i.get("command", "") if t == "Bash" else "")
except Exception:
    pass
' 2>/dev/null) || exit 0
tool=$(printf '%s' "$parsed" | sed -n '1p')
arg=$(printf '%s' "$parsed" | sed -n '2p')
[ -z "$tool" ] || [ -z "$arg" ] && exit 0

est_gros() {
  local f="$1"
  case "$f" in *docs/archive/*|*Mathis.md|Mathis.md) return 0 ;; esac
  case "$f" in
    *.json|*.jsonl|*.csv|*.rss|*.gpkg|*.sqlite|*.log|*.html) ;;
    *) return 1 ;;
  esac
  [ -f "$f" ] || return 1
  local taille
  taille=$(stat -f%z "$f" 2>/dev/null) || return 1
  [ "$taille" -gt $((15 * 1024)) ]
}

if [ "$tool" = "Read" ]; then
  if est_gros "$arg"; then echo "$MSG" >&2; exit 2; fi
elif [ "$tool" = "Bash" ]; then
  case "$arg" in
    cat\ *|head\ *|tail\ *)
      for mot in $arg; do
        if est_gros "$mot"; then echo "$MSG" >&2; exit 2; fi
      done ;;
  esac
fi
exit 0
