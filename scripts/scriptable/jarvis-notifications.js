// Jarvis : notifications sur l'iPhone (Scriptable), widget et script.
// Installation : docs/mails.md.
//
// - Widget : ce qu'il y a à voir (rendez-vous, tâches, examens, serveur…), GitHub en un compteur.
//   Toucher le widget ouvre la liste.
// - À chaque passage du widget, une notification iOS part pour chaque nouveauté de Jarvis, et une
//   seule pour toutes celles de GitHub (l'identifiant de la dernière vue est gardé sur l'iPhone).
// - Script lancé à la main : la liste. Le rond marque comme lu ; toucher une ligne montre le
//   détail, « Ouvrir » et « Annuler le RDV » (rendez-vous ajouté depuis un mail).
//
// Aucun jeton ici : le script passe par le relais web de Jarvis, joignable seulement dans ton
// réseau Tailscale. Pour une écriture, le relais exige l'en-tête Origin de Jarvis : on l'envoie.

// ⬇︎ Adresse de Jarvis dans Tailscale (celle que tu ouvres dans Safari), sans « / » final.
const JARVIS = "https://TON-PC.TON-TAILNET.ts.net";

const CLE_VUE = "jarvis-notifications-derniere-vue";
// Source d'une notification → symbole du widget (SF Symbols). La liste a ses propres dessins
// (ICONES, dans `page`). Une source inconnue prend la cloche.
const SYMBOLES = {
  rdv: "calendar",
  tache: "checklist",
  ecole: "graduationcap.fill",
  routine: "repeat",
  silence: "square.and.pencil",
  sommeil: "moon.fill",
  semaine: "target",
  analyse: "chart.line.uptrend.xyaxis",
  regle: "slider.horizontal.3",
  healthchecks: "server.rack",
  github: "chevron.left.forwardslash.chevron.right",
};

// Messages de Jarvis lui-même : toujours en premier, dans la liste comme dans le widget.
const DE_JARVIS = ["silence", "sommeil", "semaine", "analyse", "regle", "routine"];

// ── Mise en forme (calculs purs, testés dans web/lib/scriptable.test.ts) ─────────────────────

const pluriel = (n, un, plusieurs = `${un}s`) => `${n} ${n > 1 ? plusieurs : un}`;

/** « 22:41 » aujourd'hui, « hier », sinon « 24 déc. ». `creeLe` : « AAAA-MM-JJ HH:MM:SS ». */
function quand(creeLe, maintenant) {
  const [a, m, j] = creeLe.slice(0, 10).split("-").map(Number);
  const minuit = new Date(maintenant.getFullYear(), maintenant.getMonth(), maintenant.getDate());
  const jours = Math.round((minuit - new Date(a, m - 1, j)) / 86400000);
  if (jours <= 0) return creeLe.slice(11, 16);
  if (jours === 1) return "hier";
  const mois = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];
  return `${j} ${mois[m - 1]}`;
}

/** Lien à ouvrir : https, ou une page de Jarvis (« /journal »). */
function lienSur(lien) {
  if (/^\/(?!\/)/.test(lien || "")) return JARVIS + lien;
  return /^https:\/\//.test(lien || "") ? lien : null;
}

