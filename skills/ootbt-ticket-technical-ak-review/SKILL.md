---
name: ootbt-ticket-technical-ak-review
description: Use when technical ticket acceptance criteria need review.
version: 1.1.0
author: nowrap (Out-of-the-Box Thinking)
license: MIT
platforms: [windows, linux, macos]
metadata:
  hermes:
    tags: [ootbt, ticket, acceptance-criteria, technical-review, jira, youtrack, gitlab, multi-agent]
    related_skills: [ootbt-markdown-review]
---

# OOTBT Ticket Technical-AK Review

## Überblick

Dieser Skill prüft **technische Akzeptanzkriterien eines Tickets** gegen einen eingefrorenen
Code-, Konfigurations-, Test- und Dokumentationsstand. Er ist trackerneutral und unterstützt:

- Jira über `acli` zum Lesen und Jira REST API v3 für strukturiertes ADF-Publishing;
- YouTrack über vorhandene MCP-Werkzeuge oder die YouTrack REST API;
- GitLab Issues über `glab`.

Der Workflow zerlegt das Ticket in kriteriumsweise, kontextarme Prüfaufträge. Faktische Kriterien
werden nicht unnötig an ein teures Urteilmodell gegeben. Kriterien mit gebündelten Aussagen,
Systemsemantik oder Architektururteilen werden gezielt stärker geroutet. Fable ist ein
**Konflikt-Judge**, kein Erstprüfer (Ausnahme nur auf ausdrücklichen Wunsch). Beleg schlägt
Modellmehrheit. Alle Prüfer laufen über das `lib/` dieses Skills in der Judge-Sandbox.

Der Skill ist ein Geschwister-Workflow von `ootbt-markdown-review`, aber kein Aufruf
oder Spezialfall davon: Prüfgegenstand ist ein Ticket plus Repository-Bestand, nicht eine einzelne
Markdown-Datei. Er erzeugt standardmäßig ein integriertes AK-Review statt zweier unverbundener
Judge-Berichte.

## Wann verwenden

- technische oder Entwicklungs-AKs eines Jira-, YouTrack- oder GitLab-Tickets gegen Code prüfen;
- vor QA-Handoff feststellen, was am Zielstand nachgewiesen, teilweise belegt oder offen ist;
- mehrere AKs parallel, aber ohne monolithischen Modellkontext prüfen;
- strittige Kriterien evidenzbasiert mit einer zweiten Instanz entscheiden;
- ein Review als Markdown vorbereiten und optional kontrolliert im Ticketsystem publizieren.

Nicht automatisch verwenden für:

- fachliche Produktabnahme ohne technische Ground Truth;
- reine QA-/Review-AKs, sofern der Nutzer sie nicht ausdrücklich einschließt;
- allgemeine Plan- oder Sachverhalts-Challenges ohne Ticket — dafür
  `ootbt-markdown-review`;
- ein vollständiges Thesis → Judge → Evaluator-Verfahren — dafür `cross-review`;
- Ticket-Presence oder Backport-Vollständigkeit nur anhand von Ticket-IDs.

## Eingabevertrag

Vor der Collection müssen mindestens feststehen:

```text
tracker         jira | youtrack | gitlab
ticket          stabile ID oder URL
repoRoots       ein oder mehrere explizite Git-Repositories
targetRefs      je Repo ein fester Commit-SHA
baseRefs        optional je Repo ein fester Commit-SHA
criterionScope  technische/Entwicklungs-AKs; Ausschlüsse explizit
publish         false (Default) | true nach sichtbarer Freigabe
```

Ein Branchname allein ist kein eingefrorener Zielstand. Er wird vor dem Review in einen vollen SHA
aufgelöst. Bei mehreren Repositories trägt jeder Beleg `repoId` und `commit`. Vor allem Plugin- oder
Sibling-Repositories nicht still dem Hauptrepo zurechnen: den Root je relevantem Pfad mit
`git rev-parse --show-toplevel` bestimmen.

Der Zielbaum beantwortet: **Existiert die behauptete Implementierung am geprüften Stand?** Ein
optionaler Basis→Ziel-Diff erklärt, was sich änderte, ersetzt aber keinen Beleg im Zielbaum.
Ticket-ID-Treffer in Commit-Subjects oder Kommentaren sind nur Suchhilfen.

