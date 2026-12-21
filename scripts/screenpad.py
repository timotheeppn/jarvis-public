#!/usr/bin/python3
"""Appli ScreenPad : la page /ecran de Jarvis en plein écran sur l'écran tactile du bas (ZenBook Duo).

    scripts/screenpad.py installer https://<jarvis>   installe l'icône « ScreenPad » pour ce Jarvis
    scripts/screenpad.py [https://<jarvis>]           ouvre la bande (défaut : http://localhost:8520)
    scripts/screenpad.py fermer                       ferme la bande

Une fenêtre GTK 4 / WebKitGTK (paquets gir1.2-gtk-4.0 et gir1.2-webkit-6.0, Python du système) :
- elle se met elle-même sur le ScreenPad, reconnu à sa forme très allongée, quels que soient sa
  définition et le zoom de GNOME ; ScreenPad éteint, elle se cache et revient quand il se rallume ;
- la bande reste sur /ecran : tout autre lien s'ouvre dans le navigateur, sur l'écran principal ;
- Jarvis injoignable (serveur éteint, Wi-Fi coupé) : écran d'attente et nouvel essai régulier.
"""

import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

ID = "fr.jarvis.ScreenPad"
DEFAUT = "http://localhost:8520"
PAGE = "/ecran"
ESSAI_S = 10
RELECTURE_S = 6 * 3600  # recharge la page : reprend l'interface après une mise à jour de Jarvis
FORME_BANDE = 3  # largeur / hauteur : 3,7 pour le ScreenPad, 2,4 au plus pour un écran ultra-large
ATTENTE = """<!doctype html><html lang="fr"><meta charset="utf-8"><title>Jarvis</title>
<body style="margin:0;height:100vh;display:grid;place-content:center;text-align:center;
background:#fafafa;color:#18181b;font:18px/1.6 Geist,system-ui,sans-serif">
<b style="font-size:26px">Jarvis ne répond pas</b>
<span style="color:#52525b">Vérifie le Wi-Fi, Tailscale ou le serveur.
La bande revient toute seule.</span></body></html>"""


def adresse(texte: str) -> str:
    """« https://hôte[:port] », sans chemin ; ValueError si ce n'est pas une adresse web."""
    u = urlsplit(texte)
    if u.scheme not in ("http", "https") or not u.hostname or u.username:
        raise ValueError(f"Adresse invalide : {texte!r} (attendu : https://mon-jarvis…)")
    return f"{u.scheme}://{u.netloc}"


def destination(uri: str, base: str) -> str:
    """Où va un lien : « bande » (/ecran de ce Jarvis), « navigateur » (web) ou « refus »."""
    u = urlsplit(uri)
    if u.scheme not in ("http", "https"):
        return "refus"
    return "bande" if (f"{u.scheme}://{u.netloc}", u.path) == (base, PAGE) else "navigateur"


def est_bande(largeur: int, hauteur: int) -> bool:
    return hauteur > 0 and largeur / hauteur >= FORME_BANDE


def lanceur(programme: Path, base: str) -> str:
    """Contenu du .desktop, avec « Fermer la bande » au clic droit."""
    return f"""[Desktop Entry]
Type=Application
Name=ScreenPad
GenericName=Bande Jarvis du ScreenPad
Comment=Concentration, tâches, échéances et journée sur l'écran tactile du bas
Exec=/usr/bin/python3 "{programme}" {base}
Icon={programme.with_suffix(".png")}
StartupWMClass={ID}
Categories=Utility;
Keywords=jarvis;screenpad;ecran;bande;
Terminal=false
Actions=fermer;

[Desktop Action fermer]
Name=Fermer la bande
Exec=/usr/bin/python3 "{programme}" fermer
"""


def installer(base: str, donnees: Path) -> Path:
    """Copie l'appli hors du dépôt (une branche en cours ne la change pas) et écrit son icône."""
    source = Path(__file__).resolve()
    programme = donnees / "jarvis-screenpad" / "screenpad.py"
    programme.parent.mkdir(parents=True, exist_ok=True)
    for f in (source, source.with_suffix(".png")):
        shutil.copyfile(f, programme.parent / f.name)
    fichier = donnees / "applications" / f"{ID}.desktop"
    fichier.parent.mkdir(parents=True, exist_ok=True)
    fichier.write_text(lanceur(programme, base), encoding="utf-8")
    return fichier


def ouvrir_ailleurs(uri: str) -> None:
    brave = shutil.which("brave-browser")
    commande = [brave, f"--app={uri}"] if brave else ["xdg-open", uri]
    subprocess.Popen(
        commande, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )


def lancer(argv: list[str]) -> int:
    import gi

    gi.require_version("Gdk", "4.0")
    gi.require_version("Gtk", "4.0")
    gi.require_version("WebKit", "6.0")
    from gi.repository import Gdk, Gio, GLib, Gtk, WebKit

    class Bande(Gtk.Application):
        """Une seule bande : relancer l'appli remet la fenêtre ouverte à sa place."""

        def __init__(self):
            super().__init__(application_id=ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
            self.fenetre = None

        def do_command_line(self, ligne):
            args = ligne.get_arguments()[1:]
            if args == ["fermer"]:
                self.quit()
                return 0
            base = adresse(args[0] if args else DEFAUT)
            if self.fenetre is None:
                self.base = base
                self.construire()
            elif base != self.base:
                self.base = base
                self.charger()
            self.placer()
            return 0

        def construire(self):
            dossiers = [
                Path(d()) / "jarvis-screenpad"
                for d in (GLib.get_user_data_dir, GLib.get_user_cache_dir)
            ]
            session = WebKit.NetworkSession.new(str(dossiers[0] / "web"), str(dossiers[1]))
            self.vue = WebKit.WebView(network_session=session)
            fond = Gdk.RGBA()
            fond.parse("#fafafa")
            self.vue.set_background_color(fond)
            reglages = self.vue.get_settings()
            reglages.set_enable_fullscreen(False)  # le plein écran du minuteur reste dans la bande
            reglages.set_enable_back_forward_navigation_gestures(False)
            reglages.set_media_playback_requires_user_gesture(False)  # carillon de fin de séance
            self.vue.connect("decide-policy", self.decider)
            self.vue.connect("load-failed", self.echec)
            self.vue.connect("web-process-terminated", lambda *_: self.attendre())
            self.vue.connect("context-menu", lambda *_: True)
            self.fenetre = Gtk.ApplicationWindow(
                application=self, title="ScreenPad", decorated=False, child=self.vue
            )
            self.fenetre.set_default_size(1536, 412)
            self.ecrans = Gdk.Display.get_default().get_monitors()
            self.ecrans.connect("items-changed", lambda *_: GLib.timeout_add(800, self.placer))
            GLib.timeout_add_seconds(RELECTURE_S, self.relire)
            self.essai = 0
            self.charger()

        def placer(self):
            """Plein écran sur le ScreenPad ; sans ScreenPad, la bande attend cachée."""
            geometries = [(m, m.get_geometry()) for m in self.ecrans]
            bande = next((m for m, g in geometries if est_bande(g.width, g.height)), None)
            if bande is None:
                print(
                    "ScreenPad éteint ou absent : la bande s'affichera quand il sera allumé.",
                    file=sys.stderr,
                )
                self.fenetre.set_visible(False)
            else:
                self.fenetre.fullscreen_on_monitor(bande)
                self.fenetre.present()
            return GLib.SOURCE_REMOVE

        def charger(self):
            self.essai = 0
            self.vue.load_uri(self.base + PAGE)
            return GLib.SOURCE_REMOVE

        def relire(self):
            if not self.essai:
                self.charger()
            return GLib.SOURCE_CONTINUE

        def attendre(self):
            self.vue.load_html(ATTENTE, None)
            if not self.essai:
                self.essai = GLib.timeout_add_seconds(ESSAI_S, self.charger)

        def echec(self, _vue, _moment, _uri, erreur):
            # Chargement interrompu par nous (lien ouvert ailleurs, erreur 5xx déjà traitée).
            if erreur.matches(
                WebKit.NetworkError.quark(), WebKit.NetworkError.CANCELLED
            ) or erreur.matches(
                WebKit.PolicyError.quark(),
                WebKit.PolicyError.FRAME_LOAD_INTERRUPTED_BY_POLICY_CHANGE,
            ):
                return True
            self.attendre()
            return True

        def decider(self, _vue, decision, genre):
            if genre == WebKit.PolicyDecisionType.RESPONSE:
                reponse = decision.get_response()
                if decision.is_main_frame_main_resource() and reponse.get_status_code() >= 500:
                    decision.ignore()
                    GLib.idle_add(self.attendre)
                    return True
                return False
            action = decision.get_navigation_action()
            uri = action.get_request().get_uri()
            if uri == "about:blank":  # écran d'attente
                return False
            ou = destination(uri, self.base)
            if ou == "bande" and genre == WebKit.PolicyDecisionType.NAVIGATION_ACTION:
                return False
            decision.ignore()
            if ou == "navigateur" and action.is_user_gesture():
                ouvrir_ailleurs(uri)
            return True

    GLib.set_prgname(ID)
    return Bande().run(argv)


def main(argv: list[str]) -> int:
    args = argv[1:]
    try:
        if args[:1] == ["installer"]:
            base = adresse(args[1] if len(args) > 1 else DEFAUT)
            print(
                f"Appli ScreenPad installée pour {base} : {installer(base, Path.home() / '.local/share')}"
            )
            return 0
        if args and args != ["fermer"]:
            adresse(args[0])
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    return lancer(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
