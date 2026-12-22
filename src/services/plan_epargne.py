"""Plan d'épargne de la page Finances : des règles écrites en dur, aucun appel à l'IA.

Tout est en centimes entiers. Le plan répond, dans cet ordre :

1. **Matelas** : les livrets ne descendent jamais sous le seuil (1 000 € par défaut). S'ils sont
   en dessous, ce qui reste chaque mois les remet d'abord à niveau, avant tout projet.
2. **Livrets** : ce qui dépasse le seuil, moins ce qui est déjà mis de côté sur des projets (cet
   argent est sur les livrets lui aussi), finance tout de suite les projets, dans l'ordre : date
   visée la plus proche d'abord, puis les projets sans date, du plus ancien au plus récent.
3. **Chaque mois** : la capacité (revenus − frais fixes, dans la limite de l'épargne possible)
   va au premier projet pas encore atteint, puis au suivant. D'où une date estimée pour chaque
   projet, qu'il ait une date visée ou non.
4. **Faisabilité** : un projet daté qui ne passe pas dit combien il faudrait de plus par mois, et
   si c'est possible en relevant l'épargne possible.
5. **Placement** : où ranger l'argent d'un projet selon le temps avant d'en avoir besoin, et les
   plafonds des livrets réglementés.
"""

from __future__ import annotations

import datetime as dt
import re
import unicodedata

# Plafonds de versement des livrets réglementés (inchangés depuis 2023 pour le Livret A).
PLAFONDS = {"Livret A": 2_295_000, "LDDS": 1_200_000, "LEP": 1_000_000}
MOIS_MATELAS_CONSEILLES = 3  # un matelas couvre souvent 3 mois de frais fixes
COURT_TERME_MOIS = 24  # en dessous : capital garanti et disponible, rien d'autre
LONG_TERME_MOIS = 60  # au-delà : une part d'actions devient raisonnable

_MOIS_FR = (
    "janvier février mars avril mai juin juillet août septembre octobre novembre décembre"
).split()


