# Astra | Stronghold Crusader strategic doctrine

**30 December 2026 · Design for implementation and controlled evaluation · Normal skirmish, equal starts**

## The first three decisions

1. **What can kill a lord before the next reinforcement?** Reserve the smallest *deliverable* answer at home. In teams, count a reinforcement only if it can arrive before failure. The rest of the army is available for offense even when the camp is empty.
2. **Which bottleneck pays for the next wave?** On low cash this can be one sale and a working granary. On high cash it is often a peasant, a clear spawn exit, a command slot, a ladder arrival or a shot. Assign those things a price by solving the same plan with one less of each.
3. **Which enemy route becomes lethal first?** Pay to open one route, often by drawing the garrison away from it. Count the attackers that will actually reach the lord together. Stop paying for the breach as soon as walking through it wins.

The common engine computes costs, legal actions, threat envelopes and forecast distributions. Each personality chooses where to fight, which economy to fund, when to commit and what risk to carry. A human should be able to predict those choices from its profile. The league measures choices executed in matches.

**Reading guide.** Sections 1–3 define the inputs, opening and economy. Sections 4–6 define deployment, combat and siege. Sections 7–8 cover team games and fair learning. Sections 9–11 specify the authoring surface, league and engineering order. Section 12 gives reproducible acceptance fixtures and source locations.

## 1. Evidence, limits and a shared decision contract

### 1.1 What was checked

All relative paths in this document start at `S:\Projects\UCP` unless a table defines a shorter root. The following pins identify the reviewed snapshots. The worktrees were being edited concurrently. Reconcile later fixes by the stated acceptance tests.

| Root used below | Directory and reviewed revision | Purpose |
|---|---|---|
| O | `OpenSHC/src/OpenSHC` at `9693bd15a` | C++ mechanics and order of operations |
| F | `OpenSHC-Tools-AI` at `f076c10` | `canonical/openshc-facts.v1.json` pins that OpenSHC commit and the target binary. Use generated enums, typed IDs and layout provenance. |
| B | `Selfaware-AI` at `7d34f90` | `docs/FAIRNESS.md`, `CLAUDE.md`, `AGENTS.md`, `ai/facts.py` and cached combat tables |
| E | `Selfaware-AI-wt-eco` at `8c67aa3` | PR #4, corpus, opening, workers, household, fear and learning |
| M | `Selfaware-AI-wt-league` at `c5fc4e3` | PR #5, view, Mind, five packs, league, ledger |
| T | `Selfaware-AI-wt-tactics` at `1e7ff36` | PR #6, tactical planners, council, executable hand |
| L | `shc-lexicon/data/research/shc_wiki` | Secondary source for base executable tables, observations and cycle estimates. Ignore its unrelated Liga overrides. |
| A | `Hillclimb-Ascension/ucp/plugins/Ascension-AI-Balance-1.2.0/resources/balance/ascension_ai.json` | Requested mod values, checked against installed `ucp/modules/rebalancer-1.1.9.zip`, especially `init.lua` |
| V | `Hillclimb-Vanilla` | Vanilla HD preset family. Same normal resource fixture as A. |

I used the sibling `UNIFIED_AI_FRAMEWORK_AND_LEAGUE_PLAN.md` as a design brief and recomputed its examples. The tournament packaging in `AI-Tournament-2025` and `Ascension-AI-Tournament` is useful for pinning lineups, maps and dependencies. Separate Age of Trashcan and Marjapussi checkouts were not apparent under the workspace root. Their ideas here come through the blueprint and the existing sensitivity and privacy tests. No opponent AIC or AIV is an input to a policy.

**Evidence levels.** “Engine” below means the cited base implementation. “Preset” and “overlay” mean local file contents or offline corpus calculations. They must be confirmed for the running layout. “Prior” means a model to calibrate. All strategic weights, confidence levels, horizons, example force sizes and engineering estimates are proposed starting values. There were no game starts, measured win rates, live probe checks or performance benchmarks for this design.

### 1.2 Strict L0

- Run `fair_human_strict` for every scored seat, including against computer opponents. Never rely on a pack's permissive defaults. A single trusted adapter constructs one immutable `SeatView` per `(instance, session, load_epoch, observer, tick)`. Add the enclosing instance/session identity where the dataclass only has seat and epoch. Reject wrong identities, tick rollback and stale actions. Reset on a new match or reload. No commands during pause.
- Allowed inputs are our own state including counters, publicly known rules and starts, visible units, health and fight animation, visible structures and terrain, and genuinely public statistics. No foreign treasury, inventories, taxes, rations, popularity, jobs inferred from internal tables, military routes, targets, groups, reload counters, RNG, AI code, scenario triggers, hidden objects or unseen units. This design deliberately does not need the narrow F13 worker-destination exception. Do not query “is there a trap here?” via path costs, placement responses, debug layers or aggregate counts.
- `M/ai/observe/seat_view.py::_unit_visible_to_seat` applies the project rule for an enemy assassin, fighting or within 20 Chebyshev tiles of an own soldier/lord. Mask unrevealed enemies before counting, caching, planning, logging and learning. Confirm all visibility exceptions, including underground tunnelers, in the adapter. A missing reveal signal means unknown. Pit/pitch types 67/68 stay out of foreign counts. Only observed triggers enter short-lived hazard memory. Our own traps can be planned normally.
- Today's `VisibleForeignSeat` contains building **counts**, keep, lord tile and HP. `VisibleForeignUnit` contains ID, type, owner, location, health and fighting flag. These alone cannot justify a stair route, exact shot phase, worker load, fire front, wall thickness or sector HP. Add allowlisted, immutable `VisibleBuilding`, `VisibleTerrainDelta`, `VisibleEffect`, `VisibleAnimation` and own production/ammo records through L0. Until present, omit the corresponding action or use a wider prior. Never fill gaps from raw `picture`, opponent-wide counts, a cache populated by another observer, `DecisionContext` defaults or a replay with developer fields.
- F3 permits transfers only to a currently verified ally. Team coordination carries human-communicable requests and intentions only. The referee may validate starts privately. A pass/fail admission decision never discloses another seat's account. No new UI-only exception under F2. R5 permits tower stacking. Honor the measured one-command-per-tick limit at the actual transport scope and apply any tighter profile cap.
- Follow `B/CLAUDE.md` before any future launch. Daniel's per-game start gate remains in force. A schedule, a dry run, a configuration flag or this document grants no unattended execution permission.

### 1.3 The rules that must reach both sides of the planner

Use `E/ai/corpus/probe.py::probe_live → decode_ram_snapshot` once at initialization, with capability and failed-hook checks. Decode market, housing, employment, storage, start settings, own resources, no-rush, unit pay, food, fear, taxation and deliveries. Cross-check player-slot ownership, `art=1`, `ausgleich=3`, teams, effective gold, goods and clock at the first trustworthy tick before spending. A failed competitive check invalidates the run. A partial noncompetitive probe permits only verified actions and reports missing fields.

`LiveRuleset` currently exposes combat mappings, but the reviewed RAM decoder chiefly writes **recruitment gold**, while `from_rebalancer_json` can populate combat overrides. The Vanilla mappings can be empty. Create `CombatRules` alongside `LiveRuleset` from pinned base tables plus validated live deltas. Include HP, victim arrow/bolt/stone tables, attacker×victim melee, movement and firing cycles, range by projectile, building HP and damage classes, crew and material vectors, ammo, siege-specific victim overrides, fire, pitch, coverage, height behavior and UI eligibility. Distinguish unknown, inherited and explicit zero. A missing mapping cannot mean a free building or harmless enemy. Preserve explicit melee exceptions above base overrides according to the installed patch semantics. Fail closed on ambiguous fields required for ranked play.

Use `layout_fingerprint` for safe decoding, `physics_fingerprint` plus a version for the equations, `balance_fingerprint` including new combat/production fields, and a separate match key for map digest, start vector, seat, mode, rules and no-rush. Never branch strategy on name, folder, hash or “modded”. A combat-only change should invalidate a duel forecast without discarding unrelated map paths.

**Two important checks.** `reduce_height_advantage=true` in A is gated to Extreme in the installed rebalancer (`init.lua` around 2049). Do not apply a blanket 50% uphill factor on standard HD. The half-ammo hook at lines 778–785 does change initial and refill amounts to 10 when installed. Grepping JSON alone cannot prove either effect.

### 1.4 Decision units and arbitration

One week is 200 game ticks, one month 800. Optimize in ticks and gold-equivalent opportunity cost. Report per real minute only as `gold/month × 60 × measured_ticks_per_second / 800`. Compute a forecast over legal states, with a cheap conservative scenario, a central scenario and an adverse reinforcement/raid scenario. For a plan `a` use

`U(a) = E[Δfree_cash + Δuseful_stock_value + Δsurviving_force_value + Δfuture_net_output + enemy_value_denied − irrecoverable_cost] − ρ CVaR₉₀(loss)`.

All deltas are against the same wait/defend baseline. Each cost appears once. Value a committed weapon through its soldier, a sold weapon through cash and a held weapon through inventory. Use residual asset value at the horizon, never lifetime value plus the same months of production. Lords are a separate survival constraint and terminal victory objective. A cheap raid cannot compensate for a high-probability loss of our keep.

```text
on eligible tick:
    v = strict_view_for_this_seat()
    reconcile(observed_effects, v)                  # receipts alone never release claims
    expire_or_preempt_invalid_plans(v)
    update_public_events_and_beliefs_once(v)
    if rules, routes, service, enemy mix or deadline changed:
        recompute_only_dirty_concepts()
    home = cheapest_pack_that_survives_until_reinforcement(v)
    candidates = legal_economies_and_operations(v, home, rules, beliefs)
    proposals = mind.rank_and_select(candidates, previous_commitment)
    ready = hand.expand_to_primitive_dependencies(proposals)
    reserve_complete_affordable_packages(ready, ledger)
    dispatch_next_still_legal_primitive_by_deadline()
```

An operation records `{seat, epoch, snapshot, objective, enemy, sector, actors+generation, route_version, start_by, arrive_window, expiry, cost_vector, prerequisites, predicted_effect, confidence, stop_if, fallback}`. Use a single arbiter for Council, Press and Mind. Sort first by imminent lord loss, then loss of the next survival prerequisite, then deadlines, then marginal value per scarce command, with stable IDs for ties. Never let a later focus command cancel an escape, a garrison order disband a strike or a sale consume a reserved weapon. Queue dependent actions only after confirmed changes. Timeouts trigger reconciliation and a fresh proposal, never a blind second payment.

## 2. Openings that survive the first contact

### 2.1 Resource and time constraints

All eight `Hillclimb-{Vanilla,Ascension}/ucp-config.gold-{0k,2k,3k,10k}.yml` Normal presets list **100 wood, 50 stone, 60 bread**, no opening weapons and equal human/computer gold of 0, 2,000, 3,000 or 10,000. Confirm usable stocks and completed storage on the seat. `noAdvantage` selects row 3, not the cash tier. Do not silently substitute Crusader/Deathmatch or an artificial peace period.

| Offline cost | Vanilla | Ascension overlay |
|---|---:|---:|
| Granary, market | 5 wood, 5 wood | 5 wood, free market |
| Hovel, wood hut | 6 wood, 3 wood | 5 wood, 5 wood |
| Apple, dairy | 5 wood, 10 wood | 3 wood + 15 gold, 7 wood + 15 gold |
| Post, barracks, armory | 10 wood, 15 stone, 5 wood | 50 gold, 10 stone, 5 wood |
| Quarry + one ox tether, iron mine | 25 wood, 20 wood | 30 wood, 40 wood |
| Inn, chapel | 20 wood + 100 gold, 250 gold | 16 wood + 8 stone + 50 gold, 10 stone + 75 gold |
| Well | 30 gold | 2 stone |

The inherited granary + market + four hovels + ten huts + seven apples costs `5+5+24+30+35=99` wood in V. In A it costs `5+0+20+50+21=96` wood **and 105 gold**, correcting the blueprint's 131-wood estimate for this installed overlay. Zero-gold failure is mainly a liquidity and staffing problem here. One sale from 50 stone sells **10** for 70 gold, leaving 40. Another sells 5 for 35, leaving 35. This funds seven apples exactly but leaves little operating flexibility. Prefer selling only enough for the best *next* staffed package.

**A defensible 0k prefix to test.** Place the granary on a protected food route, market if legal, three reachable huts, one hovel when housing needs it. In A, one stone sale pays for three dairies if pasture and staff exist, leaving 25 gold. With six huts and three hovels total the package uses 71 wood and leaves 29. In V, six huts, granary, market, three hovels and three apples use 61 wood. Add the 10-wood post only when a hire can be financed. Protect the next wood source and its path. Stagger fruit production when delayed fruiting matters. On poor grass buy a food bridge if it beats the first local delivery. These are feasible material prefixes, never unconditional build scripts.

### 2.2 Solver specification

Construct an event-driven beam over `(tick, stocks, committed, workers, vacancies, houses, pop_clock, popularity, provisional_builds, service, routes, threat_quantiles, command_ready)`. Generate wait-to-event, place, immediate legal trade, hire, switch, defend and cancel. Events include a completed delivery, next weekly sample, next monthly settlement, opening of a placement, change of camp slot, visible arrival and end of no-rush. A funded order is distinct from a productive worker.

