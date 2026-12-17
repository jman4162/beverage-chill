# beverage-chill: design and v0.1 plan

## Context

John wants a Python package, `beverage-chill` (import `beverage_chill`), that answers "how long do I
leave this beer in the freezer to reach serving temperature, without freezing it?" Beer is the
primary case; soda, cider, wine, seltzer and water are secondary. The repo
github.com/jman4162/beverage-chill exists (public, empty) and the PyPI name is free.

The starting point was `background-information.local.md` (a ChatGPT research pass). It proposed a
closed-form Newton-cooling calculator with hand-picked heat-transfer presets, a 0-25% wet-towel
lookup table, freeze warnings, style serving temperatures, and self-calibration of a user's freezer.

Purpose (agreed): a pitchphys-style engineering package whose physics is checked against published
measurements. It later backs a web calculator and a "does the wet paper towel work?" article on
john-hodge.com. Neither of those is part of v0.1.

Decisions made in conversation:
- v0.1 = Python package + CLI + mkdocs docs site + MODEL.md. Web calculator later.
- Model = physics-based heat transfer (correlations), including a physical wet-towel model,
  flagged experimental.
- Validation uses published data only. John's own experiments are an optional future step if he
  gets logging gear and has time (see "Optional future work").

## What the research established (verified against primary sources)

