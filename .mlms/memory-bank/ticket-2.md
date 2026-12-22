# Ticket 2 · Abschlussbericht zum Mini-Loop-Piloten

**22. Dezember 2026 · [eggermann/mini-loop](https://github.com/eggermann/mini-loop) · [main bei 342f55b](https://github.com/eggermann/mini-loop/commit/342f55b3de3ed1347dc85be0f2ff6ac4289b472a)**

**Empfehlung – größerer Factory-Test unter Aufsicht.** Beide Aufgaben sind umgesetzt, geprüft und integriert. Die installierte Version bestand alle 25 Python-Tests und die Shell-Integration. Für unbeaufsichtigte Freigaben reicht die Evidenz nicht aus. Das Review fand nach 22 grünen Tests noch je einen Fehler pro PR.

Der Pilot belegt die Koordination zweier unabhängiger Aufgaben in einem lokalen Klon. Beide Issues wurden für den Versuch aus realen Befunden im eigenen Repository angelegt. Ein fremdes Projekt, ein gewachsener Ticketbestand und ein Vergleich mit rein sequenzieller Arbeit fehlen. Ein Geschwindigkeitsgewinn lässt sich daraus nicht ableiten.

## Review und Integration nach dem Pilotlauf

| PR | Fehler im ersten Kandidaten | Korrektur | Merge in main |
|---|---|---|---|
| [#4](https://github.com/eggermann/mini-loop/pull/4) | Beim Upgrade konnte ein erneuter Git-Abgleich eine alte Markierung ändern. Dadurch passte der geprüfte Stand bei einer unterbrochenen ADR-Veröffentlichung nicht mehr. | [9f9f472](https://github.com/eggermann/mini-loop/commit/9f9f472a9fafbf328b3d72315156ed4c8e840a1d) erhält die alte Markierung bei unverändertem Nachweis. | [e56e565](https://github.com/eggermann/mini-loop/commit/e56e565bc96fb0469b433587686c60a5bca0096d) |
| [#5](https://github.com/eggermann/mini-loop/pull/5) | Die Vorschau konnte Bereitschaft melden, obwohl Git Laufzeitdateien verfolgte oder nötige Ausschlüsse fehlten. Der Abschluss hätte abgebrochen. | [f2f11e7](https://github.com/eggermann/mini-loop/commit/f2f11e70b236d29c5fb2b98c803cac876bf529cb) prüft beide Bedingungen auch in der lesenden Vorschau. | [342f55b](https://github.com/eggermann/mini-loop/commit/342f55b3de3ed1347dc85be0f2ff6ac4289b472a) |

- **Bestanden** – Nach der Korrektur liefen beide Änderungen in beiden Reihenfolgen zusammen. Der Git-Dateibaum von main entsprach dem geprüften Ergebnis. Beide Issues sind geschlossen. Die lokale Installation wurde mit dem Installationspaket aus main verglichen.
- **Bestanden nach Installation** – 25/25 Python-Tests gegen die installierten Programme in 111,464 s. Shell-Integration aus main, zwei gleichnamige Subgoals in getrennten Runs, erneute Prüfung nach ADR-Änderungen und Wiederaufnahme einer vor dem Upgrade unterbrochenen Veröffentlichung bestanden.
- **Fehlgeschlagen am Endstand** – keine der ausgeführten Prüfungen. Die zwei Review-Befunde sind durch drei zusätzliche Regressionstests abgedeckt.
- **Nicht ausgeführt** – GitHub zeigte keine CI-Checks. Kein Deployment. Der Nutzer beauftragte Review, Nacharbeit und später den Merge ausdrücklich. Diese Schritte lagen außerhalb des archivierten Runs.

## Ursprünglicher Pilotlauf

- Freigabe durch den Nutzer für das öffentliche Repository eggermann/mini-loop, die beiden Issues, die Umsetzung in Codex und den Push beider Branches. Bericht und Projektgedächtnis wurden nach Abschluss zur Versionierung freigegeben. Die Laufzeitdaten bleiben lokal.
- Gemeinsamer Start auf `104b2629b94a83d55476855c811e07a9cccd505f`. Ein übergeordnetes Ziel im Modus `auto`, Run `ticket-2`, zwei Subgoals und zwei getrennte Git-Worktrees. Die ersten Implementierungen betrafen unterschiedliche Dateien. Deshalb konnte je ein Worker gleichzeitig arbeiten.
- Die installierte Version steuerte den Lauf. Der Coordinator prüfte die Änderungen aus den Branches separat und zusätzlich gemeinsam in einer temporären Kopie. Der Auftrag endete mit dem Push beider Branches. Review, Nacharbeit und Integration folgten separat auf Nutzerwunsch.

### Aufträge und Messwerte

| GitHub-Issue | Worker | Branch und Commit | Auftrag bis Checkpoint | Ergebnis |
|---|---|---|---:|---|
| [#2](https://github.com/eggermann/mini-loop/issues/2) | reconciler | fix/2-run-scoped-reconciliation · [0886899](https://github.com/eggermann/mini-loop/commit/088689908efa4dc21f41b35d956f10390266b1ca) | 116 s | Run-Auswahl und getrennte Git-Nachweise geprüft |
| [#3](https://github.com/eggermann/mini-loop/issues/3) | previewer | feat/3-adr-preflight · [2fa5e41](https://github.com/eggermann/mini-loop/commit/2fa5e4182ca4c0cd7b0539b2033f2fa9ea246975) | 127 s | Nur lesende Vorschau und erneute Prüfung beim Abschluss bestätigt |

Die Zeiten stammen aus `started` und dem ersten gespeicherten Checkpoint des jeweiligen Workers. Sie enthalten die Übermittlung und Erfassung des Ergebnisses. Die Zeiträume überlappen sich. Beide Worker erhielten jeweils die erste Auftragsnummer ihres eigenen Verlaufs. Zwei Checkpoints, keine Wiederholung, keine Unterbrechung und kein Wiederanlauf im Pilot. Die einzige Rückfrage betraf die Freigabe von Commits und Pushes. Für die fachliche Umsetzung war kein Eingriff des Nutzers erforderlich.

### Prüfungen vor dem PR-Review

- **Ausgangsstand** – Zwei unabhängige Runs mit dem Subgoal `api` ließen sich anlegen. Die Git-Prüfung meldete eine doppelte ID. Das CLI kannte `preflight` noch nicht.
- **#2 bestanden** – Shell-Suite, zwei gezielte Python-Regressionen und ein separater CLI-Test mit zwei Worktrees. Die Auswahl per `--run` isolierte die Nachweise. Verschachtelte Kontexte, wiederholte Prüfungen und alte eindeutige Aufrufe funktionierten. Ungültige und mehrdeutige Anfragen hinterließen keine Änderungen.
- **#3 bestanden** – Sieben fokussierte Python-Tests und ein separater CLI-Test. Die Vorschau erkannte fehlende, unbekannte und doppelte Zuordnungen sowie Konflikte. Bei bestehendem Lock blieben Inhalte und Änderungszeiten erhalten. Geänderte Ziele oder Entwürfe verhinderten den Abschluss trotz zuvor positiver Vorschau.
- **Zusammen bestanden** – 22 Python-Tests, Shell-Suite einschließlich Installationstests, Shell-Syntax, Diff-Prüfung und eigener CLI-Test über beide Änderungen. Die getesteten Diffs wurden vor den Commits verglichen.
- **Fehlgeschlagene Prüfungen an den ersten Kandidaten** – keine. Fehlerfälle auf dem Ausgangsstand sowie erwartete Ablehnungen waren Teil der Prüfung.
- **Nicht ausgeführt** – kein realer Prozessabbruch im Pilot, kein Deployment und kein Merge. Die Tests simulierten unter anderem unterbrochene Schreibvorgänge und die Wiederaufnahme einer Veröffentlichung. GitHub meldete für beide Commits jeweils null Checks und null Commit-Statusmeldungen.

## Was die Koordination geleistet hat

Der Coordinator prüfte beide Ergebnisse vor der Annahme separat. Die Vorschau zeigte zunächst zwei aktive Worker und zwei offene Subgoals. Vor der Konsolidierung erkannte sie beide fehlenden ADR-Zuordnungen. Der Coordinator übernahm die unabhängigen Entscheidungen getrennt. Nach der Übernahme beider ADRs wurde der temporäre Kontext in `.mlms.sup` entfernt.

Der Coordinator nahm beide Ergebnisse nach unabhängiger Prüfung an und schloss den Lauf vor dem Merge erfolgreich ab. Die beiden Entscheidungen zur [Run-Zuordnung](../decisions/run-scoped-evidence.md) und zur [Vorabprüfung](../decisions/preflight.md) dokumentieren den damaligen Stand. Die spätere Integration ist oben mit den zugehörigen Commits belegt. Worker-Protokolle und Run-Archiv bleiben lokal.

## Verbleibende Schwachstellen

| Priorität | Beobachtung oder offene Frage | Konsequenz für den nächsten Test |
|---|---|---|
| P1 | Der erste Git-Abgleich meldete leere Branches als integriert, weil ihre Spitzen dem Start-Commit entsprachen. Das ist als Aussage über Git korrekt, als Nachweis erledigter Arbeit unbrauchbar. | Tatsächliche Implementierungscommits, Diff und Akzeptanztests je Ticket prüfen. Bei fehlendem Nachweis keine Abnahme. |
| P1 | Die Prüfung der fachlichen Richtigkeit liegt beim Coordinator. Die Vorschau ist eine Momentaufnahme. Auch bei Blockern kann die Abfrage mit Exitcode 0 enden. Eine unabhängige CI fehlte. | Das Feld `ready` und die Blocker lesen. Nach Änderungen neu prüfen. Den gemeinsamen Stand unabhängig testen und den Merge manuell freigeben. |
| P1 | Im Pilot gab es keine echte Abhängigkeit und keinen inhaltlichen Konflikt. Die späteren Testergänzungen in derselben Datei ließen sich automatisch zusammenführen. | Mindestens eine Abhängigkeit und eine gemeinsame Schnittstelle prüfen. Folgearbeit erst nach überprüfter Übergabe starten. |
| P1 | Beide Worker lieferten beim ersten Versuch. Fehler- und Wiederanlauftests deckten technische Fälle ab. Ein realer Ausfall während der Arbeit blieb offen. | Einen Worker nach einem Checkpoint kontrolliert stoppen. Vor dem Neustart Stillstand bestätigen. Auf verlorene Arbeit, Doppelverarbeitung und voreiligen Abschluss prüfen. |
| P2 | Ein Coordinator, ein lokaler Klon und zwei Codex-Worker. Die Schreibsperre gilt im Klon und setzt kooperierende Prozesse voraus. Die Last durch Reviews und die Qualität bei mehr parallelen Aufgaben sind unbekannt. | Einen Klon mit getrennten Worktrees beibehalten. Wartezeiten, Nacharbeit und Eingriffe protokollieren. Keine Aussage über verteilte Klone oder andere Laufzeitumgebungen ableiten. |

## Vorgeschlagener nächster Factory-Test

**Umfang** – Vier bis sechs bestehende Tickets in einem freigegebenen Projekt, höchstens drei gleichzeitige Worker, ein Coordinator und manuelle Merge-Freigabe. Im Modus `auto` bleibt sequenzielle Bearbeitung möglich. Die Zahlen sind ein Vorschlag für den Versuch.

**Erfolg** – Jedes Ticket hat einen dokumentierten Startstand und entweder unabhängig geprüfte Akzeptanzkriterien oder einen konkreten Blocker. Abhängigkeiten wurden eingehalten, der unterbrochene Auftrag lässt sich anhand des Checkpoints fortsetzen und die gemeinsame Testsuite besteht. Anzahl der Nacharbeiten, Wartezeiten und menschliche Eingriffe getrennt erfassen.

**Sofort pausieren** – Bei Datenverlust, Überschreiben fremder Arbeit, unklarem Worker-Status oder einem als erfolgreich markierten ungeprüften Ergebnis. Entwürfe erhalten und vor der Fortsetzung den letzten verifizierten Stand klären.

**Entscheidung** – Ticket 2 ist abgeschlossen. Kein bekannter offener Blocker für diesen beaufsichtigten Versuch. Eine unbeaufsichtigte Factory bleibt unbewertet. Der nächste Versuch wurde nicht gestartet.
