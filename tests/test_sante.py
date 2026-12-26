"""Import de l'app Santé : export entièrement inventé (dates, valeurs et noms)."""

from __future__ import annotations

import sqlite3
import zipfile

import pytest
from fastapi.testclient import TestClient

from scripts import import_sante
from src.api.main import app
from src.database import connection
from src.services import sante, sport

MONTRE, TEL = "Apple\xa0Watch de Camille", "iPhone de Camille"


def _rec(type_, debut, fin, valeur, unite="count", source=TEL):
    return (
        f'<Record type="HKQuantityTypeIdentifier{type_}" sourceName="{source}" unit="{unite}" '
        f'startDate="{debut} +0100" endDate="{fin} +0100" value="{valeur}"/>'
    )


def _seance(type_, debut, fin, minutes, source=MONTRE):
    return (
        f'<Workout workoutActivityType="HKWorkoutActivityType{type_}" duration="{minutes}" '
        f'durationUnit="min" sourceName="{source}" startDate="{debut} +0100" endDate="{fin} +0100"/>'
    )


def _xml(*elements, le="2031-02-10 12:00:00 +0100"):
    return f'<?xml version="1.0"?><HealthData><ExportDate value="{le}"/>{"".join(elements)}</HealthData>'


BASE = (
    # même heure : la montre (300) l'emporte sur l'iPhone (200) ; l'heure suivante, iPhone seul
    _rec("StepCount", "2031-01-05 10:00:00", "2031-01-05 10:10:00", 200),
    _rec("StepCount", "2031-01-05 10:00:00", "2031-01-05 10:10:00", 300, source=MONTRE),
    _rec("StepCount", "2031-01-05 11:00:00", "2031-01-05 11:10:00", 50),
    _rec("RestingHeartRate", "2031-01-05 08:00:00", "2031-01-05 08:00:00", 50, "count/min", MONTRE),
    _rec("RestingHeartRate", "2031-01-05 20:00:00", "2031-01-05 20:00:00", 60, "count/min", MONTRE),
    _rec("BodyMass", "2031-01-05 08:00:00", "2031-01-05 08:00:00", 50, "kg"),
    _rec("BodyMass", "2031-01-06 08:00:00", "2031-01-06 08:00:00", 51, "kg"),
    _seance("Running", "2031-01-05 18:00:00", "2031-01-05 18:30:00", 30.2),
    _seance("Running", "2031-01-05 18:01:00", "2031-01-05 18:32:00", 31, "Strava"),  # la même
    _seance("Cycling", "2031-01-06 18:00:00", "2031-01-06 18:40:00", 40),
    _seance("Tennis", "2031-01-07 18:00:00", "2031-01-07 18:40:00", 40),
    _seance("Walking", "2031-01-08 18:00:00", "2031-01-08 18:00:10", 0.2),  # fausse manœuvre
)


@pytest.fixture
def lire(tmp_path):
    def _lire(*elements, **options):
        f = tmp_path / "export.xml"
        f.write_text(_xml(*elements, **options), encoding="utf-8")
        return sante.lire_export(f)

    return _lire


def _valeurs(conn, mesure="pas"):
    return {j["date"]: j["valeur"] for j in sante.depot.jours(conn) if j["mesure"] == mesure}


def _journal(conn):
    return (
        [tuple(r) for r in conn.execute("SELECT * FROM journal_quotidien ORDER BY date_entry")],
        [tuple(r) for r in conn.execute("SELECT * FROM journal_seances ORDER BY id")],
    )


def test_un_seul_appareil_par_heure(lire):
    jours = {j["mesure"]: j for j in lire(*BASE).jours}
    assert jours["pas"]["valeur"] == 350
    assert jours["pas"]["source"] == "Apple Watch + iPhone"  # sans prénom
    assert jours["fc_repos"]["valeur"] == 55


def test_mesure_a_cheval_sur_deux_heures():
    assert dict(sante.par_heure(3000, 4200, 120)) == {0: 60, 1: 60}
    assert dict(sante.par_heure(3600, 3600, 5)) == {1: 5}
    assert dict(sante.par_heure(0, 3600, 5)) == {0: 5}


