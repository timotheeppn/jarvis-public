import { chromium } from "@playwright/test";

import { expect, test } from "./outils";

/**
 * Lighthouse (Google), sur ordinateur : notes de performance, d'accessibilité et de bonnes
 * pratiques de quelques pages, sur la version construite (next build). Une note sous le seuil
 * fait échouer le test, avec le détail des audits ratés. La performance dépend de la machine :
 * son seuil laisse de la marge, les deux autres notes sont stables.
 */

const PAGES = ["/", "/journal", "/finances", "/objectifs"];
const SEUILS = { performance: 0.9, accessibility: 1, "best-practices": 1 };
const PORT = 9333;

test("Lighthouse : performance, accessibilité et bonnes pratiques", async ({ baseURL }, info) => {
  test.skip(info.project.name !== "ordinateur", "une seule mesure, sur ordinateur");
  test.setTimeout(180_000);
  const { default: lighthouse } = await import("lighthouse");
  const navigateur = await chromium.launch({
    args: [`--remote-debugging-port=${PORT}`],
    executablePath: process.env.PW_CHROMIUM_PATH || undefined,
    env: { ...process.env, TZ: "Europe/Paris" }, // même jour que Jarvis, même si la machine est en UTC
  });
  const defauts: string[] = [];
  try {
    for (const chemin of PAGES) {
      const r = await lighthouse(`${baseURL}${chemin}`, {
        port: PORT,
        output: "json",
        logLevel: "error",
        onlyCategories: Object.keys(SEUILS),
        formFactor: "desktop",
        screenEmulation: { mobile: false, width: 1350, height: 940, deviceScaleFactor: 1, disabled: false },
        throttlingMethod: "provided", // pas de bridage simulé : le serveur est local
      });
      const lhr = r!.lhr;
      const notes = Object.entries(SEUILS).map(([cat, seuil]) => {
        const c = lhr.categories[cat];
        if ((c.score ?? 0) < seuil) {
          // Audits ratés, avec les éléments en cause (sélecteurs) pour corriger sans relancer.
          const rates = c.auditRefs
            .filter((a) => a.weight > 0 && (lhr.audits[a.id].score ?? 1) < 0.9)
            .map((a) => {
              const items = ((lhr.audits[a.id].details as { items?: { node?: { selector?: string } }[] } | undefined)?.items ?? [])
                .map((i) => i.node?.selector)
                .filter(Boolean)
                .slice(0, 3);
              return items.length ? `${a.id} : ${items.join(" | ")}` : a.id;
            })
            .join(", ");
          defauts.push(`${chemin} · ${cat} ${Math.round((c.score ?? 0) * 100)} < ${seuil * 100} (${rates})`);
        }
        return `${cat} ${Math.round((c.score ?? 0) * 100)}`;
      });
      info.annotations.push({ type: "lighthouse", description: `${chemin} : ${notes.join(" · ")}` });
      console.log(`Lighthouse ${chemin} : ${notes.join(" · ")}`);
    }
  } finally {
    await navigateur.close();
  }
  expect(defauts, defauts.join("\n")).toEqual([]);
});
