# Source of Kern 183 (samurai_kern_183.dll, sha256 e9598ecbc7eed759..., built 30.11.2026 18:3x)

Run lauf40 ran with Kern 182 (sha256 c414feb6dcb7fd35...), whose source was not kept (Pruefer 30.11. 18:36). 182 -> 183 changed only:
- bauen.rs UHR_VOLL 4000 -> 50 (measured in lauf40), the "auf der flaeche" note on every refusal (fn einheiten_auf), div_euclid for
  unit tiles as in welt.rs;
- lib.rs VERSION 182 -> 183.
Everything else (Plan::takt, reading, sending, reserve) is identical to 182.