**Fertig, wenn:** Tracker, Ticket, Scope, alle Repo-Roots und vollständigen Ziel-SHAs im
Laufmanifest stehen.

## Tracker-Adapter

Nach Auswahl von Jira, YouTrack oder GitLab die passende Sektion aus
`references/tracker-adapters.md` laden. Toolnamen und Schemas live prüfen; insbesondere keine
YouTrack-MCP-Namen raten. Quelladapter und Abrufzeit dokumentieren. Die Rohantwort bleibt
**unverändert** und gehasht in `private/ticket/` (für Prüfer ausgeblendet); Prüfer erhalten nur
ein redigiertes Derivat ohne Secrets mit eigenem Hash. Das Manifest nennt beide Hashes.

**Fertig, wenn:** Die aktuelle Ticket-Originalquelle erfolgreich gelesen und gehasht wurde oder
der Zugriff sichtbar als `UNBEKANNT` blockiert ist.

## Artefaktvertrag

Flüchtige Arbeitsdaten:

```text
<repo-root>/.handoff/<timestamp>_<ticket>_technical-ak-review/
├── manifest.json
├── private/                 ← JUDGE_HIDE_DIR, für alle Prüfer ausgeblendet
│   ├── ticket/raw.<json|md>  ← Original, unverändert
│   └── runs/<anonymous-run-id>/
│       ├── report.md
│       ├── report.md.raw.jsonl
│       └── report.md.metrics.json
├── ticket/
│   ├── redacted.<json|md>
│   ├── criteria-extracted.json
│   └── criteria-approved.json
├── evidence/
│   ├── repository-manifest.json
│   └── criterion-<id>.md
├── prompts/
├── judgments/
└── staging/
    └── technical-ak-review.md
```

Dauerhafter ticketbezogener Output liegt im Repository des geprüften Codes:

```text
docs/tasks/<TICKET-ID>/technical-ak-review/
├── review.md
└── evidence-manifest.md
```

Existiert eine verbindliche Projektdokumentationsstruktur, gewinnt diese. `.handoff`-Pfade,
Promptpfade, Rohoutputs und absolute lokale Pfade dürfen nicht in veröffentlichte Ticketkommentare
gelangen. Dauerhafte Evidence-Manifeste nennen öffentliche Pfade/Refs und Hashes statt interner
Arbeitsordner.

## Nicht verhandelbare Regeln

1. **AK-Text zuerst einfrieren.** Modelle lesen nicht wiederholt das bewegliche Live-Ticket.
2. **Original und Zerlegung erhalten.** Atomare Teilclaims dürfen die ursprüngliche Reichweite
   weder still erweitern noch verkleinern.
3. **Ein AK = ein Prozess je Primärspur = eine Ergebnisdatei je Spur.** Claude- und
   Codex-Spur laufen getrennt; kein Prozess hängt an einem früheren Modellchat oder
   schreibt in eine gemeinsame Append-Datei.
4. **Relevanter Kontext statt Gesamtrepo.** Pro Auftrag feste Pfade, kleine Ausschnitte und fixe
   Refs; keine vollständige Quelldatei nur aus Bequemlichkeit übergeben.
5. **Zielbaum-Primat.** Diff, Commit-Subject und Ticket-ID sind keine Erfüllungsbeweise.
6. **Read-only Prüfer.** Reviewer verändern weder Repository noch Ticket und publizieren nicht.
7. **Fachurteil und Address-Gate trennen.** Eine reale Fundstelle beweist nicht automatisch die
   richtige Interpretation.
8. **Negative Claims brauchen negative Sonden.** „Existiert nicht“ oder „keine Regel greift“ darf
   nicht aus einem einzelnen Suchbegriff folgen.
9. **Gebaut ≠ getestet ≠ deployed ≠ produktiv wirksam.** Nachweisstufen getrennt ausweisen.
10. **Beleg schlägt Mehrheit.** Keine automatische Konsens- oder Mehrheitslogik.
11. **Fable judgt, sammelt aber nicht zuerst.** Ein Judge sieht einen kleinen eingefrorenen
    Konfliktvertrag, nicht das gesamte Ticket zur freien Erstprüfung.