/** Une notification de Jarvis, prête à afficher : l'essentiel dans `titre`, le reste autour. */
function presenter(n, maintenant) {
  const p = {
    id: n.id,
    source: n.source,
    quand: quand(n.cree_le, maintenant),
    lien: lienSur(n.lien),
    annulable: Boolean(n.rdv_id),
    alerte: n.source === "healthchecks" && n.titre.includes("en panne"),
    surtitre: "",
    titre: n.titre,
    detail: "",
    origine: "",
    deJarvis: DE_JARVIS.includes(n.source),
    depot: null,
    echec: false,
  };
  const texte = (n.texte || "").trim();

  if (n.source === "github") {
    // « Re: [tim/jarvis] PR run failed: CI - feat(x): sujet » → CI en échec · sujet
    const m = n.titre.match(/^(?:Re: ?)*\[[^\]/]+\/([^\]]+)\] *(.*)$/i);
    p.surtitre = "GitHub";
    if (!m) {
      p.titre = n.titre.replace(/^\[[^\]]*\] */, "") || n.titre; // message sur le compte
      p.detail = texte;
      return p;
    }
    p.depot = m[1];
    const run = m[2].match(/^(?:PR )?run failed: *(.+?) - (.+)$/i);
    p.echec = Boolean(run);
    if (run) p.surtitre = `${run[1]} en échec`;
    p.titre = (run ? run[2] : m[2]).replace(/^[a-z]+(\([^)]*\))?!?: */, "");
    return p;
  }

  const mail = texte.match(/\(mail de ([^)]+)\)/);
  if (mail) p.origine = `Mail de ${mail[1]}`;
  const [avant, apres = ""] = mail ? texte.split(mail[0]) : [texte];
  const corps = avant.trim();
  const plan = apres.trim();
  if (["rdv", "tache", "ecole"].includes(n.source)) {
    const i = n.titre.indexOf(" : ");
    if (i > 0) {
      p.surtitre = n.titre.slice(0, i);
      p.titre = n.titre.slice(i + 3);
      p.detail = corps;
    } else if (corps) {
      p.surtitre = n.titre;
      const echeance = n.source === "tache" && corps.match(/^(.+), pour (.+?)\.?$/);
      p.titre = echeance ? echeance[1] : corps.replace(/\.$/, "");
      p.detail = echeance ? `Pour ${echeance[2]}` : "";
    }
  } else if (n.source !== "healthchecks") {
    p.detail = corps; // celui de healthchecks.io répète le titre (« UP | jarvis »)
  }
  if (plan) p.detail = [p.detail, plan].filter(Boolean).join(" · ");
  return p;
}

/** « 3 échecs · 2 messages » pour des notifications GitHub. */
function resumeGithub(liste) {
  const echecs = liste.filter((p) => p.echec).length;
  const autres = liste.length - echecs;
  return [echecs && pluriel(echecs, "échec"), autres && pluriel(autres, "message")]
    .filter(Boolean)
    .join(" · ");
}

/** Trie : ce qu'il y a à voir (les messages de Jarvis d'abord), les dépôts GitHub (un groupe chacun), les dernières déjà lues. */
function ranger(notifications, maintenant = new Date()) {
  const toutes = notifications.map((n) => ({ ...presenter(n, maintenant), lue: Boolean(n.lue) }));
  const nonLues = toutes.filter((p) => !p.lue);
  const depots = [];
  for (const p of nonLues.filter((x) => x.depot)) {
    let groupe = depots.find((d) => d.nom === p.depot);
    if (!groupe) depots.push((groupe = { nom: p.depot, liste: [] }));
    groupe.liste.push(p);
  }
  for (const d of depots) d.resume = resumeGithub(d.liste);
  return {
    aVoir: nonLues.filter((p) => !p.depot).sort((a, b) => b.deJarvis - a.deJarvis), // tri stable
    depots,
    lues: toutes.filter((p) => p.lue && !p.depot).slice(0, 15),
  };
}

// ── Échanges avec Jarvis ─────────────────────────────────────────────────────────────────────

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

function retenirVues(notifications) {
  if (!notifications.length) return;
  const vue = Keychain.contains(CLE_VUE) ? Number(Keychain.get(CLE_VUE)) : 0;
  Keychain.set(CLE_VUE, String(Math.max(vue, ...notifications.map((n) => n.id))));
}

/** Notifications iOS des nouveautés depuis le dernier passage ; GitHub en une seule. */
async function prevenir(notifications) {
  const derniere = Keychain.contains(CLE_VUE) ? Number(Keychain.get(CLE_VUE)) : null;
  const nouvelles = derniere === null ? [] : notifications.filter((n) => n.id > derniere);
  const { aVoir, depots } = ranger(nouvelles);
  const envois = aVoir.reverse().map((p) => ({
    titre: p.titre,
    sousTitre: p.surtitre,
    corps: p.detail,
    lien: p.lien,
    fil: p.source,
  }));
  if (depots.length) {
    envois.push({
      titre: `GitHub : ${resumeGithub(depots.flatMap((d) => d.liste))}`,
      sousTitre: "",
      corps: depots.map((d) => `${d.nom} : ${d.resume}`).join("\n"),
      lien: null,
      fil: "github",
    });
  }
  for (const e of envois) {
    const notif = new Notification();
    notif.title = e.titre;
    if (e.sousTitre) notif.subtitle = e.sousTitre;
    notif.body = e.corps;
    notif.openURL = e.lien || URLScheme.forRunningScript();
    notif.threadIdentifier = `jarvis-${e.fil}`;
    await notif.schedule();
  }
  retenirVues(notifications);
}