1. Precompute up to three non-overlapping sites per function using actual door-to-store routes, tree/pasture/deposit availability and terrain. Keep both a compact and a geographically independent food/wood option. Forbid placements sealing the only worker, troop or firefighter path.
2. Define `T_hostile` as the earliest *legal* contact from visible formations or an explicitly uncertain recruit-from-visible-site scenario. Account for the exact no-rush rule, terrain, projectile range and deployment time. `slack = q10(T_hostile) − q90(T_answer_ready) − command_delay`. If negative, reserve the cheapest feasible stopgap and change the route or objective. Do not wait for a week boundary to defend.
3. Hard feasibility at every prefix requires nonnegative free stocks, legal buildings, storage and food through the next reliable delivery, a funded wood restart, available workers and the defense reserve. With no market and insufficient wood, prefer a reachable legal hut if possible. With a free market and tradable surplus, sell first and verify, then buy wood in fives. With neither, look for a legal existing delivery, ally request or permissible asset recovery. Return `blocked(reason, next_event)` if none exists.
4. Calculate resource prices by a finite difference `λ_r = [V(s) − V(s−δ_r)] / δ_r` over the best feasible continuation, using a legal lot for lumpy goods. Approximate initially by the next displaced build or recruit, use `growth.capital_shadow_price` only as a prior for capital scarcity. A month's worker value is the best displaced staffed job or avoided military delay. A stone committed to the only rescue tower can exceed its market quote.
5. Score a site by discounted incremental household, output and military value minus start cost, walking delay, exposure and congestion. Keep the highest-scoring feasible prefixes plus a reserve-safe fallback. Start with width 12, depth 6 macro actions and a 4-month forecast plus terminal service value. Extend the payback horizon for durable investments. Retain one path per distinct first action before pruning. Use a deterministic expansion budget per Wits tier and cached suffixes. Commit only the next primitive. Replan on invalidation or a material event. No lookahead job blocks the game thread.

### 2.3 Eight opening tests for one policy

These are expected responses to the inputs above. An early threat, sparse terrain or a long enforced peace should change them. The 2k→3k transition buys a *second capability* only after the first reaches its deadline.

| Start | Vanilla candidate | Ascension candidate | Refuse or pivot when |
|---|---|---|---|
| 0k | Wood prefix, protected staggered apples, sell the minimum surplus for a first defender or a productive bottleneck. Use barracks only with a funded equipment path. | Free market, settle neutral tax, stage stone sale as needed, cheap wood restart, dairy near granary or apples when wood/space binds. Reserve 50 gold for the post if emergency mercenaries are the fastest answer. | No workers, unsafe orchard or no legal sale means postpone vacant buildings. A working food bridge beats another hovel during starvation. |
| 2k | Fund first ranged guard and intercept. Compare one working inn plus bought ale against a short orchard/iron route. Buy a European starter batch only if the lot and armory are usable. | Compare dairy + second consumed food with a reachable chapel. Short hop-to-brewery route merits a high bid. Keep a mobile response before funding the fletcher and tanner together. | When contact precedes the first full delivery, turn the marginal build into a hire, high ground or protected gate. |
| 3k | Preserve home and food, then buy either a mobile denial wing or a second equipment stream. Use tax to fund replacement, avoid idle kit. | Compare high-value cheese/ale against crossbow supply and cheap spears. Project the first mixed volley with its screen and a reserve of materials. | No exposed economic choke means keep the wing central or pre-stage siege outside enemy arcs. Do not scatter one wave into two losing groups. |
| 10k | Spend against camp throughput. Start post and/or armory-barracks in parallel with food, shelter and an inner guard. Hire ready fighters before surplus workshops. Take a quick gate if defenders leave. | Watch the narrower bow arcs, higher engineer price, expensive European heavy kit and stone cost of field artillery. Pre-fund a mobile counter, screen and relief reserve. Buy a specialist package when its route exists. | A fully staffed camp, a locked exit or imminent interception makes more capital buildings low value. A long peace shifts spend back toward durable production and a synchronized force at expiry. |

At the arrival plateau both fixture clocks give about one peasant per 100 ticks while eligible. Spending 10,000 gold cannot bypass that rate. Assign the next peasant to the option with the highest *deadline-adjusted* value. In a cash-rich rush keep a hire slot available and pause the least valuable new job. In a cash-poor opening remove staffing vacancies before adding capacity.

## 3. The household, fear and production solver

### 3.1 Solve the whole week's policy together

Use integer hundredths of popularity and the observed current calendar phase. Each week evaluate a feasible tuple `(ration, enabled_food_mask, tax, staffed_inns, clergy_service, net_fear_objects)`. Precompute the small Pareto front of available service states by population band. New buildings, first barrels, blessings and fear objects have real lead times. A planned service contributes zero until it works. Simulate four weekly boundaries and a bad-delivery case. Extend to the next service breakpoint or construction payback as needed.

```text
dP = ration_delta(food_available, r, P) + variety_delta(types_actually_eaten)
   + crowding_delta(crowding) + tax_delta(t, cash_at_popularity_sample)
   + ale_delta(working_inns, P) + religion_delta(blessed_pct, church, cathedral)
   + fear_delta(f) + visible_event_delta
pop' = clamp(pop + dP, 0, 10000)
arrival_step = rules.peasant_clock_skirmish[clamp(pop' // 500, 0, 20)]
```

`P` is the number of people, `pop` their popularity. Follow `O/Game/GameStateStructures/processSingleTimeTick.cpp` order. Crowding and taxing run on the week change, along with ale rate, fear recomputation and productivity. Popularity then updates, followed by the peasant cycle. For V, population ≤3 and popularity below 5000 resets it to 7500 and skips the normal weekly components. Do not plan to collapse into this exception. Use today's actual diet, stock and plague/event effects, never hidden future triggers. Match the no-food and zero-population branches and the bribe clamp at zero gold.

- In V, ration levels 0…4 give `[−200,−100,0,100,200]`. A gives `[−250,−125,0,125,250]`. The 2/3/4-type increments are `[25,50,75]` and `[25,75,125]` respectively. Zero rations or empty granary cannot sustain a variety plan. Advance the clock with discrete withdrawals. The held-seat prior for monthly consumption is `800 × P × per_person × seat_percent/100 × ration_share / food_clock`. At normal rations, 60 people and 100% use 9.6 units/month. Confirm the seat's consumption class. Never silently budget the native AI discount for a held seat.
- V crowding penalties for `≤100, ≤120, ≤140, ≤160, ≤180, above` are `0,−50,−100,−150,−200,−250`. Use the actual observed band or a validated reconstruction. Add housing just before the first binding arrival or expensive crowding step. Do not consume fire breaks for empty houses.
- In both fixtures the top arrival band begins at 95. At 50 the steps are 10 and 5, so a fresh 4000-point cycle takes about 400 and 800 ticks respectively. At 95 both steps are 40. When growing, target the cheapest path to the top useful step. Once there, charge up to its lower boundary plus a downside buffer. When capped, spend excess popularity on taxes while preserving recovery time. Under 50 the fixture increments turn negative. For other mods derive both boundaries from the clock. Use `ceil((4000−own_clock)/step)` for positive steps under constant conditions and integrate changes otherwise. Check free housing, camp saturation and the worker queue.
- Inn coverage is `min(100, floor(working × coverage_per_inn / P))` for P>0. V adds 50 hundredths at 25/50/75/100%. A integrates slopes 3/2/2/1 over endpoints 20/40/80/100 and floors the sum to a multiple of 25. For the next coverage c, test `ceil(cP/coverage_per_inn)`. At P=60 one working inn gives +100 and two +200 in both. At steady rate 36, a full working inn needs `800/(36×160)=0.139` or `800/(36×120)=0.185` barrels/month. Include the first barrel, lot cost, walking and missed service. A single purchased lot of five at 240 gold ties up much more cash than that monthly expense suggests.
- Religion uses the observed blessed share. V adds 50/100/150/200 at 25/50/75/95%, plus 25 for a church and 50 for a cathedral. A uses slopes 2/2/3/4 to 20/56/61/92, snapped down to 25, plus 30/45. Charge building ownership bonuses once. Project new priest service from `priest_blessed_pct` as a prior only. Four blessings per outing, walking, 300 ticks in church, possible inn visits and 8000-tick blessing duration make placement important. Price a second chapel by its probability of reaching the *next* useful tax or arrival step before the army needs the capital.
- For service j, choose it only when `PV(Δtax + Δarrival_value + avoided_shortage + saved_food) > build_cost + PV(inputs + displaced_workers + exposure)` and its cash trough is funded. Optimize service bundles together. Two half-steps may pay together even when neither pays alone.

**Cash settlement.** Base `calculateTaxIncomeForPlayer` accumulates `floor((t−1)P/2)` weekly for t>3. Base bribe accumulates `floor((5−t)P/2)` for t<3 when gold is positive. Neutral adds neither. At month change add `income_acc//10 − bribe_acc//10`, clamp cash at zero and reset both. Include that week's contribution. At equal advantage no tax multiplier applies. For V at P=11, t=4 for four weeks this gives 6 gold, not a spendable 6.6. For a hooked ruleset use the verified weekly conversion and rounding of its own table. `monthly_tax_gold` gives the signed steady planning estimate `P × gold_x100[t]/100`. Verify actual post-hook tax and bribe accrual separately at odd P and across mid-month switches before using the estimate for affordability. Do not apply V's neutral index to a hook.

**The tax curve is discrete.** For a fixed non-tax sum S, let `δ = required_end_pop − current_pop` over the next sample. Enumerate `{t | S + tax_pop[t] ≥ δ, bribe affordable}` and maximize actual projected cash plus value of ensuing arrivals. In the steady case use δ=0. When a higher rate passes but leaves the next recruitment cycle one tick late, compare the cost of the missing unit. When nothing passes, maximize minimum popularity over the recovery horizon, then survival liquidity. Do not assume tax tables are monotone.

### 3.2 Fear breakpoints, including the cost of changing sides

At a weekly sample let `b = good_objects − bad_objects` and `d(P) = 1 + (P >> shift)`, or `1 + (max(P−1,0) >> shift)` for the installed minus-one coverage hook. Then `f = clamp(sign(b) floor(|b|/d), −5, 5)`. V and A both use shift 4 here. At P=64 V needs 25 net objects to hit an endpoint, A needs 20. At P=60 both need 20. Reaching +5 from b=−20 at P=60 requires **40 net changes**, e.g. 20 legal removals and 20 additions. Count *actual* objects including remainder and surplus at the cap. A neutral transition may require removals. Check for enemy placement restrictions, available sites, command contention, next population step and any verified refunds. Prefer clustering safe build slots near the rear, with access lanes and fire separation.

Define `C_f` as optimal projected noncombat value at f over H months, including the optimum tax and ration sequence, delivered net production, changed worker arrivals and continuity costs, measured from the same initial assets. Subtract the transition cost `K_f` including any return trip and displacement. Let `E_f=C_f−K_f`. For a common pool of eligible damage opportunity worth B gold at neutral and `m_f=combat_pct[f+5]/100`,

`J_f = E_f + B(m_f−1)`.

- **Pure economy.** −5 maximizes expected net gold/minute over a fixed horizon exactly when it is reachable and `E_−5 ≥ max_{j≠−5} E_j`. If a sector contributes X neutral net gold with throughput multipliers r and all other contributions are A, it beats j when `X(r_−5−r_j) ≥ A_j−A_−5 + K_−5−K_j`. Solve all ten inequalities. A zero denominator requires comparing intercepts directly.
- **Two endpoints.** +5 beats −5 when `B > (E_−5−E_+5)/(m_+5−m_−5)` for positive denominator. The gaps are 0.50 V and 0.60 A. If the measured net economic advantage of −5 over the whole operation is 120 gold, the two-way breakpoints are 240 and 200 gold of neutral eligible opportunity. Do not mix monthly and total values.
- **Actual optimum.** For every competitor j require `B(m_f−m_j) ≥ E_j−E_f`. Collect lower and upper bounds, handle equal slopes, and keep the feasible upper envelope of all eleven levels. Prefer the current level at a tie. Intermediate levels often win. A non-monotone mod is valid.
- **Decisive engagements.** Integer floors, lethal thresholds, shorter fights and siege exceptions break linearity. Replace `B(m−1)` with the package-specific change in expected survivors, time bought, and objective success, evaluated at each reachable level. For a fight occurring with probability p, a gain of `ΔW` on contact justifies switching when `pΔW > E_current−E_new` plus a forecast-error margin. Reject any plan missing the weekly sample before contact. Reconsider during a safe lull, with a cooldown at least as long as transition lead time. “Enemy in combat” is too late for a long switch.
- **Which damage counts.** V applies `floor((20+f)×damage×5/100)` to non-lord melee and ordinary arrows, bolts and sling stones. The attacking lord's own melee and the separate siege-projectile branch do not receive this multiplier. Do not multiply HP, building damage, burning damage or the entire army's market cost by fear. Confirm the corresponding hook by damage category.

**Reproducible steady example.** P=60, adequate housing, one food at normal ration, two working inns (+200), no religion or events, no required popularity gain. Each entry is `highest sustainable tax index / estimated gold per month`. These use the two rulesets' tax tables. They exclude service, construction, food and production costs.

| f | −5 | −4 | −3 | −2 | −1 | 0 | +1 | +2 | +3 | +4 | +5 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| V | 4/36 | 5/48 | 5/48 | 6/60 | 6/60 | 7/72 | 7/72 | 7/72 | 7/72 | 8/84 | 8/84 |
| A | 3/15 | 4/30 | 5/42 | 5/42 | 5/42 | 6/60 | 6/60 | 7/78 | 7/78 | 7/78 | 8/99 |

For boosted trips only, V −5 changes delivery from 1.5× to 2× and A from 1.5× to 2.3×. Ignoring transition costs and bottlenecks, matching neutral requires **108** or **84.375** gold/month of neutral *gross affected flow* respectively if the extra units are worth the same and inputs per trip are fixed. To beat *every other negative level*, compare the closest steps too. In V, moving −4 to −5 must recover 12 gold on a 0.1/1.5 increment, requiring 180. In A the same comparison is 15 on 0.16/1.5, requiring 140.625. Check the positive side separately using measured break time. These thresholds explain why selecting −5 by total estate value systematically overvalues it.

### 3.3 Production flow, trade and the decision to export