def _plafond(a: int, b: int) -> int:
    return -(-a // b)


def plus_mois(jour: dt.date, n: int) -> str:
    """Mois AAAA-MM, n mois après celui de `jour`."""
    m = jour.month - 1 + n
    return f"{jour.year + m // 12:04d}-{m % 12 + 1:02d}"


def ecart_mois(aujourd_hui: dt.date, mois: str) -> int:
    """Mois entre celui d'aujourd'hui et `mois` (AAAA-MM…) ; négatif s'il est passé."""
    return (int(mois[:4]) - aujourd_hui.year) * 12 + int(mois[5:7]) - aujourd_hui.month


def nom_mois(mois: str) -> str:
    return f"{_MOIS_FR[int(mois[5:7]) - 1]} {mois[:4]}"


def eur(centimes: int) -> str:
    """1234567 → « 12 345,67 € » ; les centimes ronds ne s'affichent pas."""
    e, c = divmod(abs(centimes), 100)
    texte = f"{e:,}".replace(",", "\u202f") + (f",{c:02d}" if c else "") + " €"
    return f"-{texte}" if centimes < 0 else texte


def type_livret(nom: str) -> str | None:
    """« Livret A », « LDDS » ou « LEP » d'après le nom saisi, sinon None."""
    t = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode().lower()
    mots = set(re.findall(r"[a-z]+", t))
    if "lep" in mots:
        return "LEP"
    if mots & {"ldd", "ldds"}:
        return "LDDS"
    if re.search(r"\blivret a\b", t):
        return "Livret A"
    return None


def placement(horizon_mois: int | None) -> str:
    """Où ranger l'argent d'un projet dont on aura besoin dans `horizon_mois` mois."""
    if horizon_mois is None:
        return "Sur un livret (Livret A, LDDS) tant que la date n'est pas connue : disponible à tout moment."
    if horizon_mois <= COURT_TERME_MOIS:
        return "Livret A ou LDDS : capital garanti, retrait immédiat. Pas de bourse pour un besoin à moins de 2 ans."
    if horizon_mois <= LONG_TERME_MOIS:
        return "Livret, ou fonds en euros d'une assurance vie : capital garanti, un peu plus de rendement sur plusieurs années."
    return "Assurance vie ou PEA avec une part d'actions (ETF monde) : plus de 5 ans laissent le temps d'encaisser les baisses."


def plan(
    projets: list[dict],
    livrets: list[dict],
    seuil: int,
    capacite: int,
    reste_apres_frais: int,
    revenus: int,
    frais_fixes: int,
    aujourd_hui: dt.date,
) -> dict:
    """Complète chaque projet (dans l'ordre donné) et renvoie le plan d'ensemble.

    Ajoute à chaque projet : `pris_sur_livrets_centimes`, `couvert_centimes` (mis de côté + pris
    sur les livrets), `reste_centimes`, `mois_pour_atteindre`, `atteint_le` (AAAA-MM),
    `en_retard`, `manque_par_mois_centimes` (en plus de la capacité pour tenir la date) et
    `placement`. Sans livret saisi, le matelas n'est pas compté : on ne sait pas ce qu'il y a.
    """
    total = sum(x["solde_centimes"] for x in livrets)
    reserve = sum(max(p["mis_de_cote_centimes"], 0) for p in projets)
    connus = bool(livrets)
    manque = max(seuil - total, 0) if connus else 0
    libre = max(total - seuil - reserve, 0) if connus else 0
    ce_mois = max(capacite, 0)
    repartition: list[dict] = []
    if manque and ce_mois:
        repartition.append({"nom": "Matelas (livrets)", "centimes": min(manque, ce_mois)})
        ce_mois -= repartition[-1]["centimes"]

    cumul = manque
    for p in projets:
        mis = max(p["mis_de_cote_centimes"], 0)
        besoin = max(p["cible_centimes"] - mis, 0)
        pris = min(besoin, libre)
        libre -= pris
        reste = besoin - pris
        p.update(pris_sur_livrets_centimes=pris, couvert_centimes=mis + pris, reste_centimes=reste)
        p["manque_par_mois_centimes"] = 0
        if reste == 0:
            p["mois_pour_atteindre"], p["atteint_le"] = 0, aujourd_hui.isoformat()[:7]
        else:
            cumul += reste
            if capacite > 0:
                n = _plafond(cumul, capacite)
                p["mois_pour_atteindre"], p["atteint_le"] = n, plus_mois(aujourd_hui, n - 1)
            else:
                p["mois_pour_atteindre"] = p["atteint_le"] = None
            if ce_mois:
                repartition.append({"nom": p["nom"], "centimes": min(reste, ce_mois)})
                ce_mois -= repartition[-1]["centimes"]
        cible = p["date_cible"][:7] if p["date_cible"] else None
        p["en_retard"] = bool(cible and (p["atteint_le"] is None or p["atteint_le"] > cible))
        if p["en_retard"]:
            # versements possibles jusqu'au mois visé compris (ce mois-ci au moins)
            mois_dispo = max(ecart_mois(aujourd_hui, cible), 0) + 1
            p["manque_par_mois_centimes"] = _plafond(cumul, mois_dispo) - max(capacite, 0)
        if reste == 0:
            p["placement"] = None
        else:
            horizon = ecart_mois(aujourd_hui, cible) if cible else p["mois_pour_atteindre"]
            p["placement"] = placement(horizon)

    messages = _messages(
        projets,
        livrets,
        total,
        seuil,
        manque,
        libre,
        capacite,
        reste_apres_frais,
        revenus,
        frais_fixes,
    )
    retards = [p for p in projets if p["en_retard"]]
    datees = [p["atteint_le"] for p in projets if p["atteint_le"]]
    return {
        "seuil_centimes": seuil,
        "livrets_connus": connus,
        "au_dessus_seuil_centimes": total - seuil,
        "manque_matelas_centimes": manque,
        "mois_matelas": _plafond(manque, capacite) if manque and capacite > 0 else None,
        "libre_centimes": libre,
        "ce_mois_ci": repartition,
        "faisable": bool(projets) and not retards and len(datees) == len(projets),
        "tout_atteint_le": max(datees) if projets and len(datees) == len(projets) else None,
        "messages": messages,
    }


def _messages(
    projets, livrets, total, seuil, manque, libre, capacite, reste_apres_frais, revenus, frais
) -> list[dict]:
    """Constats du plan, du plus important au moins important : `niveau` ok, attention, alerte
    ou info, et un `texte` en français."""
    m: list[dict] = []

    def dire(niveau: str, texte: str) -> None:
        m.append({"niveau": niveau, "texte": texte})

    if not revenus:
        dire(
            "info",
            "Renseigne tes revenus et tes frais fixes : Jarvis calculera ce que tu peux mettre de côté.",
        )
    elif capacite <= 0:
        dire(
            "alerte",
            f"Tes frais fixes ({eur(frais)}) dépassent tes revenus ({eur(revenus)}) : rien ne peut être mis de côté. Baisse un frais fixe pour que tes projets avancent.",
        )
    if not livrets:
        dire(
            "info",
            f"Ajoute tes livrets : ce qui dépasse ton seuil de {eur(seuil)} financera tout de suite tes projets.",
        )
    elif manque:
        fin = f", soit {_plafond(manque, capacite)} mois" if capacite > 0 else ""
        dire(
            "attention",
            f"Tes livrets ({eur(total)}) sont sous ton seuil de {eur(seuil)} : les {eur(manque)} qui manquent passent avant les projets{fin}.",
        )
    pris = [p for p in projets if p["pris_sur_livrets_centimes"]]
    if pris:
        detail = ", ".join(f"{eur(p['pris_sur_livrets_centimes'])} pour {p['nom']}" for p in pris)
        dire("ok", f"Tes livrets au-dessus du seuil financent déjà : {detail}.")
    for p in projets:
        if not p["en_retard"]:
            continue
        cible = nom_mois(p["date_cible"])
        quand = f" (plutôt {nom_mois(p['atteint_le'])})" if p["atteint_le"] else ""
        texte = f"{p['nom']} ne sera pas prêt pour {cible}{quand} : il faudrait {eur(p['manque_par_mois_centimes'])} de plus par mois."
        if capacite > 0 and reste_apres_frais >= capacite + p["manque_par_mois_centimes"]:
            texte += " C'est possible : il te reste assez après les frais fixes, relève ton épargne possible."
        else:
            texte += " Sinon repousse la date ou baisse le montant visé."
        dire("attention", texte)
    if (
        projets
        and all(p["atteint_le"] for p in projets)
        and not any(p["en_retard"] for p in projets)
    ):
        dernier = max(projets, key=lambda p: p["atteint_le"])
        if dernier["reste_centimes"] == 0:
            dire("ok", "Tous tes projets sont déjà financés.")
        else:
            dire(
                "ok",
                f"Tout est finançable : le dernier, {dernier['nom']}, sera prêt en {nom_mois(dernier['atteint_le'])}.",
            )
    if libre:
        dire(
            "info",
            f"{eur(libre)} au-dessus du seuil ne sont pris par aucun projet : de quoi en lancer un, ou placer à long terme (assurance vie).",
        )
    if frais and seuil < MOIS_MATELAS_CONSEILLES * frais:
        dixiemes = seuil * 10 // frais
        dire(
            "info",
            f"Ton seuil couvre {dixiemes // 10},{dixiemes % 10} mois de frais fixes ; on conseille souvent {MOIS_MATELAS_CONSEILLES} mois ({eur(MOIS_MATELAS_CONSEILLES * frais)}).",
        )
    types = {x["id"]: type_livret(x["nom"]) for x in livrets}
    for x in livrets:
        t = types[x["id"]]
        if t and x["solde_centimes"] >= PLAFONDS[t]:
            dire(
                "info",
                f"{x['nom']} est au plafond ({eur(PLAFONDS[t])}) : les prochains versements iront sur un autre livret ou une assurance vie.",
            )
    if livrets and "LEP" not in types.values():
        dire(
            "info",
            "Si ton revenu fiscal le permet, un LEP rapporte plus que le Livret A, garanti lui aussi (plafond 10 000 €).",
        )
    return m
