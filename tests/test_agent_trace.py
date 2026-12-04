"""Tests unitaires des traces et segments de contexte (M2)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent.trace import (
    SEGMENT_TYPES,
    assemble_prompt,
    estimate_tokens,
    make_segment,
    write_trace,
)


def test_assemble_prompt_invariant() -> None:
    """H7 : la concaténation des segments reproduit exactement le prompt."""
    segs = [
        make_segment("s1", "system", "prompt_system", "Consigne.\n\n"),
        make_segment("s2", "question", "q01", "Question : hors-jeu ?\n\n"),
        make_segment("s3", "chunk", "fixed-1600-0", "Texte du chunk.\n"),
    ]
    prompt, out_segs = assemble_prompt(segs)
    assert prompt == "".join(s["text"] for s in out_segs)
    assert [s["type"] for s in out_segs] == ["system", "question", "chunk"]
    assert all(s["n_tokens_est"] == estimate_tokens(s["text"]) for s in out_segs)


def test_segment_type_interdit() -> None:
    """Un type hors SEGMENT_TYPES (ex. 'memory' absent en M2) est refusé."""
    assert "memory" not in SEGMENT_TYPES
    with pytest.raises(ValueError):
        make_segment("s1", "memory", "mem", "du texte")


def test_write_trace_cree_fichier_valide(tmp_path: Path) -> None:
    """H7 : write_trace écrit traces/<qid>-<n>.json avec tous les champs requis."""
    segs = [
        make_segment("s1", "system", "sys", "Sys\n"),
        make_segment("s2", "question", "q01", "Q?"),
    ]
    prompt, segs = assemble_prompt(segs)
    trace_id, path = write_trace(
        traces_dir=tmp_path / "traces",
        qid="q01",
        call_idx=1,
        node="planifier",
        prompt=prompt,
        segments=segs,
        response='{"requete": "hors-jeu"}',
        usage={"prompt_tokens": 10, "output_tokens": 5, "total": 15},
        from_cache=False,
        parse_error=False,
        sources_invalides=[],
    )
    assert trace_id == "q01-1"
    assert path.exists()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["qid"] == "q01"
    assert data["node"] == "planifier"
    assert data["prompt"] == prompt
    assert "".join(s["text"] for s in data["segments"]) == data["prompt"]
    assert data["usage"] == {"prompt_tokens": 10, "output_tokens": 5, "total": 15}
    assert data["from_cache"] is False
    assert data["parse_error"] is False