For each worker completing a scalable trip with base g, let `p=max(100,productivity[f])+50×I(active_skirmish_boost_for_good)`. Carry `r` on that worker. `extra,r' = divmod((p−100)g+r,100)`. Delivered units are `g+extra`. This is the base `ComputeGoodsProduced` rule. Positive fear reduces active cycles through breaks. The current `fear_throughput_multiplier` positive-side heuristic is a prior. Never apply the delivery boost again to a measured boosted cycle. Mill flour deposits are a special case. Apply the actual production site and input decrement for each ware.

For stage j define `cycles_j = 800 × staffed_j × uptime_j / (work_ticks + walk_out + walk_back + load + queue + rest)`. Use door-to-door path times, tool and store detours, and observed waits. For multiple workers sharing one machine, cap by its serial throughput. Solve integer building counts and product choices over the small Pareto front, then feasible continuous flows or discrete events within the chosen buildings. Respect `stock_next = stock + deliveries + buys − inputs − eating − hires − sales − tribute`, lower reserves and store capacities at every event. Quantize first deliveries and trades before dispatch.

| Production family | Flow model | When the next worker pays |
|---|---|---|
| Wood | Hut → trees → stock. Prior `800g_eff/(3700+48d)` per worker for the corpus distance convention. Re-estimate when trees vanish. | Price the saved buy and launch date of the next build. Export wood only beyond the funded reserve and non-repurchase horizon. |
| Stone | Quarry → 8 raw pieces → ox dispatch → stock. Prior cycle `1432+32d` ticks. Track raw quarry inventory and deposits separately. | Buy an ox only if earlier delivered stone beats its tether, worker and vulnerability. A road cut is worth more than a quarry hit when all pending loads use it. |
| Iron, pitch | Miner plus carrier, or rig on legal marsh. For iron use `800g_eff/max(n_pickup×1695,160+32d)` per mine before rest. | Verify n=1/2 separately from base delivery. Reserve metal for armor/ram, pitch for selected traps or fire ballista. Export at its actual net alternative. |
| Apples, cheese, meat | Orchard ripening and gather, cow occupancy and regrowth, reachable game stock. Distinct first-delivery forecast for each. | Value a new consumed type, reliable diet and avoided purchases. Tanner and cheese cannot both claim the same cow. |
| Bread | Wheat → one serial grinder with up to three walkers → baker → granary. Flour per month ≤ `800/max(360,(360+56d)/3)` at neutral in the prior. One flour deposit per mill cycle. | Add the stage with the largest *delivered bread* gain. Idle bakers with no flour do not warrant another bakery. Compare buying flour to free scarce land. |
| Ale | Hops → brewer → stock → inn or sale. Reserve enough to cover the next threshold under delayed delivery. | Compare hops sold directly, hop imports, barrel purchase and local brewing against the tax step and arrival time. |
| Bows/crossbows, spears/pikes | One fletcher or poleturner mode at a time. Wood inputs 2/3 and 1/2 in the corpus. | Evaluate the value of a full recruit kit at its deadline. Switch only if this exceeds work in progress, travel and switch latency. |
| Maces/swords, metal armor, leather | Blacksmith mode and separate armorer consume iron. Tanner consumes cattle. Reserve armory space for both halves of a kit. | Export a surplus only after planned hires. Value a missing mate at the cost of the best complete alternative. |

**A unit check that matters.** `quarry_ox_ratio` models 3.2 stone/month divided by effective carrying capacity. At d=30, 2392 ticks, a 12-unit V load gives 0.797 ox per quarry and an 8-unit A load 1.196. Treat this as a testable prior. `O/Map/Units/UpdateQuarryWorker.cpp` checks eight raw pieces before the bonus. If 3.2 describes *raw* blocks/month, dispatch demand is `3.2×2392/(8×800)=1.196` in **both** at equal raw rates. The delivery multiplier belongs on the stock side. Measure quarry-ready intervals and delivered amounts separately. For a cluster use `ceil(Σ raw_rate_i × cycle_i /(8×800))` plus only the redundancy worth buying. A fractional average is not an executable ox.

**Compare outputs.** Use marginal profit `π = Σ external_sales + avoided_purchases + incremental_household_income − external_inputs − recurring_costs − expected_raid_loss − capex/H`. Credit intermediate goods only at the boundary of the subproblem. For comparisons use `π / staffed_worker_months` and `π / occupied_tile_months` with a consistent horizon, i.e. monthly π divided by average staff or tiles. Charge exclusive path and buffer land, apportion shared stores once. For constrained choice maximize total π less the shadow cost of scarce capacity. A marginal worker on existing housing earns only the *change* in taxes. Do not add all tax receipts to every chain.

**Screening priors at d=10, f=0, skirmish.** These are the offline outputs of `E/ai/corpus/openshc_physics.py::worker_cycle_prior`, gold per worker per 800 ticks, rounded. They assume the corpus's own input prices, idealized utilization and fractional balancing. Use them to shortlist, then rerank by local prices, actual staffing and route risk. A clipped zero is insufficient for deciding which loss-making line to close.

| Flow | V | A | Flow | V | A |
|---|---:|---:|---|---:|---:|
| Wood sold | 3.44 | 3.44 | Cheese | 10.07 | 20.14 |
| Fruit | 11.61 | 8.71 | Meat | 9.73 | 7.30 |
| Bread | 8.00 | 8.00 | Pitch | 7.19 | 10.78 |
| Ale | 6.19 | 14.85 | Pikes | 6.97 | 7.71 |
| Stone | 6.25 | 5.78 | Maces | 10.17 | 8.32 |
| Iron | 8.14 | 6.37 | Swords | 9.72 | 8.62 |
| Bows | 5.04 | 7.30 | Leather | 1.36 | 2.71 |
| Spears | 5.80 | 5.54 | Metal armor | 9.41 | 11.55 |
| Crossbows, alternate fletcher mode | 9.43 | 10.29 | | | |

For example, one A fletcher cycle producing 1.5 expected crossbows at 30 sale gold per piece, using three imported wood at 3 each, returns 36 before worker, buildings and time. Saving a buy at 54 instead raises its value to 72 when the buyer genuinely needs all the output. A blacksmith making swords from one A iron sells 1.5×31−27=19.5 gold of extra output before labor if the iron would otherwise be sold. Imported iron at 54 makes that same sale **−7.5**. Never rank these by weapon price alone.

**Market law.** `O/Synchrony/Actions/ProcessBuyOrSell.cpp` buys five at `getBatchBuyPrice`. A sale uses `getSellResourceAmount` on current stock s, returning s for s<5, then 5, 10, 20, 50 at thresholds 5, 50, 100, 200. `getSalesPrice` uses `(sell_table // 5) × quantity`. Keep full-batch buy arithmetic separate from integer per-unit valuations. Price every step on remaining inventory. `growth.opening_plan.liquidate_for_gold` currently simulates repeated fives and needs the executable sale function. Never sell if actual post-trade stock falls below `committed + q90(demand before next reliable supply) + emergency`. Rebuy only on a material state change such as a raid or a new lethal deadline. A closed buy/sell cycle with equal endpoints must not generate profit on these presets.

**Choose the revenue source.** Existing food that prevents an import or secures the next tax step beats its sale price. With safe bread throughput, reserve consumption, then compare selling flour, bread and the marginal oven. Without safe fertile land, tax-supported imports can win if the additional stable taxes exceed food, ale, new services and defense. If defense depletes workers, the tax base falls too. With continuous siege demand, stone's value includes avoided reload downtime. If arming a wave is gated by recruits, sell only gear exceeding the number of kits that can actually muster before the next delivery. Recompute at every meaningful transition.

### 3.4 Denial and recovery

For asset or corridor i calculate `L_i = replacement + lost_flow_until_restored + interrupted_dependents + delayed_defense`. A guard post, decoy route, second independent wood source, well or wall segment earns `Σ ΔPr(loss_i) × L_i` less its capital, staffing and path penalty. Evaluate correlated cut sets once. Protect the only granary door, campfire, last wood route and loaded ox approach before the farthest empty building. Split adjoining production clusters so one fire cannot close both paths. Route the reserve by the shorter safe interior path between clusters.

Model a well as a server walking to a **building entrance**, not an area aura. Minimize weighted high-percentile travel + queue + throw time over reachable vital doors. For two simultaneous fires use the second available firefighter, test gate-closed routes and avoid the same choke. `UpdateFireWatch.cpp` checks building identity and calls `extinguishBuildingFire`. A water pot can offer multiple staff when affordable. Do not count extinguishing ground pitch. Intercept the igniter at the first exposed approach. Clear units from burning lanes and spread the susceptible economy before contact.

After a raid freeze nonessential exports, construction and tribute. Reconcile physically remaining food, population, housing, idle workers, route and next delivery. Replace the broken bottleneck before its upstream producer. If food is short, lower taxes first and choose the *least costly* ration giving safe popularity through recovery. Double rations can accelerate collapse after a granary loss. If safe, trade only the needed food lot, restore a working inn or fund a bribe, cancel untenable negative fear, and guard rebuilding. Resume the boom after two reliable deliveries or one protected cycle plus funded fallback. Record lost time and route failure separately from clean yield.

## 4. Tempo and force selection

### 4.1 Operations and transitions

The strategic phase influences candidate priority. It never switches off defense or economic maintenance. Re-evaluate immediately on an attacked lord, visible breach, fire, collapse of a required route or ally emergency. Other switches require a positive advantage exceeding uncertainty plus the cost of abandoning work already in progress, for two planning observations separated in game time.

| Phase | Enter or continue on visible evidence | Action and exit |
|---|---|---|
| Opening | Missing food, wood restart, room or reachable response | Use the solver in section 2. Leave when the first food bridge, labor path, generation of wood or credit, and home response are credible. |
| Stabilization | Arrival/service deficit, exposed approach or missing guard | Repair the smallest failing prerequisite. Leave once the next food and attack deadlines are covered under adverse timing. |
| Harassment and map control | Exposed carrier, isolated farm, vacated tower approach or weak flank, with safe withdrawal | Hit the dependency with the largest expected delay per loss. Maintain a mobile reserve between contested routes. Leave on a favorable synchronized contact window. |
| Power-spike push | A discrete capability completes, e.g. first protected bolt volley, second flank, fear sample, or mobile intercept of a split defense | Send only if `q90(our_arrival + objective_time) < q10(enemy_relief_or_counterkill)` and enough value remains at home. If the route closes, keep the escort and retarget. |
| Siege and breach | Visible fortification prevents direct conversion and one sector has a funded opening plus follow-through | Suppress defenders, open, verify, then flood the path. Exit on a traversable winning route or abort when reload, escort, margin or route fails. |
| Endgame attrition | No cheap direct conversion, exposed replacement routes, declining defenders or equipment starvation estimated from observed output | Trade favorably at the replacement bottleneck. Move to a lord attack when contact damage passes the test in section 6.3. Revert to stabilization if home slack becomes negative. |

Use the same timing equations in peacetime with legal combat time bounded below by the verified restriction. Prepare the last wave near expiry so newly recruited soldiers do not spend a full economic cycle idle.

### 4.2 Price a force that can arrive

For unit i at objective z and deadline D, query a production graph. Choose between on-hand kit at its best forgone use, buying *legal batches* and making equipment before D. Add recruitment pay, allocated incremental buildings, horse or crew capacity, displaced labor, commands, travel and escort. Already built facilities are sunk for the next marginal hire. Count fixed cost only once when comparing whole packages.

`T_ready = max(T_person, T_equipment, T_site_operable, T_horse_or_crew) + recruit_queue + deployment + path_to_z`.

If there is no verified human command, reachable route, storage or time, mark unavailable. `T/ai/brain/siege.py::check_euro_recruit_gate` checks kit prerequisites. Add the exact material prices, due times, pending leases and horse stock. Knights need an available horse, regardless of amortized stable cost. Arabian hires remove the equipment delay but still require a post, cash, a peasant and time to arrive.

| Unit | V pay + purchased kit per man | A pay + purchased kit per man | Primary use |
|---|---:|---:|---|
| European archer | 12+31=43 | 10+36=46 | Cheap garrison, dense worker/light targets |
| Crossbow | 20+58+25=103 | 30+54+32=116 | Protected high-value opening volleys |
| Spear | 8+20=28 | 5+18=23 | Cheap interrupt, digging and screening where legal |
| Pike | 20+36+58=114 | 40+36+80=156 | Absorb sustained exposure, pin contact |
| Mace | 20+58+25=103 | 20+60+32=112 | Fast reinforcement, exploit an actual gap |
| European sword | 40+58+58=156 | 80+70+80=230 | Sustained contact, arrow resistance, lord damage |
| Arabian archer / horse archer | 75 / 80 | 60 / 75 | Fast mustering or mobile raid |
| Assassin / Arabian sword | 60 / 80 | 70 / 140 | Wall access or immediately available melee |
| Slave / slinger / fire thrower | 5 / 12 / 100 | 12 / 12 / 125 | Worker denial, short-range light damage, ignition |

Numbers assume full use of imported lots, no infrastructure and no shortage premium. One crossbow in an empty armory in A can require `270+160+30=460` gold up front, leaving four sets. Five cost 580 plus infrastructure. For equivalent battlefield contribution let `e_i` be expected objective work per surviving arrival. A European path wins when `F_E + n c_E < F_A + ceil(n e_E/e_A)c_A` and both meet the deadline. For equal e and `c_A>c_E` the first strictly cheaper count is `max(1,floor((F_E−F_A)/(c_A−c_E))+1)`. With lot discontinuities enumerate n instead. Against a single early threat a post hire may win even if every later defender should be European.

### 4.3 Rebuild the counter matrix per sector

For each candidate attacker i, victim j and contact sector z, cache `(legal, range, arrival, P_hit, damage_given_hit, time_between_attacks, contact_fraction, survival_curve)`. Use the actual melee row or the **victim's** arrow, bolt or sling value, then the correct damage pipeline. Never interpret `ai/catalog/fight.json::shots` as raw damage. Its fractional entries and `volley.rate` are model data. Use `L/units.json` base tables and effective overrides for physical values. The base shot-cycle priors from `L/army_rules.json` are 129 ticks for European bow, 228 for crossbow, 90 for Arabian bow and 78 for horse archer. Recheck effective animation and release timing for each ruleset. A projectile already in flight is different from a weapon almost ready.