12. **Publishing ist opt-in.** Vorschau und Ziel erneut zeigen; erst nach expliziter Freigabe
    kommentieren.
13. **`UNBEKANNT` ist ein korrektes Ergebnis.** Fehlende Rechte, Tests oder Laufzeitdaten niemals
    durch plausible Modellprosa ersetzen.

## Ablauf

### 1. Ticket und Repository-Stand einfrieren

- Ticket über den passenden Adapter lesen und Rohantwort hashen.
- Branch/Ref je Repo in vollen SHA auflösen; Repo-Status und Remote-URL erfassen.
- Bei ausdrücklich gewähltem Commit sind fremde Worktree-Änderungen nicht Teil des Prüfstands.
- Repository-Regeln aus dem steuernden Checkout lesen; den geprüften Code refqualifiziert mit
  `git show <sha>:<path>` oder einem detached Worktree untersuchen.
- Bei Netzaktualität klar unterscheiden: lokaler Remote-Tracking-Stand ist nicht automatisch
  aktueller Serverstand. Fetch nur, wenn erlaubt.

**Fertig, wenn:** Ticket-Hash, Target-SHAs, optional Base-SHAs, Branch-Hinweise und Repo-IDs im
Manifest stehen.

### 2. Technische AKs extrahieren und bestätigen

- Nur technische/Entwicklungs-AKs extrahieren; QA-/Review-Kriterien separat inventarisieren und
  standardmäßig ausschließen.
- Nummerierung und Wortlaut bewahren.
- Gebündelte Kriterien in atomare Subclaims zerlegen, aber unter derselben AK-ID belassen.
- Jedes Kriterium klassifizieren:

```text
FAKTISCH       direkte Existenz, Wert, Mapping, Test, Fehlerpfad
URTEIL         „typischerweise“, DRY, angemessen, vollständig, konsistent
SYSTEMISCH     Verhalten über Komponenten/Lerneinheiten/Mandanten/Phasen hinweg
NEGATIV        „keine“, „nie“, „entfernt“, „greift nicht“, Vollständigkeitsclaim
LAUFZEIT       nur durch ausgeführte Tests, Logs oder Umgebung belegbar
```

Mehrfachklassifikation ist erlaubt. Ist Extraktion, Abschnittsgrenze oder Zerlegung mehrdeutig,
dem Nutzer `criteria-extracted.json` zur Bestätigung vorlegen. Ohne interaktiven Nutzer darf ein
Cron-/Batchlauf die unsichere Menge nicht still genehmigen; er endet mit `UNBEKANNT`.

**Fertig, wenn:** Jedes freigegebene AK einen Originaltext, atomare Subclaims, Klassifikation und
stabile ID besitzt.

### 3. Evidence Pack und Routingmatrix bauen

Der Runner lokalisiert Mapper/Services/Call Paths/Tests/Config/Dokumentation, ohne schon das
Endurteil zu setzen. Je AK entsteht ein kleiner Evidence-Shard:

- Original-AK und Subclaims;
- Repo-ID, Ziel-SHA und optional Basis-SHA;
- höchstens acht primäre Pfade;
- nur relevante Ausschnitte oder refqualifizierte Lesekommandos;
- bekannte Tests und ein ausführbarer Verifikationsweg;
- offene Suchflächen und verbotene Schlussfolgerungen.

Keine Ticket-ID-Nennung als Evidenz einspeisen, wenn sie nur Dokumentation oder Kommentar ist.
Jede Routingzeile nennt Primärprüfer, Begründung und mögliche Eskalation.

**Fertig, wenn:** Jeder Primärprozess ohne Zugriff auf Ergebnisse anderer Kriterien selbstständig
antworten kann und keine Platzhalterpfade enthält.

### 4. Primärprüfer kriteriumsweise und parallel starten

Parallelität ist innerhalb dieser eingefrorenen Phase erlaubt. Pro AK laufen **zwei** frische,
gegenseitig blinde Primärprozesse gegen denselben Evidence-Shard, beide über die Runner in `lib/`:

