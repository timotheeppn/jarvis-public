"""Analyse de la note du jour (fonctions pures) : cas décrits dans tests/cerveau/fixtures/*.json.

Chaque cas : une note, une date de référence et les propositions attendues, dans l'ordre des
blocs. Les champs absents d'une proposition attendue prennent leur valeur par défaut.
"""

from __future__ import annotations

import datetime as dt
import json
from dataclasses import asdict
from pathlib import Path

import pytest

from src.cerveau import analyse

FIXTURES = Path(__file__).parent / "fixtures"
CAS = [
    pytest.param(cas, id=f"{fichier.stem}: {cas['nom']}")
    for fichier in sorted(FIXTURES.glob("*.json"))
    for cas in json.loads(fichier.read_text(encoding="utf-8"))
]


def test_au_moins_25_cas():
    assert len(CAS) >= 25


@pytest.mark.parametrize("cas", CAS)
def test_cas(cas):
    blocs = analyse.analyser(cas["note"], dt.date.fromisoformat(cas["reference"]))
    obtenu = [asdict(p) for b in blocs for p in b.propositions]
    attendu = [asdict(analyse.Proposition(**p)) for p in cas["attendu"]]
    assert obtenu == attendu
    if "blocs" in cas:
        assert len(blocs) == cas["blocs"]


def test_empreinte_stable_et_insensible_aux_espaces_de_fin():
    assert analyse.empreinte("a  \nb") == analyse.empreinte("a\nb\n")
    assert analyse.empreinte("a\nb") != analyse.empreinte("a\nc")
    assert len(analyse.empreinte("x")) == 64


def test_meme_note_memes_blocs():
    note = "TODO: a\n\n- [ ] b\n- [ ] c"
    ref = dt.date(2026, 12, 4)
    assert analyse.analyser(note, ref) == analyse.analyser(note, ref)


def test_bloc_en_attente_seulement_avec_du_texte_libre():
    blocs = analyse.analyser("TODO: a\n\nblabla", dt.date(2026, 12, 4))
    assert [b.en_attente for b in blocs] == [False, True]


def test_trouver_date_donne_le_passage():
    ref = dt.date(2026, 12, 4)
    texte = "réviser avant lundi prochain"
    debut, fin, date = analyse.trouver_date(texte, ref)
    assert texte[debut:fin] == "avant lundi prochain" and date == dt.date(2026, 12, 7)
    assert analyse.trouver_date("rien", ref) is None


# ── Rendez-vous ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "texte, titre, jour, heure, fin",
    [
        ("rdv dentiste jeudi 14h", "dentiste", "2026-12-10", "14:00", None),
        ("Rendez-vous : coiffeur demain à 9h30", "coiffeur", "2026-12-09", "09:30", None),
        ("RDV: réunion projet 14:00-15h30", "réunion projet", "2026-12-08", "14:00", "15:30"),
        ("rdv banque vendredi de 10h à 12h", "banque", "2026-12-11", "10:00", "12:00"),
        ("rdv avec Paul", "Rdv avec Paul", "2026-12-08", None, None),
    ],
)
def test_rendez_vous(texte, titre, jour, heure, fin):
    (p,) = analyse.analyser_bloc(texte, dt.date(2026, 12, 8))
    assert (p.type, p.titre, p.echeance, p.heure, p.heure_fin) == ("rdv", titre, jour, heure, fin)


def test_liste_de_rendez_vous_et_durees_intactes():
    ps = analyse.analyser_bloc(
        "Rendez-vous :\n- médecin 17h\n- garage lundi 8h15", dt.date(2026, 12, 8)
    )
    assert [(p.type, p.titre, p.heure) for p in ps] == [
        ("rdv", "médecin", "17:00"),
        ("rdv", "garage", "08:15"),
    ]
    (t,) = analyse.analyser_bloc("À faire : réviser 1h30 demain", dt.date(2026, 12, 8))
    assert (t.type, t.duree_min, t.heure) == ("tache", 90, None)
