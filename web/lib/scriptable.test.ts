import { readFileSync } from "node:fs";
import { join } from "node:path";

import { expect, test } from "@playwright/test";

// Le script de l'iPhone (Scriptable) n'est pas un module : on en exécute la partie sans lancement.
const CODE = readFileSync(join(__dirname, "../../scripts/scriptable/jarvis-notifications.js"), "utf8");
const { ranger, enCode, JARVIS } = new Function(
  `${CODE.split("// ── Lancement")[0]}; return { ranger, enCode, JARVIS };`,
)();

const MAINTENANT = new Date(2026, 11, 26, 23, 2);
let id = 0;
const notif = (source: string, titre: string, texte = "", plus = {}) => ({
  id: ++id, source, titre, texte, lien: null, rdv_id: null, lue: 0, cree_le: "2026-12-26 22:41:00", ...plus,
});

test("une tâche montre ce qu'il y a à faire, pas « Tâche ajoutée »", () => {
  const { aVoir } = ranger(
    [notif("tache", "Tâche ajoutée", "Remplir la charte (PDF, signé), pour dimanche 3 janvier. (mail de a@exemple.fr) Plan refait")],
    MAINTENANT,
  );
  expect(aVoir[0]).toMatchObject({
    surtitre: "Tâche ajoutée",
    titre: "Remplir la charte (PDF, signé)",
    detail: "Pour dimanche 3 janvier · Plan refait",
    origine: "Mail de a@exemple.fr",
    quand: "22:41",
  });
});

test("rendez-vous, rappel et panne", () => {
  const { aVoir } = ranger(
    [
      notif("rdv", "RDV ajouté : Dentiste", "jeudi 17 décembre, 14:00 · Paris (mail de a@exemple.fr)", { rdv_id: 4 }),
      notif("routine", "Bouger : 20 min", "Pas de sport noté", { cree_le: "2026-12-25 18:00:00", lien: "/journal" }),
      notif("healthchecks", "Serveur Jarvis en panne", "DOWN", { cree_le: "2026-12-24 08:00:00", lien: "javascript:alert(1)" }),
    ],
    MAINTENANT,
  );
  const [rappel, rdv, panne] = aVoir;
  expect(rdv).toMatchObject({ titre: "Dentiste", detail: "jeudi 17 décembre, 14:00 · Paris", annulable: true });
  expect(rappel).toMatchObject({ titre: "Bouger : 20 min", quand: "hier", lien: `${JARVIS}/journal` });
  expect(panne).toMatchObject({ alerte: true, quand: "24 déc.", lien: null });
});

test("les messages de Jarvis passent devant", () => {
  const { aVoir } = ranger(
    [notif("tache", "Tâche ajoutée", "Payer"), notif("sommeil", "3 nuits sans sommeil noté"), notif("semaine", "Il manque 5 h")],
    MAINTENANT,
  );
  expect(aVoir.map((p: { source: string }) => p.source)).toEqual(["sommeil", "semaine", "tache"]);
});

test("GitHub est regroupé par dépôt, sauf un message sur le compte", () => {
  const { aVoir, depots, lues } = ranger(
    [
      notif("github", "[tim/jarvis] PR run failed: Interface web - feat(sante): import (abc)"),
      notif("github", "Re: [tim/jarvis] Corriger le titre (#12)"),
      notif("github", "[tim/portail] Run failed: CI - main"),
      notif("github", "[ACTION REQUIRED] Your account will soon require 2FA", "Hey"),
      notif("github", "[tim/jarvis] déjà lue", "", { lue: 1 }),
    ],
    MAINTENANT,
  );
  expect(depots.map((d: { nom: string; resume: string }) => [d.nom, d.resume])).toEqual([
    ["jarvis", "1 échec · 1 message"],
    ["portail", "1 échec"],
  ]);
  expect(depots[0].liste[0]).toMatchObject({ surtitre: "Interface web en échec", titre: "import (abc)" });
  expect(aVoir.map((p: { titre: string }) => p.titre)).toEqual(["Your account will soon require 2FA"]);
  expect(lues).toEqual([]);
});

test("un titre de mail ne peut pas sortir du code de la page", () => {
  expect(enCode({ titre: "</script><script>alert(1)" })).not.toContain("<");
});
