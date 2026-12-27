import { execFileSync } from "node:child_process";
import { writeFileSync } from "node:fs";
import path from "node:path";

import { test } from "../e2e/outils";

// Deux thèmes : sombre « Obsidienne et ambre » et clair « Graphite et lavande » (défaut).
const THEMES = [
  { nom: "sombre-ambre", theme: "ambre", mode: "sombre" },
  { nom: "clair-lavande", theme: "lavande", mode: "clair" },
];
// `accueil` : visuel choisi (« cartes » : ordinateur seulement, même accueil sur téléphone). `bande` : taille du ScreenPad, sur ordinateur seulement.
const PAGES = [
  { nom: "accueil", adresse: "/" },
  { nom: "tableau", adresse: "/", accueil: "tableau" },
  { nom: "cartes", adresse: "/", accueil: "cartes" },
  { nom: "screenpad", adresse: "/ecran", bande: true },
];
const DOSSIER = path.resolve(__dirname, "../../docs/images");
const SAVOIRS_DEMO = "web/captures/savoirs";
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
  await remplirDemo(request, api);
});

/** Données factices des captures de la release : journal de deux semaines (bilan, santé),
 * école, finances et projets d'épargne, cours indexés et une pochette de révision. */
async function remplirDemo(
  request: import("@playwright/test").APIRequestContext,
  api: (chemin: string, data: object) => Promise<import("@playwright/test").APIResponse>,
) {
  const h = { Origin: "http://127.0.0.1:8540" };
  const envoyer = (methode: "put" | "patch", chemin: string, data: object) => request[methode](`http://127.0.0.1:8540/api/jarvis${chemin}`, { headers: h, data });
  const sports = ["Salle de musculation", "Plein air · piste", "Plein air · vélo"];
  for (let j = -13; j <= 0; j++) {
    const seances = j % 2 === 0 ? [{ categorie: sports[(-j / 2) % 3], duree_min: 45 + ((-j * 7) % 30) }] : [];
    await envoyer("put", `/journal/${iso(j)}`, { poids_kg: 72 - (13 + j) * 0.1, coucher: j % 3 ? "23:10" : "00:20", lever: "07:15", ecran_min: 150 - (13 + j) * 4, seances });
    if (j < 0) await api("/concentration/ajouter", { minutes: 40 + ((-j * 13) % 70), domaine: j % 3 ? "ecole" : "sport", date: iso(j) });
  }
  const cours = await (await api("/ecole/cours", { code: "MA21", intitule: "Probabilités", semestre: "L2" })).json();
  await api("/ecole/travaux", { genre: "examen", titre: "Partiel de probabilités", date_echeance: iso(9), cours_id: cours.id });
  await api("/ecole/travaux", { genre: "devoir", titre: "DM de diagonalisation", date_echeance: iso(4) });
  await api("/ecole/travaux", { genre: "devoir", titre: "TP graphes : Dijkstra", date_echeance: iso(12) });

  const t = await (await request.get("http://127.0.0.1:8540/api/jarvis/finances")).json();
  await envoyer("patch", `/finances/lignes/${t.revenus_lignes[0].id}`, { montant_centimes: 165000 });
  for (const c of t.categories) {
    const montant = { Logement: 52000, Courses: 22000, Transport: 3500, Abonnements: 2500, Santé: 1500 }[c.nom as string];
    if (montant !== undefined) await envoyer("patch", `/finances/categories/${c.id}`, { plafond_centimes: montant });
  }
  await envoyer("put", "/finances/epargne/livrets", { nom: "Livret A", solde_centimes: 240000 });
  await envoyer("put", "/finances/epargne/livrets", { nom: "LDDS", solde_centimes: 60000 });
  await envoyer("put", "/finances/epargne/max", { max_mensuel_centimes: 50000 });
  for (const [nom, cible, date] of [["Permis de conduire", 150000, iso(150)], ["Ordinateur portable", 120000, null], ["Voyage à Lisbonne", 90000, iso(240)], ["Moto", 600000, iso(300)]] as const)
    await api("/finances/epargne/projets", { nom, cible_centimes: cible, date_cible: date });

  // Les erreurs du démarrage des serveurs (API pas encore prête) ne vont pas dans la carte Logs
  writeFileSync(path.resolve(__dirname, "../../data/e2e/jarvis.log"), "");
  // Cours factices (captures/savoirs) indexés, puis une pochette de révision
  const script = [
    "from src.database.connection import db_session",
    "from src.services import pochettes, savoirs",
    "savoirs.indexer()",
    "with db_session() as conn:",
    "    pochettes.regrouper(conn, 'Révisions de probabilités', 'Maths')",
  ].join("\n");
  execFileSync(process.env.PYTHON ?? "python", ["-c", script], {
    cwd: path.resolve(__dirname, "../.."),
    env: { ...process.env, JARVIS_DB: "data/e2e/jarvis-e2e.db", JARVIS_SAVOIRS_DOSSIERS: SAVOIRS_DEMO, JARVIS_OBSIDIAN: "data/e2e/obsidian", JARVIS_IA: "0", JARVIS_LOG_FILE: path.resolve(__dirname, "../../data/e2e/jarvis.log") },
  });
}

