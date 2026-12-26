import { NextResponse, type NextRequest } from "next/server";

import { origineAutorisee } from "@/lib/hotes";
import { noter } from "@/lib/journal";

/**
 * Relais navigateur → API Python (`/api/jarvis/<chemin>` → `/api/v1/<chemin>`).
 *
 * Pourquoi un relais : le navigateur ne doit jamais connaître le jeton de l'API. Le jeton est lu
 * ici, côté serveur Next, dans `JARVIS_API_TOKEN` (web/.env.local) et ajouté à chaque appel.
 *
 * Contrats de sécurité (à préserver en modifiant ce fichier) :
 * - liste blanche `AUTORISEES` : seules les routes utilisées par l'interface passent ; toute autre
 *   répond 404, même avec un jeton valide ;
 * - écritures (tout sauf GET) : `Origin` identique à Jarvis, sinon 403 (anti-CSRF) ; l'hôte est
 *   vérifié en amont par `middleware.ts` (anti DNS rebinding) ;
 * - le corps est transmis tel quel : la validation est faite par l'API (Pydantic), une seule fois ;
 *   l'audio de la dictée (`audio/*`) passe en binaire avec son type, tout le reste en JSON ;
 * - le contenu d'un fichier des Savoirs (`CONTENU`) revient en flux, avec les en-têtes de l'API
 *   (type, nom, `nosniff`, `sandbox`) : c'est l'API qui décide de ce qui s'ouvre dans le navigateur.
 */
const BASE = process.env.JARVIS_API_URL ?? "http://127.0.0.1:8521";
// Une expression par route, ancrée (^…$) : pas de préfixe ouvert qui laisserait passer « …/../… ».
const AUTORISEES = [
  /^aujourdhui$/,
  /^config$/,
  /^compagnon$/,
  /^compagnon\/discuter$/,
  /^journal\/\d{4}-\d{2}-\d{2}$/,
  /^suivis(\/\d+)?$/,
  /^suivis\/valeurs\/\d{4}-\d{2}-\d{2}$/,
  /^automatisations$/,
  /^automatisations\/(routines|demandes)\/\d+$/,
  /^automatisations\/routines(\/\d+\/lancer)?$/,
  /^memoire$/,
  /^memoire\/faits(\/\d+)?$/,
  /^memoire\/methodes\/\d+$/,
  /^memoire\/reglages\/[a-z_]+$/,
  /^objectifs$/,
  /^objectifs\/\d+$/,
  /^objectifs\/\d+\/taches$/,
  /^taches$/,
  /^taches\/\d+$/,
  /^concentration$/,
  /^concentration\/(demarrer|pause|reprendre|arreter)$/,
  /^minuteur$/,
  /^sport$/,
  /^bilan$/,
  /^tendances$/,
  /^regles\/proposees\/\d+$/,
  /^accueil$/,
  /^meteo$/,
  /^agenda\/evenements$/,
  /^notifications$/,
  /^echanges$/,
  /^echanges\/pochettes\/\d+$/,
  /^notifications\/lues$/,
  /^notifications\/\d+\/(lue|annuler)$/,
  /^mails\/relever$/,
  /^plan$/,
  /^plan\/creneaux\/\d+$/,
  /^concentration\/ajouter$/,
  /^projet-todo\/\d+$/,
  /^systeme$/,
  /^systeme\/sauvegarde$/,
  /^systeme\/machine$/,
  /^finances$/,
  /^finances\/categories$/,
  /^finances\/categories\/\d+$/,
  /^finances\/banque$/,
  /^finances\/banque\/(banques|connexions|retour|relever)$/,
  /^finances\/banque\/connexions\/\d+$/,
  /^finances\/banque\/transactions\/\d+\/ignorer$/,
  /^finances\/lignes(\/\d+)?$/,
  /^finances\/epargne(\/livrets|\/projets|\/max|\/seuil)?$/,
  /^finances\/epargne\/(livrets|projets)\/\d+$/,
  /^finances\/epargne\/projets\/\d+\/mouvements$/,
  /^ecole$/,
  /^ecole\/(cours|travaux|revisions)$/,
  /^ecole\/(cours|travaux)\/\d+$/,
  /^savoirs$/,
  /^savoirs\/(recherche|actualiser)$/,
  /^savoirs\/fichiers\/\d+$/,
  /^savoirs\/fichiers\/\d+\/contenu$/,
  /^pilote$/,
  /^pilote\/(programmes|etapes|liens)$/,
  /^pilote\/(programmes|etapes|liens)\/\d+$/,
  /^projets$/,
  /^projets\/nlh\/jour$/,
  /^projets\/\d+$/,
  /^projets\/\d+\/phases$/,
  /^projets\/(nlh|\d+)\/(liens|notes)$/,
  /^projet-phases\/\d+\/taches$/,
  /^projet-(taches|liens|notes)\/\d+$/,
  /^sport\/seances(\/\d+)?$/,
  /^sport\/(sommeil|poids)\/\d{4}-\d{2}-\d{2}$/,
  /^minuteur\/(demarrer|pause|reprendre|passer|arreter)$/,
  /^ecran\/ouvrir$/,
  /^semaine$/,
  /^semaine\/\d{4}-\d{2}-\d{2}(\/revue)?$/,
  /^pilotest(\/\d+)?$/,
  /^logs$/,
  /^logs\/navigateur$/,
  /^cerveau\/notes$/,
  /^cerveau\/notes\/(\d{4}-\d{2}-\d{2}|aujourdhui)$/,
  /^cerveau\/notes\/(\d{4}-\d{2}-\d{2}|aujourdhui)\/trier$/,
  /^cerveau\/propositions$/,
  /^cerveau\/date$/,
  /^cerveau\/resume$/,
  /^cerveau\/propositions\/\d+\/(valider|refuser)$/,
  /^cerveau\/actions\/\d+\/annuler$/,
  /^dictee$/,
];