`Damage_ij(D) = Σ_{releases before D−flight} Pr(alive, eligible and unit j hit) × damage_ij`. For melee sum over valid contact ticks. For small groups simulate discrete kills and retargeting. For screening, compare `min(remaining_HP_j, Damage_ij) × target_value_j / HP_j` per incremental package cost. Include time pinned, protected shooters and interrupted siege as separate objective benefits. Aggregate by visible mix plus a bounded unseen-reinforcement distribution. Cache per balance, geometry and HP bands. Test one extra unit of each class and one swap until no affordable improvement. Solve complete packages first so the first shield, ladder or armor never has to win a standalone duel.

**Ground, neutral, isolated target, connecting hits.** V horse archer has 10,000 HP and takes 1,250 per arrow or 8,000 per bolt, hence 8 arrows or 2 bolts. A uses 15,000 / 1,500 / 7,000, hence 10 or 3. Against that A target at +5 a bolt does 9,800 and two now suffice. At −5 it does 5,600 and three suffice. Against a V European sword, 25,000 / 150 / 2,200 yields 167 arrows versus 12 bolts. A gives 40,000 / 180 / 3,000, hence 223 versus 14. These counts exclude movement, interception and elevation. A faster archer can still be preferable for finishing many low-HP workers.

| Visible problem | Default comparison | Counterplay and abort |
|---|---|---|
| Horse archers cutting carriers | Lock a protected crossbow/bow arc across the **exit**, keep a cheap blocker or mobile interceptor where they must turn. | Mounted archers win open movement and can change lanes. Avoid a foot chase. Reposition the threatened service or close the corridor if the screen cannot cover it. |
| Crossbows under shields | Attack from two useful angles, concentrate on uncovered support, use a legal flank or siege splash against dense stacks. | A direct mounted duel through protected repeat volleys wastes the mobility investment. Fall back out of range after forcing the garrison to turn. |
| Tower ballista covering a field battery | Compare another sector, a shielded mobile approach and counterbattery from a *verified* firing tile. | Ballista threatens engines and screens. Its base 85 reach ties the V trebuchet, and overlay 68 ties A. There is no guaranteed free firing lane. |
| Heavy pike/sword front | Crossbows and delaying obstacles buy release cycles. Pin before surrounding. | If the enemy can sprint around the screen, defend the hinge or destination. Do not spend the squad attacking the tank by default. |
| Light swarm, exposed workers or fragile engines | Fast bow, slinger when range permits, mobile cut-off or controlled ignition. | Do not dive into a known fire lane, tower or fresh melee interception for a low-value worker. |
| Visible mass siege | Kill engineers/engines where it stops the next shot, disperse the roof stack, contest the next deployment pocket. | Include the opportunity to force the battery to move without destroying it. Keep a second route to the lord. |

**Pike/sword ratio from exposure.** Let `v_i` be conservative useful contact time before death under the lane's incoming mix, after travel. Let `d_i` be useful damage to the actual objective during that time. Enumerate `(p,s)` minimizing `p c_p+s c_s` subject to `p v_p+s v_s ≥ screen_slots × time_needed`, `p d_p+s d_s ≥ remaining_objective_work`, frontage, deadlines and simultaneous occupancy. Re-simulate the best three to reject solutions that die together too early. If unshielded and all arrows, V pike survives to its 50th hit while sword takes 167. Under bolts pike takes 17 and sword 12. In A pike takes 25 bolts versus sword 14. A fixed “two pikes per sword” loses this reversal. A pure screen is useless without enough finishing damage. Cut one protected volley from the calculation if the formation cannot stay aligned.

## 5. The Hand in contact

### 5.1 Fire control with a release ledger

Maintain `(target_generation, arrival_tick, damage_distribution, shooter, confirmed_release, expires)`. Create a tentative reservation when an aim order is accepted, promote on an observed own release, expire if interrupted, and remove on impact, death, loss of eligibility or a reliable contradicting observation. Reconcile HP once per impact window. A pending shot cannot count as both a past hit and a future reservation.

1. For each ready shooter, enumerate a bounded set of legal targets including imminent lord attackers, engineers protecting a critical engine, exposed high-DPS units and runners about to escape. Sort shooters by fewest legal alternatives, then release time.
2. At the proposed impact time, compute remaining target HP after earlier impacts. Rank by marginal increase in kill probability × enemy damage prevented before its next release, plus expected useful nonlethal damage, interrupted objective value and route benefit, minus retarget delay, collateral and overkill. Divide by the next occupied firing opportunity. Count only gains over the reservations already made.
3. For identical shots and independent hits use the binomial tail `Pr[Binomial(n,p) ≥ ceil(HP/d)]`, not `ceil(HP/(pd))`. Stop assigning when the target's required reliability is reached or another shot has greater marginal value. Correlated volleys need a shared cover/motion scenario. Example, two hits needed with p=0.8, three releases give 0.896, four give 0.9728. At a 0.90 finish threshold allocate four if the deadline and opportunity cost justify them.
4. Retain the current aim while its expected loss from switching exceeds the improvement. Avoid changing a nearly released shot unless survival requires it. A flat `facts.ARROW×1.5` proxy cannot price crossbow bolts or a fire thrower. Fire is an area and ignition forecast.

### 5.2 Height, cover and garrison

`O/Map/Units/UnitsState/acquireShootTarget.cpp` tests squared planar distance against the projectile range for normal human targeting, then line of sight. Use the human gate, even if a computer path can behave differently. Bow, bolt and mounted bow nominal ranges are 54 V and 40 A, slinger 22/18, fire thrower 11/11. Height affects exposure, obstruction, scatter and damage. Never add arbitrary tiles of range for a tower.

For a normal direct target, let `h=target.terrain_or_climb + target.building_height − shooter.terrain_or_climb`. `prepareProjectileTarget.cpp` has a separate lead branch and can perturb target Z. For h<0 the scatter numerator for normal, catapult/tower ballista, trebuchet, mangonel and fire ballista is respectively `0,20,50,60,10`. Otherwise increase h by `h//2` if h>75, add `0,40,60,70` respectively and cap at 280. Fire ballista instead uses zero on this branch. Divide by 300. Scatter changes aim, not necessarily a miss. Estimate `p_hit=(1−s)p_clean+s p_perturbed` conditional on movement, line of sight, screen density and projectile type. Never read a random seed or predetermined landing point.

`processEntityDamageToUnit.cpp` checks projectile height against the victim's collision volume. When `startingHeight < targetZ−30` the base non-instant-kill branch divides integer damage by 20 against an oil-carrying engineer, 2 for an ET_BALLISTA bolt, otherwise 3. Verified siege-engine victims already halve ordinary projectile damage after fear. Siege instant deaths are processed earlier. Use actual projectile origins and target Z for damage, distinct from the scatter inputs. At h=90, normal scatter is 135/300, with uphill damage reduced only if the separate height test passes. The refutation test is h=75 versus 76 and a 30 versus 31 damage-height gap.

Build a short protected stair perpendicular to a legal inward wall face. `T/ai/brain/fortress.py` models `ceil((height−16)/16)` steps above the minimum, five for 90 and three for 60. Confirm traversable ground, wall connection, legal attached tower, roof entry and retreat route before buying a garrison. Guard the stair and gate inside. Cover two approaches from different platforms where a single stone volley could kill the whole roof. Place crossbows over long armored approaches and fast bows over worker/ladder approaches. Use stand-ground and verify occupancy. Prefer the site maximizing protected usable release opportunities per stone and worker-route disruption. Test a low outer wall in front of the high one as an assassin deterrent with no alternate climb via an adjoining gate/tower. Reject it if visible access still connects.

### 5.3 Movement and fire discipline

- **Shield advance.** Separate screen and shooter commands. Base portable shields have a 90-height collision volume, and siege-engine projectile reduction. Ground tests in L suggest same-tile interception can be substantial. Calibrate per angle, separation and shooter elevation. Against a straight approach compare one tile ahead and co-located. Move the screen to the next safe footprint, confirm alignment, move half the crossbows, cover with the other half, then swap. Retreat to the last aligned footprint on screen loss. Disperse against fire and rocks. Never assume a fixed immunity aura or charge only the shield frame price.
- **Mounted kiting.** Estimate enemy reach during `turn + release + latency + next_decision`. Keep `distance > melee_reach + closing_speed × vulnerable_ticks + uncertainty` while still within our legal shot range. If no safe band exists, switch lane, screen or abandon the duel. Evaluate tangential left/right, retreat, hold and advance with actual path, edge clearance, friendly arcs and predicted exposure. Weave across the likely lead *after* a visible enemy release when it changes the likely intersection. Avoid disrupting our own release. Mixed formations can inherit a slower pace. Keep fast and slow groups separate and rally by arrival time.
- **Kill zones.** Edge cost is movement ticks plus `Σ exposure_ticks × expected_incoming_damage_per_tick × replacement_value/HP` converted into a common unit, plus observed fire, traffic and retreat risk. Retain at least one escape route outside the threatened cone. Unknown trap risk is a broad context prior. Only visible triggers and observed losses may localize it. Revalidate every waypoint on gate, terrain, enemy movement or command denial. Use short cancellable rally chains and keep safe straight movement when dodging costs more than the expected damage saved.
- **Own fire.** Ignite only when a verified human action and willing source exist, the predicted overlap of enemy path and burn interval is worthwhile, and our exit, relief and worker routes remain open. Crossfire should hold attackers in the lane. Counter an observed ignition by detouring, separating and hitting its source. Wait for observed clearance. Never infer exact hidden pitch occupancy from an internal tile flag.

## 6. Open a castle and finish

### 6.1 Select a sector and method

Build a graph of accessible ground components, moat banks, gates and bridges, wall/tower tops, stairs, inner yards and lord contact tiles. Edges carry mode-specific eligibility and passage capacity. Search from a safe staging point to contact, with an explicit path home. Estimate `T_open = mobilize + travel + setup + suppression + work + confirmation` using a critical path for tasks that overlap. Optimize `Pr(open before relief) × Pr(enough survivors at lord | open) × objective value − expected losses − delay cost` over the whole package. Compare with merely cutting the economy. Invalidate the graph on visible wall, stair, gate, moat or route changes.

| Method | Necessary evidence and force | Confirmation and stop |
|---|---|---|
| Walk-in / distraction | Open reachable gate or uncovered path. Pin the mobile guard with a cheap, credible threat elsewhere. | Recompute reachability just before commitment. A closed gate requires a new route. |
| Assassin | Reachable hook face and a usable landing leading to the lord or gate. Stagger a diversion and a second arrival so defenders cannot cover both. | `UpdateAssassin.cpp` has throwing and climbing states. Budget exposure before and after the climb. Confirm capture/passability. No automatic ownership or invisibility assumption. |
| Ladder | Legal base and exit, competent climbers and a suppressing volley. Use two different faces if either can be interrupted. | Check ladder survival and an actual first crossing. Recall the queue if the top is occupied or the ladder disappears. No riders on the roof. |
| Tunnel | Short protected entrance with a plausible *nearest* eligible wall or small tower 74–76. No guessed tunnel under a moat. | Base `findTunnelTarget.cpp` tries 20,20,40,40,80,80 search steps. L's `tunnel_rules.json` documents a separate placement search and target exclusions. The engine chooses the target. Avoid competing nearer walls or invalid terrain. Verify the opened component. |
| Fire thrower / slave | An exposed flammable cluster, unprotected entrance or route to the camp. Escort to ignition then separate. | Fire denies staff and access. It cannot certify a traversable stone wall. Stop when fire blocks our follow-through. |
| Moat filling / digging | Suppress the bank first. Choose the shortest supported line that unlocks an actual inner route. Keep follow-up troops out of the exposed queue. | Dig progress reaches 4, filling decrements to 0 in `advanceMoatDigProgress.cpp` and `removeMoat.cpp`. Forecast four successful increments for a fresh full tile, not four ticks. Check each resulting walk edge. |

For a moat require `q90(T_clear + T_cross) < q10(T_screen_failure_or_reinforcement)`. Count eligible diggers and actual workfronts, never multiply work rate by everyone in the queue. Open a second lane only if added throughput or fallback value exceeds the extra exposure. On defense dig the shortest cut separating an approach, keep a controlled relief entrance and guard the banks. Verify gate and drawbridge state, friendly units on both sides and escape before closing. A sealed economy can lose while its walls remain intact.

### 6.2 Siege as a delivery problem

| Asset | Base / overlay range | Strategic test |
|---|---:|---|
| Catapult | 75 / 57 | Mobile pressure and redeployment. Two engineers. Compare multiple close lanes and the price of standing in ballista reach. |
| Trebuchet | 85 / 68 | Three engineers. Prefer when a stationary safe arc lasts through setup and firing, and the large target gives repeated collateral hits. |
| Tower ballista | 85 / 68 | One verified free, human-legal mount and crew. Prioritize a nearly firing engine or exposed blocker that changes the defense. No generic wall demolition credit. |
| Mangonel | 70 / 54 | Prefer against dense approach lanes, persistent clusters and siege concentrations with a clean friendly separation. Compare expected victims per volley with a ballista's high-value single target. |
| Fire ballista | 54 / 39 | Two engineers. Reach flammable support without walking into the defender's critical arc. Test its specific damage and ignition rules. |
| Ram, siege tower, portable shield | Contact or screen | Four, four, one field engineers respectively. Only fund the ram when the approach to a gate survives. Tower access needs a traversable base, legal docking face and a landing force. |