| Klasse | Claude (`lib/run-fable-judge.sh`) | Codex (`lib/run-astra-judge.sh`) | Einsatz |
|---|---|---|---|
| Mittel | `FABLE_MODEL=sonnet` | `ASTRA_MODEL=<neuester Terra-Slug>` | Standard je AK |
| Stark | `FABLE_MODEL=opus` | `ASTRA_MODEL=<neuester Sol-Slug>`, Effort `max` | Eskalation (Schritt 6) |
| Spitze | `FABLE_MODEL=fable` | neuester Astra, Effort `max` | Konflikt-Judge (Schritt 6) |

- Modellnamen live auflösen (`codex debug models`), nie eine Version fest verdrahten. Angefordertes
  und beobachtetes Modell je Lauf getrennt protokollieren; Codex meldet das Modell nicht
  (`UNBEKANNT`). Die Klassifikation steuert Toolbudget und `ASTRA_REASONING_EFFORT`, nicht die
  Zahl der Primärstimmen.
- Keine Primärstimme liest eine andere; keine Mehrheit wird automatisch zum Urteil.
- **Fable je AK** ist eine bewusste Ausnahme und nur auf ausdrückliche Wahl des Nutzers zulässig;
  dann läuft die Claude-Spur dieses AK in Klasse Spitze. Der Konflikt-Judge bleibt ein frischer
  Lauf mit anonymem Bundle.
- Ein Profil mit nur **einem** Primärprüfer gibt es nur auf ausdrückliche Wahl des Nutzers, nie
  automatisch aus Budget- oder Verfügbarkeitsgründen.
- Ersatz: Scheitert ein Preflight, vor einem Wechsel der Klasse fragen. Nur in ausdrücklich
  unbeaufsichtigten Läufen eine Klasse tiefer ohne Rückfrage, im Bericht vermerkt. Nie still, nie
  zwei Klassen; Mittel hat keinen Ersatz. Eine ausgefallene Spur bleibt sichtbar offen.

Aufruf je AK aus `evidence/` (Prompt-Dateien liegen außerhalb von `private/`):

```bash
JUDGE_HIDE_DIR=<arbeit>/private FABLE_MODEL=sonnet EXPECTED_TITLE="# AK <AK-ID> — Primärprüfung" \
  bash <skill>/lib/run-fable-judge.sh <arbeit>/prompts/<ak>-claude.md <arbeit>/private/runs/<id>/report.md
JUDGE_HIDE_DIR=<arbeit>/private ASTRA_MODEL=<terra-slug> ASTRA_REASONING_EFFORT=<effort> \
  bash <skill>/lib/run-astra-judge.sh <repo-root> <arbeit>/prompts/<ak>-codex.md <arbeit>/private/runs/<id>/report.md
python3 <skill>/lib/validate-report.py --profile ak --title "# AK <AK-ID> — Primärprüfung" \
  --report <report.md> --source <arbeit>/evidence/criterion-<id>.md --metrics <report.md>.metrics.json
```

**Sandbox statt Prompt-Disziplin.** Die Runner starten jeden Prüfer unter `lib/judge-sandbox.sh`
(WSL, Linux oder macOS; unter Windows über `wsl.exe --exec bash -lc '…'`, Login-Shell wegen `~/.local/bin`): Dateisystem nur lesend,
frisches Wegwerf-Home nur mit Kopien der Login-Dateien, `private/` ausgeblendet, Proben vor jedem
Lauf. Exit 69 ist ein sichtbarer technischer Ausfall, kein Fachurteil; kein Lauf ohne Sandbox und
kein Sandbox-Bypass. Gültig ist ein Lauf nur, wenn der Validator terminalen Abschluss, Ergebnistext
und null Permission-Denials bestätigt. Fehlversuche samt Telemetrie bewahren; Wiederholungen sind
frisch und enger gescoped. Eine dritte Modellfamilie kommt mit einem weiteren Runner; eine Spur
außerhalb der Sandbox gibt es nicht.

