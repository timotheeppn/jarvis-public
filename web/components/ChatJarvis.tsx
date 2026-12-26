"use client";

import { Send } from "lucide-react";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";

import BoutonDictee from "@/components/BoutonDictee";
import { useTransitions } from "@/components/Transitions";
import { ouvrirPalette } from "@/lib/palette";
import { appareil } from "@/lib/appareil";
import { PAGES, hrefPage, normaliser, type PageJarvis } from "@/lib/pages";
import type { MessageJarvis } from "@/lib/types";

const COULEUR = { alerte: "var(--alerte)", attention: "var(--attention)", info: "var(--info)" } as const;
const LIBELLE = { alerte: "Urgent", attention: "À voir", info: "Info" } as const;

type Bulle = { de: "moi" | "jarvis"; texte: string; sources?: string[] };

// « ouvre sport », « va à pilote », « menu »… : compris ici, sans appeler l'API.
const VERBE = /^(?:(?:ouvre|ouvrir|va|vas|aller|allons|montre|montre moi|affiche|emmene moi|amene moi|direction)\s+)(?:(?:a|au|aux|sur|vers|dans)\s+)?(?:(?:le|la|les|l|mon|ma|mes)\s+)?/;
const AUJOURDHUI: PageJarvis = PAGES.find((p) => p.slug === "")!;

type Intention = { type: "menu" } | { type: "page"; page: PageJarvis } | null;

/**
 * Reconnaît les ordres de navigation simples, sans IA ni appel réseau.
 * Règles : comparaison sans accents ni majuscules ; avec un verbe (« ouvre », « va à »…), le
 * début d'un titre suffit (« ouvre finances ») ; sans verbe, il faut le nom exact d'une page,
 * pour ne pas détourner une vraie question (« où j'en suis en sport ? » part au compagnon).
 * @returns l'intention, ou null si le message doit être envoyé au compagnon.
 */
function comprendre(message: string): Intention {
  const n = normaliser(message);
  const avecVerbe = VERBE.test(n);
  const cible = n.replace(VERBE, "").trim();
  if (!cible) return null;
  if (cible === "menu" || cible === "le menu") return { type: "menu" };
  if (["accueil", "aujourd hui", "aujourdhui"].includes(cible)) return { type: "page", page: AUJOURDHUI };
  const page = PAGES.find((p) => {
    const titre = normaliser(p.titre);
    const slug = normaliser(p.slug);
    if (cible === titre || (slug && cible === slug) || cible === p.autre) return true;
    // Avec un verbe, le début du titre suffit (« ouvre finances »).
    return avecVerbe && cible.length >= 4 && (titre.startsWith(cible) || (slug && slug.startsWith(cible)));
  });
  return page ? { type: "page", page } : null;
}

// Discussion intégrée au centre de la page : suggestions du compagnon, fil, champ de saisie.
/**
 * Discussion intégrée à la page Aujourd'hui : suggestions du compagnon en pastilles, fil et
 * champ de saisie. Les ordres de navigation sont traités localement (voir `comprendre`), le
 * reste part à `/compagnon/discuter` : Claude y répond à partir des notes, du journal, des tâches
 * et du coffre Obsidian, avec ses sources (niveau 2), ou le compagnon sans IA (niveau 1). Le champ garde l'id `question-jarvis` : le cercle central
 * (CoeurJarvis) y place le curseur quand il ouvre la discussion.
 */
