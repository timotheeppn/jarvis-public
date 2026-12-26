// Dates du journal au format AAAA-MM-JJ, affichées en français.
export const formatDate = (iso: string) =>
  new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" }).format(
    new Date(`${iso}T00:00:00Z`),
  );

export const decaler = (iso: string, jours: number) => {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + jours);
  return d.toISOString().slice(0, 10);
};

// ?date= valide et réelle (pas de 30 février), sinon null (= aujourd'hui).
export const dateChoisie = (date?: string) => (date && /^\d{4}-\d{2}-\d{2}$/.test(date) && !Number.isNaN(Date.parse(date)) && decaler(date, 0) === date ? date : null);