Crew sources include `O/Map/Buildings/BuildingsState/getRequiredEngineerCountForSiegeBuilding.cpp` for field construction. Check mounted engines through their own human placement, crew and occupancy path. Never infer legality from the command accepting an ID. Only one mounted engine per eligible tower. Reserve the full build vector and a reusable or consumed crew according to the observed lifecycle. At overlay prices a new shield costs 3 wood plus a 100-gold engineer, a catapult 10 stone + 150 gold + two such engineers, a trebuchet 15 stone + 250 gold + three. That is 350 versus 550 direct gold before guild, materials and escorts. A ram consumes 20 wood and one iron, a fire ballista five pitch and 120 gold before crew. The default 5-gold shield and 150-gold trebuchet shortcuts distort the choice.

For target building b and candidate aim tile x, score `E[damage_b] = Σ_y Pr(impact y|x,z) × (direct × I[y on b] + collateral × count(b tiles in 3×3 around y))`, then apply the actual building, friendly, wall, repair and destruction rules. Primary/collateral V priors are catapult 20/10 and trebuchet 60/30. A requests 40/15 and 120 with −90 collateral penalty, i.e. 30 where that hook applies. A full nine-cell hit implies ideal damage 110/330 V or 175/390 A. An exposed edge gives less. With 2,000 observed HP a hypothetical A full-center trebuchet needs at least six perfect hits, an A catapult twelve. The former may fit one ten-shot supply, the latter already needs another engine or refill. This is a lower bound. Monte Carlo over *empirical* miss, repair and interruption distributions decides the operational count. A one-tile wall requires its own damage model. Stop firing through friendly assault paths.

Reserve ammunition by engine identity. V `TryAcquireAmmunitionOrPlanToBuyStone.cpp` takes 10 stone for +20, even if some ammunition remains. A's installed half-ammo hook requests 10 initial and +10 per single refill, verify the cost. The selected-group mode uses a different path. Default to single-engine commands while group pricing is unverified. Let `n_need` be a high quantile of required releases, `a` observed ammo, `b` refill gain. Reserve `ceil(max(0,n_need−a)/b) × refill_cost`, split into appropriate leases. Trigger at `a ≤ ceil(q90(resupply_delay)/shot_cycle)+safety_shots`. Missing ammo is unknown, never zero. Track confirmed shots versus observations, release failed reservations and prevent repeated refills from a stale frame. Sell no earmarked stone. Abort if timely resupply is less valuable than repositioning.

### 6.3 Lord preservation and a falsifiable lethal test

For each scenario draw a *joint* path, interference and reinforcement realization consistent with visible data. Calculate `T_stop = min(enemy_reinforcement, exit_closure, our_home_failure − required_return_time, end_of_screen)`. For each arriving attacker compute its **surviving, unblocked contact ticks** before that deadline. Account for melee reach, actual attack cadence, incapacitation, target motion and overkill. Sum per-hit post-rule damage plus credible arriving projectile damage. Commit only when `Pr(D_before_stop ≥ upper_visible_lord_HP + plausible_recovery AND home_survives) ≥ q_finish`, with a conservative initial q of 0.90 for an exposed assault, and when expected match value beats the alternative. If only a health band is shown, use its upper end. A wounded-lord score proposes a check, never waives it.

Example, 24,000 HP, 60 real contact ticks per survivor, equal-height melee only. Base assassin-vs-lord damage is 80 per contact tick in the V table. The A override is **100**, despite its general base melee value of 250. At f=0, `ceil(24000/(60×80))=5` V and 4 A. At +5 the conditional lower bounds become 4 and 3. Five V assassins at neutral have zero slack. If the credible window falls to 45 ticks the requirement becomes seven. Solve for *arrivals* from the distribution of survivors, never divide by an optimistic average travel survival rate. Verify the physically possible number in contact.

Our lord may sortie only if a retreat path survives, his current fraction passes policy and `HP−q95(incoming_damage_through_retreat) ≥ max_HP × required_fraction`. Keep `fortress.lord_safety_threshold`, which starts near 0.50 and tightens for wounds, more enemies and ranged exposure, capped at 0.85. Keep the 0.35 hard critical guard plus the authored minimum. Use measured HP, never assume all opponents or lords have the same maximum. When already trapped, choose the action maximizing survival probability even if every safe-sortie condition fails. Recall the screen, secure stairs and interpose bodies on first credible contact. A noncombatant claim on the last defender is preemptible.

## 7. Team and free-for-all play

### 7.1 Two versus two

**Assign roles from geography and the first visible deadline.** Evaluate both assignments and an independent defense fallback. For each pair compute `U = surplus_output_by_wave + expected_enemy_delay + coordinated_impact − relief_gap_loss − duplicated_capex − home_exposure`. The Anchor takes the safer productive routes and covers a joint reinforcement lane. The Aggressor takes the faster legal approach, contests enemy carriers and delays the opponent who can relieve the main target. Swap jobs on a destroyed economy, blocked route or a sustained change in marginal value. A personality bias breaks close ties. Both teams still require a credible inner guard.

**Traffic on the team board.** Scope by `(instance, session, epoch, verified_team)` with per-seat authentication, tick, expiry and nonce. Allow “need 5 bows by t, can accept 5”, “I can meet at tile by t”, “I am covering this lane”, “help at my keep”. No automatic publication of exact stocks, foreign targets or internal clocks. Use only a sanctioned human-equivalent communication channel. If such a channel is unavailable, fall back to explicit in-game ally requests, public movement and agreed conventions. No cross-team board or information transfer via shared caches, profiles or learning.

**Tribute.** Each recipient uses its own L0 to determine an accepted amount and reserves capacity against concurrent receipts. The sender checks verified membership again on dispatch, rejects unknown teams, self and dead recipients, verifies the human menu ware and quantity, and rounds down to the largest legal request satisfying

`q ≤ min(request_left, communicated_acceptance_left, sender_stock−local_reserve−pending, policy_surplus_share_limit)`.

For goods use the correct store and its uncommitted slots in the receiver's own calculation. For gold use the sender's readily available cash. Avoid inferring storage from hidden ally counts. If acceptance is unknown send no speculative goods. `GCT 113` send and request variants differ in resource indexing. Use the actual menu mapping, e.g. human amount buttons include 5/10/25/100/500. Check `ResourceType` versus `ResourceTypeMin1`. Validate at both Mind and Hand. Reconcile release once on sender effect and recipient acknowledgment or expiry.

Send only when `recipient_deadline_gain + avoided_buy − donor_opportunity_cost − delivery_risk > 0`. Wood to restart the last hut, stone to complete the only gate or reload, and the missing half of a weapon kit beat undirected support. Five A crossbows can avoid 270 of buying versus 150 of foregone sale, a joint saving of 120 before opportunity costs. That saving disappears if the donor must rebuy them or the recipient lacks leather. Gold has no spread. Use it when the ally's binding constraint is payroll or a specific purchase. Retain the donor's next home defense, food and committed kit.

**Combine or split.** Compute `T_meet = max(q90(ETA_A),q90(ETA_B))` and stagger departure from protected positions. Ask for a rendezvous interval and abort on stale acknowledgment. Combined focus wins when the defenders of target 1 can be disabled or killed before target 2's earliest effective relief *and* both home routes remain safe. Split if one attacker can make a credible pin that delays that relief past the main kill, or both can independently destroy time-critical production. Allocate the cheapest pin achieving the delay. Never split merely because there are two opponents.

**Relief or trade.** Estimate `T_fail` from visible lord health, inner guards, incoming releases, breach and travel. Send the smallest force for which `q90(T_intercept+deploy)<q10(T_fail)` and the simulated interception materially changes survival. Choose the choke on the enemy path, often earlier than the ally keep. If too late, compare remote pin, a timely ally hire funded by tribute and counterattack. For each action estimate `Σ_s Pr(s|a) × Pr(team_win|surviving_lords, forces, home_damage, next_arrivals)_s`. Before calibration, favor saving a reachable ally unless the counterkill is very likely and its survivors can defend the remaining lord. Example, 380 ticks to failure and a 450-tick relief march rules out that march. A 170-tick local recruitment or 230-tick blocking intercept can still work. Killing one opposing lord in 300 ticks need not stop troops already on the ally's stairs. Simulate their actual fate conservatively.

### 7.2 Four-corner FFA

Determine neighbors by shortest viable **attack and return** routes, not lobby order or Euclidean distance. Track the opposite seat's access to both neighbors. `Drawn and Quartered.map` is the canonical symmetric test. Recompute the route graph on every terrain family. For each enemy i estimate the distribution of

- `leader_i`, probability of strongest deployable power after one replacement horizon, from field value, surviving production, position and plausible replacement capacity.
- `cheap_i`, expected cost and time for a third party to remove i. Include the price of leaving the victor's own home exposed.
- `open_i`, probability of a clean kill before relief. A missing visible lord HP or uncertain inner route lowers confidence.
- `counter_i`, chance another seat reaches our keep before our mobile reserve or the proposed sortie can return.

Choose among hold, suppress, raid, finish and redeploy. A first implementation maximizes `ΔP(our eventual win)` estimated by short continuations. A transparent fallback, with all features normalized to [0,1], is `0.35 open_i + 0.25 leader_i × suppression_feasible + 0.20 replacement_denied + 0.20 position_gain − 0.45 counter_i − 0.25 army_loss − 0.20 benefit_to_other_leader`. Compare with hold=0. Hard home survival overrides every score. Use an advantage margin over the current target plus reroute cost before switching. Remove dead seats immediately.

**Deterrence.** Keep visible, credible covering arcs at both entrances and a central reserve that can meet either neighbor. Compare the opponent's estimated cost of attacking us to its cheapest alternative. Fund another guard when we are the cheapest reachable target. If already the projected leader, shorten exposed supply routes, avoid losing the reserve to a distant display of force and synchronize a short decisive push. Do not waste resources to manipulate a visual score. When a neighbor is running away but a frontal attack would reward the opposite player, cut that neighbor's replacement route or deny a deployment pocket instead.

**Sandwich lock.** Two independent hostile approaches with overlapping arrival intervals inside the return horizon suspend discretionary deep attacks. Keep separate first-contact screens, hold the reserve at the minimax intercept point, turn the faster fight into a local numerical advantage and use terrain to delay the other. Release only after a route closes, one wave withdraws or the remaining reserve covers both scenarios. Distinguish two enemies on one opposing 2v2 team from an FFA.

**Third-party finish.** Require consecutive public evidence of fighting, meaningful HP/force loss, and a still-open route. Time arrival after likely mutual damage but before a neighbor can refill the breach. Use only a detachable finishing force, account for the surviving neighbor's attack on it and the value of retaining a buffer state. If taking the kill hands the strongest seat an undefended border, pin or damage the winner and withdraw. At three seats, explicitly test who benefits from every elimination. At two, clear FFA threat/pin weights, invalidate obsolete routes and roles, rerun the duel economy, and convert spare deterrence into the best supported breach.

## 8. Learning from what a player can see

### 8.1 A small set of useful observations

The following order is a **prior** for value of information. Rank each cue by held-out reduction in log loss for a defined future event, then by expected reduction in decision regret per processing cost. Exclude the outcome window from its own predictors. Use only L0-derived labels, such as a visible attack crossing our defensive ring in the next 800 ticks.

| Cue | Evidence and possible confound | Action |
|---|---|---|
| Time-to-contact distribution | Successive visible positions and fighting flags, approach speed toward defended doors, legal routes. A nearby patrol can turn. | Reserve a real intercept and pre-stage a blocker. Do not infer a stored target. |
| New fighters relative to plausible muster | Distinct visible appearances by role and movement, observed losses and public starts, gated by travel. Reappearance after invisibility is not recruitment. | Reprice the next two counter packages and identify a spending window with broad uncertainty. |
| Working production versus vacant shells | Today use visible building-count changes. With the new L0 use completed worker round trips, traffic, deposits visible as such, public aggregate sale stats if exposed. | Raise or lower the probability of a boom, then raid the dependency with the highest recoverable value. |
| Fortification access | Visible gate state, stairs, landing capacity, roof occupancy, damaged structure, travel to reinforce. Counts alone give a weak fortification prior. | Fund the cheapest feasible exploitation edge. If exact geometry is missing, forgo a claimed lethal shortcut. |
| Opponents already engaged | Visible mutual proximity, fighting flags, HP changes, loss events and displaced garrisons. | In FFA update the finish and counterattack clocks together. |
| Triggered hazards and route losses | Public ignition or triggered hazard, own loss and visible cause. No silent inference of exact untriggered cells. | Raise local short-term route cost and decay when the route changes or cools. |

### 8.2 Invariance to polling and balance

`M/ai/mind/beliefs.py::OpponentBelief.update` already uses elapsed-tick role EMA and log-evidence decay. Retain that property. Its fixed early cutoff, counts, gold-rate coefficients and likelihood multipliers are starting heuristics. Separate **persistent state** from **one-time evidence**.

1. Canonicalize by observer, epoch, enemy and tick, with event IDs and an observed-generation key. Drop duplicate and out-of-order frames. Treat a gap in visibility as censored evidence. Never convert a gap into a death, a new spawn or repeated confirmations.
2. Normalize force by own affordable defense at equal public starts, timing by first legal contact and muster cycles, buildings by feasible staffed capacity, and distance by traversable ETA. Learn postures such as rush, raid, boom, fortress and battery with a prior conditional on public setup and visible geometry. Native implementation details or enemy files never specify the prior.
3. For a state statistic x assumed constant on an interval, update `m' = exp(−kΔt)m + (1−exp(−kΔt))x`. Apply the *previous* observed value to elapsed time, then install the new one. For a dynamic state distribution use `p⁻ = p exp(QΔt)` with a small transition generator Q or a fixed-tick transition matrix raised to elapsed bins. One-time evidence e updates `p_z ∝ p⁻_z Pr(e|z,context)^w` once. Fit likelihoods with count smoothing on training data. Group correlated cues into one observation or reduce w. For counts over observed exposure τ use `log L_z = n log λ_z − λ_z τ` up to constants. No exposure means no negative evidence.
4. Predict visible next-window outcomes, monitor Brier score, calibration and interval coverage by balance, tier and role. A useful cue has `IG = mean(log p_with(y) − log p_without(y))` on unseen blocks, with positive effect on expected action value. Prefer simple, calibrated models. Fix the competitive sensor cadence. Replaying a constant signal at 4 versus 80 ticks must agree, as must the same timestamped event stream. No algorithm can reconstruct an event skipped by coarse polling. Increase uncertainty on gaps.
5. For hidden economics keep a broad distribution of **replacement ability and readiness**. Propagate feasible own-rule production cycles, alternative purchases, time to arrive and observable hires. Constrain impossible hypotheses softly when coverage is partial. Never present an exact enemy gold, inventory, tax or build script. When uncertainty would flip a decision, buy information through a low-cost reversible movement or hold the reserve.