// Pages de la release, thème par défaut (clair lavande) : les 6 pages autour de Jarvis (menu 1), la vue des cartes
// (menu 2 ; sur téléphone, les cartes des onglets), et les nouveautés. `vue2` : l'accueil basculé
// sur les cartes (Page suivante). `telephone` : iPhone seulement.
const RELEASE = [
  { nom: "menu-jarvis", adresse: "/" },
  { nom: "menu-cartes", adresse: "/", vue2: true },
  { nom: "menu-onglets", adresse: "/menu", telephone: true },
  { nom: "journal", adresse: "/journal" },
  { nom: "agenda", adresse: "/agenda", section: "Calendrier" },
  { nom: "objectifs", adresse: "/objectifs" },
  { nom: "concentration", adresse: "/concentration" },
  { nom: "sante", adresse: "/sport" },
  { nom: "ecole", adresse: "/ecole" },
  { nom: "finances", adresse: "/finances" },
  { nom: "galaxie", adresse: "/cours?vue=galaxie", attente: 4000 },
  { nom: "pochettes", adresse: "/cours?vue=pochettes" },
  { nom: "bilan", adresse: "/bilan" },
];

test("captures de la release", async ({ page }, info) => {
  test.setTimeout(90_000);
  const pc = info.project.name === "ordinateur";
  if (pc) await page.setViewportSize({ width: 1440, height: 900 });
  await page.context().addCookies([{ name: "jarvis_accueil", value: "jarvis", url: info.project.use.baseURL! }]);
  for (const p of RELEASE) {
    if (p.telephone && pc) continue;
    await page.goto(p.adresse);
    await page.waitForLoadState("networkidle");
    if (p.vue2) {
      await page.waitForTimeout(800);
      await page.keyboard.press("PageDown");
    }
    if (p.section) await page.getByRole("button", { name: p.section }).evaluate((el) => el.closest("section")?.scrollIntoView({ block: "start" }));
    await page.waitForTimeout(p.attente ?? 1200);
    await page.screenshot({ path: `${DOSSIER}/release/${p.nom}-${info.project.name}.png` });
  }
});

for (const t of THEMES) {
  test(`captures ${t.nom}`, async ({ page }, info) => {
    await page.addInitScript(([theme, mode]) => {
      localStorage.setItem("jarvis:theme", theme);
      localStorage.setItem("jarvis:mode", mode);
    }, [t.theme, t.mode]);
    for (const p of PAGES) {
      if ((p.bande || p.accueil === "cartes") && info.project.name !== "ordinateur") continue;
      await page.setViewportSize(info.project.use.viewport!);
      if (p.bande) await page.setViewportSize({ width: 1536, height: 412 });
      await page.context().addCookies([{ name: "jarvis_accueil", value: p.accueil ?? "jarvis", url: info.project.use.baseURL! }]);
      await page.goto(p.adresse);
      await page.waitForLoadState("networkidle");
      await page.waitForTimeout(800); // animations d'entrée
      await page.screenshot({ path: `${DOSSIER}/${p.nom}-${info.project.name}-${t.nom}.png` });
    }
  });
}
