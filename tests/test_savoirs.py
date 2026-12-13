"""Savoirs : index des fichiers de cours (lecture seule), recherche, reliés, envoi des fichiers.

Les dossiers indexés sont une copie de `tests/fixtures/savoirs` (cours fictifs), jamais ceux de Tim.
"""

from __future__ import annotations

import datetime as dt
import shutil
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.cerveau import question
from src.services import savoirs

H = {"Authorization": "Bearer secret"}
EXEMPLE = Path(__file__).parent / "fixtures" / "savoirs"


@pytest.fixture
def dossiers(tmp_path, monkeypatch, db):
    """Copie du dossier d'exemple, avec un projet Node à ignorer, réglée comme deux racines."""
    racine = tmp_path / "fichiers"
    shutil.copytree(EXEMPLE, racine)
    (racine / "Cours/UTC/GI03/AI38/node_modules/x").mkdir(parents=True)
    (racine / "Cours/UTC/GI03/AI38/node_modules/x/index.js").write_text("rigidbody")
    monkeypatch.setenv(
        "JARVIS_SAVOIRS_DOSSIERS", f"{racine / 'Cours'}:{racine / 'Ecole'}:{tmp_path / 'absent'}"
    )
    return racine


@pytest.fixture
def client(dossiers, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    return TestClient(app)


# ─── Fonctions pures ─────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("dossier", "attendu"),
    [
        ("UTC/GI03/AI38/TD", ("GI03", "AI38")),
        ("UTC/GI01/ai02", ("GI01", "AI02")),
        ("PT/Maths/Cours", ("PT", "Maths")),
        ("Divers/NOÉ", ("Divers", "NOÉ")),
        ("Divers", (None, "Divers")),
        ("", (None, None)),
    ],
)
def test_classer_deduit_periode_et_matiere(dossier, attendu):
    assert savoirs.classer(dossier) == attendu


def test_cle_matiere_relie_les_annees():
    assert savoirs.cle_matiere("Maths") == savoirs.cle_matiere("Mathématiques") == "math"
    assert savoirs.cle_matiere("AI38") == "ai38"
    assert savoirs.cle_matiere(None) is None


def test_fichiers_et_dossiers_ignores():
    assert savoirs.ignore_dossier("node_modules") and savoirs.ignore_dossier("Library")
    assert savoirs.ignore_dossier(".git") and not savoirs.ignore_dossier("Cours")
    assert savoirs.ignore_fichier("a.cs.meta") and savoirs.ignore_fichier("~$rapport.docx")
    assert not savoirs.ignore_fichier("rapport.docx")


def test_requete_fts_neutralise_la_syntaxe():
    assert savoirs.requete_fts(['inté"grale', "OR", "*"], ou=False) == '"integrale"* "or"*'
    assert savoirs.requete_fts(["a", "b"], ou=True) == '"a"* OR "b"*'


def test_a_indexer_la_nuit_ou_la_premiere_fois():
    nuit = dt.datetime(2026, 12, 13, 4, 0)
    assert savoirs.a_indexer(None, dt.datetime(2026, 12, 13, 15, 0))
    assert savoirs.a_indexer(dt.datetime(2026, 12, 12, 4, 0), nuit)
    assert not savoirs.a_indexer(dt.datetime(2026, 12, 13, 3, 30), nuit)  # déjà fait cette nuit
    assert not savoirs.a_indexer(dt.datetime(2026, 12, 12, 4, 0), dt.datetime(2026, 12, 13, 15))


def _f(id, periode, matiere, cle, texte, modifie="2026-01-01", genre="texte"):
    return {"id": id, "nom": f"f{id}.txt", "periode": periode, "matiere": matiere, "genre": genre,
            "matiere_cle": cle, "modifie_le": modifie, "debut": texte}  # fmt: skip


