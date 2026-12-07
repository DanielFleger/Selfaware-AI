# Plan: SHC wiki - the remaining game areas (SAI, 07.12.2026)

## Request (Daniel's wording)

- 18:59 "Nice ist damit alles erledigt? Was fehlt denn noch? Jetzt mal wirklich von ALLEM ALLEM vom spiel. Ich meine schon das spiel"
- 19:03 "Auf deiner liste fehlt noch Taktiken: -Stacking -Seasoning Funfacts (z.B: den Extra baumodus siege that, was passiert wenn
  man gewissen dinge im spiel macht z.B: wenn man bei einem ki gegner den eingang versperrt reißt er seine außenwirtschaft ab etc."
- 19:07 pasted list 1-9; "Ja, mit Handel" (answer to "Soll ich die neun Bereiche der Reihe nach abarbeiten, mit Handel beginnend?")

## Order (one after another; each: search code + page first (feedback_archiv_vor_gibt_es_nicht), read code, data json, text in a
## section, build, German check, browser, checker, commit #367, sheet)

1. Handel: buy / sell prices per good, trader, Liga prices (goods.json / goods_liga.json exist - check first what they hold).
2. Feuer: how a fire starts, spreads (SomeFireSpreadFunction 00405130, AFireSpreadFunction 004054e0, spreadFireRandomlyToBuildings
   00422c60), damages, is put out (well / water pot).
3. KI-Gegner: how AI lords build, trade, recruit, attack (AI functions 004c..-004f..; Liga AI files).
4. Karte und Rohstoffe: deposits, fertile ground, oases, trees (part 3 has trees / growth).
5. Spielablauf: start goods and gold, victory / defeat, campaign.
6. Belagerung im Ganzen: HP and repair of walls, towers, gates in one place.
7. Krankheit: how plague starts and spreads.
8. Taktiken: stacking, seasoning (SamurAI wirtschaft.py has seasoning - read it, not in the wiki).
9. Funfacts: build mode "Siege That", AI tears down its outer economy when its entrance is blocked, etc.

## Rules

- Search before "fehlt": git log -S, grep tools/ and the built page (07.12.2026: stage F was already done).
- Every number with its code line; Liga values from liga_ai.json / rebalancer / code_abgleich; "nicht gemessen" where it is so.
- Game names only from cr.tex (the page check stops made-up German words).
- No game start without Daniel's yes (start-riegel).

## Log

- 19:08 plan written, starting 1 Handel.
- 19:09 1 Handel: ALREADY ON THE PAGE - building 'Marketplace' has the price table of all goods (buy / sell 5 pieces, base and Liga, worker_knowledge_sheet.py lines 461-473, goods.json from goods_read.py) and 'how a trade works' (ProcessBuyOrSell @ 00465e60). My inventory sheet of 19:02 called it missing: the sample read only the first 300 characters of the German spans and counted German words - a weak sample generalised (my error, told Daniel). Before each next area: grep the built page in both languages AND the sheet builder for the topic. Next: 2 Feuer.
- 19:10 2 Feuer, started. On the page so far (grep): fire watch walks to burning buildings (worker_knowledge_sheet.py ~583-594, UpdateFireWatch @ 00543340 lines 156-165), pitch store destroyed sets fire (strength 3, ~877); NO rule section on fire. Read: spreadFireRandomlyToBuildings @ 00422c60 - lights `count` random buildings of a player, weighted by getBuildingFlammabilityFactor (factor 0 or 4: never, 5: weight 5, else 1; lines 21-83; lightUpBuilding). Next: callers of it (events?), SomeFireSpreadFunction @ 00405130, AFireSpreadFunction @ 004054e0, lightUpBuilding, getBuildingFlammabilityFactor table per building type, fire damage per tick, how wells / water pots put it out, Liga changes (code_abgleich).