@pytest.mark.parametrize(
    ("heure_export", "jour"),
    [
        ("2030-07-14 23:30:00", "2030-07-15"),  # été : 0 h 30 à Paris
        ("2030-07-14 22:30:00", "2030-07-14"),
        ("2031-01-14 23:30:00", "2031-01-14"),  # hiver : même heure
    ],
)
def test_jour_en_heure_de_paris(lire, heure_export, jour):
    export = lire(_rec("StepCount", heure_export, heure_export, 10))
    assert [j["date"] for j in export.jours] == [jour]


def test_minuit_partage_entre_deux_jours(lire):
    export = lire(_rec("StepCount", "2031-01-05 23:50:00", "2031-01-06 00:10:00", 100))
    assert {j["date"]: j["valeur"] for j in export.jours} == {"2031-01-05": 50, "2031-01-06": 50}


def test_unites(lire):
    h = "2031-01-05 10:00:00"
    export = lire(
        _rec("DistanceWalkingRunning", h, h, 2, "mi"),
        _rec("ActiveEnergyBurned", h, h, 5, "furlong"),
    )
    assert [(j["mesure"], j["valeur"], j["unite"]) for j in export.jours] == [
        ("distance", 3.22, "km")
    ]
    assert sum(export.ignores.values()) == 1


def test_import_relance_et_annulation(conn, lire):
    conn.execute("INSERT INTO journal_quotidien (date_entry, notions) VALUES ('2031-01-05', 'x')")
    conn.execute(
        "INSERT INTO journal_quotidien (date_entry, poids_kg) "
        "VALUES ('2031-01-06', 70), ('2031-01-07', NULL)"
    )
    conn.execute(
        "INSERT INTO journal_seances (date_entry, categorie, duree_min) "
        "VALUES ('2031-01-06', 'Autre', 20), ('2031-01-07', 'Kiné', 30)"
    )
    avant = _journal(conn)
    comptes = sante.importer(conn, lire(*BASE))
    assert comptes["seances"] == {
        "ajoutées": 2,  # course du 5, tennis du 7 (le kiné ne compte pas comme du sport)
        "en double dans l'export": 1,
        "jour déjà noté à la main": 1,
        "durée hors limites": 1,
    }
    assert +comptes["pesees"] == {"ajoutées": 1, "jour déjà noté à la main": 1}
    assert conn.execute(
        "SELECT poids_kg, notions FROM journal_quotidien WHERE date_entry = '2031-01-05'"
    ).fetchone()[:] == (50, "x")
    assert conn.execute(
        "SELECT categorie, duree_min, notes FROM journal_seances WHERE date_entry = '2031-01-05'"
    ).fetchall()[0][:] == ("Plein air · piste", 30, "Course à pied (app Santé)")

    apres = _journal(conn)
    encore = sante.importer(conn, lire(*BASE))
    assert _journal(conn) == apres
    assert encore["pas"] == {"inchangés": 1}
    assert "ajoutées" not in encore["seances"] and not encore["pesees"]["ajoutées"]

    sante.annuler(conn)
    assert _journal(conn) == avant  # saisies de Tim et maj_le compris
    assert sante.depot.jours(conn) == [] and sante.depot.traces(conn) == []


def test_export_suivant_complete(conn, lire):
    def pas(valeur, jour="2031-01-05"):
        return _rec("StepCount", f"{jour} 10:00:00", f"{jour} 10:05:00", valeur)

    sante.importer(conn, lire(pas(10)))
    course = _seance("Running", "2031-01-05 18:00:00", "2031-01-05 18:30:00", 30)
    velo = _seance("Cycling", "2031-01-05 20:00:00", "2031-01-05 20:30:00", 30)
    sante.importer(conn, lire(pas(10), course))
    recent = lire(pas(80), pas(5, "2031-01-06"), course, velo, le="2031-03-01 12:00:00 +0100")
    comptes = sante.importer(conn, recent)
    assert comptes["pas"] == {"mis à jour": 1, "ajoutés": 1}
    assert comptes["seances"] == {"déjà importées": 1, "ajoutées": 1}
    # un vieil export relancé ensuite remplit les trous sans rien écraser
    sante.importer(conn, lire(pas(10), pas(3, "2031-01-04")))
    assert _valeurs(conn) == {"2031-01-04": 3, "2031-01-05": 80, "2031-01-06": 5}


