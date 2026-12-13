// Jarvis : tâches du jour sur l'écran d'accueil de l'iPhone (widget Scriptable).
// Installation et limites : docs/widget.md.
//
// - Le widget montre les tâches à faire aujourd'hui et celles en retard (hors objectif : celles
//   de la note du jour et de la page Objectifs).
// - Toucher une tâche (widget moyen ou grand) la coche : Scriptable s'ouvre un instant et montre
//   la liste à jour.
// - Toucher ailleurs ouvre la page Objectifs de Jarvis (liste, calendrier, ajout de tâches).
//
// Aucun jeton ici : le widget passe par le relais web de Jarvis, joignable seulement dans ton
// réseau Tailscale. Pour une écriture, le relais exige l'en-tête Origin de Jarvis : on l'envoie.

// ⬇︎ Adresse de Jarvis dans Tailscale (celle que tu ouvres dans Safari), sans « / » final.
const JARVIS = "https://TON-PC.TON-TAILNET.ts.net";

const ACCENT = Color.dynamic(new Color("#8a5a32"), new Color("#d4a373"));
const ALERTE = Color.dynamic(new Color("#b4483b"), new Color("#e07a6d"));
const TEXTE = Color.dynamic(new Color("#18181b"), new Color("#f4f4f5"));
const DOUX = Color.dynamic(new Color("#6b6660"), new Color("#a1a1aa"));
const FOND = Color.dynamic(new Color("#f7f5f2"), new Color("#0e0e10"));

/** Aujourd'hui (AAAA-MM-JJ) à l'heure de l'iPhone. */
function aujourdhui() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

async function api(chemin, methode = "GET", corps) {
  const r = new Request(`${JARVIS}/api/jarvis/${chemin}`);
  r.method = methode;
  r.timeoutInterval = 10;
  r.headers = { "Content-Type": "application/json", Origin: JARVIS };
  if (corps !== undefined) r.body = JSON.stringify(corps);
  const json = await r.loadJSON();
  const statut = r.response.statusCode;
  if (statut >= 400) throw new Error(json.detail || `Erreur ${statut}`);
  return json;
}

/** Tâches ouvertes dues aujourd'hui ou en retard, les plus anciennes d'abord. */
async function tachesDuJour() {
  const jour = aujourdhui();
  const { taches } = await api("taches");
  return taches
    .filter((t) => (t.statut === "todo" || t.statut === "en_cours") && t.date_echeance && t.date_echeance.slice(0, 10) <= jour)
    .sort((a, b) => a.date_echeance.localeCompare(b.date_echeance));
}

function creerWidget(taches, erreur, famille) {
  const jour = aujourdhui();
  const w = new ListWidget();
  w.backgroundColor = FOND;
  w.url = `${JARVIS}/objectifs`;
  w.refreshAfterDate = new Date(Date.now() + 15 * 60 * 1000);
  w.setPadding(14, 14, 14, 14);

  const tete = w.addStack();
  tete.centerAlignContent();
  const titre = tete.addText("Aujourd'hui");
  titre.font = Font.boldSystemFont(15);
  titre.textColor = ACCENT;
  tete.addSpacer();
  if (!erreur) {
    const n = tete.addText(String(taches.length));
    n.font = Font.boldMonospacedSystemFont(15);
    n.textColor = DOUX;
  }
  w.addSpacer(8);

  if (erreur) {
    const t = w.addText(`Jarvis injoignable : ${erreur}`);
    t.font = Font.systemFont(12);
    t.textColor = ALERTE;
  } else if (taches.length === 0) {
    const t = w.addText("Rien à faire aujourd'hui.");
    t.font = Font.systemFont(13);
    t.textColor = DOUX;
  }

  const max = famille === "small" ? 3 : famille === "medium" ? 4 : 11;
  for (const tache of taches.slice(0, max)) {
    const retard = tache.date_echeance.slice(0, 10) < jour;
    const ligne = w.addStack();
    ligne.centerAlignContent();
    ligne.spacing = 8;
    // Petit widget : iOS n'y permet qu'une seule zone à toucher (tout le widget).
    if (famille !== "small") ligne.url = `scriptable:///run/${encodeURIComponent(Script.name())}?cocher=${tache.id}`;
    const cercle = ligne.addImage(SFSymbol.named("circle").image);
    cercle.imageSize = new Size(16, 16);
    cercle.tintColor = retard ? ALERTE : ACCENT;
    const libelle = ligne.addText(tache.titre);
    libelle.font = Font.systemFont(13);
    libelle.textColor = TEXTE;
    libelle.lineLimit = 1;
    w.addSpacer(famille === "small" ? 4 : 6);
  }
  if (taches.length > max) {
    const plus = w.addText(`+ ${taches.length - max} autre${taches.length - max > 1 ? "s" : ""}`);
    plus.font = Font.systemFont(11);
    plus.textColor = DOUX;
  }
  w.addSpacer();
  return w;
}

async function afficher(famille) {
  let taches = [];
  let erreur = null;
  try {
    taches = await tachesDuJour();
  } catch (e) {
    erreur = e.message;
  }
  const w = creerWidget(taches, erreur, famille);
  if (config.runsInWidget) Script.setWidget(w);
  else await w.presentLarge();
}

const aCocher = args.queryParameters && args.queryParameters.cocher;
if (aCocher) {
  // Lancé depuis le widget : on coche, puis on montre la liste à jour.
  try {
    await api(`taches/${aCocher}`, "PATCH", { fait: true });
  } catch (e) {
    const a = new Alert();
    a.title = "Tâche non cochée";
    a.message = e.message;
    await a.present();
  }
  await afficher("large");
} else {
  await afficher(config.widgetFamily || "large");
}
Script.complete();
