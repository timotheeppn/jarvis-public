import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";

import AxeBuilder from "@axe-core/playwright";

import { couloir } from "./couloirs";
import { expect, test } from "./outils";

const jour = (decalage: number) => {
  const d = new Date();
  d.setDate(d.getDate() + decalage);
  return d.toLocaleDateString("sv-SE", { timeZone: "Europe/Paris" });
};

/** Page École : un plan en retard est redistribué, et on peut dire ce qu'on a révisé. */
test("révisions : retard redistribué, temps noté à la main", async ({ page }, info) => {
  const nom = `Révisions ${info.project.name}`; // la base est partagée entre les appareils
  const uv = `MA${10 + ["ordinateur", "iphone", "ipad-portrait", "ipad-paysage"].indexOf(info.project.name)}`;
  const dossier = path.join(couloir(info.parallelIndex).dossier, "revisions");
  const fichier = path.join(dossier, `${info.project.name}.json`);
  const seance = (id: string, code: string, titre: string) => ({ id, uv: code, titre, heures: 1 });
  mkdirSync(dossier, { recursive: true });
  writeFileSync(
    fichier,
    JSON.stringify({
      nom,
      jours: [
        { date: jour(-1), taches: [seance("a", uv, "Fiche du cours")] },
        { date: jour(0), taches: [seance("b", "PH10", "Fiche du cours")] },
        { date: jour(2), taches: [seance("c", uv, "Annale")] },
      ],
    }),
  );
  try {
    await page.goto("/ecole");
    const plan = page.getByRole("region", { name: "Plan de révisions" }).filter({ hasText: nom });
    await expect(plan).toContainText("Tu as pris du retard");
    await expect(plan.getByRole("list", { name: "Séances du jour" })).toContainText(`${uv} · Fiche du cours (1 h)`);
    await plan.getByText("Temps par UV et prochains jours").click();
    await expect(plan).toContainText("Ne rentre plus dans le plan : PH10 1 h");

    await plan.getByLabel("J'ai révisé").selectOption(uv);
    await plan.getByLabel("Le (aujourd'hui si vide)").fill(jour(-1));
    await plan.getByRole("button", { name: "Noter" }).click();
    await expect(plan.getByRole("status")).toContainText(`Noté : ${uv}`);
    await expect(plan).toContainText("1 h faites sur 3 h");
    await expect(plan).not.toContainText("Tu as pris du retard");
    await expect(plan.getByRole("list", { name: "Séances du jour" })).toContainText("PH10 · Fiche du cours (1 h)");

    const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
    expect(violations.map((v) => `${v.id} ${v.nodes[0].target}`)).toEqual([]);
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
    if (process.env.CAPTURES) await plan.screenshot({ path: `${process.env.CAPTURES}/revisions-${info.project.name}.png` });
  } finally {
    rmSync(fichier, { force: true });
  }
});
