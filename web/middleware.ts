import { NextResponse, type NextRequest } from "next/server";

import { hoteAutorise } from "@/lib/hotes";

/**
 * Garde d'entrée de toutes les requêtes : refuse un en-tête `Host` inconnu (protection contre
 * le DNS rebinding, qui permettrait à un site tiers de lire les pages de Jarvis).
 */
export function middleware(req: NextRequest) {
  if (!hoteAutorise(req.headers.get("host"))) {
    return new NextResponse("Hôte non autorisé", { status: 421 });
  }
  return NextResponse.next();
}

export const config = { matcher: "/:chemin*" };