**Optionale lokale Zusatzspur (Ollama über OpenCode).** Nur auf ausdrücklichen Wunsch, zählt nie
als Primärstimme und ersetzt keine. Sie läuft ebenfalls unter der Sandbox
(`bash <skill>/lib/judge-sandbox.sh <arbeit>/private -- opencode run …`), ausschließlich mit einem
live geprüften lokalen Modell unter einem explizit konfigurierten lokalen Provider; kein Cloud-
Fallback. Ein Auftrag je frischem Prozess, Shard inline, jeder Tool-Event macht den Lauf ungültig.
Fällt das lokale Modell aus, bleibt die Zusatzspur sichtbar offen.

Unmittelbar vor dem Rendern Branch und HEAD des steuernden Checkouts erneut erfassen. Hat sich ein
beweglicher Branch nach dem Einfrieren verändert, bleibt das Review am ursprünglichen Ziel-SHA;
der spätere Stand wird sichtbar als nicht geprüft ausgewiesen und nicht still in Belege gemischt.

Der Einzelauftrag folgt `templates/criterion-review-prompt.md` und endet mit
`Fertig: <konkrete Ergebnisdatei>`.

**Fertig, wenn:** Pro AK zwei validierte Primärberichte oder je Spur ein
sichtbarer technischer Ausfall vorliegen; fehlende Kriterien oder Spuren werden nie still
ausgelassen.

### 5. Runner-Gate: Belege mechanisch und semantisch gegenprüfen

Für jeden positiven Codebeleg:

1. Repo-ID und Commit stimmen mit dem Laufvertrag.
2. Datei existiert per `git show <sha>:<path>`.
3. Zeilenbereich ist gültig.
4. Der Runner liest den kanonischen Ausschnitt selbst; keine LLM-Transkription als Ground Truth.
5. Commitgebundener GitLab-Link ist reproduzierbar.
6. Kommentar, String, Dokumentation und aktiver Code werden nicht gleichgesetzt.

Für jeden negativen oder absoluten Befund:

- mindestens zwei verschiedenartige, scopesichtbare Gegenproben;
- Suchwurzel und ausgeschlossene Flächen nennen;
- relevante Synonyme, alte Namen, dynamische Aufrufe und sibling call paths berücksichtigen;
- bei nicht ausführbarer Probe `UNBEKANNT`, nicht `NICHT_NACHGEWIESEN`.

Tests nur als ausgeführt bezeichnen, wenn echter Command, Exit-Code und relevante Ausgabe
vorliegen. Ein vorhandener Test beweist nur die von ihm tatsächlich asserted Semantik.

**Fertig, wenn:** Jeder tragende Beleg einen getrennten fachlichen Status und Gate-Status besitzt;
alle empfehlungsändernden Zahlen, Pfade und Tests reproduziert sind.

### 6. Nur getriggert eskalieren

Eine zusätzliche, claimbezogene Gegenprüfung wird nur gestartet, wenn mindestens ein Trigger
vorliegt. Sie ist keine weitere reguläre Primärspur, sondern eine fokussierte Zusatzprüfung nach
den abgeschlossenen Primärprozessen.

- AK bündelt mehrere Wirkungen oder hat `URTEIL`/`SYSTEMISCH`/`NEGATIV`;
- absolute Aussage wie „alle“, „keine“, „einzige“, „vollständig“, „immer“, „nie“;
- DRY-, Seiteneffekt-, Fallback-, Mandanten-, Berechtigungs- oder Reihenfolgebehauptung;
- Primärbeleg scheitert am Gate oder Test ist nicht reproduzierbar;
- zwei Kriterien oder Quellen widersprechen sich;
- Primärurteil ist `UNBEKANNT` und die offene Frage kann die Empfehlung ändern;
- der Runner findet ein entscheidungsänderndes Gegenbeispiel.

Die zusätzliche Gegenprüfung erhält nur den strittigen Claim, den nötigen Evidence-Shard, Triggergrund und
fixe Refs. Sie läuft eine Klasse höher (Stark) über denselben Runner, bevorzugt in der Familie,
deren Primärstimme nicht die strittige These vertritt. Ihre Aufgabe ist Gegenprüfung, nicht
Bestätigung.

Bleibt danach ein **belegter** entscheidungsrelevanter Dissens, wird ein anonymes Judge-Bundle
gebaut. Belegt heißt: beide Seiten nennen eine reproduzierbare Fundstelle; eine Gegenthese ohne
Fundstelle ist kein Dissens, sondern `UNBELEGT`.

