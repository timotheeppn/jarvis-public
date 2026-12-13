// Argent en centimes entiers : jamais de nombres à virgule, ni pour le calcul ni pour la saisie.

// « 12 », « 12,5 », « 12.50 », « 1 234,56 » → 1250… ; null si illisible.
export function enCentimes(saisie: string): number | null {
  const s = saisie.replace(/[\s €]/g, "");
  const m = /^(\d{1,9})(?:[.,](\d{1,2}))?$/.exec(s);
  if (!m) return null;
  return Number(m[1]) * 100 + Number((m[2] ?? "0").padEnd(2, "0"));
}

// 123456 → « 1 234,56 € » (formatage par chaînes, sans division flottante)
export function euros(centimes: number, signe = false): string {
  const negatif = centimes < 0;
  const abs = Math.abs(centimes);
  const entier = new Intl.NumberFormat("fr-FR").format(Math.trunc(abs / 100));
  const cts = String(abs % 100).padStart(2, "0");
  return `${negatif ? "−" : signe ? "+" : ""}${entier},${cts} €`;
}

// Valeur d'un champ à partir de centimes (« 300,00 » → affiché « 300 » si rond)
export const versSaisie = (centimes: number) => (centimes % 100 === 0 ? String(centimes / 100) : `${Math.trunc(centimes / 100)},${String(centimes % 100).padStart(2, "0")}`);
