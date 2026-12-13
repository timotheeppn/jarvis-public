"""Les 3 documents de la méthode, donnés à Claude (discussion et résumé de la semaine)."""

from __future__ import annotations

import datetime as dt

from src.cerveau import question
from src.core import methode


def test_sans_document_rien_n_est_ajoute(monkeypatch, tmp_path):
    monkeypatch.setenv("JARVIS_METHODE", str(tmp_path))
    assert methode.documents() == [] and methode.pour_claude() == ""


def test_documents_lus_dans_l_ordre_et_coupes(monkeypatch, tmp_path):
    monkeypatch.setenv("JARVIS_METHODE", str(tmp_path))
    (tmp_path / "3-pao.md").write_text("# PAO\nMode nominal : 5 séances", encoding="utf-8")
    (tmp_path / "1-boussole.md").write_text("# Boussole\n" + "x" * 20_000, encoding="utf-8")
    (tmp_path / "2-unfair-advantage.md").write_text("  ", encoding="utf-8")  # vide : ignoré
    docs = methode.documents()
    assert [t.split(" :")[0] for t, _ in docs] == ["La Boussole", "Le PAO"]
    assert len(docs[0][1]) == methode.TAILLE_MAX
    bloc = methode.pour_claude()
    assert bloc.startswith("<methode>\n[La Boussole") and "Mode nominal : 5 séances" in bloc


def test_la_discussion_recoit_la_methode(conn, monkeypatch, tmp_path):
    monkeypatch.setenv("JARVIS_METHODE", str(tmp_path))
    (tmp_path / "1-boussole.md").write_text("Objectif unique : pilote de ligne", encoding="utf-8")
    texte = question.message(conn, "je fais quoi ce soir ?", dt.date(2026, 12, 12), [])
    assert "<methode>" in texte and "Objectif unique : pilote de ligne" in texte
    assert texte.index("<methode>") < texte.index("<memoire_jarvis>")
    assert "<methode>" in question.CONSIGNE  # la consigne explique quoi en faire