```text
AK-ID und Originaltext
strittiger atomarer Claim
Urteil A + Belegadresse
Urteil B + Belegadresse
fixe Refs und reproduzierbare Prüfkommandos
keine Modellnamen, keine Urheberhinweise
```

Fable (Klasse Spitze, `FABLE_MODEL=fable`, `lib/run-fable-judge.sh`) entscheidet dieses Bundle in
einer frischen Instanz mit
`TRÄGT | ÜBERZOGEN | FALSCH | UNBELEGT` und separater Sicherheit
`VERIFIZIERT | PLAUSIBEL | UNBEKANNT | WIDERSPRUCH`. Fable darf zusätzliche kleine Gegenprüfungen
am eingefrorenen Bestand ausführen, aber keinen neuen Gesamtreview beginnen. Das Judge-Urteil ist
wiederum ein Claim; der Runner reproduziert jeden entscheidungsändernden Befund.

**Fertig, wenn:** Jeder Eskalationslauf einen dokumentierten Trigger hat, Dissens sichtbar bleibt
und kein Urteil allein per Stimmenzahl übernommen wurde.

### 7. AK-Disposition auswerten

Das integrierte Ergebnis beantwortet getrennt:

1. Ist das AK am eingefrorenen Stand erfüllt?
2. Ist das AK selbst eindeutig, atomar, technisch zugeordnet und prüfbar formuliert?

Ein frischer Auswerter erhält die anonymisierten Primärurteile, Gate-Ergebnisse, Konflikturteile
und den Original-AK-Text. Er ist keine zusätzliche Stimme. Er entscheidet nach reproduzierbarer
Evidenz anhand von `templates/ak-disposition-prompt.md` und weist pro AK genau eine Disposition zu:

- `KEEP`: AK ist brauchbar und am Zielstand erfüllt;
- `KEEP_UNMET`: AK ist brauchbar, aber nicht oder nur teilweise erfüllt;
- `REFINE`: Reichweite oder Nachweisbedingung muss präzisiert werden;
- `SPLIT`: gebündelte, unabhängig prüfbare Subclaims werden getrennt;
- `MOVE_TO_QA`: Kriterium beschreibt Produkt-/QA-Abnahme statt technischen Zielzustand;
- `REMOVE_PROPOSED`: nachweislich obsolet oder redundant; Entfernung benötigt Menschenfreigabe;
- `PRODUCT_DECISION_REQUIRED`: Konflikt kann nicht technisch entschieden werden;
- `UNKNOWN`: zugängliche Ground Truth reicht für keine belastbare Disposition.

„Nicht erfüllt“ führt niemals automatisch zu `REMOVE_PROPOSED`. Der Auswerter schreibt nur einen
Änderungsvorschlag. Eine neue AK-Liste wird erst aus einem eingefrorenen Dispositionsvertrag erzeugt;
Trackeränderungen bleiben opt-in und benötigen Vorschau, Hash, Ziel-Recheck und explizite Freigabe.

Pflichtmatrix:

```text
| AK | Erfüllungsstatus | Gate-Status | Disposition | Vorgeschlagener Wortlaut | Begründung | Freigabe |
```

Bei `REFINE` oder `SPLIT` enthält der Vertrag Originaltext, atomare Zielclaims und vollständig
ausformulierten Ersatztext. Ein separater Reviser darf nur diesen Vertrag anwenden und keine neuen
Produktentscheidungen treffen.

**Fertig, wenn:** Jedes AK genau eine evidenzgebundene Disposition besitzt und jede vorgeschlagene
Textänderung auf einen vom Runner reproduzierten Befund oder eine sichtbare offene Entscheidung
zurückgeführt ist.

### 8. Integriertes Review rendern

Status je AK:

- `ERFÜLLT_LAUT_REVIEW`;
- `TEILWEISE_LAUT_REVIEW`;
- `NICHT_NACHGEWIESEN`;
- `WIDERSPRUCH`;
- `UNBEKANNT`.

Gate-Status separat:

- `BELEGE_ADRESSGEPRÜFT`;
- `BELEGE_TEILWEISE_GEPRÜFT`;
- `BELEGE_FEHLERHAFT`;
- `BELEGE_UNGEPRÜFT`.