| Source | What it gives us | Caveats |
|---|---|---|
| Butts & Murillo 2023, Qeios DOI 10.32388/AARDLP.2, Table I + supplement | Glass bottle (Bell's Bright White Ale), walk-in industrial freezer, model air −21.1 °C, 70→45 °F times. Unwrapped/towel: no airflow 74.1/57.0, low 50.9/37.3, high (fan) 23.0/22.7 min. Supplement fitted h (W/m²K): none 5.72 / towel 8.02; high 17.86 / towel 18.40 | Airflow qualitative (lidded bin / floor / near fan), no m/s. Towel water mass not reported (modeled as 0.073 cm water layer). Center thermocouple. 3-4 bottles per condition; supplement τ for high airflow 30.0 ± 9.4 min, so the 1% "towel doesn't help with a fan" gap is inside the noise. Wrapped bottles started warmer and were run separately. No evaporation model, no raw data |
| SINTEF blog (Thinn, Dec 2025) + Datawrapper CSVs | 0.33 L water-filled can and 1.5 L bottle, 21 °C start, center thermocouple, 30 s steps. To 5 °C: salt-ice (−16 °C) 2.5 min, ice water 10 min (CSV: 11.5), snow (−2 °C) 30 min, freezer (−20 °C) 60 min, fridge (≈4 °C) 10 h. CSVs: datawrapper.dwcdn.net/MDjWk/1/dataset.csv (can), .../2LPQr/1/dataset.csv (bottle) | Home kitchen, single runs. Can CSV time column corrupted after row 2 (rebuild from 30 s steps). Towel claim ("identical") has no data and no container stated |
| Schulze Grachtrup et al. 2018, J. Phys. Commun. 2 035026 (arXiv 1702.07014) | 500 cm³ glass bottle, 5% ethanol in water, room temp → 8 °C: freezer (≈−17 °C) ≈2400 s, ice water ≈870 s, ice-salt ≈810 s, water-ice-salt (≈−20 °C) ≈500 s | Values read from text/figures; check start temp in the paper |
| Jiracheewanun et al. 2011, ANZIAM J. 52 | CFD of a can cooling in air: liquid-side resistance is a few % of total, so the mean beverage temperature is well described by a lumped node in air. Standing on a cold floor shortens cool-down ~40% | Cold water stratifies; center probe ≠ mean temperature |

My own unfitted check (textbook correlations, written during planning): SINTEF can in freezer 38 min
vs 60 measured; bottle in B&M setup 33 min vs 23-74; SINTEF ice water 11.6 vs 11.5 (CSV); salt-ice
2.4 vs 2.5. Baths match without fitting; the freezer depends on placement and needs one fitted factor.

**Freezing point, serving temperatures, containers, prior art**

| Topic | Source to use | Status |
|---|---|---|
| Beer freezing point | Brewing rule FP(°C) = −(0.42·A + 0.04·E + 0.2), A = alcohol % w/w, E = original extract °P. Only accessible text is US 9,903,644 (prints the sign wrong; its own Table 1 fits the negated form: German Pilsner 27.6 °F, pale bock 26.5 °F, malt beer 28.5 °F) | Provenance unverified (ASBC PDF is members-only). Use, cite as a rule of thumb, cross-check |
| Ethanol-water freezing | Lange 1967 via Wikipedia ethanol data page: 2.5 wt% → −1 °C, 4.8 → −2, 6.8 → −3, 11.3 → −5, 13.78 → −6.1, 16.4 → −7.5, 18.8 → −9.4, 20.3 → −10.6, 22.11 → −12.2 | Verified |
| Sugar drinks | Goff (U. Guelph) sucrose depression table (g sucrose/100 g water → °C) + sucrose-equivalent factors (HFCS ×1.8, fructose ×1.9) | Verified |
| Wine | Purdue FS-54-W: 10% ABV → 25 °F, 12% → 23 °F, 14% → 21 °F | Verified; test anchors |
| Supercooling | Patents only (US 9,903,644; US 12,185,737: CO₂ release on opening can nucleate ice) | Warn qualitatively; no numbers |
| Beer serving temps | AHA table (from Mosher, *Tasting Beer*): light lager 33-40 °F, pilsner 38-45, cream/blonde 40-45, wheat 40-50, IPA/APA 45-50, stout/porter 45-55, strong lager / Belgian dubbel / cask 50-55, etc. Brewers Association disputes "stronger → warmer" | Verified; show both views in docs |
| Wine serving | Wine Spectator: sparkling/light white/rosé 40-50 °F, full white/light red 50-60, full red 60-65 | Verified |
| Soda, cider serving | Soda 34-38 °F (secondary only); cider none found | Mark as assumptions |
| Containers | Crown can specs: 355 mL 66×122.2 mm, 330 mL 66×115.2, 473 mL 66×157.2, 500 mL 66×168, 355 mL sleek 58×156.6; Al. Assoc. average can 13 g. Cary glass: 12 oz longneck 60.6×228.6 mm 193 g, 12 oz stubby 67.3×157.5 mm 177 g, 22 oz bomber 73.9×280.4 mm 358 g. 750 mL wine ≈75×300 mm ≈550 g; 2 L PET 110×315 mm ≈37.5 g | 500 mL PET dims and all wall thicknesses unsourced → assumptions |
| Prior art | Omni (Newton, no h/A/C published; presets fridge 4, freezer −18, ice 0, salt-ice −6 °C), IceCold (h reverse-engineered from Omni), MiniWebtool. No Python package exists | None publish validation against measurements |

## Approaches considered

1. **Closed-form Newton + hand-picked U presets** (the background doc's Level 1). Small and
   portable, but it is what Omni Calculator already does, it gets ice baths wrong by ~2× (ignores
   the liquid-side film), and it can't say when ice forms at the wall.
2. **Physics nodes with correlation-based heat transfer, one fitted placement factor** (chosen).
   Air and bath predictions come from physics; freezer placement is the one calibrated quantity;
   wet towel modeled physically. ~2-3× the code of (1).
3. **1-D radial / axisymmetric finite-volume solver** (what Butts & Murillo did). More fidelity
   than the data can check; deferred, possibly as an offline reference later.

Chosen: 2, because it makes testable predictions on data it was not fitted to, and the towel
question gets a mechanism instead of a lookup table.

## Model specification (goes into MODEL.md)

SI units internally (K or °C, s, kg, m). Conversions only at the API/CLI boundary.

**Nodes**
- Beverage bulk `T_b`: capacitance = m_bev·cp_bev + m_container·cp_container (thin walls lumped in).
- Container wall: massless, solved algebraically each step by balancing flux across inside film →
  wall conduction (k/t, matters for glass/PET) → outside film. Gives inner-wall temperature
  `T_wi` for the ice-at-the-wall warning.
- Wet towel (optional): explicit node with water mass m_w (liquid+ice), paper mass, and evaporated
  mass as states; enthalpy formulation so freezing holds the node at 0 °C until latent heat
  (334 J/g) is removed; towel in good contact with the outer wall.

**Heat transfer paths**
- Inside film (beverage → wall): natural convection, Churchill-Chu vertical plate/cylinder with
  liquid properties at film temperature. Use β(T) from a water density fit so internal convection
  weakens near the density maximum (~4 °C for water); Nu floored at its conduction limit. Beer's
  density-maximum shift is a documented approximation.
- Outside film, air environments: natural convection (Churchill-Chu vertical cylinder upright;
  Churchill-Chu horizontal cylinder lying down) combined with forced convection
  (Churchill-Bernstein crossflow) as Nu³ = Nu_n³ + Nu_f³; plus gray radiation
  h_r = εσ(T_s²+T∞²)(T_s+T∞) with ε by container finish (printed can, glass, PET).
- Outside film, liquid baths: natural convection in water/brine at bath temperature (stirred
  option adds forced convection).
- Towel evaporation/sublimation: Chilton-Colburn analogy, h_m = h_conv/(ρ_air·cp_air·Le^(2/3)),
  driving force = saturated vapor density at towel temperature (over water or ice) minus freezer
  air vapor density (default: saturated over ice at air temperature × configurable RH).
- Placement factor `f` multiplies the outside air-side h (convection + radiation). It absorbs
  shelf contact, crowding, view factor to frozen goods, and probe placement.

**Environments**: `Freezer(air_temp, airflow="restricted"|"typical"|"fan"|<m/s>, placement=f)`,
`Fridge(air_temp)`, `Ambient(air_temp)`, `IceBath()` (0 °C), `SaltIceBath(temp, default −10 °C)`,
`Cooler(ice water)`. Snow is out of scope for v0.1.

**Integrator**: pure-Python adaptive Dormand-Prince RK45 with fixed tolerances and event location
(target reached; inner wall reaches freezing point; bulk reaches freezing point; towel fully frozen
or dry). Deterministic so a TypeScript port can reproduce results. Constant-h runs must match the
closed-form Newton solution.

**Closed-form layer** (`newton.py`): t = τ·ln((T0−T∞)/(T−T∞)); τ from one reading; equivalent τ of
a full simulation, used to explain results ("your can behaves like τ = 86 min").

**Freezing point** (`freezing.py`): beer uses the brewing rule (ABV → ABW via density; original
extract from the style default or user input). Other drinks use Lange ethanol-water interpolation
plus Goff sucrose-equivalent depression from °Brix (sweetener type selectable). Tests check: the
two methods agree within 0.5 °C on typical beers, the patent Table 1 beer values, and Purdue's wine
values within 1 °F. Warnings use a 1 °C safety margin above the computed freezing point. Output used for: "can this environment freeze it?", time until the bulk
reaches its freezing point (fast-case), time until the inner wall does. Docs note supercooling: a
drink can sit below its freezing point and freeze when opened or bumped, so a predicted freezing
time is never presented as a safe deadline.

**Calibration and fitting**
- Placement presets: each preset gets a nominal air speed (restricted = 0 m/s, B&M's lidded bin;
  typical/low ≈ 0.3 m/s; fan ≈ 2.5 m/s; labeled assumptions the builder may revise with a cited
  household-freezer air-speed source). Then fit one `f` per preset to the matching Butts & Murillo
  *unwrapped* time only, using their bottle geometry (5.785 cm beer diameter, 0.215 cm glass) and
  −21.1 °C air. Report the fitted `f` values; near 1 means the physics alone explains that setup.
- `f` scales convection and radiation, and the towel's mass-transfer coefficient h_m is derived
  from the scaled convection coefficient (my call: the analogy holds for whatever boundary layer
  is really there). The towel docs page also reports the result with unscaled h_m as a
  sensitivity check.
- Out-of-sample checks: B&M *wrapped* runs (tests the towel model); SINTEF freezer can (different
  freezer, "typical" preset); SINTEF baths and fridge and Schulze Grachtrup runs (no fitting).
- User calibration: `calibrate(container, start, freezer_temp, elapsed, measured)` solves for `f`
  by bisection on the full model; profiles saved as JSON (path given by the user, or
  `~/.config/beverage-chill/profiles.json`).

**Ranges**: typical = preset `f`; range = the preset's `f` bounds (unknown airflow spans
restricted..fan). Called a sensitivity range, not a prediction interval. No Monte Carlo in v0.1.
"Check at" = low end of the range, rounded down to 5 min.

**Default target**: when no target is given, use the lower bound of the style's serving range
(AHA: serve a few degrees colder than target because the drink warms in the glass). Drinks with no
sourced range require an explicit target or use a labeled assumption.

## Package layout

```
beverage-chill/
├── pyproject.toml        # hatchling; uv dependency-groups; ruff; mypy strict; pytest (pitchphys pattern)
├── README.md  LICENSE (MIT)  CHANGELOG.md  CITATION.cff  CLAUDE.md  MODEL.md
├── .gitignore            # must include *.local.md (keeps background-information.local.md out of the public repo)
├── mkdocs.yml  docs/     # quickstart, CLI, model, validation, wet towel, freezing & safety, serving temps, API
├── .github/workflows/ci.yml   # ruff, mypy, pytest on 3.11-3.13
├── src/beverage_chill/
│   ├── __init__.py       # estimate, simulate, compare_methods, towel_effect, calibrate, freezing_point, serving_range
│   ├── units.py          # °F/°C/K, fl oz/mL, parse "70F", "12oz", "30m"
│   ├── properties.py     # air, water/ethanol-water, brine props vs T; psat over water and ice; latent heats
│   ├── correlations.py   # Churchill-Chu (vertical, horizontal), Churchill-Bernstein, mixing rule, h_rad, Chilton-Colburn
│   ├── containers.py  beverages.py  serving.py  environments.py
│   ├── model.py          # node RHS, massless-wall solve, towel enthalpy node
│   ├── integrate.py      # Dormand-Prince RK45 + events
│   ├── newton.py  freezing.py  calibration.py
│   ├── estimate.py       # ChillEstimate: minutes, range, check_at, freezing info, warnings, curve
│   ├── cli.py            # argparse; subcommands time (default), compare, towel, calibrate, styles, containers; --json, --units
│   ├── plot.py           # optional, needs [viz] (matplotlib)
│   └── data/             # containers.json, beverages.json (style, ABV, extract, serving range, source),
│                         # materials.json, placement_presets.json, published_results.json (derived values + citations)
├── scripts/
│   ├── fetch_published_data.py   # downloads SINTEF CSVs to a gitignored cache (no redistribution of raw files)
│   ├── fit_placement.py          # writes placement_presets.json from B&M unwrapped
│   ├── validate.py               # writes docs/validation.md table + figure
│   └── make_golden.py            # writes tests/golden/*.json for regression + a future TS port
└── tests/                # units, properties, correlations (textbook worked examples), newton limit,
                          # energy balance, monotonicity, freezing point vs tabulated data, towel limits
                          # (zero water → no towel), validation regression, golden vectors, CLI
```

Core dependencies: none (stdlib only). Extras: `viz` (matplotlib), `docs` (mkdocs-material,
mkdocstrings). Dev group: pytest, ruff, mypy. Python ≥ 3.11.

## CLI sketch

```
$ beverage-chill can-12oz --style ipa --from 70F --freezer 0F
IPA, 12 oz can: 70°F → 48°F (IPA serving range 45-50°F), freezer 0°F, airflow unknown
  Ready in about 40 min (range 25-65 min). First check at 25 min.
  Freezes near 28°F. This freezer can freeze it; ice can start at the wall before the center.
  Faster: ice water ~14 min, salt + ice ~5 min.
$ beverage-chill towel bottle-12oz --freezer -6F     # with/without towel at each airflow, with caveats
$ beverage-chill calibrate can-12oz --from 70F --freezer 0F --after 30m --measured 50F --save home
$ beverage-chill can-12oz --profile home ...
```
(Numbers above are illustrative, not model output.)

## Build order (TDD per module)

1. Scaffold: git init on `main`, pyproject, .gitignore (with `*.local.md`), CI, empty package, CLAUDE.md.
2. `units`, `properties`, `correlations` with tests against textbook worked examples.
3. `containers`, `beverages`, `serving`, `freezing` data + tests. Research is done except: original
   extract per beer style (builder converts BJCP style-guideline OG ranges to °P), emissivities
   (cite a heat-transfer text table, e.g. Incropera App. A), container wall thicknesses and 500 mL
   PET dimensions (labeled assumptions).
4. `integrate` + `model` (beverage + massless wall; air and bath environments) + `newton`; tests:
   constant-h matches closed form, energy balance, monotonic cooling, target ≤ medium temp is
   reported as unreachable.
5. `fit_placement.py` on B&M unwrapped → `placement_presets.json`; `validate.py` against SINTEF and
   Schulze Grachtrup; validation page.
6. Towel node. **Decided: towel inputs are fixed before any comparison** (default towel water mass
   from a cited or stated value for a wrung-out paper towel; freezer air humidity = saturated over
   ice at air temperature unless a source says otherwise). Commit those defaults, then compare to
   B&M wrapped runs with no tuning. The wet-towel docs page and `towel` command show the model
   prediction (marked experimental) next to B&M's measured times, and say plainly where they
   disagree (e.g., a fan-case benefit B&M didn't see, with their ±9 min spread there). Note for
   the builder: in B&M's 70→45 °F range the wall stays near beverage temperature, so the towel
   should not freeze before the target; its latent-heat penalty mainly affects long stays and the
   freeze-risk times.
7. `estimate`, `compare_methods`, `towel_effect`, `calibrate`, CLI, `--json`.
8. MODEL.md, README, docs site, golden vectors, CHANGELOG, CITATION.cff.

Pushing to GitHub, enabling GitHub Pages, and publishing to PyPI happen only when John says so.

After approval: save this design to `docs/superpowers/specs/2026-12-17-beverage-chill-design.md`
in the repo, then expand it into a task-by-task implementation plan (writing-plans) and build
test-first.

## Left to the builder

Exact property fits (air, water, brine), emissivity values with sources, bottle neck/shoulder
geometry approximation, default towel water mass (cite a measured damp paper towel value or state
the assumption), RK45 tolerances, preset `f` bounds, CLI wording. Every constant in `data/` carries
a source or is marked as an assumption.

## Optional future work (not v0.1)

- **Own experiments**, if John gets a multi-channel thermocouple logger and has time: water-filled
  can/bottle, 2×2×2 factorial (container × airflow × towel) with replicates, randomized order,
  logged freezer air temperature, towel water mass weighed before/after. Would add an experiment
  data schema and least-squares fitting to full time series (`[fit]` extra with scipy).
- TypeScript port + calculator page on john-hodge.com, checked against `tests/golden/`.
- Monte Carlo prediction intervals once there is enough data to calibrate them.
- 1-D radial finite-volume reference solver; spinning-can-in-ice mode; snow; multiple drinks.

## Verification

- `uv run pytest`, `uv run ruff check .`, `uv run mypy` all clean.
- `uv run python scripts/validate.py` prints the predicted-vs-measured table; report the actual
  errors (fitted and out-of-sample separately) in docs/validation.md without tuning tolerances to
  hide misses. Regression tests lock current errors.
- Run the CLI end to end: `uv run beverage-chill can-12oz --from 70F --freezer 0F`,
  `... towel ...`, `... calibrate ...` then `--profile`, and `--json` output.
- `uv run mkdocs build --strict` succeeds.
- Run John's slopscore on README.md, MODEL.md and docs/ to catch AI-slop prose (per CLAUDE.md).
- Confirm `git status` shows `background-information.local.md` ignored.