def test_galaxie_periodes_matieres_notions_et_fichiers():
    g = savoirs.construire_galaxie(
        [
            _f(1, "PT", "Maths", "math", "integrales integrales convergence convergence"),
            _f(2, "PCSI", "Mathématiques", "math", "integrales integrales primitives primitives"),
            _f(3, "GI03", "AI38", "AI38", "rigidbody rigidbody unity unity", "2026-02-01"),
            _f(4, "GI03", "AI38", "AI38", "rigidbody collider", "2026-03-01"),
            _f(
                5, "GI03", "AI38", "AI38", "printf printf printf", genre="code"
            ),  # code : pas de notion
            _f(
                6, None, "GI03", "gi03", "fiche fiche"
            ),  # à la racine d'une période : pas une matière
        ],
        fichiers_max=1,
    )
    noeuds = {n["id"]: n for n in g["noeuds"]}
    liens = {(e["s"], e["t"], e["rel"]) for e in g["liens"]}
    assert noeuds["p:GI03"]["type"] == "periode" and noeuds["p:GI03"]["nb"] == 3
    assert noeuds["m:GI03|AI38"]["resume"] == "3 fichiers · GI03"
    assert ("p:PT", "m:PT|Maths", "arbre") in liens
    # Maths (PT) et Mathématiques (PCSI) : même matière d'une année à l'autre, et une notion partagée
    assert ("m:PCSI|Mathématiques", "m:PT|Maths", "matiere") in liens
    assert {
        ("m:PT|Maths", "n:integrales", "notion"),
        ("m:PCSI|Mathématiques", "n:integrales", "notion"),
    } <= liens
    assert noeuds["n:integrales"]["resume"] == "Notion de 2 matières"
    assert "n:rigidbody" in noeuds and "n:collider" not in noeuds  # une seule fois : pas une notion
    # seulement le fichier le plus récent de la matière
    assert ("m:GI03|AI38", "f:4", "fichier") in liens and "f:3" not in noeuds
    assert "n:printf" not in noeuds and "m:|GI03" not in noeuds
    assert all(e["s"] in noeuds and e["t"] in noeuds for e in g["liens"])


def test_galaxie_notions_partagees_relient_les_matieres():
    # « vecteur » est présent dans 2 matières sur 4 mais n'est le mot propre d'aucune : il est
    # gardé comme notion commune et relie les deux.
    texte = (
        "{0} {0} {0} {0} {0} {1} {1} {1} {1} {2} {2} {2} {3} {3} {3} {4} {4} {4} vecteur vecteur"
    )
    g = savoirs.construire_galaxie(
        [
            _f(
                1,
                "PT",
                "Physique",
                "phys",
                texte.format("optique", "lentille", "miroir", "prisme", "foyer"),
            ),
            _f(
                2,
                "PT",
                "SII",
                "sii",
                texte.format("moteur", "couple", "engrenage", "reducteur", "inertie"),
            ),
            _f(3, "PT", "Anglais", "angl", "grammar grammar essay essay"),
            _f(4, "PT", "Chimie", "chim", "acide acide redox redox"),
        ]
    )
    liens = {(e["s"], e["t"]) for e in g["liens"]}
    assert {("m:PT|Physique", "n:vecteur"), ("m:PT|SII", "n:vecteur")} <= liens


def test_galaxie_vide():
    assert savoirs.construire_galaxie([]) == {"noeuds": [], "liens": []}


def test_mots_cles():
    assert savoirs.mots_cles("Rigidbody rigidbody collider collider collider scène") == [
        "collider",
        "rigidbody",
    ]


def test_texte_d_un_docx_et_d_un_odt(tmp_path):
    docx = tmp_path / "td.docx"
    with zipfile.ZipFile(docx, "w") as z:
        z.writestr(
            "word/document.xml",
            "<w:document><w:p><w:r><w:t>Théorème de Gauss</w:t></w:r></w:p>"
            "<w:p><w:t>Flux &amp; charge</w:t></w:p></w:document>",
        )
    assert savoirs.extraire_texte(docx, "docx", 1) == "Théorème de Gauss\nFlux & charge"
    odt = tmp_path / "cours.odt"
    with zipfile.ZipFile(odt, "w") as z:
        z.writestr("content.xml", "<office:text><text:p>Loi d'Ohm</text:p></office:text>")
    assert savoirs.extraire_texte(odt, "odt", 1) == "Loi d'Ohm"
    abime = tmp_path / "abime.docx"
    abime.write_bytes(b"pas un zip")
    assert savoirs.extraire_texte(abime, "docx", 10) is None
    assert savoirs.extraire_texte(tmp_path / "photo.png", "png", 10) is None