Pflichtstruktur:

```text
# Technischer AK-Review — <TICKET>
## Scope und eingefrorener Stand
## Kriterienmatrix
## Detailprüfung je AK
## Ausgeführte Tests und Sonden
## Eskalationen und Dissens
## Nicht geprüfte Flächen / UNBEKANNT
## Empfehlung für den technischen Handoff
## Provenienz und Methodengrenzen
```

Die Kriterienmatrix enthält mindestens:

```text
| AK | Kurzfassung | Fachstatus | Gate-Status | Disposition | Primärbeleg | Eskalation | Konsequenz |
```

Reviewer-/Modellzuordnung bleibt während eines anonymen Judgments verborgen, wird im finalen
Review aber vollständig mit tatsächlichem Tool, systemverifiziertem canonical model und Rolle
aufgelöst. Hilfsmodelle/Subagenten offenlegen, nicht als zusätzliche unabhängige Stimme zählen.

Keine QA-Testempfehlungen aus ausgeschlossenen Review-AKs erfinden. Technische Restprüfungen sind
zulässig, müssen aber klar von Produkt-/QA-Abnahme getrennt sein. Footer sinngemäß:

> Dieser Review ist eine technische Lesehilfe, keine Produkt-, QA- oder Release-Freigabe.

**Fertig, wenn:** Alle freigegebenen AK-IDs genau einmal in der Matrix vorkommen, Teilclaims in der
Detailprüfung vollständig abgedeckt sind und jede stärkere Aussage mit ihrer Methodengrenze
vereinbar ist.

### 9. Validieren und optional publizieren

Vor Publikation:

- Ticket-Livequelle erneut lesen oder mindestens Ziel-ID/URL unmittelbar verifizieren;
- Target-SHAs und Berichtshash nennen;
- keine Secrets, lokalen absoluten Pfade, `.handoff`-Pfade oder Rohtelemetrie im Kommentar;
- Links sind commitgebunden und zeigen auf die tatsächlich zitierte Zeile;
- Vorschau und Payload hashen;
- Nutzer sieht Tracker, Ticket, Vorschau und Ziel und gibt das Publishing ausdrücklich frei.

Publishing-Adapter:

- **Jira:** ADF über getesteten Repo-Adapter oder REST API v3; `acli` nicht blind als
  Formatgarantie behandeln.
- **YouTrack:** vorhandenes MCP-Comment-Tool gemäß Live-Schema, sonst REST API; Antwort-ID/URL
  zurücklesen.
- **GitLab:** `glab issue note`; anschließendes `glab issue view --comments` oder API-Readback.

Nach dem Schreiben Kommentar/Notiz zurücklesen und Marker oder Hash gegen die freigegebene
Payload prüfen. Ohne Readback nicht „publiziert und verifiziert“ behaupten.

**Fertig, wenn:** Entweder ein validierter Dry-Run-Bericht vorliegt oder der freigegebene Kommentar
mit externer ID/URL zurückgelesen wurde.

## Abbruchkriterium

Eine weitere Modellrunde ist nur gerechtfertigt, wenn sie Fachstatus, Empfehlung, Scope oder eine
tragende Abhängigkeit ändern kann. Liefert eine Runde nur Formulierungsvarianten, stoppen. Ein
technischer Ausfall wird nicht durch beliebig viele identische Retries in derselben Modellfamilie
kompensiert.

## Häufige Fehler

1. **Alle AKs in einen Prompt kippen.** Kontext und Zustände vermischen sich. → Ein AK je Prozess
   und je Primärspur eine eigene Ergebnisdatei.
2. **Primärstimmen per Mehrheit entscheiden.** Zwei gleiche Stimmen sind kein Beweis. → Belege
   einzeln gaten; Dissens erhalten und nur triggerbasiert eskalieren.
3. **Stark oder Spitze für triviale Fakten verwenden.** Teuer ohne Urteilsvorteil. → Nur punktuell
   eskalieren.
4. **Modellversion fest verdrahten.** → Klasse nennen, Slug live auflösen.
5. **Fable still als Erstprüfer einsetzen.** Judge-Rolle geht verloren. → Nur Konfliktbundle,
   außer der Nutzer wählt es ausdrücklich.
