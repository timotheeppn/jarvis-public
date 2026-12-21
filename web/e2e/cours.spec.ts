import { expect, test } from "./outils";

// Cours (index des savoirs) : les dossiers d'exemple (tests/fixtures/savoirs, cours fictifs) sont lus, rangés par
// matière, cherchables dans leur contenu, et un fichier montre ses fichiers reliés.
test("cours : actualiser, parcourir, ouvrir un fichier, reliés et recherche", async ({
  page,
}) => {
  await page.goto("/cours");
  await expect(
    page.getByRole("heading", { level: 1, name: "Base de connaissance" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Actualiser" }).click();
  const dossiers = page.getByRole("list", { name: "Dossiers" });
  await expect(page.getByText(/^6 fichiers/)).toBeVisible({ timeout: 20_000 });

  await dossiers.getByRole("link", { name: /Cours/ }).click();
  await page
    .getByRole("list", { name: "Dossiers" })
    .getByRole("link", { name: /UTC/ })
    .click();
  await page
    .getByRole("list", { name: "Dossiers" })
    .getByRole("link", { name: /GI03/ })
    .click();
  await page
    .getByRole("list", { name: "Dossiers" })
    .getByRole("link", { name: /AI38/ })
    .click();
  await page
    .getByRole("list", { name: "Dossiers" })
    .getByRole("link", { name: /TD/ })
    .click();
  await expect(
    page.getByRole("navigation", { name: "Fil d'Ariane" }),
  ).toContainText("GI03");
  await page
    .getByRole("list", { name: "Fichiers" })
    .getByRole("link", { name: /td1-unity\.md/ })
    .click();

  await expect(
    page.getByRole("heading", { level: 2, name: "td1-unity.md" }),
  ).toBeVisible();
  await expect(page.locator("pre")).toContainText("Rigidbody");
  await expect(page.getByRole("list", { name: /Même matière/ })).toContainText(
    "joueur.cs",
  );
  await expect(page.getByRole("list", { name: /Même sujet/ })).toContainText(
    "collisions.txt",
  );
  const ouvrir = page.getByRole("link", { name: "Ouvrir" });
  const r = await page.request.get((await ouvrir.getAttribute("href"))!);
  expect(r.headers()["content-type"]).toContain("text/plain");
  expect(await r.text()).toContain("premiers pas avec Unity");

  await page.getByRole("searchbox").fill("impropres");
  await page.getByRole("button", { name: "Chercher" }).click();
  const resultats = page.getByRole("list", { name: "Résultats" });
  await expect(resultats).toContainText("integrales.txt");
  await expect(resultats.locator("mark")).toContainText(/impropres/i);
});

test("cours : carte dans la vue du bas de l'accueil", async ({
  page,
}, info) => {
  test.skip(
    ["iphone", "ipad-portrait"].includes(info.project.name),
    "pas de vue du bas sur téléphone et iPad en portrait",
  );
  await page.goto("/");
  const carte = page
    .getByRole("navigation", { name: "Autres pages" })
    .getByRole("link", { name: /^Base de connaissance/ });
  await expect(carte).toHaveAttribute("href", "/cours");
  await page.goto("/ecole");
  await expect(
    page.getByRole("link", { name: "Mes fichiers de cours" }),
  ).toHaveCount(0);
});

// Galaxie : périodes, matières et notions ; une notion partagée relie deux matières, et le panneau
// mène à la liste. Les fichiers, masqués au départ, s'affichent d'une touche.
test("cours : galaxie, recherche d'une notion, panneau et retour à la liste", async ({
  page,
}) => {
  await page.goto("/cours");
  await page.getByRole("button", { name: "Actualiser" }).click();
  await expect(page.getByText(/^6 fichiers/)).toBeVisible({ timeout: 20_000 });
  await page
    .getByRole("navigation", { name: "Vue" })
    .getByRole("link", { name: "Galaxie" })
    .click();
  await expect(page).toHaveURL(/vue=galaxie/);
  await expect(
    page.getByRole("img", { name: /Galaxie : \d+ périodes/ }),
  ).toBeVisible();

  const fichiers = page
    .getByRole("group", { name: "Afficher" })
    .getByRole("button", { name: /Fichiers/ });
  await expect(fichiers).toHaveAttribute("aria-pressed", "false");
  await fichiers.click();
  await expect(fichiers).toHaveAttribute("aria-pressed", "true");

  await page
    .getByRole("searchbox", { name: "Chercher dans la galaxie" })
    .fill("rigid");
  await page
    .getByRole("list", { name: "Trouvés dans la galaxie" })
    .getByRole("button", { name: /rigidbody/ })
    .click();
  await expect(
    page.getByRole("heading", { level: 2, name: "rigidbody" }),
  ).toBeVisible();
  const relies = page.getByRole("list", { name: "Relié à" });
  await expect(relies).toContainText("AI38");
  await expect(relies).toContainText("AI25");

  // Rien ne déborde à l'horizontale, même panneau ouvert
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);

  await page.getByRole("link", { name: "Voir dans la base" }).click();
  await expect(page).toHaveURL(/q=rigidbody/);
  await expect(page.getByRole("list", { name: "Résultats" })).toContainText(
    "td1-unity.md",
  );
});
