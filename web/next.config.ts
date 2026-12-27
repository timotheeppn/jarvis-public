import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // Dossier de construction : `.next` pour le vrai Jarvis ; scripts/dev.sh et les tests e2e
  // prennent le leur (`.next-dev`, `.next-e2e`) pour ne jamais se marcher dessus.
  distDir: process.env.NEXT_DIST_DIR || ".next",
  poweredByHeader: false,
  // Pas de pastille « N » de Next en dev : elle cachait le premier raccourci de /ecran.
  devIndicators: false,
  // scripts/dev.sh : le Jarvis de dev s'ouvre aussi depuis l'iPhone via Tailscale (port 8444).
  allowedDevOrigins: process.env.JARVIS_DEV_ORIGINE ? [process.env.JARVIS_DEV_ORIGINE] : [],
  // L'ancienne page Agenda est dans Objectifs (vue Mois) : les vieux liens y mènent, `?date=` compris.
  async redirects() {
    return [{ source: "/agenda", destination: "/objectifs?vue=mois", permanent: false }];
  },
  // En-têtes de sécurité de base (OWASP HTTP Headers Cheat Sheet) : pas d'intégration dans un
  // cadre tiers (clickjacking), pas de devinette du type MIME, pas de fuite de l'URL.
  async headers() {
    return [
      {
        source: "/:chemin*",
        headers: [
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Content-Security-Policy", value: "frame-ancestors 'none'" },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "no-referrer" },
        ],
      },
      // Le navigateur revérifie le service worker à chaque ouverture : une nouvelle version est
      // prise sans attendre.
      { source: "/sw.js", headers: [{ key: "Cache-Control", value: "no-cache" }] },
    ];
  },
};

export default nextConfig;