export default function ChatJarvis({ suggestions }: { suggestions: MessageJarvis[] }) {
  const [relances, setRelances] = useState(suggestions);
  const [fil, setFil] = useState<Bulle[]>([]);
  const [saisie, setSaisie] = useState("");
  const [envoi, setEnvoi] = useState(false);
  const bas = useRef<HTMLDivElement>(null);
  const { naviguer } = useTransitions();
  const router = useRouter();

  const ajouter = (b: Bulle) => {
    setFil((f) => [...f, b]);
    requestAnimationFrame(() => bas.current?.scrollIntoView({ block: "nearest" }));
  };

  async function envoyer(e: React.FormEvent) {
    e.preventDefault();
    const texte = saisie.trim();
    if (!texte || envoi) return;
    ajouter({ de: "moi", texte });
    setSaisie("");

    const intention = comprendre(texte);
    if (intention?.type === "menu") {
      ajouter({ de: "jarvis", texte: "J'ouvre le menu." });
      ouvrirPalette();
      return;
    }
    if (intention?.type === "page") {
      ajouter({ de: "jarvis", texte: `J'ouvre ${intention.page.titre}.` });
      naviguer(hrefPage(intention.page), intention.page.cote);
      return;
    }

    setEnvoi(true);
    try {
      // Les derniers échanges partent avec la question : Claude comprend « et la semaine d'avant ? ».
      const historique = fil.slice(-6).map(({ de, texte: t }) => ({ de, texte: t.slice(0, 4000) }));
      const r = await fetch("/api/jarvis/compagnon/discuter", { method: "POST", body: JSON.stringify({ message: texte, historique, source: appareil() }) });
      const corps = (await r.json()) as { reponse?: string; sources?: string[]; actions?: string[]; messages?: MessageJarvis[]; detail?: unknown };
      ajouter({ de: "jarvis", texte: corps.reponse ?? (typeof corps.detail === "string" ? corps.detail : "Pas de réponse."), sources: corps.sources });
      if (corps.messages) setRelances(corps.messages);
      if (corps.actions?.length) router.refresh(); // rendez-vous, tâche ou plan : les cartes se mettent à jour
    } catch {
      // Requête perdue en route (réseau, Safari mis en arrière-plan) : rien n'a été fait côté Jarvis.
      ajouter({ de: "jarvis", texte: "Ta demande n'est pas arrivée jusqu'à Jarvis (réseau coupé ?), rien n'a été fait. Je l'ai remise dans la saisie : renvoie-la." });
      setSaisie((s) => s || texte);
    } finally {
      setEnvoi(false);
    }
  }

  return (
    <section aria-label="Discussion avec Jarvis" className="verre bloc flex min-h-0 min-w-0 flex-col gap-2 p-3">
      {/* Suggestions en pastilles, sur une ligne qui défile horizontalement */}
      {relances.length > 0 && (
        <ul aria-label="Messages de Jarvis" className="flex shrink-0 snap-x gap-2 overflow-x-auto pb-1 [scrollbar-width:thin]">
          {relances.map((m) => (
            <li key={m.code} title={m.texte} className="flex shrink-0 snap-start items-center gap-2 rounded-full border pointer-coarse:max-w-[min(20rem,80vw)] pointer-coarse:rounded-2xl border-[var(--bord-verre)] bg-[var(--verre)] py-1 pr-3 pl-1 text-xs">
              <span className="shrink-0 rounded-full px-2 font-bold whitespace-nowrap" style={{ color: COULEUR[m.niveau], border: `1px solid ${COULEUR[m.niveau]}` }}>
                {LIBELLE[m.niveau]}
              </span>
              {/* Au doigt, pas d'infobulle (title) : le texte passe sur deux lignes au lieu d'être coupé. */}
              <span className="whitespace-nowrap pointer-coarse:line-clamp-2 pointer-coarse:whitespace-normal">{m.texte}</span>
            </li>
          ))}
        </ul>
      )}
      {/* Fil de discussion : défile à l'intérieur de la bande */}
      <div className="flex max-h-[40dvh] min-h-0 flex-1 flex-col gap-2 overflow-y-auto overscroll-contain pr-1 hud:max-h-none" aria-live="polite">
        {fil.map((b, i) => (
          <div key={i} className={`flex max-w-[85%] flex-col gap-0.5 ${b.de === "moi" ? "self-end" : "self-start"}`}>
            <p
              className={`whitespace-pre-line rounded-2xl px-3 py-1.5 text-sm ${
                b.de === "moi" ? "bg-[var(--accent)] text-[var(--sur-accent)]" : "bg-[var(--verre-fort)]"
              }`}
            >
              {b.texte.replace(/\*\*([^*]+)\*\*/g, "$1")}
            </p>
            {b.sources && b.sources.length > 0 && <p className="texte-doux px-3 text-xs">Sources : {b.sources.join(" · ")}</p>}
          </div>
        ))}
        {envoi && (
          <p className="texte-doux self-start px-3 text-sm" role="status">
            Jarvis réfléchit…
          </p>
        )}
        <div ref={bas} />
      </div>
      <form onSubmit={envoyer} className="flex shrink-0 gap-2">
        <label htmlFor="question-jarvis" className="sr-only">
          Ta question
        </label>
        <input
          id="question-jarvis"
          className="champ compact"
          placeholder="Demande à Jarvis (Claude Haiku)… ex. « qu’ai-je appris en AI05 ? »"
          value={saisie}
          onChange={(e) => setSaisie(e.target.value)}
          maxLength={2000}
          autoComplete="off"
          enterKeyHint="send"
        />
        <BoutonDictee
          onTexte={(t) => setSaisie((s) => (s.trim() ? `${s.trimEnd()} ${t}` : t))}
          onErreur={(m) => setFil((f) => [...f, { de: "jarvis", texte: m }])}
        />
        <button type="submit" className="bouton bouton-principal compact shrink-0" disabled={envoi} aria-label="Envoyer">
          <Send aria-hidden size={18} />
        </button>
      </form>
    </section>
  );
}