### 8.3 Corpus partitions and learning rules

| Store | Key and update | Prohibited transfer |
|---|---|---|
| Physical mechanics | Engine revision, validated mechanic flags, unit/work stage, distance, terrain, target and stance. Learn trip ticks, deviations from expected travel, shot timing and hit rates. | No raw mod price, map identity or opponent script in a universal rule. |
| Economics and combat | Physics + balance hash, worker chain/mode, path bucket, conditions and effective rules. Apply current prices after estimating physical throughput. | No pooling absolute gold/worker, armor, food, fear or damage across mismatched mechanics. |
| Geometry | Map byte digest, spawn transform, route/sector and public geometry revision. Store terrain connectivity, door travel, resource-site and approach quality. | No assumed symmetry without checking the transform. Rebuild constructed geometry from today's observation. Never persist an opponent's hidden hazards or planned castle. |
| Experience | Public context features, game mode, tier, visible castle class and decision version. Record anonymized opening failures, approach duration, visible loss causes and whether a passable breach resulted. | Never key a policy to an opponent configuration, private replay field, future layout, hidden placement, held-out result or a worker's neighboring game. |

`E/ai/record/yield_memory.py::YieldMemory` keys by physics, balance, chain and distance bucket. Retain its empirical Bayes estimate `(k₀μ₀ + Σ w_i y_i)/(k₀+Σ w_i)` with k₀=4 as an initial prior strength. Normalize for fear only if the corresponding scale is identifiable. Add effective supervised worker-months, within-bucket variance, direction of travel, boost mode and stage bottleneck, or separate the physical residual from its gold valuation. Reject raided, unstaffed, storage-blocked, input-starved and ambiguous intervals for intrinsic yield. Preserve those failures in an independent availability model. Merge by sufficient statistics at training boundaries. Never double-normalize observed goods. Learn signed margins from output and inputs separately, since a negative margin is not a corrupt delivery.

For a proposed breach at a familiar *visible* castle class, shrink success toward a general Beta prior and store unsuccessful and censored attempts. Retry only after a changed defense, different route or significantly improved package. For openings share normalized features such as deadline slack, food bridge length, time to first productive delivery and share of surplus invested. An unfamiliar balance starts from physical priors and its own rules. Freeze all cross-match updates, saves, opponent-specific histories and archive mutations during evaluation. In-match inference remains active and resets every epoch. Keep an immutable prior version plus isolated overlays per worker and seat. Never train from the referee stream.

## 9. Five authored personalities and ten strategic axes

### 9.1 What the existing packs actually express

Reviewed `M/ai/personalities/<id>/ai.json`, `ai/mind/{profile,decision,store,beliefs,wits}.py`, `F/schemas/ai-pack.v2.schema.json` and `M/tests/test_trait_sensitivity.py`. The numbers below are current pack values. The named operational signatures are recommendations.

| Identity | Existing emphasis | Signature decision and failure to prevent |
|---|---|---|
| SamurAI, `assassin_raider` | Nemesis. Raid ace 1.90, stealth 2.00, fire 1.95, split .98, risk .25, idle floor 6. | Show a cheap outer raid, use a second access face, finish only if contact math clears. If an inner guard and moat invalidate infiltration, divert into carrier denial and a short supported breach. No repeated loss on a sealed wall. |
| Eco Boomer, `eco_boomer` | Tactician. Growth 1.85, 38,400 ticks, payback 36 months, weapons .98, ranged 2, pop 95, fear −5/−2, idle floor 28. | Build the cheapest second source of replacements. Convert a reliable kit surplus into an escorted bolt wave. Permit a safe combat fear pivot. Stop scaling when the first useful wave misses its deadline. |
| Siege Fortress, `siege_fortress` | Tactician. Turtle 1.90, siege 2, heavy 1.75, moat 2.5, tower 2, chest 2, idle floor 36, dwell 3,400. | Defend a firing lane, then move a battery behind the counterattack. End enclosure spending when a new segment buys fewer protected shots than attacking the enemy battery. |
| Sovereign, `sovereign` | Tactician. Raid 1.40, mobile 2, counter .98, split .95, wood reserve 2.90 months. | Own the interior line. Threaten two exits, collapse on the slower responder and switch fronts after a real counter appears. Cap wood hoarding when workforce or armor binds. |
| Quartermaster, `quartermaster` | Standard. Heavy 2, ally relief 2, tribute .60, joint 2, food 120, idle floor 22. | Fund the decisive missing kit and intercept before the allied gate falls. In solo play spend the same reserve on self-relief and counterattack. Avoid stockpiling 120 food regardless of population or selling the last home defense. |

**Audit by reachability.** The current test checks behavioral signatures under low/high perturbations. That is useful evidence of scorer sensitivity. It cannot certify live commands or the usefulness of every interior mutation. Distinguish genuine redundancy, conditional inactivity and missing integration.

- **Likely unreachable gates.** `_score_military` tests `idle_peasants ≥ spare_peasant_raid_floor` before a strike or mass recruit. `SeatView` derives this from type-1 counts, not guaranteed ready camp slots. `L/popularity_rules.json` records a 24-person camp limit and `O/Map/Buildings/BuildingsState/determinePeasantSitPosition.cpp` handles the 24 boundary. Values 28 and 36 exceed ordinary ready capacity. Test the count invariant. Use ready troops to launch and `free_people_by_deadline − critical_jobs − promised_recruits` for new hires. Normalize the reserve to a fraction of attainable replacement flow. A fully armed wave must be able to leave with zero idle peasants.
- **Exact masking.** `payback_ok` compares to `min(payback_max_months, growth_horizon_ticks/800)`. For SamurAI the 5-month cap is masked by 3.5 months, for Eco Boomer the 48-month horizon is masked by 36. Separate forecast depth from acceptable payback or expose only effective payback. Scaling all role affinities equally leaves their ranking invariant in `_score_military`, though absolute intent scores can move. Center role logits before mutation.
- **Dominance and coarse bins.** The fixed role multiplier in `ROLE_COUNTER_MATRIX` spans roughly .65–1.55, so even full adaptation cannot overturn a 2 versus .30 affinity in many matchups. A preferred role must lose to a materially higher-value viable package. The .50 supply split, rounded split count, Wits squad cap, cooldown and boolean relocation/retool can make whole intervals indistinguishable. Use a costed soft bias and measure the realized frontier. Portfolio primary bonus, first-ace weight and dwell can lock out alternatives. `SCHEMA_LEAF_SPECS` exposes the first ace's weight for mutation, not all later weights. Normalize the whole portfolio or evolve explicit challenger conditions.
- **Contextual inactivity.** Team traits need allies, a switch needs a staffed workshop, a tower needs access and no-rush changes the opportunity set. Record opportunity counts. Missing opportunities are N/A, not a zero trait. Current difficulty varies between packs. Compare first at a fixed Wits tier, then report shipped tiers separately. Do not evolve fairness, compute budget, metadata or controller identity.
- **Unwired meaning.** `DecisionContext` contains illustrative margins, wood burn, perimeter, front count and payback. Replace them with computed values and provenance. `DecisionBundle.to_domain_intents` builds abstract domain commands and charges only tribute gold there. An accepted generic intent must compile to a real operation with actor, goods, time and a measurable effect. `_score_portfolio` needs a survival preemption path independent of dwell. A scenario that changes only a proposed scalar is insufficient evidence of an executed tactic.

### 9.2 Proposed authoring format

Keep strict v2 documents valid. New strategy axes need a versioned authoring file and compiler or a versioned successor schema. Do not insert unknown keys into v2, which rejects additional properties. A modder picks a shipped template, changes ten short sliders, specifies a fallback and reads three generated scenario traces. An example **proposed** authoring file follows. It is not directly loadable by `load_pack` today.

```json
{
  "schema": "strategy-author.v1",
  "template": "assassin_raider",
  "name": "The Ferryman",
  "axes": {
    "tempo": 85, "investment": 35, "supply": 20, "recovery": 45,
    "mobility": 75, "breach": 15, "fortification": 25, "commitment": 60,
    "fronts": 80, "support": 40
  },
  "fallback": "deny_replacements"
}
```

Convert `u=slider/100`. These are ten independently testable choices. Each descriptor is measured *after* action and conditioned on comparable opportunities. Pick bounded monotone defaults, show physical thresholds in the editor and allow advanced pack overrides. The compiler emits v2-compatible fields plus a separately validated operation policy for missing semantics. Reject unknown or unimplemented behavior. Fingerprint both outputs.

| Axis, low → high | One behavioral control | Observed descriptor |
|---|---|---|
| 1 Tempo, prepare → pressure | Charge delay of the first viable harassment package at `0…0.25` of its value per enemy replacement cycle. | Fraction of first safe opportunities exploited within one such cycle, relative to peace expiry and travel. |
| 2 Investment, liquid → long payback | Effective investment horizon `4×9^u` months, independent of Wits. | Median realized payback estimate of accepted non-emergency expansions at decision time, normalized by horizon range. |
| 3 Supply, immediate purchase → integrate | Apply up to ±15% preference to total landed kit value when both procurement paths meet D. | Locally made kit value consumed / all contested kit-equivalent mobilization including imports and mercenaries. |
| 4 Recovery, lean → redundant | Size reserves at demand quantile `0.50+0.45u` after mandatory home survival. | Median funded disruption cover in cycles, excluding committed goods and unused campaign cash. |
| 5 Mobility, hold → maneuver | Bid up to 25% of force value for a demonstrated ability to change sectors within one response window. | Fraction of field value reassigned across sectors before the defender can respond, conditional on two valid routes. |
| 6 Breach, bypass → demolish | Bias comparable access plans by ±20% toward covert/ladder access or artillery/ram clearance. | Share of confirmed access investment spent on direct demolition when both options existed. |
| 7 Fortification, patrol → fixed defense | Bias equivalent protection by ±20% toward static coverage versus mobile reserve. | Fixed defensive investment / total incremental protective investment at matched threat. |
| 8 Commitment, preserve → gamble | Downside quantile `0.90−0.35u` for discretionary operations. Mandatory lord and legality gates stay fixed. | Fraction of calibrated marginal-risk opportunities taken at matched odds and timing. |
| 9 Fronts, concentrate → split | Allow an extra front if its incremental value exceeds `0.25(1−u)` of primary package value, with adequate critical mass on each. | Time-weighted effective number of active objectives from force-share entropy, normalized by feasible fronts. |
| 10 Support, local → partner | Set extra weight `0.5+1.5u` for ally relief beyond shared team survival, cap donated discretionary surplus at `0.6u`. | Share of eligible relief, pin and transfer value delivered before allied deadlines in 2v2 only. |

Keep iconic unit preferences, named aces and their public counter-triggers in the template. The same template can be competent across patches without purchasing an illegal or dominated unit. Derive fear, rations, exact wood quantities, tower counts and lethal thresholds from rules. Use a small tie bias for flavor. Team-only sliders are masked outside team evaluation. Iconic differences should remain observable at a common Wits level.

Validate orthogonality using a ±10-point single-axis change on matched, reachable opportunities. Build `J_ij=Δdescriptor_i/Δaxis_j` normalized by descriptor spread. Require a reproducible intended change per axis and inspect pairs with absolute conditional rank correlation >.70 or nearly collinear columns. Merge or reparameterize persistent duplicates. Require an actual action or resource allocation difference plus, when possible, its effect. Use ≥35% fixture decision divergence as the existing roster regression target, then measure divergence again on matched successful operations. Do not reward a bot for losing differently.

## 10. A league that rewards strong, distinct play

### 10.1 Experimental unit

I compared `Vanilla-Retraced/resources/maps/*.map` with both installed `maps` folders. All **43/43** source maps matched by name and bytes in each installation, including `Drawn and Quartered.map` (SHA-256 prefix `ce3206ab51`). These are a subset of the installed maps. Freeze the map hash, seat count, valid spawn and team geometry, controller identifiers, roster, balance, start resources, effective seed, first observed spawn positions, observation cadence, Wits, prior version, policy build and run health. Verify map capacity and legal spawns separately. The listed hashes do not prove a live start.

Use `M/tools/league/schedule.py` seeds and current selection maps Green Haven and Arnon River for duels, Drawn and Quartered and Lakes of Konya for four seats. Keep Great Euphrates / Dunes of Nicaea and Flood plains of Jordan / Litani and Jordan sealed by default. Split further by topology family and public resource scarcity to prevent mirror leakage. Test the requested four-corner setting repeatedly on Drawn and Quartered, and use fresh opponents and seeds for its final stress test. Label it a **seen map**. Keep separate unseen-map tests. Do not select mutations against a publicized holdout result. Rotate to a new sealed panel after a promotion cycle. A third, withheld rules perturbation is an optional generalization diagnostic only.

| Mode | Matched comparison block | Measure |
|---|---|---|
| 1v1 | Same opponent, seed, map, tier, balance and controllers, swap corners. If comparing two policies on a panel, run both against the same panel and match both swaps. | Win=1, draw=.5, loss=0. Elo for display. |
| 2v2 | Current two-game team-side swap plus the mirrored within-team seating as a paired second block. Rotate teammates and opposing pairs across blocks, including support × aggressor and support × support. | One team result per game. Fit team skill with linked lineups. Solo credit is unidentifiable without crossed partners. |
| FFA4 | Current four cyclic rotations equalize seats but preserve the identity of the opposite rival. For final gates use three base orders `ABCD, ACBD, ABDC`, each with four rotations, so each possible opposite occurs. Add reversals for asymmetric maps. | Full placement with ties. Report first place, last place and normalized opponents beaten. Keep one ranked game as one datum. |

