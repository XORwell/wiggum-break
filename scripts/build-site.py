#!/usr/bin/env python3
"""Copies site/ to an output folder and adds the legal notice.

The site in site/ is plain HTML and CSS, with one script of its own for the
stepped diagram (site/flow.js), and can be opened as it is. It holds
no operator data. This step adds it at deploy time, from the same repository
variables the owner's other Pages site uses:

  IMPRINT_NAME      operator name; when set, imprint.html (Impressum and
                    Datenschutzerklaerung, in German) is written and linked
  IMPRINT_ADDRESS   postal address, lines separated by "|" (optional)
  CONTACT_EMAIL     contact address (optional)
  IMPRINT_URL       link to an imprint elsewhere, used when IMPRINT_NAME is
                    not set

With none of them set the site is built without a legal notice and the script
says so. Standard library only.

  scripts/build-site.py OUT [--imprint-name ..] [--imprint-address ..]
                            [--contact-email ..] [--imprint-url ..]
"""
import argparse
import shutil
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARK = "<!--LEGAL-LINKS-->"

PAGE = """<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer">
<meta name="robots" content="noindex">
<title>Impressum und Datenschutz: wiggum-break</title>
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="style.css">
</head>
<body>
<header>
  <nav class="top" aria-label="Seite">
    <a class="name" href="index.html">wiggum-break</a>
    <ul><li><a href="index.html" lang="en">Back to the project page</a></li></ul>
  </nav>
  <div class="hazard" aria-hidden="true"></div>
</header>
<main class="legal">
{body}
</main>
</body>
</html>
"""


def imprint_body(name: str, address: list[str], email: str) -> str:
    """Operator and privacy page, in German because it answers to German law.

    Without a postal address the page states that the site is a private,
    non-commercial project and gives the contact details voluntarily.
    """
    contact = (f'<br>E-Mail: <a href="mailto:{escape(email, quote=True)}">{escape(email)}</a>'
               if email else "")
    who = "<br>".join(escape(line) for line in [name, *address]) + contact
    if address:
        kind = "<h2>Angaben gemäß § 5 DDG</h2>"
    else:
        kind = """<h2>Art des Angebots</h2>
<p>Diese Website ist ein privates, nicht-kommerzielles Open-Source-Projekt. Es werden keine
Waren oder Dienstleistungen angeboten, es wird keine Werbung geschaltet und es besteht keine
Gewinnerzielungsabsicht. Eine Impressumspflicht nach § 5 DDG für geschäftsmäßige digitale
Dienste besteht daher nicht; die folgenden Kontaktangaben werden freiwillig bereitgestellt.</p>
<h2>Verantwortlich / Kontakt</h2>"""
    return f"""<h1>Impressum</h1>
{kind}
<p>{who}</p>
<h2>Inhalt und Haftung</h2>
<p>Die Seiten beschreiben ein Open-Source-Werkzeug. Die Software wird ohne Gewähr
bereitgestellt; es gelten die Bedingungen der MIT-Lizenz. Für die Richtigkeit und
Vollständigkeit der Beschreibung wird keine Gewähr übernommen. Für Inhalte verlinkter Seiten
sind deren Betreiber verantwortlich.</p>

<h1 id="datenschutz">Datenschutzerklärung</h1>
<h2>Verantwortlicher (Art. 4 Nr. 7 DSGVO)</h2>
<p>{who}</p>
<h2>Hosting</h2>
<p>Diese Website wird über GitHub Pages bereitgestellt, einen Dienst der GitHub, Inc.,
88 Colin P. Kelly Jr. Street, San Francisco, CA 94107, USA. Beim Aufruf der Seiten
verarbeitet GitHub technisch notwendige Zugriffsdaten, insbesondere die IP-Adresse des
anfragenden Geräts, und speichert Zugriffsprotokolle zu Sicherheitszwecken. Auf diese
Protokollierung habe ich keinen Zugriff. Rechtsgrundlage ist Art. 6 Abs. 1 lit. f DSGVO;
das berechtigte Interesse liegt in der sicheren und kostengünstigen Bereitstellung der
Website. Eine Übermittlung in die USA ist möglich; GitHub stützt sie auf die
EU-Standardvertragsklauseln bzw. das EU-US Data Privacy Framework. Weitere Informationen:
<a href="https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement">GitHub
Privacy Statement</a>.</p>
<h2>Cookies, Tracking und externe Dienste</h2>
<p>Diese Website setzt keine Cookies und legt nichts im Speicher Ihres Browsers ab. Es findet
kein Tracking statt, es werden keine Analyse-Tools eingesetzt und beim Laden der Seiten
werden keine externen Dienste eingebunden. Alle Stile, Bilder und das eine Skript der
Projektseite kommen von derselben Domain wie die Website. Das Skript schaltet nur die Schritte
eines Schaubilds weiter; es sendet und speichert nichts.</p>
<h2>Ihre Rechte</h2>
<p>Sie haben das Recht auf Auskunft, Berichtigung, Löschung, Einschränkung der Verarbeitung
und Widerspruch (Art. 15 bis 21 DSGVO) sowie das Recht auf Beschwerde bei einer
Datenschutz-Aufsichtsbehörde (Art. 77 DSGVO).</p>"""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out")
    ap.add_argument("--imprint-name", default="")
    ap.add_argument("--imprint-address", default="")
    ap.add_argument("--contact-email", default="")
    ap.add_argument("--imprint-url", default="")
    args = ap.parse_args()

    out = Path(args.out)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(ROOT / "site", out)

    name = args.imprint_name.strip()
    email = args.contact_email.strip()
    url = args.imprint_url.strip()
    address = [part.strip() for part in args.imprint_address.split("|") if part.strip()]

    links = ""
    if name:
        links += ('<a href="imprint.html">Impressum</a>'
                  '<a href="imprint.html#datenschutz">Datenschutz</a>')
        (out / "imprint.html").write_text(
            PAGE.format(body=imprint_body(name, address, email)), encoding="utf-8")
    elif url:
        links += f'<a href="{escape(url, quote=True)}">Imprint</a>'
    if email:
        links += (f'<span>Contact: <a href="mailto:{escape(email, quote=True)}">'
                  f"{escape(email)}</a></span>")

    index = out / "index.html"
    html = index.read_text(encoding="utf-8")
    if MARK not in html:
        print(f"error: {MARK} not found in site/index.html", file=sys.stderr)
        return 1
    index.write_text(html.replace(MARK, links), encoding="utf-8")

    if not name and not url:
        print("::warning::No legal notice: neither IMPRINT_NAME nor IMPRINT_URL is set. "
              "The site is built without an imprint.")
    print(f"site written to {out}" + (" with imprint.html" if name else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