// ── Widget ───────────────────────────────────────────────────────────────────────────────────

function creerWidget(donnees, erreur, famille) {
  // Couleurs « Graphite & Lavande » (docs/design.md), claires puis sombres.
  const duo = (clair, sombre) => Color.dynamic(new Color(clair), new Color(sombre));
  const accent = duo("#4f5bc4", "#7c84ea");
  const alerte = duo("#b4483b", "#e07a6d");
  const texte = duo("#18181b", "#f4f4f5");
  const doux = duo("#52525b", "#a1a1aa");
  const pastille = duo("#eceefa", "#23253a");

  const petit = famille === "small";
  const w = new ListWidget();
  w.backgroundColor = duo("#ffffff", "#16171a");
  w.refreshAfterDate = new Date(Date.now() + 10 * 60 * 1000);
  w.url = URLScheme.forRunningScript();
  w.setPadding(14, 14, 14, 14);

  const ecrire = (pile, contenu, police, couleur, lignes = 1) => {
    const t = pile.addText(contenu);
    t.font = police;
    t.textColor = couleur;
    t.lineLimit = lignes;
    return t;
  };

  const { aVoir, depots } = donnees || { aVoir: [], depots: [] };
  const tete = w.addStack();
  tete.centerAlignContent();
  ecrire(tete, "Jarvis", Font.boldSystemFont(15), accent);
  if (aVoir.length) {
    tete.addSpacer(6);
    ecrire(tete, String(aVoir.length), Font.semiboldSystemFont(13), doux);
  }
  tete.addSpacer();
  const github = depots.reduce((n, d) => n + d.liste.length, 0);
  if (github) ecrire(tete, `GitHub ${github}`, Font.mediumSystemFont(11), doux);
  w.addSpacer(petit ? 10 : 8);

  if (erreur || !aVoir.length) {
    w.addSpacer();
    ecrire(w, erreur ? "Jarvis injoignable" : "Rien à voir", Font.semiboldSystemFont(14), erreur ? alerte : texte);
    w.addSpacer(2);
    ecrire(w, erreur ? "Vérifie que Tailscale est activé." : "Tu es à jour.", Font.systemFont(12), doux, 2);
    w.addSpacer();
    return w;
  }

  const max = petit ? 2 : famille === "large" ? 8 : 3;
  const montrees = aVoir.slice(0, max);
  for (const [i, p] of montrees.entries()) {
    if (i) w.addSpacer(petit ? 8 : 6);
    const ligne = w.addStack();
    ligne.centerAlignContent();
    if (!petit) {
      const rond = ligne.addStack();
      rond.size = new Size(28, 28);
      rond.cornerRadius = 8;
      rond.backgroundColor = pastille;
      rond.centerAlignContent();
      const icone = rond.addImage(SFSymbol.named(SYMBOLES[p.source] || "bell.fill").image);
      icone.imageSize = new Size(15, 15);
      icone.tintColor = p.alerte ? alerte : accent;
      ligne.addSpacer(10);
    }
    const colonne = ligne.addStack();
    colonne.layoutVertically();
    ecrire(colonne, p.titre, Font.semiboldSystemFont(13), p.alerte ? alerte : texte, petit ? 2 : 1);
    const sous = petit ? p.detail || p.surtitre : [p.surtitre, p.detail].filter(Boolean).join(" · ");
    ecrire(colonne, sous || p.quand, Font.systemFont(11), doux);
    ligne.addSpacer();
  }
  w.addSpacer();
  return w;
}

// ── Liste (page web affichée par Scriptable) ─────────────────────────────────────────────────

