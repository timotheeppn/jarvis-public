// Jarvis : notifications sur l'iPhone (Scriptable), widget et script.
// Installation : docs/mails.md.
//
// - Widget : les dernières notifications non lues (rendez-vous ajoutés depuis un mail, GitHub,
//   serveur en panne ou de retour). Toucher le widget ouvre le script.
// - À chaque passage, une notification iOS est envoyée pour chaque nouvelle notification de Jarvis
//   (l'identifiant de la dernière vue est gardé sur l'iPhone).
// - Script lancé à la main : la liste ; toucher une ligne propose « Ouvrir », « Annuler le RDV »
//   (pour un rendez-vous ajouté depuis un mail) et « Marquer lue ».
//
// Aucun jeton ici : le script passe par le relais web de Jarvis, joignable seulement dans ton
// réseau Tailscale. Pour une écriture, le relais exige l'en-tête Origin de Jarvis : on l'envoie.

// ⬇︎ Adresse de Jarvis dans Tailscale (celle que tu ouvres dans Safari), sans « / » final.
const JARVIS = "https://TON-PC.TON-TAILNET.ts.net";

const ACCENT = Color.dynamic(new Color("#8a5a32"), new Color("#d4a373"));
const ALERTE = Color.dynamic(new Color("#b4483b"), new Color("#e07a6d"));
const TEXTE = Color.dynamic(new Color("#18181b"), new Color("#f4f4f5"));
const DOUX = Color.dynamic(new Color("#6b6660"), new Color("#a1a1aa"));
const FOND = Color.dynamic(new Color("#f7f5f2"), new Color("#0e0e10"));
const SYMBOLES = { rdv: "calendar.badge.plus", tache: "checklist", ecole: "graduationcap", github: "chevron.left.forwardslash.chevron.right", healthchecks: "server.rack" };
const CLE_VUE = "jarvis-notifications-derniere-vue";

async function api(chemin, methode = "GET") {
  const r = new Request(`${JARVIS}/api/jarvis/${chemin}`);
  r.method = methode;
  r.timeoutInterval = 10;
  r.headers = { "Content-Type": "application/json", Origin: JARVIS };
  const json = await r.loadJSON();
  const statut = r.response.statusCode;
  if (statut >= 400) throw new Error(json.detail || `Erreur ${statut}`);
  return json;
}

/** Une notification iOS par nouvelle notification de Jarvis depuis le dernier passage. */
async function prevenir(liste) {
  const derniere = Keychain.contains(CLE_VUE) ? Number(Keychain.get(CLE_VUE)) : null;
  const nouvelles = derniere === null ? [] : liste.filter((n) => n.id > derniere);
  for (const n of nouvelles.reverse()) {
    const notif = new Notification();
    notif.title = n.titre;
    notif.body = n.texte || "";
    notif.openURL = n.lien || undefined;
    notif.threadIdentifier = `jarvis-${n.source}`;
    await notif.schedule();
  }
  if (liste.length) Keychain.set(CLE_VUE, String(Math.max(...liste.map((n) => n.id))));
}

function creerWidget(donnees, erreur, famille) {
  const w = new ListWidget();
  w.backgroundColor = FOND;
  w.refreshAfterDate = new Date(Date.now() + 10 * 60 * 1000);
  w.setPadding(14, 14, 14, 14);
  const tete = w.addStack();
  const titre = tete.addText("Jarvis");
  titre.font = Font.boldSystemFont(15);
  titre.textColor = ACCENT;
  tete.addSpacer();
  if (donnees) {
    const nb = tete.addText(String(donnees.non_lues));
    nb.font = Font.boldSystemFont(15);
    nb.textColor = donnees.non_lues ? ALERTE : DOUX;
  }
  w.addSpacer(8);
  if (erreur) {
    const t = w.addText(`Jarvis injoignable : ${erreur}`);
    t.font = Font.systemFont(12);
    t.textColor = ALERTE;
    return w;
  }
  const max = famille === "small" ? 3 : famille === "large" ? 9 : 4;
  const liste = donnees.notifications.slice(0, max);
  if (!liste.length) {
    const t = w.addText("Rien de nouveau.");
    t.font = Font.systemFont(13);
    t.textColor = DOUX;
  }
  for (const n of liste) {
    const ligne = w.addStack();
    ligne.centerAlignContent();
    const icone = ligne.addImage(SFSymbol.named(SYMBOLES[n.source] || "bell").image);
    icone.imageSize = new Size(13, 13);
    icone.tintColor = n.titre.includes("en panne") ? ALERTE : ACCENT;
    ligne.addSpacer(6);
    const t = ligne.addText(n.titre);
    t.font = Font.systemFont(13);
    t.textColor = TEXTE;
    t.lineLimit = 1;
    w.addSpacer(4);
  }
  w.addSpacer();
  return w;
}

async function liste() {
  const donnees = await api("notifications?limite=30");
  const table = new UITable();
  table.showSeparators = true;
  for (const n of donnees.notifications) {
    const ligne = new UITableRow();
    ligne.height = 64;
    const cellule = ligne.addText(n.titre, n.texte || "");
    cellule.titleFont = n.lue ? Font.systemFont(15) : Font.boldSystemFont(15);
    cellule.subtitleColor = Color.gray();
    ligne.onSelect = async () => {
      const menu = new Alert();
      menu.title = n.titre;
      menu.message = n.texte || "";
      const actions = [];
      if (n.lien) actions.push(["Ouvrir", () => Safari.open(n.lien)]);
      if (n.rdv_id) actions.push(["Annuler le RDV", () => api(`notifications/${n.id}/annuler`, "POST")]);
      if (!n.lue) actions.push(["Marquer lue", () => api(`notifications/${n.id}/lue`, "POST")]);
      actions.forEach(([nom]) => menu.addAction(nom));
      menu.addCancelAction("Fermer");
      const choix = await menu.presentSheet();
      if (choix >= 0) await actions[choix][1]();
    };
    table.addRow(ligne);
  }
  await table.present();
}

if (config.runsInWidget) {
  let donnees = null;
  let erreur = null;
  try {
    donnees = await api("notifications?non_lues=true&limite=10");
    await prevenir(donnees.notifications);
  } catch (e) {
    erreur = e.message;
  }
  Script.setWidget(creerWidget(donnees, erreur, config.widgetFamily));
} else {
  await liste();
}
Script.complete();