@pytest.mark.parametrize("colonne", ["sans_sport", "sport_min"])
def test_jour_declare_par_tim_respecte(conn, lire, colonne):
    conn.execute(f"INSERT INTO journal_quotidien (date_entry, {colonne}) VALUES ('2031-01-07', 1)")
    sante.importer(conn, lire(*BASE))
    assert sport.repo.seances(conn, "2031-01-07") == []


def test_correction_de_tim_gardee(conn, lire):
    sante.importer(conn, lire(*BASE))
    conn.execute("UPDATE journal_seances SET duree_min = 99 WHERE date_entry = '2031-01-05'")
    conn.execute("DELETE FROM journal_seances WHERE date_entry = '2031-01-07'")
    conn.execute("UPDATE journal_quotidien SET poids_kg = 52 WHERE date_entry = '2031-01-05'")
    sante.importer(conn, lire(*BASE))
    assert sport.repo.seances(conn, "2031-01-07") == []  # supprimée : ne revient pas
    sante.annuler(conn)
    assert [s["duree_min"] for s in sport.repo.seances(conn, "2031-01-05")] == [99]
    assert [r[0] for r in conn.execute("SELECT poids_kg FROM journal_quotidien")] == [52]


def test_ecarts_avec_les_resumes(lire):
    def cal(jour, v):
        return _rec("ActiveEnergyBurned", f"{jour} 10:00:00", f"{jour} 10:05:00", v, "kcal", MONTRE)

    def resume(jour, v):
        return (
            f'<ActivitySummary dateComponents="{jour}" activeEnergyBurned="{v}" '
            'activeEnergyBurnedUnit="kcal"/>'
        )

    export = lire(
        cal("2031-01-05", 102),
        cal("2031-01-06", 150),
        cal("2031-02-10", 1),  # jour de l'export, incomplet : pas comparé
        *(resume(j, 100) for j in ("2031-01-05", "2031-01-06", "2031-02-10")),
    )
    assert sante.ecarts_resumes(export) == {
        "calories": {"jours": 2, "ecart_median_pct": 26.0, "jours_a_moins_de_5_pct": 1}
    }


@pytest.mark.parametrize(
    "contenu",
    [
        "<Autre/>",
        "<HealthData>",
        "<HealthData/>",
        '<!DOCTYPE HealthData [<!ENTITY a "b">]><HealthData/>',
    ],
)
def test_fichier_refuse(tmp_path, contenu):
    f = tmp_path / "export.xml"
    f.write_text(contenu, encoding="utf-8")
    with pytest.raises(sante.ExportIllisible):
        sante.lire_export(f)


def test_ligne_de_commande(db, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(connection, "DB_PATH", connection.DB_PATH)  # rétabli après le test
    archive = tmp_path / "export.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("apple_health_export/exportation.xml", _xml(*BASE))
        z.writestr("apple_health_export/export_cda.xml", "<ClinicalDocument/>")

    def nombre():
        with sqlite3.connect(db) as c:
            return c.execute("SELECT COUNT(*) FROM sante_jours").fetchone()[0]

    commande = [str(archive), "--base", str(db)]
    assert import_sante.main([*commande, "--a-blanc"]) == 0
    assert nombre() == 0
    assert import_sante.main(commande) == 0
    assert nombre() == 2
    assert "350" not in capsys.readouterr().out  # aucune valeur mesurée à l'écran
    assert import_sante.main(["--annuler", "--base", str(db)]) == 0
    assert nombre() == 0


def test_api(db, conn, lire, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "jeton-test")
    client = TestClient(app)
    h = {"Authorization": "Bearer jeton-test"}
    assert client.get("/api/v1/sante").status_code == 401
    assert client.get("/api/v1/sante", headers=h).json() == {"mesures": []}
    autre = _rec("StepCount", "2031-02-01 10:00:00", "2031-02-01 10:10:00", 50)
    sante.importer(conn, lire(*BASE, autre))
    conn.commit()
    pas = client.get("/api/v1/sante", headers=h).json()["mesures"][0]
    assert pas["derniere"] == {"date": "2031-02-01", "valeur": 50, "source": "iPhone"}
    assert [m["periode"] for m in pas["mois"]] == ["2031-01", "2031-02"]
    assert pas["annees"] == [{"periode": "2031", "valeur": 200, "jours": 2}]