const STYLE = `
:root { color-scheme: light dark; --fond:#fafafa; --carte:#fff; --bord:rgba(24,24,27,.09); --texte:#18181b;
  --doux:#52525b; --accent:#4f5bc4; --sur-accent:#fff; --pastille:#eceefa; --alerte:#b4483b; --fond-alerte:#fbeceb; }
@media (prefers-color-scheme: dark) { :root { --fond:#0f1012; --carte:#16171a; --bord:rgba(255,255,255,.08);
  --texte:#f4f4f5; --doux:#a1a1aa; --accent:#8f96f0; --sur-accent:#0d0f24; --pastille:#23253a; --alerte:#e07a6d; --fond-alerte:#33201e; } }
* { box-sizing: border-box; margin: 0; -webkit-tap-highlight-color: transparent; }
body { background: var(--fond); color: var(--texte); font: 16px/1.35 -apple-system, system-ui, sans-serif;
  padding: 8px 16px calc(32px + env(safe-area-inset-bottom)); -webkit-text-size-adjust: 100%; overflow-wrap: anywhere; }
button { font: inherit; color: inherit; background: none; border: 0; padding: 0; text-align: left; min-height: 44px; }
header { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 4px; }
h1 { font-size: 28px; letter-spacing: -.02em; }
h2 { font-size: 13px; font-weight: 600; color: var(--doux); margin: 20px 4px 8px; }
.lien { color: var(--accent); font-size: 15px; font-weight: 600; flex: none; }
.carte { background: var(--carte); border: 1px solid var(--bord); border-radius: 16px; overflow: hidden; }
.ligne + .ligne { border-top: 1px solid var(--bord); }
.tete { display: flex; align-items: flex-start; }
.ouvrir { flex: 1; min-width: 0; display: flex; gap: 12px; padding: 12px 0 12px 12px; }
.icone { flex: none; width: 36px; height: 36px; border-radius: 10px; background: var(--pastille); color: var(--accent);
  display: grid; place-items: center; }
.icone svg { width: 19px; height: 19px; }
.alerte .icone { background: var(--fond-alerte); color: var(--alerte); }
.corps { flex: 1; min-width: 0; }
.haut { display: flex; justify-content: space-between; gap: 8px; font-size: 13px; color: var(--doux); }
.heure { flex: none; font-variant-numeric: tabular-nums; }
.titre { font-weight: 600; }
.detail { font-size: 14px; color: var(--doux); margin-top: 2px; }
.replie .titre { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden; }
.replie .detail { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; overflow: hidden; }
.lire { flex: none; width: 52px; height: 60px; display: grid; place-items: center; }
.lire i { width: 24px; height: 24px; border: 1.5px solid var(--doux); border-radius: 50%; display: grid; place-items: center; color: transparent; }
.lire:active i { background: var(--accent); border-color: var(--accent); color: var(--sur-accent); }
.lire svg { width: 14px; height: 14px; }
.lue .titre { font-weight: 400; } .lue .ouvrir { padding-right: 12px; }
.plus { padding: 0 12px 12px 60px; font-size: 14px; color: var(--doux); }
.replie > .plus { display: none; }
.actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
.actions button { padding: 0 16px; border-radius: 12px; background: var(--pastille); color: var(--accent); font-size: 15px; font-weight: 600; }
.actions .danger { background: var(--fond-alerte); color: var(--alerte); }
.sous { display: block; width: 100%; padding: 10px 0; border-top: 1px solid var(--bord); color: var(--texte); font-size: 15px; }
.sous small { display: block; font-size: 13px; color: var(--doux); } .sous .rouge { color: var(--alerte); }
.vide { padding: 28px 20px; text-align: center; color: var(--doux); font-size: 15px; }
.vide b { display: block; color: var(--texte); font-size: 17px; margin-bottom: 2px; }
#message { position: sticky; top: 8px; z-index: 1; margin-bottom: 12px; padding: 12px 16px; border-radius: 12px;
  background: var(--fond-alerte); color: var(--alerte); font-size: 14px; }
#message:empty { display: none; }
`;

/** Code de la page (exécuté dans la page, pas par Scriptable). Tout passe par `textContent` :
 *  les titres viennent de mails, ils ne doivent jamais être lus comme du HTML. */
