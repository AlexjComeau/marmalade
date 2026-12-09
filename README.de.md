<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="brand/banner-dark.svg">
    <img src="brand/banner-light.svg" width="720" alt="Marmalade: Finde heraus, welche Marken die KI deinen Käufern empfiehlt.">
  </picture>
</p>

<p align="center"><a href="README.md">English</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.zh-CN.md">简体中文</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.ja.md">日本語</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.es.md">Español</a>&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.pt-BR.md">Português</a>&nbsp;&nbsp;·&nbsp;&nbsp;Deutsch&nbsp;&nbsp;·&nbsp;&nbsp;<a href="README.fr.md">Français</a></p>

<p align="center"><sub>Dies ist eine Übersetzung. Die aktuelle Version ist die <a href="README.md">englische README</a>.</sub></p>

<p align="center">Entwickelt von <a href="https://github.com/AlexjComeau">Alex Comeau</a></p>

<p align="center">
  <a href="https://github.com/AlexjComeau/marmalade/actions/workflows/ci.yml"><img src="https://github.com/AlexjComeau/marmalade/actions/workflows/ci.yml/badge.svg" alt="Tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-b85a00" alt="MIT-Lizenz"></a>
  <img src="https://img.shields.io/badge/python-3.12%2B-b85a00" alt="Python 3.12 oder neuer">
  <img src="https://img.shields.io/badge/dependencies-none-b85a00" alt="Keine Abhängigkeiten">
  <a href="docs/judging.md"><img src="https://img.shields.io/badge/graded%20by-Jev%201.14-b85a00" alt="Antworten bewertet von Jev 1.14"></a>
  <a href="https://glama.ai/mcp/servers/AlexjComeau/marmalade"><img src="https://img.shields.io/badge/MCP-Glama-b85a00" alt="Marmalade auf Glama"></a>
</p>

<p align="center">
  <a href="https://alexjcomeau.github.io/marmalade/">Demo-Report</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="docs/README.md">Doku</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="docs/compare.md">Vergleich</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="CHANGELOG.md">Changelog</a>&nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="https://github.com/AlexjComeau/marmalade/discussions">Diskussionen</a>
</p>

https://github.com/user-attachments/assets/89be7be2-8307-465d-964a-f535dbd8c31f

## Hör auf, Hunderte von Dollar für AEO / GEO zu zahlen.

**Marmalade stellt ChatGPT, Gemini, Perplexity und vier weiteren KI-Engines die Fragen, die deine Käufer
stellen, und zeigt dir, welche Marken sie empfehlen.** Dann bekommst du einen nach Priorität geordneten Plan
mit Seiten, die du schreiben oder korrigieren solltest, damit sie auch dich nennen. Starte ohne Key über den
Coding-Agenten, den du schon hast, Claude Code, Codex oder Gemini CLI, und füge einen Key hinzu, wenn du die
Antworten der Apps selbst willst.

So richtest du es in Claude Code ein, von Anfang bis Ende (1:37):

https://github.com/user-attachments/assets/80189378-9026-47c6-b2e4-c12914fc2c3f

Für AEO (Answer Engine Optimization) ist es eine Open-Source-Alternative zu Profound, Peec AI und Jam. Es läuft auf deinem Rechner und speichert
jede Antwort. Ein erster Blick über deinen Coding-Agenten kostet nichts über den Plan hinaus, den du schon hast.
Um die Apps zu tracken, die Käufer nutzen, bezahlst du nur die API-Aufrufe: etwa **$4.80 im Monat** für
50 Fragen auf sechs Engines, jede Woche. Der Einstiegsplan von Jam listet dasselbe Tracking für $144 im Monat
([alle Pläne im Vergleich](docs/compare.md)).

Mit einem Treg- oder OpenRouter-Key bewertet [Jev](docs/judging.md), ein Entscheidungsmodell von TypeSafe, jede
Antwort, für etwa $0.0001 pro Antwort. Jev entscheidet, welche Marken eine Antwort wirklich meint, damit ein gewöhnliches Wort oder eine
andere Firma mit deinem Namen nicht als deine Nennung zählt. Es bewertet auch, wie die Antwort jede Marke
darstellt, welche sie empfiehlt und ob sie deine Fakten richtig wiedergibt. Jev gibt Labels und
Wahrscheinlichkeiten zurück, nie einen eigenen Text.

<p align="center">
  <img src="docs/demo.gif" width="800" alt="Ein Befehl baut ein Beispielprojekt, dann öffnet sich der Report: Scores, eine Trendlinie und ein Leaderboard">
</p>