@pytest.mark.skipif(not shutil.which("pdftotext"), reason="poppler-utils absent")
def test_texte_d_un_pdf(tmp_path):
    contenu = b"BT /F1 12 Tf 72 712 Td (Equation de Bernoulli) Tj ET"
    objets = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(contenu) + contenu + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    pdf, positions = b"%PDF-1.4\n", []
    for i, o in enumerate(objets, 1):
        positions.append(len(pdf))
        pdf += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(pdf)
    pdf += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(
        b"%010d 00000 n \n" % p for p in positions
    )
    pdf += b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % xref
    chemin = tmp_path / "cours.pdf"
    chemin.write_bytes(pdf)
    assert "Bernoulli" in savoirs.extraire_texte(chemin, "pdf", len(pdf))


# ─── Indexation ──────────────────────────────────────────────────────


def test_indexation_incrementale(dossiers, conn):
    bilan = savoirs.indexer()
    assert bilan["ajoutes"] == 6 and bilan["supprimes"] == 0
    assert bilan["absentes"] == ["absent"]
    lignes = {r["chemin"]: dict(r) for r in conn.execute("SELECT * FROM savoirs_fichiers")}
    assert "UTC/GI03/AI38/node_modules/x/index.js" not in lignes  # projet Node ignoré
    assert "UTC/GI03/AI38/joueur.cs.meta" not in lignes
    td = lignes["UTC/GI03/AI38/TD/td1-unity.md"]
    assert (td["periode"], td["matiere"], td["genre"]) == ("GI03", "AI38", "texte")
    assert "Rigidbody" in td["texte"]

    assert savoirs.indexer()["ajoutes"] == 0  # rien n'a changé : rien n'est relu

    (dossiers / "Ecole/PT/Maths/integrales.txt").write_text("Séries entières, rayon de convergence")
    (dossiers / "Cours/UTC/GI02/AI25/collisions.txt").unlink()
    bilan = savoirs.indexer()
    assert (bilan["ajoutes"], bilan["modifies"], bilan["supprimes"]) == (0, 1, 1)
    assert savoirs.rechercher("rayon convergence")[0]["nom"] == "integrales.txt"


def test_racine_debranchee_garde_ses_fichiers_racine_retiree_les_perd(dossiers, conn, monkeypatch):
    savoirs.indexer()
    shutil.move(dossiers / "Ecole", dossiers / "Ecole-debranche")
    savoirs.indexer()
    assert conn.execute("SELECT count(*) FROM savoirs_fichiers").fetchone()[0] == 6
    monkeypatch.setenv("JARVIS_SAVOIRS_DOSSIERS", str(dossiers / "Cours"))
    savoirs.indexer()
    assert conn.execute("SELECT count(*) FROM savoirs_fichiers").fetchone()[0] == 3


# ─── API ─────────────────────────────────────────────────────────────


def test_arbre_recherche_et_relies(client):
    savoirs.indexer()
    r = client.get("/api/v1/savoirs", headers=H).json()
    assert [d["nom"] for d in r["dossiers"]] == ["Cours", "Ecole", "absent"]
    assert r["etat"]["total"] == 6 and r["etat"]["racines"][2]["present"] is False

    r = client.get("/api/v1/savoirs?racine=0&dossier=UTC", headers=H).json()
    assert [(d["nom"], d["nb"]) for d in r["dossiers"]] == [("GI02", 1), ("GI03", 2)]
    assert [f["nom"] for f in r["fil"]] == ["Cours", "UTC"]

    r = client.get("/api/v1/savoirs?racine=0&dossier=UTC/GI03/AI38/TD", headers=H).json()
    td = r["fichiers"][0]
    assert td["nom"] == "td1-unity.md" and td["racine"] == 0 and "texte" not in td

    f = client.get(f"/api/v1/savoirs/fichiers/{td['id']}", headers=H).json()
    assert "Unity" in f["apercu"] and f["ouvrable"]
    assert [x["nom"] for x in f["relies"]["matiere"]] == ["joueur.cs"]  # même UV, autre dossier
    assert "collisions.txt" in [x["nom"] for x in f["relies"]["sujet"]]  # AI25, même sujet
    assert {"rigidbody", "collider"} <= set(f["relies"]["mots_cles"])

    # Maths (PT) et Mathématiques (PCSI) : même matière, deux années différentes
    integrales = client.get("/api/v1/savoirs/recherche?q=impropres", headers=H).json()
    assert integrales["resultats"][0]["nom"] == "integrales.txt"
    assert "\x02" in integrales["resultats"][0]["extrait"]
    f = client.get(f"/api/v1/savoirs/fichiers/{integrales['resultats'][0]['id']}", headers=H)
    assert [x["nom"] for x in f.json()["relies"]["matiere"]] == ["primitives.md"]

    assert client.get("/api/v1/savoirs/recherche?q=intégrale", headers=H).json()["resultats"]
    assert client.get('/api/v1/savoirs/recherche?q="(*', headers=H).json()["resultats"] == []
    assert client.get("/api/v1/savoirs/fichiers/999", headers=H).status_code == 404