Keep a common parent block ID for mirrored/rotated subblocks and their policy replacements. Validate exact scheduled membership and identities, not just record count. Use `score=(number worse + .5×other ties)/(teams−1)` for comparable 0–1 utilities. Expected neutral score is .5 even though neutral FFA first place is .25. With a time cap, tie surviving players unless a predeclared public scoring rule says otherwise. Do not reward deliberate stalling by a secret army valuation. Report win conversion and timeout rate. Remove duplicates, crashes, hangs, invalid settings and their paired siblings from skill estimation. Retry the **whole** block on allowed fresh setup and record all invalids against reliability. Quarantine recurrent candidate-caused failures so invalidating a losing game cannot improve promotion.

One basic slate with one lineup per cell, two maps per mode and existing swap sizes costs `2 balances × 4 starts × 2 maps × (2+2+4)=128` games. Adding the within-team swap and three FFA orders yields `2×4×2×(2+4+12)=288` games per tested lineup before repeat seeds or an external incumbent counterpart. This is a planning count, not independent samples. Use balanced incomplete panels early and reserve large blocks for finalists.

### 10.2 Ratings and promotion

Use independent `(mode,balance)` rating pools with a shared anchor **definition** and connected opponents. Preserve `Wolf-Vanilla` at 1500 for a literal Vanilla reference where appropriate. A Wolf under different rules is its own anchored reference. Never compare raw Elo across disconnected pools. For a duel `P(A wins)=1/(1+10^((R_B−R_A)/400))`, and online update `R_A += K(score−P)` with K=24 for scheduling. For a team use the sum of centered player log strengths with regularized pair interaction if enough crossed pairings exist. For placements, stagewise Plackett–Luce takes `Pr(next=i|S)=exp(θ_i)/Σ_{j∈S}exp(θ_j)`. Preserve ties via an explicit tie-aware stage or marginalize compatible orders. Do not turn one FFA into six independent wins. Convert centered θ to display points with `400/ln(10)`. Use online ratings for matchmaking, refit on the frozen comparison panel for promotion.

Equal-weight the four gold tiers and three modes within each balance after averaging complete paired blocks by map family and opponent stratum. With V and A these balanced mean scores, keep the current fitness concept

`F = 0.5 × harmonic(V,A) + 0.5 × mean(V,A) − 0.15 |V−A| + 0.10 min_slice`.

Define the worst slice in advance over the 24 balance × start × mode cells with adequate exposure. A missing cell is insufficient evidence, never automatic success. F is a ranking index and can exceed 1. Track per-balance floors, mode scores and FFA first-place rate separately. `_compute_agent_fitness` currently pools games and slices by balance and gold. That lets four FFA rotations outweigh two duel games.

**Paired gate.** Bootstrap whole matched parent blocks within strata, preserving seat, teammate and shared-seed correlation. Refit ratings and recompute ΔF and Δrating on each resample, including both policies. Use a one-sided 95% lower bound on the **difference**, rather than comparing one player's lower bound with the other's point estimate. For early selection drop only after a predeclared futility check, e.g. upper confidence bound for ΔF below −.03 on independent selection blocks. Use a confidence sequence or fixed scheduled looks with alpha spending. Holdout has one locked comparison per finalist, with multiplicity adjustment for several challengers. No evidence means no replacement. For a rough power check, an unpaired .5 proportion needs about 384 independent observations for ±.05 at 95%. Forty games are a screen, not proof of a small improvement. Plan final paired block count from pilot SD s of block differences and chosen detectable δ, `ceil(((1.645+0.842)s/δ)²)` for a one-sided .05, 80%-power approximation.

| Division | Curriculum | Proposed admission gate |
|---|---|---|
| Workshop | Static validators, L0 twins, economy and tactical fixtures, synthetic scheduling | All invariants pass. Synthetic results may exercise the gate but cannot update competitive ratings or champions. |
| Bronze | Pinned installed UCP or Community baseline panel, including weaker and middle opponents. Equal settings and swapped starts. | At least 16 complete duel pairs across eight balance/start cells, mean ≥.55 and both balances ≥.40. Otherwise diagnose openings. |
| Silver | Strong fixed references including a pinned Wolf, five frozen personalities and distinct raid, boom, defensive and mobile opponents | At least 40 complete matched blocks, all eight resource cells and all three modes represented. Score ≥.50 on both balances and no repeated catastrophic opening failure. Promote to contender tests, never straight to champion. |
| Gold | Matched incumbent, partner rotations, held-out map families and adverse archetypes | At least 40 independent parent blocks on sealed data, at least two blocks per 24 cells, hence effectively ≥48, plus the power requirement. Each balance ≥.40, ΔF lower bound >0 and no mode lower bound below −.03 normalized score. Require positive paired rating lower bound in the declared primary mode. |
| Crown / archive | Current elite of the relevant niche, best responses, previous champions and a rotating off-meta panel | Gold plus valid health and privacy audit, robust counterprofile and demonstrated distinct behavior for a *new* identity. For general champion require each balance ≥.50 and positive paired composite difference. A strong specialist may retain a niche without holding the general crown. |

Schedule by *division*, never give a lower division better resources. Relegation follows two fresh panels with upper confidence bound below the entry floor. Retain the former champion in a historical archive to catch forgetting. `M/tools/league/hillclimb.py::evaluate_stage2_promotion` currently checks 40 unique scoreable holdout matches, both .40 floors, point fitness, candidate lower Elo versus incumbent point and inter-champion JSD. Keep it as a clearly labeled simulation compatibility test until the matched gate is implemented.

### 10.3 Quality diversity and strategically meaningful cycles

1. Freeze a common opponent mixture per generation. A starting allocation is 30% fixed references, 30% neighboring elites, 25% historical best responses, 15% sampled diverse challengers. Use common random numbers and lineup rotations. Choose a small panel for initial pruning, then widen to balance × start × mode coverage.
2. Seed from the five human templates. Mutate one or two interpretable coordinates, e.g. reflected Gaussian σ=.10 on [0,1], keeping identities and invariants fixed. Occasionally mutate one challenger trigger or one legal fallback. Use ± pairs for sensitivity. Cache by compiled policy hash. Preserve parent and explanation.
3. Build fingerprints from **observed** unit value recruited, production throughput, protective spending and operation time per eligible opportunity. Extend the existing .40/.20/.20/.20 distribution tracks to include all material economic chains and separate team behavior. Balance the contexts before averaging. Use `fingerprint_from_pack` and `_pack_strength_score` for synthetic smoke only. A score invented from a trait cannot demonstrate that the trait wins.
4. Avoid a 10-dimensional Cartesian archive. Use a small set of fixed normalized behavior centroids, e.g. 32 with masked distances for unavailable axes, and within-cell performance frontiers for V, A and mode robustness. First require viability. Replace a same-cell elite by paired improvement or admit an uncertainty-limited challenger. Do not require a replacement to differ from its own incumbent. For new roster identities start with composite Jensen–Shannon divergence .14 bits hard and .22 soft, .015 within-lineage exploratory separation, matching `diversity.py`. Monitor entropy and apply the existing 1.75× mutation surge only on training collapse. Keep old matches after archive eviction.
5. Check strategic non-transitivity directly. Maintain a paired matchup matrix `M_ij=score(i,j)−.5` in each duel context and equivalent matched lineup advantages for other modes. Look for replicated positive lower bounds on A>B, B>C, C>A. Test the hypothesis that harassment beats a vulnerable boom, covered defense beats a rush and a patient siege/boom beats static defense. Keep counterexamples and compare mixtures, exploitability and worst-case losses. Never award a bonus for fabricating cycles or losing to a designated foil. If one strategy dominates, publish that result and search its best response.
6. Every promotion report shows version hashes, real/simulated flag, unique healthy and tainted blocks, exposure by cell, confidence limits, top adverse matchup, signature decisions, missed deadlines and one representative loss per failure family. Holdout outcomes cannot update a learning prior, opponent mixture or the next genome using the same sealed split.

## 11. Wiring order by expected competitive impact per engineering hour

**Revision update.** I also checked E `efbcc6d` (includes `55eac94`), M `290698b` (includes `7b0dbae`) and T `55c812a` after the worktrees advanced. Preserve E's goods normalization, multi-material deductions and fear accounting changes, M's building filters and zero-based start-list conversion, and T's active weave, recruitment, relief, garrison, focus and FFA wiring. The objectives below are integration and verification, not wholesale replacements. The worktrees share filenames and have been rebased. Use symbols rather than line offsets. Resolve `ai/run.py`, `ai/facts.py` and `ai/brain/situation.py` with behavioral merge tests.

These are engineering estimates for an engineer familiar with the codebase. Priority reflects expected frequency × severity × confidence divided by effort, not a measured percentage win-rate delta. Dependencies and compliance come first. Measure actual value with a paired ablation against the immediately preceding version, initially on selection data only.