function page() {
  const trait = (d) =>
    `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>`;
  const ICONES = {
    rdv: "M8 2v4M16 2v4M3 10h18M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z",
    tache: "M3 6l2 2 4-4M3 17l2 2 4-4M13 6h8M13 18h8",
    ecole: "M22 9L12 4 2 9l10 5 10-5zM6 11v5c0 2 3 3 6 3s6-1 6-3v-5M22 9v6",
    routine: "M17 2l4 4-4 4M3 11V9a3 3 0 0 1 3-3h15M7 22l-4-4 4-4M21 13v2a3 3 0 0 1-3 3H3",
    sommeil: "M21 13A9 9 0 1 1 11 3a7 7 0 0 0 10 10z",
    silence: "M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z",
    semaine: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0zM16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0z",
    analyse: "M3 3v18h18M7 15l4-4 3 3 6-7",
    healthchecks: "M4 3h16v7H4zM4 14h16v7H4zM8 6.5h.01M8 17.5h.01",
    github: "M16 18l6-6-6-6M8 6l-6 6 6 6",
    autre: "M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9M10.3 21a2 2 0 0 0 3.4 0",
  };
  const COCHE = "M5 12l5 5L20 7";

  // Une action part vers Scriptable par une adresse « jarvis: », qu'il lit puis bloque.
  const demander = (type, valeur = null) => {
    location.href = `jarvis:${encodeURIComponent(JSON.stringify({ type, valeur }))}`;
  };

  const el = (balise, classe, texte) => {
    const e = document.createElement(balise);
    if (classe) e.className = classe;
    if (texte) e.textContent = texte;
    return e;
  };
  const bouton = (classe, texte, action) => {
    const b = el("button", classe, texte);
    b.type = "button";
    b.onclick = action;
    return b;
  };
  /** Premier appui : demande confirmation ; second : agit. */
  const confirmer = (classe, texte, question, action) => {
    const b = bouton(classe, texte, () => {
      if (b.textContent === question) return action();
      b.textContent = question;
      setTimeout(() => (b.textContent = texte), 4000);
    });
    return b;
  };

  function ligne({ source, surtitre, quand, titre, detail, alerte, lue }, plus, ids) {
    const l = el("div", `ligne replie${alerte ? " alerte" : ""}${lue ? " lue" : ""}`);
    const tete = l.appendChild(el("div", "tete"));
    const ouvrir = tete.appendChild(
      bouton("ouvrir", "", () => ouvrir.setAttribute("aria-expanded", String(!l.classList.toggle("replie")))),
    );
    ouvrir.setAttribute("aria-expanded", "false");
    ouvrir.appendChild(el("span", "icone")).innerHTML = trait(ICONES[source] || ICONES.autre);
    const corps = ouvrir.appendChild(el("span", "corps"));
    const haut = corps.appendChild(el("span", "haut"));
    haut.append(el("span", "", surtitre || (source === "healthchecks" ? "Serveur" : "Jarvis")), el("span", "heure", quand));
    corps.appendChild(el("div", "titre", titre));
    if (detail) corps.appendChild(el("div", "detail", detail));
    if (!lue) {
      const lire = tete.appendChild(bouton("lire", "", () => demander("lire", ids)));
      lire.setAttribute("aria-label", `Marquer comme lu : ${titre}`);
      lire.appendChild(el("i")).innerHTML = trait(COCHE);
    }
    const bas = l.appendChild(el("div", "plus"));
    bas.append(...plus);
    return l;
  }

  function notification(p) {
    const plus = p.origine ? [el("div", "", p.origine)] : [];
    const actions = el("div", "actions");
    if (p.lien) actions.append(bouton("", "Ouvrir", () => demander("ouvrir", p.lien)));
    if (p.annulable)
      actions.append(confirmer("danger", "Annuler le RDV", "Confirmer l'annulation", () => demander("annuler", p.id)));
    if (actions.childNodes.length) plus.push(actions);
    if (!plus.length) plus.push(el("div", "", "Rien de plus à afficher."));
    return ligne(p, plus, [p.id]);
  }

  function depot(d) {
    const plus = d.liste.map((p) => {
      const b = bouton("sous", "", () => p.lien && demander("ouvrir", p.lien));
      if (p.surtitre !== "GitHub") b.append(el("small", p.echec ? "rouge" : "", p.surtitre));
      b.append(p.titre);
      return b;
    });
    const resume = { source: "github", surtitre: "GitHub", quand: d.liste[0].quand, titre: d.nom, detail: d.resume };
    return ligne(resume, plus, d.liste.map((p) => p.id));
  }

  window.afficher = ({ aVoir, depots, lues, erreur }) => {
    const main = document.querySelector("main");
    const y = window.scrollY;
    main.replaceChildren();
    document.querySelector("#message").textContent = "";
    const tete = main.appendChild(el("header"));
    tete.append(el("h1", "", "Notifications"));
    if (erreur) {
      const vide = main.appendChild(el("div", "carte vide"));
      vide.append(el("b", "", "Jarvis injoignable"), "Vérifie que Tailscale est activé sur l'iPhone.", el("div", "detail", erreur));
      tete.append(bouton("lien", "Réessayer", () => demander("actualiser")));
      return;
    }
    if (aVoir.length || depots.length)
      tete.append(confirmer("lien", "Tout marquer lu", "Confirmer", () => demander("toutLire")));
    const bloc = (titre, lignes) => {
      if (!lignes.length) return;
      main.append(el("h2", "", titre));
      main.appendChild(el("section", "carte")).append(...lignes);
    };
    const autres = aVoir.filter((p) => !p.deJarvis);
    bloc("Jarvis te dit", aVoir.filter((p) => p.deJarvis).map(notification));
    bloc("À voir", autres.map(notification));
    if (!aVoir.length) main.appendChild(el("div", "carte vide")).append(el("b", "", "Rien à voir"), "Tu es à jour.");
    bloc("GitHub", depots.map(depot));
    bloc("Déjà lues", lues.map(notification));
    window.scrollTo(0, y);
  };
  window.signaler = (texte) => (document.querySelector("#message").textContent = texte);
}