def test_galaxie_des_fichiers_d_exemple(client):
    savoirs.indexer()
    g = client.get("/api/v1/savoirs/galaxie", headers=H).json()
    noeuds = {n["id"]: n for n in g["noeuds"]}
    liens = {(e["s"], e["t"]) for e in g["liens"]}
    assert {"p:GI02", "p:GI03", "p:PCSI", "m:GI03|AI38", "m:GI02|AI25"} <= set(noeuds)
    # AI25 et AI38 parlent tous deux de rigidbody : la notion les relie
    assert {("m:GI02|AI25", "n:rigidbody"), ("m:GI03|AI38", "n:rigidbody")} <= liens
    assert {n["nom"] for n in g["noeuds"] if n["type"] == "fichier"} >= {
        "td1-unity.md",
        "joueur.cs",
    }
    assert client.get("/api/v1/savoirs/galaxie", headers=H).json() == g  # en cache, identique


def test_dossier_invalide(client):
    assert client.get("/api/v1/savoirs?racine=0&dossier=../..", headers=H).status_code == 422
    assert client.get("/api/v1/savoirs?racine=9", headers=H).status_code == 422


def test_contenu_envoye_sans_risque(client, dossiers, conn):
    savoirs.indexer()
    ids = {r[0]: r[1] for r in conn.execute("SELECT nom, id FROM savoirs_fichiers")}
    r = client.get(f"/api/v1/savoirs/fichiers/{ids['integrales.txt']}/contenu", headers=H)
    assert r.status_code == 200 and "Riemann" in r.text
    assert r.headers["content-type"].startswith("text/plain")
    assert r.headers["content-disposition"].startswith("inline")
    assert r.headers["x-content-type-options"] == "nosniff"
    # Un HTML de cours ne s'exécute jamais dans Jarvis : montré comme du texte, sous « sandbox »
    r = client.get(f"/api/v1/savoirs/fichiers/{ids['page.html']}/contenu", headers=H)
    assert r.headers["content-type"].startswith("text/plain")
    assert r.headers["content-security-policy"] == "sandbox"
    r = client.get(
        f"/api/v1/savoirs/fichiers/{ids['integrales.txt']}/contenu?telecharger=1", headers=H
    )
    assert r.headers["content-disposition"].startswith("attachment")
    # Chemin falsifié dans la base : refusé, rien n'est lu hors de la racine
    conn.execute(
        "UPDATE savoirs_fichiers SET chemin = '../../secret.txt' WHERE id = ?",
        (ids["primitives.md"],),
    )
    conn.commit()
    (dossiers.parent / "secret.txt").write_text("secret")
    r = client.get(f"/api/v1/savoirs/fichiers/{ids['primitives.md']}/contenu", headers=H)
    assert r.status_code == 404


def test_sans_dossier_regle(db, monkeypatch):
    monkeypatch.setenv("JARVIS_SAVOIRS_DOSSIERS", ":")
    monkeypatch.setenv("JARVIS_API_TOKEN", "secret")
    client = TestClient(app)
    r = client.get("/api/v1/savoirs", headers=H).json()
    assert r["dossiers"] == [] and r["etat"]["total"] == 0
    assert client.post("/api/v1/savoirs/actualiser", headers=H).status_code == 202
    assert savoirs.actualiser() is False


def test_demande_a_jarvis_recoit_les_extraits_de_cours(dossiers, conn):
    savoirs.indexer()
    texte = question.message(conn, "c'est quoi le critère de Riemann ?", dt.date(2026, 12, 13), [])
    assert "<fichiers_de_cours>" in texte and "[Ecole/PT/Maths/integrales.txt]" in texte
    texte = question.message(conn, "qu'est-ce que je fais demain ?", dt.date(2026, 12, 13), [])
    assert "<fichiers_de_cours>" not in texte
