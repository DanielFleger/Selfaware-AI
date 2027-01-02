# Selfaware AI: Siege Fortress (`Selfaware-AI-SiegeFortress` v1.0.0)

- **Author:** DanielFleger
- **Pack ID:** `siege_fortress`
- **Lobby Slot:** `wolf`
- **Primary Strategy:** `mil.turtle_then_strike`
- **Fairness Profile:** `fair_vs_shc_ai`

## Runtime Helper Required

> **Warning:** This UCP 3.0.8 plugin packages lobby slot metadata, starting troops, and declarative `ai.json` v2 strategy configuration (zero Lua code). To let this Selfaware-AI personality actively control its seat in Stronghold Crusader, attach the Python Selfaware runtime helper (`python ai/run.py --attach`) while playing. If the Python runtime helper is not attached, `ucp/villagestudio/seats.txt` will be absent and Stronghold Crusader will not run Selfaware-AI decisions for this seat.
