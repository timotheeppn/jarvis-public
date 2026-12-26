import AxeBuilder from "@axe-core/playwright";

import { expect, preparerRegle, test } from "./outils";

/** Bilan : cibles de la semaine, et une règle proposée ne s'applique qu'une fois acceptée. */
test("tendances : cibles de la semaine et règle proposée", async ({ page }, info) => {
  const jours = 11 + ["ordinateur", "iphone", "ipad-portrait", "ipad-paysage"].indexOf(info.project.name); // base partagée
  const regle = `Relance si rien n'est noté depuis ${jours} jours`;
  preparerRegle("silence_jours", String(jours));
  await page.goto("/bilan");
  const section = page.getByRole("region", { name: "Tes cibles et tes tendances" });
  await expect(section.getByRole("list", { name: "Cibles de la semaine" })).toContainText("Sport");
  await expect(section.getByRole("list", { name: "Règles proposées" })).toContainText(regle);

  const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(violations.map((v) => `${v.id} ${v.nodes[0].target}`)).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
  if (process.env.CAPTURES) await section.screenshot({ path: `${process.env.CAPTURES}/tendances-${info.project.name}.png` });

  await section.getByRole("button", { name: `Accepter : ${regle}` }).click();
  await expect(section.getByRole("status")).toContainText(`Règle acceptée : ${regle}`);
  await expect(section.getByRole("button", { name: `Accepter : ${regle}` })).toHaveCount(0);
});
