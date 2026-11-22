# Schatten-Vergleich Raster 4 gegen Raster 1 - Vorhersage VOR dem Lauf (22.11.2026, Daniel 19:51 "dann sage ich ja")

Frage: Aendert Raster 1 (Zelle 1x1 Feld) die Entscheidungen des Kerns so, dass eine Gruppe im Schatten einer Huette steht, wo sie mit
Raster 4 im Feuer steht - und wie viel Feuer spart das?

Aufbau (Kern-Test schatten_vergleich_kern133, Rechner ohne Spiel): Ziel = Kornspeicher (Art 19, 4x4) bei (100,100); eine Huette (Grundriss
aus dem Spiel: Holzfaeller 3x3 / Bauernhaus der Apfelplantage / Wachturm-Kreuz) direkt neben einer Seite des Ziels; Bogenschuetzen aus
einer Richtung in 15 und 30 Feldern Abstand, 1 und 3 Schuetzen; Gruppen mit 1, 3 und 7 Speertraegern (Start 40 Felder entfernt).
Gemessen je Lage und Raster: gewaehlte Arbeitsseite (Stand), Sammelpunkt, Feuer je Takt am Stand und summiert ueber den Platzbedarf der
Gruppe (dicht_r-Umkreis), Rechenzeit.

Vorhersage (qualitativ, keine selbst gesetzte Schwelle):
1. Mit 1 Kopf steht Raster 1 in mindestens einer Lage im Schatten der Huette (Feuer am Stand 0), wo Raster 4 einen Stand mit Feuer > 0 hat.
2. Mit 7 Koepfen ist der Vorteil kleiner: ueber den Platzbedarf summiert spart Raster 1 weniger als mit 1 Kopf (der Schatten einer 3x3-Huette
   deckt keine 7x7 Felder).
3. Rechenzeit Raster 1 je Plan mindestens das 10-Fache von Raster 4 (gemessen Probe 42: ~17-fach).

Widerlegt ist die Annahme "Raster 1 lohnt", wenn in keiner Lage Raster 1 weniger Feuer am Platzbedarf hat als Raster 4.
