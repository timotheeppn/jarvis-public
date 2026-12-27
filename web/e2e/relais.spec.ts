import { expect, test } from "./outils";

test("le relais refuse une route inconnue de l'API", async ({ request }) => {
  const r = await request.get("/api/jarvis/workouts");
  expect(r.status()).toBe(404);
});

test("le relais refuse les écritures d'un autre site et les hôtes inconnus", async ({
  request,
  baseURL,
}) => {
  const autreSite = await request.post("/api/jarvis/compagnon/discuter", {
    headers: {
      Origin: "https://site-malveillant.example",
      "Content-Type": "text/plain",
    },
    data: JSON.stringify({ message: "test" }),
  });
  expect(autreSite.status()).toBe(403);
  const sansOrigine = await request.post("/api/jarvis/compagnon/discuter", {
    data: { message: "test" },
  });
  expect(sansOrigine.status()).toBe(403);
  const rebinding = await request.get("/api/jarvis/finances", {
    headers: { Host: `attaquant.example:${new URL(baseURL!).port}` },
  });
  expect(rebinding.status()).toBe(421);
  const page = await request.get("/", {
    headers: { Host: `attaquant.example:${new URL(baseURL!).port}` },
  });
  expect(page.status()).toBe(421);
  const legitime = await request.post("/api/jarvis/compagnon/discuter", {
    headers: { Origin: new URL(baseURL!).origin },
    data: { message: "Où j'en suis ?" },
  });
  expect(legitime.status()).toBe(200);
  expect((await request.get("/")).headers()["x-frame-options"]).toBe("DENY");
});