Sieh es dir an, bevor du es installierst: [der Demo-Report](https://alexjcomeau.github.io/marmalade/) oder
[ein echter Report zu PostHog](https://alexjcomeau.github.io/marmalade/posthog/) ([seine Dateien](examples/live-report/)),
der 118 Antworten von fünf Engines enthält und 20 Cent gekostet hat. Dazu gibt es Karten, die zeigen,
[wen die KI nennt](examples/who-gets-named/), bei Produktanalyse, CRMs und E-Mail-Marketing.

## Loslegen

**Gib es deinem Agenten.** Füge eine Zeile in Claude Code, Codex, Cursor oder einen anderen Coding-Agenten ein:

```text
Set up Marmalade for mysite.com from github.com/AlexjComeau/marmalade
```

Du führst eine Agentur, die Arbeit für die KI-Suche verkauft?

```text
Set up Marmalade Agency Mode for my agency from github.com/AlexjComeau/marmalade
```

Dein Agent installiert Marmalade, stellt dir ein paar Fragen und öffnet deinen Report, oder für eine Agentur HQ mit deinen ersten Kunden. Kein Konto, keine Karte und kein Schlüssel für den Anfang. In [AGENTS.md](AGENTS.md) stehen die Schritte, denen er folgt.

Kein Terminal? [Die Vorlage](https://github.com/AlexjComeau/marmalade-template) führt Marmalade jede Woche auf den Rechnern von GitHub aus, eingerichtet im Browser.

```bash
pipx install marmalade-ai    # Python 3.12 or newer, no other dependencies
```

Neu bei pipx? [Installiere es zuerst](https://pipx.pypa.io). Mit uv stattdessen: `uv tool install marmalade-ai`. Aktualisieren kannst du später mit
`pipx upgrade marmalade-ai`, entfernen mit `pipx uninstall marmalade-ai`. Hinweise zu Windows stehen in den
[FAQ](docs/faq.md).

1. **Prüfe deine Website kostenlos.** `marmalade audit yoursite.com` prüft, ob KI-Bots deine Website lesen
   können. Es braucht keinen Key und kein Projekt.
2. **Wähle, wie Marmalade fragt.** Es gibt kein Marmalade-Konto, und du kannst alle drei in einem Projekt
   mischen.

   | | Wer antwortet | Was es kostet |
   | - | - | - |
   | **Dein Coding-Agent**: Claude Code, Codex oder Gemini CLI | das eigene Modell des Agenten, aus seinem Wissen | nichts über deinen Plan hinaus, kein Key |
   | **Ein [Treg](https://treg.to)-Key** | die Apps, die Käufer nutzen: ChatGPT, Gemini, Perplexity, Google AI Mode und AI Overviews, Copilot, Claude | pro Antwort, die meisten unter einem Cent |
   | **Dein Router-Key**: OpenRouter oder dein eigener | jedes Modell per API | die Preise deines Routers |

   Die Antworten eines Coding-Agenten sind nicht die der ChatGPT-App, deshalb führt der Report sie getrennt auf.
   Nur ein Treg-Key erreicht die Apps selbst ([was jeder Weg misst](docs/own-key.md)).
3. **Richte alles ein und wirf einen ersten Blick darauf.** `marmalade start yoursite.com` findet heraus, was du
   hast. Ist Claude Code, Codex oder Gemini CLI angemeldet und kein Key vorhanden, bietet es an, den Agenten zu
   nutzen (`--engine claude_code`, `codex` oder `gemini_cli` wählt ihn selbst); mit einem Treg-Key fragt es danach, die Eingabe bleibt verdeckt, und speichert ihn in der
   `.env`-Datei des Projekts. Nachdem du zugestimmt hast, entwirft es aus deiner Startseite deine Wettbewerber
   und etwa 25 Fragen. Dann bietet es einen ersten Blick an: 10 Fragen an deinen Agenten, oder mit einem Key an
   ChatGPT, Google AI Overviews und Perplexity, für etwa 5 Cent. Vor jedem Schritt, der Geld kostet, fragt es
   nach, und am Ende öffnet es deinen Report.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/no-key-dark.svg">
    <img src="docs/no-key-light.svg" width="1100" alt="marmalade start ohne Treg-Key und mit Claude Code auf dem Rechner: Es bietet Claude Code an, entwirft damit 5 Wettbewerber und 25 Fragen, stellt 10 Fragen über deinen eigenen Plan ohne Treg-Kosten und schreibt deinen Report. Codex und Gemini CLI funktionieren genauso.">
  </picture>
</p>

4. **Prüfe den Entwurf, dann scanne alles.** `start` legt einen Projektordner an, `marmalade-yoursite-com`.
   Lies seine `marmalade.toml`, die Datei, die deine Marke, Wettbewerber und Fragen auflistet. Korrigiere
   jeden Wettbewerber, den es falsch erkannt hat, und streiche die Fragen, die kein Käufer stellen würde.
   Dann:

   ```bash
   cd marmalade-yoursite-com
   marmalade run       # every question on every engine, then the plan and the report
   ```

   `marmalade run` nennt zuerst seinen Preis und hält bei `max_cost` aus marmalade.toml an. `marmalade schedule` legt es auf
   einen Timer: eine Cron-Zeile, einen macOS-launchd-Job, eine geplante Windows-Aufgabe oder einen
   [GitHub-Actions-Workflow](examples/scheduled-scan/marmalade.yml), der läuft, während dein Rechner aus ist.
   Trage einen Webhook für Slack, Discord oder Teams in `.env` ein, und jeder Lauf postet die wichtigsten Kennzahlen dorthin
   ([zwei Minuten Einrichtung](docs/slack.md)).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/commands-dark.svg">
    <img src="docs/commands-light.svg" width="1100" alt="Die fünf Schritte und ihre Befehle: einrichten (init, doctor), scannen, lesen (report, changes), beheben (plan, why, verify), wiederholen (run, schedule, slack).">
  </picture>
</p>

Noch kein Key? `marmalade demo --open` baut ein erfundenes Projekt und öffnet seinen Report. In einem Projekt
zeigt dir ein einfaches `marmalade`, wo du stehst und was du als Nächstes ausführen sollst.
[Deine ersten zehn Minuten](docs/quickstart.md) führt dich durch jeden Schritt, auch dazu, wie du jeden
davon von Hand machst. Die Begriffe des Produkts, etwa erster Blick, Plan und Briefing, sind im
[Glossar](docs/glossary.md) erklärt.

## So funktioniert es

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/how-it-works-dark.svg">
    <img src="docs/how-it-works-light.svg" width="1100" alt="Deine Fragen werden auf einem von drei Wegen gestellt: über einen Coding-Agenten, den du schon hast, ohne Key; über einen Treg-Key, für die Apps, die Käufer nutzen, wie ChatGPT, Gemini und Google; oder über einen eigenen Router-Key, für jedes Modell per API. Jede Antwort wird auf deinem Rechner gespeichert. Aus den Antworten entstehen der Report, der Plan und ein MCP-Server für deinen Agenten.">
  </picture>
</p>

Marmalade stellt jede Frage auf dem Weg, den du gewählt hast, und speichert die vollständige Antwort auf
deinem Rechner. Alles andere, von den Scores bis zum Plan, wird aus diesen gespeicherten Antworten abgeleitet,
und der Report nennt zu jeder Antwort, wie sie gestellt wurde: App, API oder Coding-Agent. Mit einem Treg- oder
OpenRouter-Key bewertet Jev jede Antwort einmal, und die Version des Modells wird zusammen mit der Bewertung
gespeichert ([was Jev fragt, Wort für Wort](docs/judging.md)).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/questions-dark.svg">
    <img src="docs/questions-light.svg" width="1100" alt="marmalade start liest deine Website in einem Aufruf für unter einen Cent und entwirft 5 Themen mit je 5 Formulierungen. Ein Thema, agency crm, aufgeklappt: eine Formulierung mit deiner Nische, ein konkreter Fall, eine „best“-Formulierung, eine im Chat-Stil und eine Anleitungsfrage. Keine Frage nennt dich oder einen Konkurrenten.">
  </picture>
</p>

## Was du bekommst

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/report-dark.png">
    <img src="docs/report-light.png" width="900" alt="Der Marmalade-Report mit Demodaten: eine Zusammenfassung in einem Satz, die ersten drei Aktionen, Sichtbarkeit, Zitieranteil, durchschnittliche Position, eine Trendlinie und ein Leaderboard">
  </picture>
</p>

### Drei Kennzahlen

| Kennzahl | Bedeutung |
| - | - |
| Sichtbarkeit | Der Anteil der Antworten, die dich nennen |
| Zitieranteil | Der Anteil der Antworten, die auf deine Website verlinken |
| Durchschnittliche Position | Wo du unter den getrackten Marken stehst, wenn du genannt wirst |

Eine Sichtbarkeit von 40% heißt: 40 von 100 gezählten Antworten haben dich genannt. Antworten schwanken von
Scan zu Scan, deshalb hat jede Zahl eine Schwankungsbreite, und eine Veränderung, die kleiner ist als diese
Breite, ist als „innerhalb des Rauschens“ gekennzeichnet. Fragen, die dich oder einen Wettbewerber schon
nennen, werden gestellt, aber nicht in die Scores gerechnet, damit die Zahlen aus Fragen stammen, bei denen
jede Marke gewinnen könnte. Jede Kennzahl wird aus Antworten wie dieser berechnet
([wie, im Detail](docs/scoring.md)):

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/anatomy-dark.svg">
    <img src="docs/anatomy-light.svg" width="900" alt="Eine erfundene KI-Antwort auf „best crm for a small agency“, die drei Marken nennt, mit Lumen an zweiter Stelle, einen Link auf Lumens eigener Website zitiert und im Ton bewertet wird, und wie sie in Sichtbarkeit, Zitieranteil und durchschnittliche Position einfließt.">
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/noise-dark.svg">
    <img src="docs/noise-light.svg" width="1100" alt="Eine Sichtbarkeit von 43 % über 118 Antworten hat ein Band von plus/minus 9 Punkten, also 34 % bis 52 %. Im Vergleich mit dem nächsten Scan liegt ein Wert von 47 % im Rauschen, einer von 58 % ist eine echte Bewegung. Mit mehr Antworten wird das Band schmaler: plus/minus 19 bei 25, 9 bei 118 und 6 bei 300.">
  </picture>
</p>

### Wer genannt wird, und wie

- **Ein Leaderboard** gegen die Wettbewerber, die du auswählst, mit dem Share of Voice jeder Marke, einer
  Trendlinie und Aufschlüsselungen nach Engine, Thema, Frage, Käuferphase, Fragesteller und Zielgruppe.
- **Eine Wettbewerbskarte ab dem ersten Report.** Sie zeigt, wen die Antworten in jedem Thema nennen,
  auch Namen, die du noch nicht trackst. `marmalade discover` listet diese Namen auf, und
  `marmalade add-competitor` trackt einen davon, indem es die Antworten, die du schon hast, noch einmal liest.
  Es wird also nichts erneut gefragt.
- **Wie die KI dich beschreibt.** Der neueste Satz, den jede Engine über dich geschrieben hat,
  nebeneinander, mit dem Ton jeder Nennung. Antworten, die dich nennen, werden gegen deine `facts.md`
  geprüft, und ein falscher Preis, ein falscher Plan oder die Beschreibung eines anderen Produkts wird
  markiert.
- **Deine Nische und der Rest.** Setze `niche` (oder lass Marmalade sie in deinen Fragen erkennen), und der
  Report teilt deine Zahlen auf in die Fragen, die sie nennen, und den Rest.
- **Die Antworten selbst.** Öffne eine beliebige Frage im Report, um zu lesen, was jede Engine gesagt hat,
  wobei jede getrackte Marke markiert ist, dazu die zitierten Seiten, nach Art gruppiert: deine Website,
  Websites von Wettbewerbern, Bewertungsseiten, Community und Doku.

### Was du beheben solltest

`marmalade analyse` macht aus den Antworten den Plan: nach Priorität geordnete Aktionen in fünf Arten.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/plan-dark.svg">
    <img src="docs/plan-light.svg" width="1100" alt="Fünf Dinge, die die Antworten zeigen können, führen je zu einer Art von Aktion (Seite schreiben, Seite korrigieren, Website-Setup, Eintragen lassen, In eine Diskussion einsteigen). Der Plan ordnet sie nach dem Anteil der Antworten, die sie betreffen; abgewiesene KI-Bots kommen zuerst.">
  </picture>
</p>

Jede Aktion nennt, wie viele Antworten dahinterstehen, und kommt mit Anweisungen, die du an deinen eigenen
KI-Agenten übergeben kannst. `marmalade next` sagt, was sich jetzt lohnt. `marmalade brief ID` schreibt ein
Seiten-Briefing aus den Antworten und den Seiten, die die Engines zitieren: wer an deiner Stelle genannt
wird, was diese Seiten haben und deine nicht, eine Gliederung und die Fakten, die du verwenden darfst. Dein
Agent oder ein Autor schreibt den Entwurf der Seite, oder `marmalade draft ID` schreibt einen ersten Entwurf aus
dem Briefing und deinen Fakten, über Treg oder über einen Coding-Agenten auf deinem Rechner. Die Entwurfsprüfung,
`marmalade check draft.md --for ID`, hält jeden Entwurf gegen das Briefing und listet jede Zahl auf, die nicht in
deiner Fakten-Datei steht.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/loop-dark.svg">
    <img src="docs/loop-light.svg" width="1100" alt="Der Kreislauf: scannen, mit marmalade next entscheiden, ein Briefing holen, dein Agent schreibt die Seite, den Entwurf prüfen, beim nächsten Scan verifizieren.">
  </picture>
</p>

`marmalade why ID` liest die Seiten, die die Engines zu einer Frage zitieren, und listet auf, wie sie sich
von deinen unterscheiden, etwa durch eine Vergleichstabelle, ein FAQ, Preise, ein Datum oder strukturierte
Daten. Es zeigt, was diese Seiten haben, nicht, warum eine Engine sie gewählt hat. Wenn die Seite live ist,
markiere sie mit `marmalade action ID --status shipped --url https://...`, scanne weiter, und
`marmalade verify` sagt dir, ob sich die Antworten verändert haben oder ob die neue Seite zitiert wurde. Der
ganze Kreislauf, Schritt für Schritt: [docs/next-steps.md](docs/next-steps.md).

### Warnungen, Daten und Extras

- **Warnungen.** Eine Frage auf drei Engines verloren, ein falscher Fakt oder eine ausgefallene Engine
  stehen ganz oben im Report, im Digest und in der Nachricht in Slack, Discord oder Teams. `marmalade changes` gibt aus, was sich
  seit dem letzten Scan verändert hat.
- **Was die gespeicherten Antworten schon sagen.** Der Report zeigt auch, wie positiv die Erwähnungen jeder Marke im
  Zeitverlauf sind, die Fragen, die du fast hast (deine Seite zitiert, aber nicht genannt, oder ein Wettbewerber nur
  wenig öfter genannt als du), woher jede Engine ihre Antworten nach Art der Seite holt, die fremden Seiten, auf die
  sich die Engines stützen, und neben wem sie dich dort nennen, sowie seit dem letzten Scan deine Seiten, die weniger
  Antworten zitieren, und Seiten von Wettbewerbern, die zum ersten Mal zitiert werden. Alles aus den Antworten, die
  du schon hast, ohne eine neue Frage.
- **Ein Entwurf für llms.txt.** `marmalade llms-txt deineseite.com` schreibt den einfachen Index deiner wichtigsten
  Seiten, den KI-Agenten zuerst lesen, aus deiner Sitemap und dem Titel und der Beschreibung jeder Seite. Kostenlos,
  ohne Projekt, und ein Entwurf, den du vor dem Veröffentlichen liest.
- **Nachfrage.** `marmalade volume` schätzt für etwa einen Cent, wie oft Leute KI-Tools zu jedem Thema und
  jeder getrackten Marke fragen. Gefragtere Themen rücken ihre Aktionen im Plan nach oben.
- **KI-Bots auf deiner Website.** `marmalade traffic access.log` liest deine eigenen Server-Logs: welche
  KI-Bots welche Seiten lesen, wo sie auf Fehler treffen und wie viele Leute von KI-Antworten kamen. Es
  ist kostenlos und sendet nichts irgendwohin ([so kommst du an die Logs](docs/traffic.md)).
- **Eine Karte zum Teilen.** `marmalade card` zeichnet aus deinen Antworten ein Bild „Wen die KI nennt“, mit
  deiner Marke in Orange. Kostenlos.
- **Ein Badge für deine README.** `marmalade badge` schreibt ein Badge, das sagt, in wie vielen KI-Antworten du
  genannt wirst, und der geplante Scan hält es aktuell. Es ist kostenlos.
- **Deine eigenen Coding-Agenten als Engines.** Füge `claude_code`, `codex` oder `gemini_cli` zu `engines` hinzu, und dieselben
  Fragen gehen an diesen Agenten auf deinem Rechner, damit ein Entwickler-Tool sieht, ob Coding-Agenten es empfehlen. Jeder nutzt deinen eigenen Plan, nicht Treg.
- **Dein eigener Router-Key als Engines.** Mit einem OpenRouter-Key oder jeder OpenAI-kompatiblen Adresse fügst du `api:` und
  den Namen eines Modells zu `engines` hinzu, und die Fragen gehen über dein Konto an dieses Modell, ohne Treg-Key. Das sind
  API-Antworten, die sich von dem unterscheiden, was die Apps zeigen, deshalb führt der Bericht sie getrennt auf. [So geht es](docs/own-key.md).
- **Deine Daten als Dateien.** `marmalade export` schreibt die Kennzahlen, den Plan und jede gespeicherte
  Antwort als CSV, und `marmalade report --md` schreibt eine kurze Markdown-Fassung für einen Pull Request
  oder ein Wiki.
- **Mehrere Kunden.** Agency Mode (`marmalade agency`) führt den ganzen Kundenstamm einer Agentur aus einem Ordner:
  Kunden anlegen, eine Seite für jeden Interessenten, Reports mit Ihrer Marke und HQ, die Seite, die sagt, welche Kunden
  Sie brauchen und warum ([die Anleitung, auf Englisch](docs/agencies.md)). Ohne ihn schreibt `marmalade overview` eine Seite für alle Kunden.
- **Ein Report, den du eingrenzen kannst.** Die Fragen-Tabelle filtert sich selbst nach Thema, Persona und Engine,
  und ein Suchfeld findet ein Wort in den Fragen und in den Antworten darunter.
- **Der Report in deiner Sprache.** Seine Beschriftungen und Sätze gibt es auch auf Deutsch, Spanisch, Französisch,
  Portugiesisch, Japanisch und Chinesisch, nach `language` in marmalade.toml oder `[report] language`.
- **Mehrere Länder in einem Projekt.** Gib einer Frage ihr eigenes `country` (und `language`), und sie wird als
  Käufer dort gestellt; der Report trennt die Zahlen nach Land, und die Fragentabelle filtert danach. Dieselben
  Worte in zwei Ländern sind zwei Fragen.
- **Deine vorhandenen Fragen.** `marmalade add-prompt --from export.csv` importiert eine Liste aus einem
  anderen Tracker oder einer Tabelle. `marmalade suggest --from calls.txt` gibt Notizen aus Sales-Calls
  oder Support-Tickets an deinen Agenten, der daraus die Fragen deiner Käufer in ihren eigenen Worten zieht.

## Aus deinem Agenten nutzen

`marmalade init` verbindet deine KI-Agenten, während es ein Projekt einrichtet. Es schreibt die
MCP-Einstellungen, die Claude Code, Cursor und VS Code beim Öffnen des Ordners lesen (MCP ist der
Standardweg, wie ein Agent ein Tool aufruft), und eine `AGENTS.md`, die jedem Agenten sagt, welche Befehle
Geld kosten. `marmalade connect` macht dasselbe für ein bestehendes Projekt, und jeder Befehl, den ein Agent
braucht, gibt mit `--json` JSON aus. Für einen anderen MCP-Client fügst du den Server selbst hinzu:

```bash
claude mcp add marmalade -- marmalade -C /path/to/project mcp
```

Der Server ist in der offiziellen [MCP Registry](https://registry.modelcontextprotocol.io/v0/servers?search=io.github.AlexjComeau/marmalade) als `io.github.AlexjComeau/marmalade` eingetragen, und auf [Glama](https://glama.ai/mcp/servers/AlexjComeau/marmalade).

Das Plugin bringt dieselben Tools mit und dazu vier Befehle: `/marmalade:setup`, `/marmalade:report`,
`/marmalade:next-action` und `/marmalade:build-page`. Jedes braucht vorher eine installierte Marmalade.

| Agent | Installation |
| - | - |
| Claude Code | `/plugin marketplace add AlexjComeau/marmalade`, dann `/plugin install marmalade@marmalade` |
| Codex | `codex plugin marketplace add AlexjComeau/marmalade`, dann Marmalade über `/plugins` installieren |
| Cursor | Kopiere den Ordner [plugin](plugin/) nach `~/.cursor/plugins/local/marmalade` und führe dann Developer: Reload Window aus. Der Button unten fügt nur den MCP-Server hinzu. |
| Andere Agenten | `npx skills add AlexjComeau/marmalade` installiert die vier Skills unten (es braucht Node.js 22.20 oder neuer) |

<a href="https://cursor.com/install-mcp?name=marmalade&amp;config=eyJjb21tYW5kIjoibWFybWFsYWRlIiwiYXJncyI6WyJtY3AiXX0="><img src="https://cursor.com/deeplink/mcp-install-dark.svg" alt="Marmalades MCP-Server zu Cursor hinzufügen" height="32"></a>

### Skills für deinen Agenten

| Skill | Was dein Agent damit kann |
| - | - |
| [ai-visibility-tracking](plugin/skills/ai-visibility-tracking/SKILL.md) | Tracking einrichten, einen ersten Scan bepreisen, ihn mit deinem Ja ausführen, den Report lesen |
| [ai-crawler-check](plugin/skills/ai-crawler-check/SKILL.md) | Prüfen, ob KI-Bots deine Website lesen können, und beheben, was sie blockiert. Kostenlos |
| [ai-bot-traffic](plugin/skills/ai-bot-traffic/SKILL.md) | Aus deinen Logs lesen, welche KI-Bots vorbeikommen und wer von KI-Antworten kommt. Kostenlos |
| [ai-answer-to-page](plugin/skills/ai-answer-to-page/SKILL.md) | Eine Frage, die du verlierst, in ein Briefing, eine Seite und einen geprüften Entwurf verwandeln |

Kein Node.js 22? Kopiere die Ordner in [plugin/skills](plugin/skills/) in den Skills-Ordner deines Agenten,
zum Beispiel `.claude/skills/` in deinem Projekt für Claude Code.

Die Tools richten ein Projekt ein, lesen die gespeicherten Antworten, arbeiten den Plan ab, schreiben
Briefings und prüfen Entwürfe. `/marmalade:build-page` schreibt die Seite und stellt sie nur dann als Pull
Request bereit, wenn du es sagst. Kein MCP-Tool gibt Geld aus. Ein kostenpflichtiger Befehl erreicht deinen
Agenten als kostenpflichtig markiert, und der Agent führt ihn erst aus, nachdem er dir den Preis genannt hat
und du zugestimmt hast. `get_report` übergibt deinem Agenten die Report-Seite samt Zahlen, sodass ein Agent mit
Artefakten, Canvas oder Vorschaufenster den Report dort zeigt. Die Einrichtung für andere Clients und die
vollständige Tool-Liste: [docs/agent.md](docs/agent.md).

## Was es kostet

Ein Coding-Agent kostet nichts über den Plan hinaus, den du bei ihm hast. Für die Apps, die Käufer nutzen,
bezahlst du Treg für die Aufrufe und sonst nichts. Das sind die Schätzungen pro Antwort, die die
Einrichtungsprüfung (`marmalade doctor`) und `--dry-run` verwenden:

| Engine | Pro Antwort |
| - | - |
| Google AI Mode, Google AI Overviews | $0.00015 |
| Gemini | $0.0024 |
| ChatGPT | $0.0028 |
| Perplexity | $0.002 |
| Copilot (Bing) | $0.015 |
| Claude | $0.065 |

50 Fragen auf den ersten sechs Engines sind 300 Antworten und etwa $1.12 pro Scan. Bei wöchentlichen Scans
sind das etwa $4.80 im Monat, bei täglichen etwa $34. Claude ist standardmäßig aus, weil eine Claude-Antwort
mehr kostet als die anderen sechs Engines zusammen. Treg meldet die echten Kosten jedes Aufrufs, und
Marmalade speichert sie zu jeder Antwort. `max_cost` in `marmalade.toml` begrenzt einen Scan: Ein Aufruf
startet nur, wenn seine Schätzung noch unter die Grenze passt. Die gemessenen Preise aus echten Aufrufen
vom 26 November 2026 und das Treg-Tool jeder Engine stehen in [docs/engines.md](docs/engines.md).

Fünf Befehle können Geld kosten, und jeder nennt seine Kosten und wer abrechnet, bevor er etwas aufruft:

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/costs-dark.svg">
    <img src="docs/costs-light.svg" width="900" alt="scan, run, volume, init --site und draft können Geld kosten und nennen vorher ihre Kosten und wer abrechnet. Ein Coding-Agent kostet kein Treg-Geld: Er läuft über deinen eigenen Plan. Jeder andere Befehl und jedes MCP-Tool ist kostenlos, und max_cost begrenzt jeden Scan.">
  </picture>
</p>

Claude ist die Engine, für die die bezahlten Tracker am meisten berechnen. Jam verkauft sie als Zusatzoption.
Bei jeder Größe, die sein Rechner am 26 November 2026 zeigte, lag Marmalades gesamte Rechnung für alle sieben
Engines unter dieser Zusatzoption allein:

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/claude-cost-dark.svg">
    <img src="docs/claude-cost-light.svg" width="1100" alt="Monatliche Kosten, wenn jede Frage jeden zweiten Tag auf sieben Engines gestellt wird. 50 Fragen: Jam $282, Marmalade $66. 200 Fragen: Jam $591, Marmalade $262. 400 Fragen: Jam $1,003, Marmalade $525. In jedem Fall liegt Marmalades gesamte Rechnung unter Jams Claude-Zusatzoption allein.">
  </picture>
</p>

## Im Vergleich zu den gehosteten Trackern

Das ist, was Jam, Peec AI, OtterlyAI und Profound auf ihren eigenen Websites auflisten, gelesen am
26 November 2026, im Vergleich zu Marmalade. Jeder Plan und jede Funktion, mit Nennung jedes Produkts, steht
in [docs/compare.md](docs/compare.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/same-tracking-dark.svg">
    <img src="docs/same-tracking-light.svg" width="1100" alt="Gleiches Tracking, pro Monat: Jam Starting out $144 gegenüber etwa $4.80 mit Marmalade; Peec AI Starter $95 gegenüber etwa $7.40; OtterlyAI Standard 189 € gegenüber etwa $26. Preise vom 26. November 2026.">
  </picture>
</p>

| | Marmalade | Die gehosteten Tracker |
| - | - | - |
| Preis | Die API-Aufrufe: etwa $4.80 im Monat für 50 Fragen pro Woche auf sechs Engines | Ein Abo: €29 bis $974 im Monat bei den Plänen, die sie auflisten, oder auf Anfrage |
| Deine Daten | Jede Antwort, vollständig, in einer SQLite-Datei auf deinem Rechner | In ihrer Cloud |
| Claude | Zum Selbstkostenpreis, etwa 6.5 Cent pro Antwort | Eine Zusatzoption, dreifache Credits oder nur Enterprise |
| KI-Bots auf deiner Website | Aus deinen eigenen Server-Logs, kostenlos | Enthalten bei Peec AI, OtterlyAI und Profound |
| Nachfrage nach einem Thema | KI-Suchvolumen, etwa ein Cent pro Aktualisierung | Enthalten bei Peec AI und Profound |
| Seitenarbeit | Ein Briefing, auf Wunsch ein erster Entwurf, eine Entwurfsprüfung, und dein Agent öffnet den Pull Request | Jam und Profound entwerfen Seiten für dich |
| Agenten | MCP-Server, vier Agent-Skills, Plugins für Claude Code, Codex und Cursor, `--json`-Ausgabe, AGENTS.md | MCP bei allen vier |
| Team-Logins, KI-Shopping | Nicht gebaut | Logins bei allen vier; Shopping bei Peec AI und Profound |
| Quellcode | Open Source, MIT | Geschlossen |

## Andere Open-Source-Werkzeuge

Marmalade ist nicht der einzige kostenlose Weg, um zu sehen, was KI über dich sagt.

**Für ein erstes Audit ohne API-Schlüssel fang mit [OpenAEO](https://github.com/wespreadjam/openaeo) von Jam (MIT) an.**
Es ist ein Claude-Code-Skill: Die Antworten von Claude holt es selbst, die Antworten von ChatGPT, Copilot, Gemini,
Googles AI Mode und Perplexity kopierst du selbst hinein. Dann bewertet es sie, prüft deine Website und listet auf,
was zu tun ist. Dazu kommen Jams Notizen und ausgearbeitete Beispiele aus ihren Kunden-Audits.

Marmalade macht dort weiter: dieselben Fragen jede Woche auf sieben Engines, für dich eingesammelt, mit jeder
Antwort aufbewahrt.

Drei weitere Tracker, die du selbst hosten kannst:

- **[Elmo](https://github.com/elmohq/elmo)** (MIT): eine Web-App, die jede Frage mehrmals am Tag stellt und jede
  Antwort in PostgreSQL speichert. Ein Scraping-Dienst liest die Apps von ChatGPT, Gemini und Google.
- **[Limelit Open](https://github.com/limelit-co/open)** (Apache-2.0): ein einzelnes Programm mit Dashboard,
  MCP-Server und einer SQLite-Datei. Es startet mit einem API-Schlüssel, Scraper ergänzen Copilot und Googles
  KI-Antworten.
- **[GEO/AEO Tracker](https://github.com/danishashko/geo-aeo-tracker)** (MIT): ein Dashboard, eine Kommandozeile und
  ein MCP-Server für ChatGPT, Gemini, Google AI Mode und Perplexity, eingesammelt über Bright Data. Die Ergebnisse
  bleiben standardmäßig in deinem Browser.

Weitere Tracker und kostenlose Werkzeuge für die Website-Seite stehen in [docs/alternatives.md](docs/alternatives.md).

## Warum ich es gebaut habe

Ich bin Go-to-Market-Engineer. Seit Monaten stelle ich jede Woche allen großen KI-Engines (ChatGPT, Claude,
Gemini, Perplexity, Copilot und der KI von Google) die Fragen, die ein Käufer stellen würde, um zu sehen, wen
sie nennen, welche Seiten sie zitieren und woher der Traffic aus der KI-Suche kommt. Jede Runde hat mir etwas
beigebracht, und ich habe die Methode immer weiter verbessert: bessere Fragen, eine strengere Prüfung, was als
Erwähnung zählt, und eine klarere Reihenfolge, was zuerst zu beheben ist.

In denselben Monaten haben immer mehr Firmen angefangen, das als Dienstleistung zu verkaufen, und meiner
Meinung nach sind die meisten davon für ein junges Unternehmen unerschwinglich. Dabei ist die eigentliche
Arbeit eine Reihe von API-Aufrufen, und für ein kleines Setup kosten die ein paar Dollar im Monat, wie die
Tabelle oben zeigt. Also habe ich Marmalade so gebaut, dass es genau das kostet. Es läuft auf deinem Rechner,
speichert jede Antwort in einer Datei, die du öffnen kannst, und macht aus den Antworten eine kurze, nach
Priorität geordnete Liste, was zu beheben ist. Ich habe es für Teams gemacht, die sich einen teuren AEO-Dienst
nicht leisten können, diese Arbeit aber trotzdem gut machen wollen. Es ist kostenlos und Open Source, und du
bezahlst nur die API-Aufrufe.

Wenn du ebenfalls Growth-Systeme baust, würde ich gern hören, was du trackst. Du findest mich auf
[GitHub](https://github.com/AlexjComeau).

## Was deinen Rechner verlässt

Marmalade hat keinen eigenen Server, kein Konto und keine Telemetrie. Wohin deine Fragen gehen, hängt davon
ab, wie du fragst:

- Ein Coding-Agent auf deinem Rechner sendet sie an seinen Hersteller (Anthropic, OpenAI oder Google), über
  dein eigenes Konto bei diesem Agenten. Kein Key von Marmalade geht mit.
- Mit einem Treg-Key gehen deine Fragen, dein Land und deine Sprache an Treg, das sie an jede Engine weitergibt.
- Die Bewertung sendet die Frage, die Antwort, die Markennamen und deine Fakten-Datei über Treg an Jev.
- `init --site` liest deine Startseite, `volume` sendet deine Themen und Markennamen, und Slack, Discord oder
  Teams bekommen nur dann eine Nachricht, wenn du einen Webhook setzt.
- `draft` sendet das Seiten-Briefing und deine Fakten-Datei über Treg an Claude, oder an einen Coding-Agenten auf
  deinem Rechner, nur wenn du es ausführst.

Alles andere bleibt im Projektordner. Die vollständige Liste steht in [SECURITY.md](SECURITY.md), und [PRIVACY.md](PRIVACY.md) ist die Datenschutzerklärung: was deinen Rechner verlässt, was gespeichert wird und wo (auf Englisch).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/data-flow-dark.svg">
    <img src="docs/data-flow-light.svg" width="900" alt="Deine Fragen werden auf einem von drei Wegen gestellt: über deinen Coding-Agenten an seinen Hersteller, über dein Konto, über Treg an die Apps, die Käufer nutzen, oder über deinen eigenen Router. Die Antworten kommen in eine lokale Datenbank zurück. Bewertung, Volumen und init --site senden etwas mehr, Slack, öffentliche Webseiten und Server-Logs sind optional, und es gibt keinen Marmalade-Server, kein Konto und keine Telemetrie.">
  </picture>
</p>

Mehr zu Treg, für die eigenen Antworten der Apps:

- [treg.to/pricing](https://treg.to/pricing) - was jeder Aufruf kostet
- [treg.to/docs](https://treg.to/docs) - wie Keys und Aufrufe funktionieren
- [treg.to/mcp/](https://treg.to/mcp/) - jedes Treg-Tool in deinem Agenten, nicht nur diese neun
- [treg.to/gtm-engineering.md](https://treg.to/gtm-engineering.md) - Tregs Leitfaden für Go-to-Market-Arbeit mit diesen Tools

## FAQ

**Gibt es eine kostenlose Open-Source-Alternative zu den bezahlten Trackern für KI-Sichtbarkeit?** Ja.
Marmalade steht unter der MIT-Lizenz und läuft auf deinem Rechner ohne Abo. Du bezahlst nur die
API-Aufrufe. Für ein einzelnes Audit ohne API-Schlüssel probier OpenAEO von Jam. Weitere Open-Source-Werkzeuge
stehen in [docs/alternatives.md](docs/alternatives.md).

**Wie schneidet der Preis bei größeren Mengen ab?** Der Abstand schrumpft, je größer die Menge wird. Bei
1,000 Fragen am Tag ist die API-Rechnung echtes Geld. Jeder Plan, die Methode und was die Preise der
bezahlten Tracker bieten, das Marmalade nicht kann, stehen in [docs/compare.md](docs/compare.md).

**Kann man den Zahlen trauen, wenn sich KI-Antworten jedes Mal ändern?** Lies sie mit ihrer
Schwankungsbreite. Jede Sichtbarkeitszahl hat eine, und eine Veränderung innerhalb dieser Breite ist Zufall.

Mehr Fragen, auch zu Windows: [docs/faq.md](docs/faq.md). Wenn etwas schiefgeht:
[docs/troubleshooting.md](docs/troubleshooting.md).

## Dokumentation

| Hier anfangen | Im Ernst einsetzen | Referenz |
| - | - | - |
| [Deine ersten zehn Minuten](docs/quickstart.md) | [Jeden Tag ein Report in Slack, Discord oder Teams](docs/slack.md) | [Jeder Befehl](docs/commands.md) |
| [Von der Antwort zur Seite](docs/next-steps.md) | [Nach Zeitplan ausführen](docs/schedule.md) | [Jeder Konfigurationsschlüssel](docs/configuration.md) |
| [FAQ](docs/faq.md) und das [Glossar](docs/glossary.md) | [Aus deinem Agenten nutzen](docs/agent.md), [aus Muse](docs/muse.md) | [Wie die Zahlen berechnet werden](docs/scoring.md) |
| [Fehlerbehebung](docs/troubleshooting.md) | [Was die bezahlten Tracker kosten](docs/compare.md), [andere Open-Source-Werkzeuge](docs/alternatives.md) | [Engines und Kosten](docs/engines.md), [wie es gebaut ist](docs/architecture.md) |
| [Ein echter Beispiel-Report](examples/live-report/), [wen die KI nennt](examples/who-gets-named/) | [KI auf deiner Website](docs/traffic.md), [hat es gewirkt?](docs/impact.md) | [Hinweise für KI-Agenten](AGENTS.md) |

## Wo Marmalade aufhört

Marmalade liefert dir den Plan, das Briefing, die Anweisungen für deinen Agenten, auf Wunsch einen ersten Entwurf
und die Entwurfsprüfung. Du, ein Autor oder dein Agent stellt die Seite fertig, und dein Agent öffnet nur dann
einen Pull Request, wenn du es sagst. Der Report ist eine Datei, die du öffnest, und der Zeitplan ist Cron,
launchd, die Windows-Aufgabenplanung oder eine GitHub Action.

## Die Dateien in einem Projekt

`marmalade.toml` listet deine Marke, Wettbewerber, Engines und Fragen auf; jede Frage ist ein
`[[prompt]]`-Eintrag. `facts.md` enthält, was über dein Produkt stimmt, damit eine falsche Antwort auffällt.
`marmalade.db` speichert alles, was gefragt und beantwortet wurde, und `marmalade export` schreibt es als CSV
aus. Jeder Key, den du hinzufügst, Tregs oder der deines Routers, liegt in `.env`.

[Schnellstart](docs/quickstart.md) - [Fehlerbehebung](docs/troubleshooting.md) - [Changelog](CHANGELOG.md) - [Mitwirken](CONTRIBUTING.md) - [Sicherheit](SECURITY.md) - [Datenschutz](PRIVACY.md) - MIT-lizenziert.
