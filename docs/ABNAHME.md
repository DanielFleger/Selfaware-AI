# Abnahme und Übergabe

Der Auftrag bestimmt die Abnahme. Ein Erfolg in einer anderen Disziplin kann eine verfehlte Vorgabe nicht ausgleichen.
Die Liste gehört in das bestehende Issue oder bei privatem Inhalt in die lokale Übergabe mit Verweis vom jeweiligen Arbeitsstand.
Ein Kontextwechsel ändert diese Liste nicht.

## Vor der Arbeit

- Jede entscheidende Vorgabe als beobachtbares Soll festhalten. Dazu gehören die Abweichungen, die ausdrücklich ausgeschlossen wurden.
  Routineentscheidungen trifft die Sitzung im Auftrag. Wenn sich das Soll ändern muss, holt sie dafür eine Entscheidung ein und hält
  sie am Soll fest. Die ursprüngliche Fassung bleibt nachvollziehbar.
- Festlegen, welcher Beleg die Vorgabe tatsächlich prüft. Bei Verhalten im Spiel die Aufstellung, den geprüften Commit und die
  Beobachtung festhalten, die als Erfolg oder Fehlschlag zählt. Ein Auftrag zum Start und die Freigabe zur Unterbrechung werden
  nach den bestehenden Spielregeln behandelt. Wenn ein deutlicher Fehlverlauf sichtbar ist, die Beobachtung sofort melden und
  eine Pause zur Auswertung vorschlagen, sofern sie noch nicht freigegeben ist.

## Nach der Arbeit und bei der Übergabe

| Soll aus dem Auftrag | Prüfmethode | Ergebnis | Beleg |
| --- | --- | --- | --- |
| Je Vorgabe eine Zeile | Direkte Beobachtung plus Gegenprobe, wo sinnvoll | Bestanden, verfehlt oder offen | Geprüfter Commit und Fundstelle |

- **Bestanden** verlangt einen Beleg für genau diese Zeile. Tests belegen das Verhalten, das sie ausführen. Eine Spielsituation kann
  nur durch das geprüft werden, was in der Spielsituation tatsächlich passiert. Ein angenommener Befehl ist noch keine Wirkung.
- **Verfehlt** bedeutet, dass die Gegenprobe die Abweichung gezeigt hat. **Offen** bedeutet, dass der Nachweis fehlt.
  Bis alle verpflichtenden Zeilen bestanden sind, bleibt die Umsetzung offen. Eine Untersuchung kann mit einem belegten
  Fehlschlag abgeschlossen sein. Ihr Ergebnis schließt die Umsetzung der verfehlten Vorgabe nicht ab.
- Im Bericht kommen verfehlte und offene Vorgaben zuerst. Anschließend folgen die belegten Erfolge. Beobachtung und Erklärung
  bleiben getrennt. Eine vermutete Ursache wird als Vermutung gekennzeichnet.
- Beim Wechsel liest die nächste Sitzung den letzten Sollstand, den geprüften Commit und die Belege. Ein älterer grüner Test,
  eine Zusammenfassung im Chat und das Ergebnis eines anderen Spielstands übernehmen keinen Status.

## Gegenprobe aus der Spielpraxis (#420)

| Soll aus dem Auftrag | Beobachtung | Ergebnis |
| --- | --- | --- |
| Die KI baut in der Probepartie eine Schenke. | Die erste Schenke steht bei Takt 13.214. | Bestanden |
| Das Heer rückt gemeinsam aus. | Bis der gegnerische Lord fällt, gibt es keinen Ausmarsch des geplanten Heers. Der Sieg kommt durch einen Angriff der Meuchelmörder zustande. | Verfehlt |

Die Probe belegt, dass die Anforderung an das Heer verfehlt wurde. Die taktische Wirkung und Wirtschaftlichkeit des Sieges sind eigene Fragen.
Der Sieg und bestandene Offline-Tests ändern den Status der zweiten Zeile nicht.

## Technische Absicherung als nächster Schritt

Die erste technische Sicherung gehört an den bestehenden Abschlussbefehl des Backlogs. Er soll den Abschlussstatus aus den
verpflichtenden Zeilen ableiten. Fehlt eine Zeile aus der vorher festgelegten Sollfassung, ist sie offen oder verfehlt, oder fehlt
ihr der Beleg zum geprüften Stand, bleibt der Abschluss offen. Eine neue Fassung des Solls muss die Änderung nachvollziehbar
ausweisen. Eine ungeprüfte Zeile erzeugt so keinen Abschluss durch eine umformulierte Zusammenfassung.

Die Prüfung kontrolliert Vollständigkeit und Zuordnung. Ob der Beleg das behauptete Verhalten tatsächlich zeigt, bleibt eine
eigene Sichtung der Quelle. Die Gegenprobe oben muss mit einer offenen Schlusswertung durchlaufen, selbst wenn man einen Sieg
und erfolgreiche Tests hinzufügt. Eine vollständige Abnahme mit Belegen muss durchgehen.