6. **Prüfer außerhalb der Sandbox starten.** Prompt-Regeln begrenzen keine Schreibzugriffe. → Nur
   über die `lib/`-Runner.
7. **Eine Spur still auslassen oder herabstufen.** → Ausfall sichtbar ausweisen; Ersatz nur nach
   Rückfrage.
8. **Eine frische Instanz als neue Modelldiät zählen.** Kontextisolation ist keine
   Familienunabhängigkeit. → Canonical Modelle und Provider offenlegen.
9. **Ticket-ID als Codebeleg.** Commit-Subject oder Kommentar beweist keine Erfüllung. → Zielbaum.
10. **Belegadresse als Fachbeweis behandeln.** Reale Zeile kann semantisch irrelevant sein. →
   Gate und Urteil trennen.
11. **„Keine Regel greift“ aus einem Nulltreffer.** Synonyme/dynamische Pfade fehlen. → Mehrere
    Sonden oder `UNBEKANNT`.
12. **Branchlinks veröffentlichen.** Branch bewegt sich. → Voller Commit-SHA im Link.
13. **Trackerkommentar ohne Freigabe posten.** → Vorschau, Hash, Ziel-Recheck, explizites Opt-in.
14. **Toolalias oder Modellname glauben.** → Live-Smoke-Test und canonical Telemetrie.
15. **Dissens glattbügeln.** → Alle Belege zeigen; evidenzbasiert entscheiden oder offenlassen.
16. **Nicht erfüllt mit unnötig verwechseln.** → Brauchbare offene Anforderungen als `KEEP_UNMET`
    erhalten; Entfernung nur begründet vorschlagen und menschlich freigeben.
17. **Auswerter schreibt das Ticket um.** → Dispositionsvertrag und Reviser trennen; Publishing
    bleibt ein eigenes Opt-in-Gate.

## Verifikationscheckliste

- [ ] Ticket wurde über die aktuelle Originalquelle gelesen und gehasht.
- [ ] Scope enthält nur die ausdrücklich gewünschten technischen AKs.
- [ ] Alle Repo-Roots und Zielstände sind als volle SHAs fixiert.
- [ ] Original-AKs, atomare Subclaims und Klassifikation sind nachvollziehbar.
- [ ] Jedes AK besitzt je einen getrennten Claude- und Codex-Lauf über die `lib/`-Runner mit
      eigener Ergebnisdatei oder einem sichtbaren technischen Ausfall.
- [ ] Shards enthalten feste Pfade und keinen monolithischen Kontext.
- [ ] Angeforderte Klasse und beobachtetes Modell sind je Lauf protokolliert; kein stiller Ersatz.
- [ ] Gleiche Familien werden nicht doppelt als Modelldiät gezählt.
- [ ] Jede Zweitprüfung nennt einen deterministischen Eskalationstrigger.
- [ ] Fable lief nur als frischer, anonymer Konflikt-Judge oder auf ausdrücklichen Wunsch je AK.
- [ ] Das Ticket-Original liegt unverändert in `private/`; Prüfer sahen nur das redigierte Derivat.
- [ ] Positive Belegadressen wurden am fixen Commit reproduziert.
- [ ] Negative/absolute Claims besitzen ausreichende Sonden oder bleiben `UNBEKANNT`.
- [ ] Testbehauptungen stammen aus echten abgeschlossenen Testläufen.
- [ ] Fachstatus und Gate-Status sind getrennt.
- [ ] Jedes AK besitzt genau eine Disposition; `KEEP_UNMET` und `REMOVE_PROPOSED` sind getrennt.
- [ ] Vorgeschlagene AK-Änderungen stammen ausschließlich aus dem reproduzierten Dispositionsvertrag.
- [ ] Kein Mehrheitsurteil ersetzt Evidenz.
- [ ] Finales Review löst tatsächliche Tools/Modelle/Rollen auf.
- [ ] Kommentar enthält keine Secrets oder internen Arbeitswege.
- [ ] Ohne Publishing-Freigabe blieb der Lauf read-only.
- [ ] Bei Publishing wurde Ziel erneut verifiziert und Ergebnis zurückgelesen.