const CONTENU = /^savoirs\/fichiers\/\d+\/contenu$/;
const ENTETES_CONTENU = ["content-type", "content-length", "content-disposition", "x-content-type-options", "content-security-policy", "cache-control"];

type Contexte = { params: Promise<{ chemin: string[] }> };

/**
 * Transmet la requête à l'API et renvoie sa réponse telle quelle (statut et JSON).
 * L'API injoignable donne 503 avec un message lisible, pour que l'interface l'affiche.
 */
async function relayer(req: NextRequest, { params }: Contexte) {
  // Écritures : seulement depuis Jarvis lui-même (anti-CSRF ; l'hôte est vérifié par middleware.ts).
  if (req.method !== "GET" && !origineAutorisee(req.headers.get("origin"))) {
    return NextResponse.json({ detail: "Origine non autorisée" }, { status: 403 });
  }
  const chemin = (await params).chemin.join("/");
  if (!AUTORISEES.some((re) => re.test(chemin))) {
    return NextResponse.json({ detail: "Route inconnue" }, { status: 404 });
  }
  const type = req.headers.get("content-type") ?? "";
  const audio = /^audio\/[\w.+-]+$/.test(type);
  const corps = req.method === "GET" || req.method === "DELETE" ? undefined : audio ? await req.arrayBuffer() : await req.text();
  try {
    const reponse = await fetch(`${BASE}/api/v1/${chemin}${req.nextUrl.search}`, {
      method: req.method,
      body: corps,
      cache: "no-store",
      headers: {
        "Content-Type": audio ? type : "application/json",
        Authorization: `Bearer ${process.env.JARVIS_API_TOKEN ?? ""}`,
      },
    });
    if (CONTENU.test(chemin) && reponse.ok) {
      const entetes = new Headers();
      for (const nom of ENTETES_CONTENU) {
        const valeur = reponse.headers.get(nom);
        if (valeur) entetes.set(nom, valeur);
      }
      return new NextResponse(reponse.body, { status: reponse.status, headers: entetes });
    }
    return new NextResponse(await reponse.text(), {
      status: reponse.status,
      headers: { "Content-Type": "application/json" },
    });
  } catch (e) {
    await noter("ERROR", "relais", `${req.method} /api/v1/${chemin} : l'API ne répond pas (${e instanceof Error ? e.message : "erreur réseau"})`);
    return NextResponse.json({ detail: "L'API Jarvis ne répond pas." }, { status: 503 });
  }
}

export { relayer as DELETE, relayer as GET, relayer as PATCH, relayer as POST, relayer as PUT };