/** Donnée glissée dans du code de page : `<` échappé, pour ne jamais fermer la balise script. */
const enCode = (donnee) => JSON.stringify(donnee).replace(/</g, "\\u003c");

function html(donnees) {
  return `<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Notifications</title><style>${STYLE}</style></head>
<body><div id="message" role="alert"></div><main></main>
<script>(${page})();afficher(${enCode(donnees)});</script></body></html>`;
}

/** Tout ce qu'affiche la liste ; Jarvis injoignable donne un message, pas une erreur Scriptable. */
async function charger() {
  try {
    const { notifications } = await api("notifications?limite=200");
    retenirVues(notifications); // déjà sous les yeux : le widget ne les fera pas sonner
    return ranger(notifications);
  } catch (e) {
    return { ...ranger([]), erreur: e.message };
  }
}

async function agir({ type, valeur }) {
  if (type === "ouvrir") Safari.open(valeur);
  if (type === "lire") for (const id of valeur) await api(`notifications/${id}/lue`, "POST");
  if (type === "toutLire") await api("notifications/lues", "POST");
  if (type === "annuler") await api(`notifications/${valeur}/annuler`, "POST");
}

async function liste() {
  const vue = new WebView();
  const traiter = async (action) => {
    try {
      await agir(action);
      if (action.type !== "ouvrir") await vue.evaluateJavaScript(`afficher(${enCode(await charger())}); true`);
    } catch (e) {
      await vue.evaluateJavaScript(`signaler(${enCode(`Action impossible : ${e.message}`)}); true`);
    }
  };
  vue.shouldAllowRequest = ({ url }) => {
    if (!url.startsWith("jarvis:")) return true;
    traiter(JSON.parse(decodeURIComponent(url.slice("jarvis:".length))));
    return false;
  };
  await vue.loadHTML(html(await charger()));
  await vue.present(); // rend la main à la fermeture de la fenêtre
}

// ── Lancement ────────────────────────────────────────────────────────────────────────────────

if (config.runsInWidget) {
  let donnees = null;
  let erreur = null;
  try {
    const { notifications } = await api("notifications?non_lues=true&limite=200");
    await prevenir(notifications);
    donnees = ranger(notifications);
  } catch (e) {
    erreur = e.message;
  }
  Script.setWidget(creerWidget(donnees, erreur, config.widgetFamily));
} else {
  await liste();
}
Script.complete();