| Order and estimate | Exact entry points | Change and acceptance signal |
|---|---|---|
| P0, prerequisite, 8–16 h | M `ai/run.py::Player.enforce_fairness_view, enforce_fairness_buildings, enforce_fairness_seen, step`, `ai/observe/seat_view.py::FairnessGate.filter, build_seat_view, SeatView.to_domain_snapshot`. T `ai/brain/situation.py::read, visible_units`. | Make the strict view the sole source of decisions including legacy adapters. Add typed visible geometry and own fields incrementally. Freeze identity before caching and check eligibility at dispatch. Hidden-input twins must give identical primitive streams. |
| P0, prerequisite, 8–16 h | M `ai/mind/decision.py::MindEngine.new_state, evaluate, commit_to_ledger, DecisionBundle.to_domain_intents`, `src/selfaware/execution/ledger.py::ActionLedger.register, receive, reconcile`. T `ai/run.py::Player.lead, hand_on` and `ai/hands/hands.py::Press.send_out, enlist, weave`. | Instantiate one persistent Mind per seat and epoch. Proposed `ai/execute/operations.py` expands the winning intent to validated primitive packages before ledger registration. Route both old and new dispatch through one budget. No empty-cost abstract command is executable. Verify no actor or goods double spend and latency-bounded preemption. |
| 1, 3–6 h | M `ai/mind/decision.py::MindEngine._score_military, _score_portfolio`, `ai/mind/profile.py::SCHEMA_LEAF_SPECS`. T `ai/brain/army.py::Council.decide, _lord_in_danger, _lord_wins`. | Remove idle-head launch lock, compute camp readiness only for future hires, give home crises an immediate override independent of dwell. Regression with a ready wave, 0/24 idle and an imminent home attack. |
| 2, 6–12 h | E `ai/run.py::Player._set_rules, _eco_rules, _sync_types_for_rules, next_of_opening, _opening_plan_next, buy_materials, trade`. `ai/corpus/schema.py::normalize_goods, goods_get`. `ai/brain/growth.py::opening_plan, opening_score, capital_shadow_price`, `ai/brain/economy.py::lot, surplus, wood_buffer`. | Use the same candidate generator for all balances. Replace fixed 3/4/6 hovel and 6/10 hut targets with funded prefixes, realistic sales and invalidation on threats or missed deliveries. Preserve the legacy script as a regression opponent only. No stranded first hut or food and no unconfirmed sale proceeds. |
| 3, 8–16 h | E `ai/corpus/schema.py::LiveRuleset, ProbeCapabilities`, `ai/corpus/probe.py::build_tick0_probe, decode_ram_snapshot, from_rebalancer_json`, `ai/corpus/fingerprint.py::balance_fingerprint, physics_fingerprint`, `ai/run.py::Player.probe_balance`. F `canonical/openshc-facts.v1.json` and `python/openshc_facts/balance.py`. | Add provenance-tagged effective combat, ammo, kit, siege and building values, sourced through the authorized adapter. Compare fixtures with a preserved, authorized rules capture. Unknown fields disable dependent precision. Cache the compiled table, not a mod-name branch. |
| 4, 6–12 h | T `ai/brain/tactics.py::_shot_damage_estimate, score_focus_fire_target, assign_focus_fire`, `ai/brain/fortress.py::projectile_scatter_chance, elevation_damage_multiplier`, `ai/brain/volley.py::rate, shared`, `ai/run.py::Player.focus_fire_ranged, lead`. | Add a shared victim/damage function, LOS, timing and in-flight reservations. Reduce wasted shots per kill without increasing cancelled releases or moving a leased defender. |
| 5, 8–16 h | E `ai/corpus/openshc_physics.py::weekly_popularity_breakdown, monthly_tax_gold, ale_popularity_weekly, religion_popularity_weekly`. `ai/brain/economy.py::household, tax_level, inns_that_pay, chapels_that_pay, variety_plan`. `ai/run.py::Player.comforts, supply, close_month`. | Implement the four-sample integer cash forecast and simultaneous household front. Use actual own crowding, working service, cash and next payment. Pass the 60-person table, odd-population settlement, outage and food-bridge tests. |
| 6, 8–16 h | E `ai/corpus/taxonomy.py::UnitTaxonomy._effective_cost, _build_vectors, rank_for_role`. T `ai/brain/army.py::needs, watch_chest, recruit, levy`, `ai/brain/battle.py::fight`, `ai/brain/siege.py::check_euro_recruit_gate, plan_workshop_switches`, `ai/run.py::Player._maybe_recruit_euro, _sync_euro_pending, recruit_euro`. M `ai/mind/decision.py::_score_military`. | Use effective force-by-deadline packages in place of fixed role multipliers. Reuse T's recruitment gate, add the source of each kit and confirmed switch via `Hands.workshop_switch`. Clear stale horse/armor claims. Measure useful force arriving per gold and per recruit. |
| 7, 8–14 h | E `ai/brain/works.py::chains_for, works_for, stage, bread_next_stage, choose`, `ai/brain/ground.py::Worth.of, quarry_oxen_needed, divided`. `ai/corpus/openshc_physics.py::effective_delivery, worker_cycle_prior, quarry_ox_ratio, mill_mutex_flour_cap`. `ai/record/yield_memory.py::YieldMemory.key_for, observe, estimate`. | Remove fingerprint as an eligibility test for chain access. Include the crossbow mode explicitly. Correct raw-versus-delivered ox units, price ore, cattle and storage paths. Use uncertainty-weighted clean yields and a separate raid-risk model. |
| 8, 6–12 h | E `ai/brain/fear.py::objects_needed, cheapest_object, evaluate_level, target_fear_level`, `ai/run.py::Player.evaluate_fear, comforts`. M `ai/mind/decision.py::_score_economy`. | Replace aggregate industrial scaling with per-stage throughput, real net objects and b→target action costs. Compare all eleven reachable levels and confirm the new level before committing. Test negative to positive, population boundary and siege-only cases. |
| 9, 8–16 h | T `ai/brain/tactics.py::horse_archer_kite_step, plan_horse_archer_kiting, plan_anti_projectile_weave`. `ai/brain/strike.py::Strikes.decide, _set_off, _weave`. `ai/run.py::Player.dispatch_weave, _dispatch_weave_orders` and `ai/hands/hands.py::Hands.rally_extend, stance`. | Feed short collision-checked routes into existing dispatch, rescore after movement, preserve releases and cancel on new threats. Measure carrier uptime denied per horse archer lost and group command contention. |
| 10, 10–20 h | T `ai/brain/fortress.py::plan_perpendicular_stairs, validate_attached_tower, plan_attached_tower, plan_garrison_assignments, lord_may_engage`. `ai/run.py::Player.garrison_fortifications, _garrison_idle_picture`. `ai/hands/hands.py::Hands.stairs, gate_open_close, drawbridge, mark_moat`. | Connect safe site selection, construction, observed access and active garrison. Guard entrances and fire access. Validate garrison arrival after a lost stair and the lord retreat forecast. |
| 11, 12–24 h | T `ai/brain/breach.py::Breach._cheapest, open, reached, through, lane`, `ai/brain/aims.py::Aims.offers, choose, falls_to`, `ai/brain/siege.py::plan_siege_force, plan_tower_ballistas, rank_ballista_targets, plan_shield_screen, SiegeAmmoTracker.sync, plan_siege_reloads`. `ai/run.py::Player.reload_siege_engines`, `ai/hands/hands.py::Hands.siege_tent, reload_siege`. | Price the whole breach with crew and post-breach damage, tie reload to observed ammo and releases, test both ammo regimes. Add missing human-legal ladder, tunnel and ignition primitives only with validated prerequisites and observed postconditions. |
| 12, 8–16 h | T `ai/brain/diplomacy.py::is_verified_ally, validate_f3_allied_transfer, plan_allied_tribute, plan_ally_relief, plan_hammer_and_anvil, score_ffa_targets, evaluate_ffa_sandwich, detect_wounded_lord_snipe`, `ai/brain/army.py::Council.is_ffa, evaluate_ffa, strike_context, ally_relief_plans, _help`. `ai/run.py::Player._maybe_send_tribute, send_allied_tribute, Seats._bind_team`. | Route M `_score_team` into capacity-limited consent, ETA rendezvous and relief. Keep existing FFA weighting and add independent ingress risk, kill proof and last-two reset. Test zero transfers to every non-ally. Move up immediately after 3 for a team-only sprint. |
| 13, 8–16 h | M `ai/mind/beliefs.py::OpponentBelief.update, SeatBeliefTracker.observe`, `ai/mind/store.py::ConceptStore.set_input, register_concept, begin_epoch`, `ai/mind/decision.py::MindState._register_concepts, DecisionContext`. | Replace default constants with rule- and route-conditioned distributions. Add duplication, censoring, 4/80-tick invariance, calibration and hidden-state twin tests. |
| 14, 12–24 h | M `ai/mind/profile.py::validate_pack, load_pack, SCHEMA_LEAF_SPECS`, `ai/personalities/*/ai.json`, `tests/test_trait_sensitivity.py`, `tools/league/hillclimb.py::pack_to_vector, mutate_pack, fingerprint_from_pack`. F `schemas/ai-pack.v2.schema.json`. | Add the ten-axis compiler separately from v2, action traces, opportunity masks and matched Wits evaluation. No new active slider without an observed behavioral distinction. |
| 15, 12–24 h, before competitive selection | M `tools/league/schedule.py::generate_1v1_paired_swaps, generate_2v2_paired_swaps, generate_ffa4_latin_squares, validate_schedule_fairness`, `worker_runner.py::ZeroRestartMatchLoop.prepare_match, verify_tick1_resources`, `ratings.py::_filter_complete_blocks, fit_mle_plackett_luce, paired_block_bootstrap_ci, fit_mode_separated_mle_cis`, `hillclimb.py::_compute_agent_fitness, evaluate_stage2_promotion, run_qd_hillclimb`, `diversity.py::composite_jsd, select_intra_lineage_archive`, `report.py::generate_league_report`. | Require authority, real outcome provenance, exact complete parent blocks, balanced slices and paired differences. Retain the current offline gate and simulated reports in a separate namespace. A synthetic champion must have no promotion path into a competitive roster. |

**Performance budget.** Retain the blueprint targets of game-thread p99 under 0.2 ms/tick and one-time probe under 5 ms as targets to measure. Keep transport and observations batched, with seat-filtered deltas. Update urgent threat state on new observed events, update household at weekly boundaries or stock/service shocks, and perform slower searches off-thread with deterministic node caps, immutable snapshot IDs and cancellation. Cache only immutable public terrain globally. Scope changing overlays, visible actor indices, plans and beliefs to the seat and epoch. Limit nearby target lists with spatial buckets, cache combat rows per ruleset, and invalidate dependent sectors only. Never do per-tick disk reloads or polling storms. On overrun discard stale results, preserve safety and issue the next previously validated primitive if it remains legal. Record tick age, decision and bridge p50/p95/p99, action queue delay, command rejections, missed deadlines and matched game speed. Difficulty scales search breadth, precision and concurrency under identical observations and legality.

## 12. Acceptance fixtures and evidence map

### 12.1 Minimal regression deck

These are proposed tests. The offline arithmetic in sections 2–4 was checked against local tables. The behavior of an integrated bot remains to be demonstrated.

| Test | Fixture and required result |
|---|---|
| Observation twins | Vary foreign gold, goals, groups, timers, hidden assassins, hidden underground actors, untriggered pit/pitch, raw count tables, RNG and unrelated team cache. Same strict view, belief, primitive command sequence and learning rows. An observed trigger changes only subsequent decisions. |
| Identity and reset | Same IDs and tick in two sessions, unit-ID reuse, reload, duplicate frame, missing frame and stale receipt. Reject stale actions, reset plans and release no resource twice. |
| Eight openers | Cross both rule fixtures × all four equal starts with short/long paths, poor grass, isolated deposits, immediate pressure and a peace interval. Verify every prefix physically executable. Mutate the **name only** and expect identical actions. Change one price, delivery flag or neutral tax in a synthetic rules fixture and require the affected comparison to move. |
| Market and camp | Stocks 4/5/49/50/99/100/199/200 give sale sizes 4/5/5/10/10/20/20/50. Two A sales from 50 stone yield 105 total. At zero idle, an already ready wave may still leave. At 24 idle no policy can demand 36 currently recruitable people. |
| Weekly controller | P=60 example in section 3.2, V odd-population settlement, A level 2 neutral and level 3 costing 25 hundredths/week, unstaffed inn, outage just before sample, bribe at zero, P=63→64→65 and 20 net objects of the opposite sign. Confirm the rule effect before spending. |
| Delivery | Compare boosted V and A wood at −5, a one-good alternating fractional delivery, nonboosted stone, raw quarry versus ox deposit, double ore pickup, three walkers sharing one mill, empty inputs and full armory. No duplicated multiplier. |
| Combat | Validate the neutral and +5 examples, h=75/76, damage gap 30/31, release interrupted after an aim, overkill reservation against two targets, blocked LOS, shield misalignment, kite into an edge, drill through a gate that closes, interrupted stair and missing crew. |
| Siege and finish | One legal refill per 10 available stone in single mode, missing ammo, observed 20/10 gains, dead-engine lease, friendly approach inside splash, tunnel with nearer competing wall, four moat progress changes, injured lord with 45 versus 60 contact ticks. |
| Diplomacy | Non-ally, team zero, inconsistent membership, full storage, two simultaneous requests for the same capacity, late relief, legal intercept, stale joint invitation, two enemies on one opposing team, FFA sandwich and 4→3→2 survivors. |
| Memory and league | Duplicate or cadence-refined history, genuinely missing event, cold-start mod, no cross-seat writes, invalid or partial block, synthetic outcome, absent cell, identical champion with renamed pack, same genotype with a different Wits tier, mirrored FFA opponent permutations. No false diversity gain or live promotion. |

A small reproducible arithmetic check from E, using only local rule data and no game I/O, follows. It tests the steady planning curve, not actual month-end hook behavior.

```python
from pathlib import Path
from ai.corpus.schema import VANILLA
from ai.corpus.probe import from_rebalancer_file
from ai.corpus.openshc_physics import ale_popularity_weekly

overlay = Path("../Hillclimb-Ascension/ucp/plugins/Ascension-AI-Balance-1.2.0"
               "/resources/balance/ascension_ai.json")
for rules in (VANILLA, from_rebalancer_file(str(overlay))):
    order = [(19, 1), (26, 1), (1, 4), (3, 10), (32, 7)]
    costs = [sum(rules.building_cost(b)[k] * n for b, n in order) for k in range(5)]
    ale = ale_popularity_weekly(rules, 2, 60)
    result = []
    for f in range(-5, 6):
        feasible = [t for t, dp in enumerate(rules.tax.pop_weekly)
                    if t >= rules.tax.neutral_level and
                    ale + rules.fear.pop_weekly[f + 5] + dp >= 0]
        if not feasible:
            result.append((f, None, None))
            continue
        t = max(feasible, key=lambda x: rules.tax.gold_x100[x])
        result.append((f, t, 60 * rules.tax.gold_x100[t] / 100))
    print(rules.name, costs, result)
```

### 12.2 Source index for implementation

Each O path is under `OpenSHC/src/OpenSHC`. Grouped filenames below are in the same indicated directory. Additional paths and function names appear in section 11.

- **Calendar, tax and popularity** — `O/Game/GameStateStructures/`, especially `processSingleTimeTick.cpp`, `updateDateAndTime.cpp`, `updateTaxing.cpp`, `calculateTaxIncomeForPlayer.cpp`, `calculateTaxBribeExpenseForPlayer.cpp`, `updatePopularity.cpp`, `computeAleCoverage.cpp`, `updateAleRate.cpp` and `updateFearFactorProductivity.cpp`. `L/popularity_rules.json` supplies the base consumption and spawn tables. `O/Map/Buildings/BuildingsState/recomputeAllFearFactors.cpp` and `O/Map/Units/UnitsState/computeDamageFearFactorBonus.cpp` give base object and damage rules.
- **Economy and fire** — `O/Map/Units/ComputeGoodsProduced.cpp`, `UpdateMiller.cpp`, `UpdateQuarryWorker.cpp`, `UpdatePriest.cpp`, `UpdateInnkeeper.cpp` and `UpdateFireWatch.cpp`. Also `O/Map/Buildings/UpdateMill.cpp`, `UpdateQuarry.cpp` and `UpdateInn.cpp`. Check `L/fire_rules.json` and `L/goods_per_trip.json` for calibration context.
- **Trade and team** — `O/Game/GameStateStructures/getSellResourceAmount.cpp`, `getSalesPrice.cpp`, `getBatchBuyPrice.cpp`, `O/Synchrony/Actions/ProcessBuyOrSell.cpp` and `ProcessAllyGoodsRequest.cpp`, `O/Synchrony/Commands/SendPlayerToPlayerRequestOrResponse.cpp` and `O/UI/MenuItems/AlliesSendAndRequestGoods/MenuItemActionHandler_AlliesSendAndRequestGoods_Main.cpp`.
- **Damage and geometry** — `O/Map/Units/UnitsState/processUnitAttackOtherUnit.cpp`, `processEntityDamageToUnit.cpp`, `acquireShootTarget.cpp`, `prepareProjectileTarget.cpp` and `O/Map/TileMapState/processDamageToBuilding.cpp`. `L/units.json`, `unit_ranges.json`, `army_rules.json`, `siege_rules.json`, `sight_terrain_rules.json` and `B/ai/catalog/fight.json` provide base table and estimation context.
- **Access and siege** — `O/Map/Units/UpdateAssassin.cpp`, `UpdateLadderman.cpp`, `UpdateTunneler.cpp`, `O/Map/Units/UnitsState/findTunnelTarget.cpp` and `applyTunnelDamageAlongPathPlan.cpp`, `L/tunnel_rules.json`, `O/Map/TileMapState/advanceMoatDigProgress.cpp` and `removeMoat.cpp`, `O/Synchrony/Commands/ClickPlaceSiegeTent.cpp` and `CommandSelectionReplenishAmmo.cpp`, `O/Synchrony/Actions/TryAcquireAmmunitionOrPlanToBuyStone.cpp`.
- **Boundary and regression** — `B/docs/FAIRNESS.md`, `B/CLAUDE.md`, `E/tests/test_openshc_corpus_and_eco.py`, `M/tests/test_trait_sensitivity.py`, `M/tests/test_ucp_series_and_league.py` and `T/tests/test_phase4_tactics_siege_diplomacy.py`. Compare actual operations and effects as well as policy signatures.

**First integration milestone.** Replay two identical fair fixtures with a changed cash start, then with one changed unit damage row. Show exactly which hire, reserve, tax setting, first contact or breach decision changed and why. Repeat with only a hidden enemy field changed. The first experiments should have predictable effects. The last must have none.
