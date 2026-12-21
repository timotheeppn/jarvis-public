import path from "node:path";

import { test } from "../e2e/outils";

// Deux thèmes : sombre « Obsidienne et ambre » (défaut) et clair « Graphite et lavande ».
const THEMES = [
  { nom: "sombre-ambre", theme: "ambre", mode: "sombre" },
  { nom: "clair-lavande", theme: "lavande", mode: "clair" },
];
// `tableau` : accueil « Tableau de bord ». `bande` : taille du ScreenPad, sur ordinateur seulement.
const PAGES = [
  { nom: "accueil", adresse: "/" },
  { nom: "tableau", adresse: "/", tableau: true },
  { nom: "screenpad", adresse: "/ecran", bande: true },
];
const DOSSIER = path.resolve(__dirname, "../../docs/images");
const iso = (jours: number) =>
  new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Paris" }).format(new Date(Date.now() + jours * 86_400_000));

test.beforeAll(async ({ request }) => {
  const h = { Origin: "http://127.0.0.1:8540" };
  const api = (chemin: string, data: object) => request.post(`http://127.0.0.1:8540/api/jarvis${chemin}`, { headers: h, data });
  const existants = await (await request.get("http://127.0.0.1:8540/api/jarvis/objectifs")).json();
  if (JSON.stringify(existants).includes("semi-marathon")) return; // déjà rempli par l'autre appareil
  const obj = await (await api("/objectifs", { titre: "Courir un semi-marathon", domaine: "sport", date_cible: iso(90) })).json();
  for (const [titre, j] of [["Sortie longue de 12 km", 1], ["Séance de fractionné", 3]] as const)
    await api(`/objectifs/${obj.id}/taches`, { titre, date_echeance: iso(j) });
  const obj2 = await (await api("/objectifs", { titre: "Réussir le partiel de maths", domaine: "ecole", date_cible: iso(30) })).json();
  for (const [titre, j] of [["Fiche sur les séries entières", 0], ["Annales 2024", 2], ["TD d'intégrales", 6]] as const)
    await api(`/objectifs/${obj2.id}/taches`, { titre, date_echeance: iso(j) });
  for (const [titre, j] of [["Appeler le garage", 0], ["Rendre les livres à la bibliothèque", -1], ["Acheter un cadeau pour Sam", 5]] as const)
    await api("/taches", { titre, date_echeance: iso(j) });
  for (const [minutes, domaine, j] of [[50, "ecole", 0], [25, "projet-perso", 0], [90, "ecole", -1], [50, "sport", -2], [75, "projet-perso", -3]] as const)
    await api("/concentration/ajouter", { minutes, domaine, date: iso(j) });
  await api("/plan", {});
});

for (const t of THEMES) {
  test(`captures ${t.nom}`, async ({ page }, info) => {
    await page.addInitScript(([theme, mode]) => {
      localStorage.setItem("jarvis:theme", theme);
      localStorage.setItem("jarvis:mode", mode);
    }, [t.theme, t.mode]);
    for (const p of PAGES) {
      if (p.bande && info.project.name !== "ordinateur") continue;
      if (p.bande) await page.setViewportSize({ width: 1536, height: 412 });
      await page.context().addCookies([{ name: "jarvis_accueil", value: p.tableau ? "tableau" : "jarvis", url: info.project.use.baseURL! }]);
      await page.goto(p.adresse);
      await page.waitForLoadState("networkidle");
      await page.waitForTimeout(800); // animations d'entrée
      await page.screenshot({ path: `${DOSSIER}/${p.nom}-${info.project.name}-${t.nom}.png` });
    }
  });
}
