import Link from "next/link";

export default function Introuvable() {
  return (
    <section className="verre p-6">
      <h1 className="text-2xl font-extrabold">Page introuvable</h1>
      <Link href="/" className="bouton mt-4 inline-block">
        Retour à Aujourd&apos;hui
      </Link>
    </section>
  );
}
