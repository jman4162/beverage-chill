# beverage-chill v0.1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A stdlib-only Python package and CLI that predicts how long a beverage takes to chill
(freezer, fridge, ice bath, salt-ice bath), warns about freezing, models the wet-towel trick
physically, and reports its error against published measurements.

**Architecture:** Lumped beverage node + massless container wall solved algebraically each step +
optional wet-towel enthalpy node, integrated with a pure-Python Dormand-Prince RK45. Heat-transfer
coefficients come from textbook correlations; freezer placement is the only fitted quantity
(one factor per airflow preset, fitted to Butts & Murillo unwrapped runs). Everything else is
validated out of sample.

**Tech Stack:** Python ≥ 3.11 (stdlib only at runtime), hatchling, uv, pytest, ruff, mypy strict,
mkdocs-material + mkdocstrings, optional matplotlib.

**Spec:** `docs/superpowers/specs/2026-12-17-beverage-chill-design.md`

## Global Constraints

- Python `>=3.11`; runtime `dependencies = []`; extras `viz = ["matplotlib>=3.8"]`,
  `docs = ["mkdocs-material>=9.5", "mkdocstrings[python]>=0.24"]`; dev group
  `pytest>=8`, `ruff>=0.6`, `mypy>=1.10`.
- Build: hatchling, src layout, JSON files under `src/beverage_chill/data/` shipped in the wheel.
- SI units internally (°C for temperatures in the API, s, kg, m, W). °F, fl oz and minutes only in
  `units.py`, CLI and display strings.
- ruff line-length 100, target py311, lint select `["E","F","I","B","UP","N","SIM","RUF"]`, ignore
  `["E501","RUF001","RUF002","RUF003"]`; physics modules may ignore `N803`, `N806`.
- mypy `strict = true` on `src`.
- Every numeric constant in `data/*.json` carries a `source` string or an `assumption` string.
- License MIT, author John Hodge. CLI command `beverage-chill`.
- Prose (README, MODEL.md, docs, docstrings, commits): no AI-slop vocabulary (delve, crucial,
  pivotal, robust, seamless, leverage, showcase, underscore, tapestry, vibrant), no puffery, no
  gratuitous em-dashes.
- Commits end with
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` and
  `Claude-Session: https://claude.ai/code/session_01BnuqRR4oat2hSgXt7oQwyb`.
- Never push, enable GitHub Pages, or publish to PyPI.
- Towel model inputs are fixed before comparing to Butts & Murillo wrapped runs; never tuned.
- Validation tolerances are never loosened to hide a miss; regression tests lock the current error.

## Review Focus

1. Negative temperatures on the command line (`--freezer -6F`) are parsed as values, not as
   unknown options. Test in Task 14.
2. A target at or below the cooling medium's temperature (ice bath to 32 °F, fridge to below its
   own temperature) returns "unreachable" immediately and never hangs. Test in Task 12.
3. Start temperature at or below the target returns 0 minutes with an "already cold" warning;
   start at or below the freezing point raises `ValueError`. Test in Task 12.
4. Unknown container or style ids raise `UnknownIdError` naming close matches; the CLI prints it
   and exits 2 without a traceback. Tests in Tasks 5 and 14.
5. A towel in a liquid bath, or a drink stronger than the ethanol table (> 22.11 % w/w), raises a
   clear `ValueError`. Tests in Tasks 6 and 11.

---

### Task 1: Scaffold

**Files:**
- Create: `pyproject.toml`, `LICENSE`, `README.md` (stub: one paragraph + install), `CLAUDE.md`,
  `.github/workflows/ci.yml`, `src/beverage_chill/__init__.py`, `src/beverage_chill/py.typed`,
  `tests/test_smoke.py`
- Test: `tests/test_smoke.py`

**Interfaces:**
- Produces: `beverage_chill.__version__ == "0.1.0"`.

- [ ] **Step 1: Write the failing test**

```python
import beverage_chill

def test_version():
    assert beverage_chill.__version__ == "0.1.0"
```

- [ ] **Step 2: Run** `uv run pytest tests/test_smoke.py -q` → FAIL (no package).
- [ ] **Step 3: Create** pyproject per Global Constraints (`[project.scripts] beverage-chill =
  "beverage_chill.cli:main"`, `[tool.hatch.build.targets.wheel] packages = ["src/beverage_chill"]`,
  `[tool.uv] default-groups = ["dev"]`, pytest `testpaths=["tests"]`, `addopts="-q --strict-markers"`).
  CI: matrix 3.11/3.12/3.13 with `astral-sh/setup-uv`, steps `uv sync`, `uv run ruff check .`,
  `uv run ruff format --check .`, `uv run mypy`, `uv run pytest`. CLAUDE.md: point to the spec and
  this plan, list the commands, restate the units and sourcing rules. Add a placeholder `cli.py`
  with `def main(argv: list[str] | None = None) -> int: return 0` so the entry point resolves.
- [ ] **Step 4: Run** `uv sync && uv run pytest -q && uv run ruff check . && uv run mypy` → all pass.
- [ ] **Step 5: Commit** "Scaffold package, tooling and CI".

---

### Task 2: Units and parsing

**Files:** Create `src/beverage_chill/units.py`; Test `tests/test_units.py`

**Interfaces:**
- Produces: `f_to_c(f: float) -> float`, `c_to_f(c: float) -> float`, `floz_to_ml(oz: float) ->
  float` (1 US fl oz = 29.5735295625 mL), `ml_to_floz(ml: float) -> float`,
  `parse_temperature(text: str, default_unit: str = "F") -> float` (returns °C; accepts `70F`,
  `70 °F`, `21c`, `-6F`, `294K`, bare numbers use `default_unit`), `parse_duration(text: str) ->
  float` (seconds; `30m`, `1h`, `1h30m`, `90s`, bare number = minutes),
  `format_temperature(c: float, units: str) -> str` (`"45°F"` / `"7.2°C"`, F rounded to integer,
  C to 0.1).

- [ ] **Step 1: Tests**

```python
import pytest
from beverage_chill.units import *

def test_conversions():
    assert f_to_c(32) == 0 and f_to_c(212) == pytest.approx(100)
    assert c_to_f(-40) == pytest.approx(-40)
    assert floz_to_ml(12) == pytest.approx(354.88, abs=0.01)

@pytest.mark.parametrize("text,unit,expected", [
    ("70F", "F", 21.111), ("70 °F", "C", 21.111), ("21c", "F", 21.0), ("-6F", "F", -21.111),
    ("273.15K", "F", 0.0), ("70", "F", 21.111), ("21", "C", 21.0)])
def test_parse_temperature(text, unit, expected):
    assert parse_temperature(text, unit) == pytest.approx(expected, abs=1e-3)

@pytest.mark.parametrize("text", ["", "warm", "70X", "--5F"])
def test_parse_temperature_rejects(text):
    with pytest.raises(ValueError):
        parse_temperature(text)

@pytest.mark.parametrize("text,s", [("30m", 1800), ("1h", 3600), ("1h30m", 5400), ("90s", 90), ("45", 2700)])
def test_parse_duration(text, s):
    assert parse_duration(text) == s

def test_format():
    assert format_temperature(7.2222, "F") == "45°F"
    assert format_temperature(7.2222, "C") == "7.2°C"
```

- [ ] **Step 2: Run** → FAIL. **Step 3: Implement** (regex-based parsers). **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** "Add unit conversion and parsing".

---

### Task 3: Fluid and phase-change properties

**Files:** Create `src/beverage_chill/properties.py`; Test `tests/test_properties.py`

**Interfaces:**
- Produces (all temperatures °C, SI out):
  - `@dataclass(frozen=True) class FluidProps: rho: float; cp: float; k: float; nu: float;
    alpha: float; pr: float; beta: float` (beta is |β|, never negative)
  - `air_props(t_c: float) -> FluidProps`: ρ = 101325/(287.05·T_K); Sutherland μ =
    1.716e-5·(T/273.15)^1.5·(383.55)/(T+110.4); k = 0.0241·(T/273.15)^1.5·(467.15)/(T+194.0);
    cp = 1006; β = 1/T_K.
  - `water_density(t_c: float) -> float`: ρ = 1000·(1 − (T+288.9414)/(508929.2·(T+68.12963))·(T−3.9863)²)
  - `water_props(t_c: float) -> FluidProps`: μ = 2.414e-5·10^(247.8/(T_K−140)); k = 0.561 +
    0.00190·T − 8e-6·T²; cp = 4186; β = |dρ/dT|/ρ by central difference (±0.01 K) of
    `water_density`, floored at 1e-6. Evaluate at max(t_c, −5).
  - `brine_props(t_c: float) -> FluidProps`: constants ρ=1150, cp=3300, k=0.52, μ=3.0e-3,
    β=3.5e-4 (assumption: ~20 wt% NaCl near −10 °C; documented in MODEL.md).
  - `vapor_density_water(t_c) -> float`, `vapor_density_ice(t_c) -> float` (kg/m³) from Buck
    1981: e_w = 611.21·exp((18.678 − T/234.5)·T/(257.14+T)), e_i = 611.15·exp((23.036 −
    T/333.7)·T/(279.82+T)); ρ_v = e·0.018015/(8.314462·T_K).
  - `latent_vaporization(t_c) -> float` = 2.501e6 − 2361·T; `LATENT_FUSION = 333.55e3`;
    `CP_ICE = 2050.0`; `CP_WATER = 4186.0`.
  - `vapor_diffusivity(t_c) -> float` = 2.26e-5·(T_K/273.15)^1.81 (assumption, cite Marrero &
    Mason form); `lewis_number(t_c) -> float` = α_air / D.

- [ ] **Step 1: Tests** (reference values: Incropera Table A.4 air; standard water data; WMO)

```python
def test_air_matches_incropera():
    a = air_props(26.85)          # 300 K
    assert a.k == pytest.approx(0.0263, rel=0.03)
    assert a.nu == pytest.approx(15.89e-6, rel=0.03)
    assert a.pr == pytest.approx(0.707, rel=0.03)
    b = air_props(-23.15)         # 250 K
    assert b.k == pytest.approx(0.0223, rel=0.03) and b.nu == pytest.approx(11.44e-6, rel=0.03)

def test_water_density_maximum_near_4c():
    assert water_density(3.9863) == pytest.approx(1000.0)
    assert water_density(20) == pytest.approx(998.2, abs=0.1)
    assert water_props(3.9863).beta < 1e-5 < water_props(15).beta

def test_water_viscosity_and_k():
    w = water_props(20)
    assert w.nu * w.rho == pytest.approx(1.002e-3, rel=0.02)
    assert w.k == pytest.approx(0.598, rel=0.02)

def test_saturation():
    assert vapor_density_water(20) == pytest.approx(0.01729, rel=0.02)   # 2339 Pa
    assert vapor_density_ice(-10) < vapor_density_water(-10)

def test_lewis_number_air_water_vapor():
    assert 0.75 < lewis_number(-10) < 0.95
```

- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** "Add air, water, brine and vapor properties".

---

### Task 4: Heat-transfer correlations

**Files:** Create `src/beverage_chill/correlations.py`; Test `tests/test_correlations.py`

**Interfaces:**
- Produces:
  - `rayleigh(beta: float, delta_t: float, length: float, props: FluidProps) -> float`
    (g = 9.81, uses |delta_t|)
  - `nu_vertical(ra: float, pr: float) -> float`: Churchill-Chu
    {0.825 + 0.387·Ra^(1/6)/[1+(0.492/Pr)^(9/16)]^(8/27)}²
  - `nu_horizontal_cylinder(ra_d: float, pr: float) -> float`: Churchill-Chu
    {0.60 + 0.387·Ra^(1/6)/[1+(0.559/Pr)^(9/16)]^(8/27)}²
  - `nu_crossflow(re_d: float, pr: float) -> float`: Churchill-Bernstein
    0.3 + 0.62·Re^½·Pr^⅓/[1+(0.4/Pr)^⅔]^¼·[1+(Re/282000)^(5/8)]^(4/5)
  - `combine_h(h_natural: float, h_forced: float) -> float` = (h_n³ + h_f³)^(1/3)
  - `h_radiation(t_surface_c: float, t_surround_c: float, emissivity: float) -> float`
  - `h_mass(h_conv: float, air: FluidProps, lewis: float) -> float` = h/(ρ·cp·Le^(2/3))

- [ ] **Step 1: Tests**

```python
def test_limits():
    assert nu_vertical(0.0, 0.71) == pytest.approx(0.825**2)
    assert nu_crossflow(0.0, 0.71) == pytest.approx(0.3)

def test_vertical_vs_mcadams():           # independent correlations agree within 20 %
    assert nu_vertical(1e6, 0.71) == pytest.approx(0.59 * 1e6**0.25, rel=0.2)
    assert nu_vertical(1e10, 0.71) == pytest.approx(0.1 * 1e10**(1/3), rel=0.2)

def test_horizontal_vs_morgan():
    assert nu_horizontal_cylinder(1e6, 0.71) == pytest.approx(0.48 * 1e6**0.25, rel=0.1)

def test_crossflow_vs_hilpert():
    assert nu_crossflow(1e4, 0.71) == pytest.approx(0.193 * 1e4**0.618 * 0.71**(1/3), rel=0.1)

def test_radiation_and_combine():
    assert h_radiation(5, -20, 0.9) == pytest.approx(0.9 * 5.670374e-8 * (278.15**2 + 253.15**2) * (531.3), rel=1e-6)
    assert combine_h(3.0, 4.0) == pytest.approx(91 ** (1/3))
```

- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** "Add natural, forced and radiative heat-transfer correlations".

---

### Task 5: Containers, materials, beverages, serving temperatures

**Files:**
- Create: `src/beverage_chill/data/containers.json`, `materials.json`, `beverages.json`,
  `src/beverage_chill/_data.py` (JSON loading via `importlib.resources`, `UnknownIdError`),
  `containers.py`, `beverages.py`, `serving.py`
- Test: `tests/test_catalog.py`

**Interfaces:**
- Produces:
  - `class UnknownIdError(KeyError)` with message `unknown <kind> 'x'; did you mean: a, b?`
    (difflib.get_close_matches, n=3, cutoff 0.5).
  - `@dataclass(frozen=True) class Material: id: str; k: float; cp: float; source: str`;
    `get_material(id) -> Material`. Entries: aluminum (k 160 alloy 3004, cp 900), glass
    (soda-lime k 1.0, cp 840), pet (k 0.2, cp 1200), paper (cp 1340).
  - `@dataclass(frozen=True) class Container: id, label: str; volume_ml: float; material: str;
    outer_diameter_mm: float; height_mm: float; empty_mass_g: float; wall_thickness_mm: float;
    emissivity: float; metal_lid: bool; sources: tuple[str, ...]; assumptions: tuple[str, ...]`
    with methods `inner_diameter_m() -> float`, `liquid_height_m() -> float`
    (V / (π r_i²)), `side_area_m2() -> float` (π·D_o·H_liq), `heat_transfer_area_m2() -> float`
    (side + bottom π D_o²/4 + top π D_o²/4 if `metal_lid`), `wall_resistance_area() -> float`
    (t/k, m²K/W).
  - `get_container(id) -> Container`, `list_containers() -> list[Container]`.
  - `@dataclass(frozen=True) class Beverage: id, label, category: str; abv_pct: float;
    original_gravity: float | None; solids_pct: float; sweetener: str | None; carbonated: bool;
    serving_f: tuple[float, float] | None; serving_source: str | None;
    serving_is_assumption: bool; sources: tuple[str, ...]` with methods
    `original_extract_plato() -> float | None` (cubic: −616.868 + 1111.14·SG − 630.272·SG² +
    135.997·SG³), `abw_pct() -> float` (ABV·789.24/ρ0 with ρ0 = 998 − 1.3·ABV),
    `dissolved_solids_pct() -> float` (beer: Balling real extract OE − 2.0665·ABW, floored at 0;
    others: `solids_pct`), `density() -> float` (998 − 1.3·ABV + 3.9·solids),
    `cp() -> float` (4186·(1 − w_s) + 1250·w_s, w_s = solids/100), `mass_kg(volume_ml) -> float`.
  - `get_beverage(id) -> Beverage`, `list_beverages() -> list[Beverage]`.
  - `serving_range_c(b: Beverage) -> tuple[float, float] | None`;
    `default_target_c(b: Beverage) -> tuple[float, str]` → (lower bound °C, label such as
    `"IPA serving range 45-50°F (AHA)"` or `"assumed range ... (no published source)"`);
    raises `ValueError` if `serving_f is None`.

Data to enter (values from the spec's research tables; BJCP 2021 vital-statistics midpoints for
ABV and OG):

| id | ABV | OG | serving °F | source |
|---|---|---|---|---|
| american-light-lager | 3.5 | 1.034 | 33-40 | AHA |
| american-lager | 4.75 | 1.045 | 33-40 | AHA (mainstream light lagers) |
| pilsner | 4.8 | 1.047 | 38-45 | AHA |
| blonde-ale | 4.65 | 1.046 | 40-45 | AHA |
| wheat | 5.0 | 1.0485 | 40-50 | AHA |
| pale-ale | 5.35 | 1.0525 | 45-50 | AHA |
| ipa | 6.5 | 1.063 | 45-50 | AHA |
| dark-lager | 5.05 | 1.052 | 45-50 | AHA |
| nitro-stout | 4.25 | 1.040 | 40-45 | AHA |
| stout | 6.0 | 1.0625 | 45-55 | AHA |
| porter | 5.65 | 1.060 | 45-55 | AHA |
| belgian-tripel | 8.5 | 1.080 | 40-45 | AHA |
| belgian-dubbel | 6.8 | 1.0685 | 50-55 | AHA |
| doppelbock | 8.5 | 1.092 | 50-55 | AHA (strong lagers) |
| na-beer | 0.4 | 1.030 | 38-45 assumption | none |
| cider | 6.0, solids 2.0 | – | 40-50 assumption | none |
| hard-seltzer | 5.0, solids 0.5 | – | 35-40 assumption | none |
| cola | 0, 10.6 Brix hfcs | – | 34-38 assumption (secondary sources) | |
| water / sparkling-water | 0 | – | 40-50 assumption | |
| wine-sparkling | 12, solids 2.5 | – | 40-50 | Wine Spectator |
| wine-white | 12.5, 2.5 | – | 40-50 | Wine Spectator (light whites) |
| wine-white-full | 13.5, 2.5 | – | 50-60 | Wine Spectator |
| wine-red-light | 12.5, 2.5 | – | 50-60 | Wine Spectator |
| wine-red | 14, 2.5 | – | 60-65 | Wine Spectator |

Beers, cider, seltzer, cola, sparkling water and sparkling wine are `carbonated: true`.

Containers: can-12oz (355, 66×122.2, 13 g, Crown + Aluminum Association), can-12oz-sleek
(355, 58×156.6), can-16oz (473, 66×157.2), can-330ml (330, 66×115.2), can-500ml (500, 66×168),
bottle-12oz (355, 60.6×228.6, 193 g, Cary), bottle-12oz-stubby (355, 67.3×157.5, 177 g),
bottle-22oz (650, 73.9×280.4, 358 g), bottle-wine (750, 75×300, 550 g), pet-500ml (500, 65×205,
24 g, assumption), pet-2l (2000, 110×315, 37.5 g). Wall thickness assumptions: aluminum 0.1 mm,
glass 2.5 mm (750 mL wine 3.5 mm), PET 0.3 mm. Emissivity assumptions: printed can 0.75 (coated
side, bare base), glass 0.90, PET 0.90. Non-Crown can masses are assumptions scaled by area.

- [ ] **Step 1: Tests**

```python
def test_every_entry_is_sourced():
    for c in list_containers():
        assert c.sources or c.assumptions
    for b in list_beverages():
        assert b.sources or b.serving_is_assumption

def test_can_geometry():
    c = get_container("can-12oz")
    assert c.liquid_height_m() == pytest.approx(0.104, rel=0.03)
    assert c.heat_transfer_area_m2() == pytest.approx(0.0284, rel=0.05)
    for c in list_containers():
        assert c.liquid_height_m() < c.height_mm / 1000

def test_unknown_id_suggests():
    with pytest.raises(UnknownIdError, match="can-12oz"):
        get_container("can-12-oz")

def test_beer_composition():
    p = get_beverage("pilsner")
    assert p.original_extract_plato() == pytest.approx(11.7, abs=0.2)
    assert p.dissolved_solids_pct() == pytest.approx(3.9, abs=0.3)
    assert 1003 < p.density() < 1012 and 4000 < p.cp() < 4120

def test_default_target_is_lower_bound():
    t, label = default_target_c(get_beverage("ipa"))
    assert t == pytest.approx(f_to_c(45)) and "AHA" in label
    assert "assum" in default_target_c(get_beverage("cider"))[1]
```

- [ ] **Step 2: Run** → FAIL. **Step 3: Implement and enter data.** **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** "Add container, beverage and serving-temperature catalogs".

---

### Task 6: Freezing point

**Files:** Create `src/beverage_chill/freezing.py`; Test `tests/test_freezing.py`

**Interfaces:**
- Consumes: `Beverage` (Task 5).
- Produces:
  - `ethanol_water_freezing_c(ethanol_wt_pct: float) -> float`: linear interpolation of Lange
    1967 points (0, 0), (2.5, −1), (4.8, −2), (6.8, −3), (11.3, −5), (13.78, −6.1), (16.4, −7.5),
    (18.8, −9.4), (20.3, −10.6), (22.11, −12.2); `ValueError` above 22.11 ("spirits are outside
    the supported range").
  - `sucrose_depression_c(g_per_100g_water: float) -> float`: Goff table (0,0), (6,0.35),
    (9,0.53), (12,0.72), (15,0.90), (18,1.10), (21,1.29), (24,1.47); linear extrapolation beyond
    24 from the last two points.
  - `SUCROSE_EQUIVALENT = {"sucrose": 1.0, "hfcs": 1.8, "fructose": 1.9, "extract": 1.0}`
    (extract factor is an assumption); `CO2_DEPRESSION_C = 0.2` (≈5 g/L dissolved CO₂ × Kf 1.86).
  - `beer_rule_freezing_c(abw_pct: float, original_extract_plato: float) -> float` =
    −(0.42·A + 0.04·E + 0.2)
  - `colligative_freezing_c(b: Beverage) -> float`: ethanol table at ABW (expressed per solution
    mass) + sucrose-equivalent solids per 100 g water + CO₂ if carbonated.
  - `@dataclass(frozen=True) class FreezingPoint: celsius: float; method: str; note: str`
  - `freezing_point(b: Beverage) -> FreezingPoint`: beer with OG → brewing rule; else colligative.
  - `FREEZE_MARGIN_C = 1.0`.

- [ ] **Step 1: Tests**

```python
def test_tables():
    assert ethanol_water_freezing_c(0) == 0 and ethanol_water_freezing_c(4.8) == -2
    assert ethanol_water_freezing_c(3.65) == pytest.approx(-1.5)
    assert sucrose_depression_c(12) == pytest.approx(0.72)
    with pytest.raises(ValueError, match="spirits"):
        ethanol_water_freezing_c(30)

def test_beer_rule_matches_patent_table():   # US 9,903,644 Table 1
    assert c_to_f(beer_rule_freezing_c(4.0, 11.5)) == pytest.approx(27.6, abs=0.5)
    assert c_to_f(beer_rule_freezing_c(5.5, 16.5)) == pytest.approx(26.5, abs=0.5)

def test_methods_agree_for_every_beer_style():
    for b in list_beverages():
        if b.category == "beer" and b.original_gravity:
            assert abs(beer_rule_freezing_c(b.abw_pct(), b.original_extract_plato())
                       - colligative_freezing_c(b)) <= 0.5

@pytest.mark.parametrize("abv,purdue_f", [(10, 25), (12, 23), (14, 21)])
def test_wine_against_purdue(abv, purdue_f):
    wine = replace(get_beverage("wine-white"), abv_pct=abv)
    assert c_to_f(freezing_point(wine).celsius) == pytest.approx(purdue_f, abs=2.0)
```

Note: the spec asked for ±1 °F on Purdue. Ethanol + sugar alone ignores glycerol and acids, and a
planning check put the 14 % case ~1.8 °F warm; the test uses ±2.0 °F and MODEL.md states the bias
(the 1 °C warning margin covers it). Report this deviation to John at the end.

- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** "Add freezing-point estimates for beer, wine and sweet drinks".

---

### Task 7: Integrator and closed-form Newton layer

**Files:** Create `src/beverage_chill/integrate.py`, `src/beverage_chill/newton.py`;
Test `tests/test_integrate.py`, `tests/test_newton.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class Event: name: str; func: Callable[[float, Sequence[float]],
    float]; direction: int = -1; terminal: bool = False` (direction −1 = crosses from + to −)
  - `@dataclass(frozen=True) class Solution: t: tuple[float, ...]; y: tuple[tuple[float, ...],
    ...]; events: dict[str, float]; terminated_by: str | None`
  - `solve(rhs: Callable[[float, Sequence[float]], list[float]], y0: Sequence[float], t_end:
    float, *, events: Sequence[Event] = (), rtol: float = 1e-6, atol: float | Sequence[float] =
    1e-6, first_step: float = 1.0, max_step: float = 60.0) -> Solution`
  - `newton_time_s(t0_c, target_c, medium_c, tau_s) -> float` (0 if t0 ≤ target; `math.inf` if
    target ≤ medium), `newton_temperature_c(t_s, t0_c, medium_c, tau_s) -> float`,
    `tau_from_reading(t0_c, medium_c, elapsed_s, measured_c) -> float` (`ValueError` unless
    medium < measured < t0), `equivalent_tau_s(t_target_s, t0_c, target_c, medium_c) -> float`.

Algorithm (not determined by the signature): Dormand-Prince 5(4) tableau, FSAL; error norm =
RMS over components of err_i/(atol_i + rtol·max(|y_i|, |y_new_i|)); accept if ≤ 1; next step =
h·min(5, max(0.2, 0.9·err^(−1/5))), capped by `max_step` and by `t_end`. Events: record first
crossing per name in the requested direction; locate by 50-iteration bisection on τ ∈ [t_n,
t_{n+1}] using one DP step of size τ from (t_n, y_n); on a terminal event, append the located
state and stop. Store every accepted step.

- [ ] **Step 1: Tests**

```python
def newton_rhs(t, y):  return [-(y[0] + 18.0) / 3000.0]

def test_matches_closed_form():
    sol = solve(newton_rhs, [21.0], 3600.0)
    assert sol.y[-1][0] == pytest.approx(newton_temperature_c(3600, 21, -18, 3000), rel=1e-6)

def test_event_location():
    ev = Event("target", lambda t, y: y[0] - 5.0, terminal=True)
    sol = solve(newton_rhs, [21.0], 1e5, events=[ev])
    assert sol.events["target"] == pytest.approx(newton_time_s(21, 5, -18, 3000), abs=0.01)
    assert sol.terminated_by == "target"

def test_oscillator():
    sol = solve(lambda t, y: [y[1], -y[0]], [1.0, 0.0], 10.0, rtol=1e-9, atol=1e-12, max_step=0.5)
    assert sol.y[-1][0] == pytest.approx(math.cos(10.0), abs=1e-6)

def test_newton_edges():
    assert newton_time_s(4, 5, -18, 3000) == 0
    assert newton_time_s(21, 0, 0, 3000) == math.inf
    tau = tau_from_reading(21, -18, 1800, newton_temperature_c(1800, 21, -18, 2500))
    assert tau == pytest.approx(2500)
    with pytest.raises(ValueError):
        tau_from_reading(21, -18, 1800, -20)
```

- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** "Add Dormand-Prince integrator and closed-form Newton cooling".

---

### Task 8: Environments and the thermal model (no towel)

**Files:** Create `src/beverage_chill/environments.py`, `src/beverage_chill/model.py`,
`src/beverage_chill/data/placement_presets.json` (placeholders: restricted 0 m/s, typical 0.3,
fan 2.5, all `placement_factor: 1.0`, `range_factor: 0.25`, `"fitted": false`);
Test `tests/test_model.py`

**Interfaces:**
- Consumes: Tasks 3-7.
- Produces:
  - `@dataclass(frozen=True) class PlacementPreset: name: str; air_speed_m_s: float;
    placement_factor: float; range_factor: float; fitted: bool; note: str`;
    `load_presets() -> dict[str, PlacementPreset]`.
  - `@dataclass(frozen=True) class AirEnvironment: kind: str ("freezer"|"fridge"|"ambient");
    air_temp_c: float; air_speed_m_s: float; placement_factor: float; airflow: str
    ("unknown"|"restricted"|"typical"|"fan"|"custom"|"calibrated"); range_factor: float;
    relative_humidity: float = 1.0`
  - `@dataclass(frozen=True) class LiquidBath: kind: str ("ice-water"|"salt-ice"); temp_c:
    float; liquid: str ("water"|"brine"); stirred_m_s: float = 0.0; range_factor: float = 0.2`
  - `Environment = AirEnvironment | LiquidBath`; `medium_temp_c(env) -> float`;
    `describe(env, units: str) -> str`.
  - `freezer(air_temp_c: float = -18.0, airflow: str | float = "unknown", placement_factor:
    float | None = None) -> AirEnvironment` ("unknown" uses the typical preset's numbers; a float
    is air speed with `airflow="custom"`, f from typical unless given); `fridge(air_temp_c: float =
    4.0) -> AirEnvironment` (0 m/s, f = 1.0, range 0.25); `ambient(air_temp_c: float)`;
    `ice_bath() -> LiquidBath` (0 °C water); `salt_ice_bath(temp_c: float = -10.0) -> LiquidBath`.
  - `@dataclass(frozen=True) class Towel: water_g: float | None = None; paper_g: float = 3.0;
    layer_thickness_m: float = 0.73e-3; emissivity: float = 0.95` (`water_g=None` → layer
    thickness × container side area × 1000 kg/m³; layer thickness cited to Butts & Murillo's towel
    model; paper mass and emissivity are assumptions)
  - `@dataclass(frozen=True) class Setup: beverage: Beverage; container: Container; environment:
    Environment; start_c: float; towel: Towel | None = None; orientation: str = "upright";
    h_m_uses_placement: bool = True`
  - `@dataclass(frozen=True) class Curve: t_s: tuple[float, ...]; beverage_c: tuple[float, ...];
    inner_wall_c: tuple[float, ...]; towel_c: tuple[float, ...] | None`
  - `@dataclass(frozen=True) class SimulationResult: curve: Curve; events: dict[str, float];
    terminated_by: str | None; final_c: float; extra: dict[str, float]` (`extra` holds
    diagnostics such as `"evaporated_g"`, empty without a towel)
  - `capacitance_j_k(setup) -> float` = m_bev·cp_bev + m_container·cp_material
  - `simulate(setup: Setup, *, target_c: float | None = None, freezing_point_c: float | None =
    None, t_end_s: float = 21600.0) -> SimulationResult`. Events: `"target"` (terminal),
    `"bulk_freeze"` (terminal), `"wall_freeze"` (non-terminal; inner-wall temperature crosses the
    freezing point), plus towel events from Task 11. With `target_c=None` it runs to `t_end_s`
    or bulk freeze.
  - `time_to_target_s(setup, target_c, t_end_s=21600.0) -> float | None` (None if not reached;
    returns `None` immediately when target ≤ medium temperature).

Algorithm (massless wall, per RHS evaluation): unknowns inner-wall T_wi and outer-surface T_wo.
Start T_wo = (T_b + T_m)/2. Iterate (≤ 60, stop when |ΔT_wo| < 1e-7 K, under-relax 0.5):
h_i from `nu_vertical` with `water_props` at (T_b+T_wi)/2, ΔT = T_b − T_wi, L = liquid height;
h_o: air → f·(combine_h(h_nat, h_forced) + h_rad(ε)) with natural = `nu_vertical` on liquid
height (upright) or `nu_horizontal_cylinder` on D (lying), forced = `nu_crossflow` on D at air
speed, `air_props` at film temperature; bath → `combine_h(h_nat, h_forced)` with water or brine
props; R = 1/(h_i·A) + wall_resistance_area/A + 1/(h_o·A); q = (T_b − T_m)/R;
T_wi = T_b − q/(h_i·A); T_wo = T_m + q/(h_o·A). dT_b/dt = −q / C. Inner and outer areas are both
`heat_transfer_area_m2()` (thin wall).

- [ ] **Step 1: Tests**

```python
def setup_for(container="can-12oz", env=None, bev="american-lager", start=21.1):
    return Setup(get_beverage(bev), get_container(container), env or freezer(-18, "typical"), start)

def test_monotonic_and_bounded():
    r = simulate(setup_for(), t_end_s=4 * 3600)
    assert all(a >= b for a, b in zip(r.curve.beverage_c, r.curve.beverage_c[1:]))
    assert min(r.curve.beverage_c) > -18
    assert all(w <= b + 1e-9 for w, b in zip(r.curve.inner_wall_c, r.curve.beverage_c))

def test_physical_orderings():
    t = lambda **kw: time_to_target_s(setup_for(**kw), 5.0)
    assert t(env=freezer(-18, "fan")) < t(env=freezer(-18, "typical")) < t(env=freezer(-18, "restricted"))
    assert t(env=salt_ice_bath(-10)) < t(env=ice_bath()) < t(env=freezer(-18, "fan"))
    assert t(container="can-12oz") < t(container="can-16oz")
    assert t(container="can-12oz") < t(container="bottle-12oz")

def test_ice_bath_cannot_go_below_zero():
    assert time_to_target_s(setup_for(env=ice_bath()), 0.0) is None
    r = simulate(setup_for(env=ice_bath()), t_end_s=7200)
    assert min(r.curve.beverage_c) >= 0.0

def test_lying_is_close_to_upright():
    up = time_to_target_s(setup_for(), 5.0)
    lying = time_to_target_s(replace(setup_for(), orientation="lying"), 5.0)
    assert abs(lying / up - 1) < 0.3
```

- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** "Add environments and the beverage-wall thermal model".

---

### Task 9: Published data and placement fitting

**Files:**
- Create: `src/beverage_chill/data/published_results.json`, `src/beverage_chill/published.py`,
  `src/beverage_chill/calibration.py` (fitting functions only here; profiles in Task 13),
  `scripts/fetch_published_data.py`, `scripts/fit_placement.py`
- Modify: `src/beverage_chill/data/placement_presets.json` (written by the script)
- Test: `tests/test_published.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class PublishedCase: id: str; source: str; role: str
    ("fit"|"out_of_sample"|"no_fit"); description: str; setup: Setup; target_c: float;
    measured_s: float; note: str`; `load_published_cases() -> list[PublishedCase]`.
    JSON environments: `{"kind": "freezer", "air_temp_c": -21.1, "airflow": "restricted"}`,
    `{"kind": "fridge", ...}`, `{"kind": "ice-water"}`, `{"kind": "salt-ice", "temp_c": -16}`.
    Containers may be an id or an inline object (B&M bottle: inner Ø 57.85 mm, wall 2.15 mm →
    outer 62.15 mm, 355 mL, 193 g glass assumption).
  - `fit_placement_for_time(setup: Setup, target_c: float, measured_s: float, lo: float = 0.05,
    hi: float = 20.0) -> float`: bisection on log f (60 iterations or relative width < 1e-6),
    replacing `setup.environment.placement_factor`.
  - `fit_placement_for_reading(setup: Setup, elapsed_s: float, measured_c: float, lo: float =
    0.05, hi: float = 20.0) -> float`: same on the simulated temperature at `elapsed_s`.

Cases (from the spec tables; `start_c` 21.1 and `target_c` 7.2 for B&M; water in SINTEF):
B&M unwrapped restricted 74.1, typical(low) 50.9, fan 23.0 min → role `fit`, beverage `wheat`
(Bell's Bright White is a wheat ale; assumption), freezer −21.1 °C. B&M wrapped 57.0 / 37.3 /
22.7 min → role `out_of_sample` (added in Task 11 once towels exist; enter now with
`"towel": true` and skip them in loaders until Task 11). SINTEF 330 mL can, water, 21 → 5 °C:
freezer −20 °C typical 60 min (`out_of_sample`), ice water 11.5 min (CSV), salt-ice −16 °C
2.5 min (`no_fit`); fridge 4 °C 21 → 9 °C at the CSV-derived crossing (`no_fit`). SINTEF 1.5 L
bottle cases from the CSV (`no_fit`; container is an inline 1.5 L PET assumption: Ø 90 mm,
330 mm, 35 g). Schulze Grachtrup 2018 500 mL glass bottle, 5 % ABV ethanol-water
(`water`-like beverage with abv 5, solids 0): freezer −17 °C 2400 s, ice water 870 s, water-ice-salt
−20 °C 500 s (`no_fit`; the ice-salt case without a stated temperature is skipped). Before entering
the Schulze Grachtrup cases, read arXiv 1702.07014 for start temperature and bottle dimensions; if
absent, use 21 °C and a 500 mL bottle Ø 70 mm (assumptions).

- [ ] **Step 1: Run** `uv run python scripts/fetch_published_data.py` (downloads the two SINTEF
  CSVs to `data_cache/`, rebuilds the can time column as 30 s steps, prints first crossing times
  of each series through 5 °C and 9 °C). Record the printed values into `published_results.json`.
- [ ] **Step 2: Tests**

```python
def test_cases_load_and_have_roles():
    cases = load_published_cases()
    assert {c.role for c in cases} >= {"fit", "no_fit", "out_of_sample"}
    assert all(c.measured_s > 0 for c in cases)

def test_fit_recovers_known_factor():
    s = Setup(get_beverage("wheat"), get_container("bottle-12oz"), freezer(-21.1, "typical", 0.7), 21.1)
    t = time_to_target_s(s, 7.2)
    s1 = replace(s, environment=replace(s.environment, placement_factor=1.0))
    assert fit_placement_for_time(s1, 7.2, t) == pytest.approx(0.7, rel=1e-4)

def test_presets_are_fitted():
    p = load_presets()
    assert all(x.fitted for x in p.values())
    assert p["fan"].air_speed_m_s > p["typical"].air_speed_m_s > p["restricted"].air_speed_m_s
```

- [ ] **Step 3: Run** → FAIL (presets unfitted). **Step 4: Implement**, then run
  `uv run python scripts/fit_placement.py` (fits f for each B&M unwrapped case, writes
  `placement_presets.json` with `fitted: true`, the fitted f, and a note naming the case).
- [ ] **Step 5: Run** tests → PASS. Print the fitted f values; keep them for the validation page.
- [ ] **Step 6: Commit** "Add published cases and fit freezer placement presets".

---

### Task 10: Validation report

**Files:** Create `src/beverage_chill/validation.py`, `scripts/validate.py`,
`tests/golden/validation_errors.json`, `docs/validation.md` (generated); Test
`tests/test_validation.py`

**Interfaces:**
- Produces: `@dataclass(frozen=True) class ValidationRow: case_id: str; role: str; description:
  str; measured_min: float; predicted_min: float | None; rel_error: float | None`;
  `validation_rows(include_towel: bool = True) -> list[ValidationRow]`;
  `render_markdown(rows) -> str` (table grouped by role, plus median absolute relative error per
  role, plus the fitted f values).
- `scripts/validate.py` prints the table and writes `docs/validation.md`;
  `--write-golden` writes `tests/golden/validation_errors.json` (case_id → rel_error).

- [ ] **Step 1: Tests**

```python
def test_fit_cases_reproduce():
    for r in validation_rows():
        if r.role == "fit":
            assert abs(r.rel_error) < 1e-3

def test_errors_are_locked():
    locked = json.loads(Path("tests/golden/validation_errors.json").read_text())
    for r in validation_rows():
        assert r.rel_error == pytest.approx(locked[r.case_id], abs=0.02)
```

- [ ] **Step 2: Run** → FAIL. **Step 3: Implement**, run `uv run python scripts/validate.py
  --write-golden`, read the table. If an out-of-sample case misses badly, write the reason in
  `docs/validation.md`; do not change model constants to fix it.
- [ ] **Step 4: Run** → PASS. **Step 5: Commit** "Add validation against published measurements".

---

### Task 11: Wet-towel node

**Files:** Modify `src/beverage_chill/model.py`, `src/beverage_chill/published.py`
(enable towel cases), `tests/golden/validation_errors.json`, `docs/validation.md`;
Test `tests/test_towel.py`

**Interfaces:**
- Produces: when `setup.towel` is set, the state vector is `[T_b, H_t, m_w_g]`; `Curve.towel_c`
  filled; events `"towel_frozen"` and `"towel_dry"` (non-terminal). `simulate` raises
  `ValueError("a wet towel only applies in air ...")` for a `LiquidBath`. A towel with
  `water_g=0` and `paper_g=0` is treated as no towel.

Algorithm: enthalpy H_t relative to all-liquid water and paper at 0 °C. With m_w water (kg),
m_p paper, C_l = m_p·cp_paper + m_w·CP_WATER, C_s = m_p·cp_paper + m_w·CP_ICE:
H ≥ 0 → T_t = H/C_l, liquid fraction φ = 1; −m_w·L_f ≤ H < 0 → T_t = 0, φ = 1 + H/(m_w·L_f);
H < −m_w·L_f → T_t = (H + m_w·L_f)/C_s, φ = 0. Wall solve runs between T_b and T_t (towel in
perfect contact). Towel to air: q_out = f·(h_conv + h_rad(ε_towel))·A·(T_t − T_air) using
`side_area + bottom` as the wrapped area. Evaporation: ṁ = h_m·A_w·max(0, ρ_v,s − RH·ρ_v,ice(T_air))
with ρ_v,s over water if φ > 0 else over ice, h_m from (f·h_conv if `h_m_uses_placement` else
h_conv); ṁ = 0 when m_w ≤ 0. dH/dt = q_wall − q_out − ṁ·(L(φ) + h_w), L(φ) = L_v + (1−φ)·L_f,
h_w = specific enthalpy of the removed water (CP_WATER·T_t if φ = 1, CP_ICE·T_t − L_f if φ = 0,
−(1−φ)·L_f at 0 °C). dm_w/dt = −ṁ. atol vector `[1e-5, 1e-2, 1e-7]`; max_step 20 s with a towel.

- [ ] **Step 1: Tests**

```python
def towel_setup(airflow="typical", **towel):
    return Setup(get_beverage("wheat"), get_container("bottle-12oz"), freezer(-21.1, airflow), 21.1,
                 towel=Towel(**towel))

def test_empty_towel_is_no_towel():
    a = time_to_target_s(towel_setup(water_g=0.0, paper_g=0.0), 7.2)
    b = time_to_target_s(replace(towel_setup(), towel=None), 7.2)
    assert a == b

def test_evaporation_is_bounded():
    r = simulate(towel_setup(), t_end_s=3600)
    assert r.curve.towel_c is not None
    assert 0 < r.extra["evaporated_g"] < Towel().resolved_water_g(get_container("bottle-12oz"))

def test_towel_freezes_with_plateau():
    r = simulate(towel_setup(), t_end_s=5 * 3600, freezing_point_c=-50)
    plateau = [t for t, c in zip(r.curve.t_s, r.curve.towel_c) if abs(c) < 0.01]
    assert plateau and plateau[-1] - plateau[0] > 60
    assert "towel_frozen" in r.events

def test_towel_rejected_in_bath():
    with pytest.raises(ValueError, match="air"):
        simulate(replace(towel_setup(), environment=ice_bath()))
```

(`Towel` gains `resolved_water_g(container) -> float`.)

- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** Commit the towel defaults first
  (`git commit` "Fix towel defaults before comparison"), then enable the B&M wrapped cases.
- [ ] **Step 4: Run** `uv run python scripts/validate.py --write-golden`; record the wrapped-run
  results (with and without placement scaling of h_m) on a new `docs/wet-towel.md` page.
- [ ] **Step 5: Run** tests → PASS. **Step 6: Commit** "Add wet-towel model and compare with Butts & Murillo".

---

### Task 12: Estimates, method comparison and towel effect

**Files:** Create `src/beverage_chill/estimate.py`; Modify `src/beverage_chill/__init__.py`
(public API); Test `tests/test_estimate.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class ChillWarning: code: str; message: str`
  - `@dataclass(frozen=True) class ChillEstimate: beverage: Beverage; container: Container;
    environment: Environment; start_c: float; target_c: float; target_label: str; minutes: float
    | None; range_minutes: tuple[float, float] | None; check_at_minutes: float | None;
    freezing_point: FreezingPoint; can_freeze: bool; bulk_freeze_minutes_fast: float | None;
    wall_freeze_minutes_fast: float | None; equivalent_tau_minutes: float | None; warnings:
    tuple[ChillWarning, ...]; curve: Curve`
  - `estimate(beverage: str | Beverage, container: str | Container, start_c: float, *, target_c:
    float | None = None, environment: Environment | None = None, towel: Towel | bool = False,
    orientation: str = "upright") -> ChillEstimate` (default environment `freezer()`)
  - `@dataclass(frozen=True) class MethodTime: label: str; minutes: float | None; range_minutes:
    tuple[float, float] | None`; `compare_methods(beverage, container, start_c, *, target_c=None,
    freezer_temp_c=-18.0) -> list[MethodTime]` (freezer unknown airflow, fridge 4 °C, ice water,
    salt-ice −10 °C).
  - `@dataclass(frozen=True) class TowelEffectRow: airflow: str; without_minutes: float | None;
    with_minutes: float | None; change_pct: float | None`; `towel_effect(beverage, container,
    start_c, *, target_c=None, freezer_temp_c=-18.0, towel: Towel | None = None) ->
    list[TowelEffectRow]` for restricted, typical, fan.

Rules: range for `airflow="unknown"` = (fan-preset time, restricted-preset time); otherwise f·(1 ±
range_factor) for air, h·(1 ± range_factor) via f for baths (baths: scale the outside h by the
same factor). `check_at_minutes` = low end floored to 5 min when ≥ 10, else floored to 1 min,
minimum 1. Fast case = the low-end setup run past the target (`target_c=None`, 6 h) for freeze
times. Warnings (codes): `already_cold`, `unreachable`, `not_reached` (beyond 6 h),
`target_near_freezing` (target < FP + 1 °C), `can_freeze` (medium < FP; message mentions
supercooling and that the freeze time is not a safe deadline), `wall_ice` (fast-case wall freeze
before the target), `assumed_serving_range`, `towel_experimental`.

- [ ] **Step 1: Tests**

```python
def test_unknown_airflow_range_brackets_estimate():
    e = estimate("ipa", "can-12oz", f_to_c(70), environment=freezer(f_to_c(0)))
    lo, hi = e.range_minutes
    assert lo < e.minutes < hi and e.check_at_minutes <= lo
    assert e.target_c == pytest.approx(f_to_c(45)) and e.can_freeze

def test_unreachable_target():
    e = estimate("american-lager", "can-12oz", 21, target_c=0.0, environment=ice_bath())
    assert e.minutes is None and "unreachable" in {w.code for w in e.warnings}

def test_already_cold():
    e = estimate("american-lager", "can-12oz", 3.0, target_c=5.0)
    assert e.minutes == 0 and "already_cold" in {w.code for w in e.warnings}

def test_start_below_freezing_point_rejected():
    with pytest.raises(ValueError):
        estimate("american-lager", "can-12oz", -5.0)

def test_not_reached_within_six_hours():
    e = estimate("water", "pet-2l", 21, target_c=4.5, environment=fridge(4.0))
    assert e.minutes is None and "not_reached" in {w.code for w in e.warnings}

def test_fridge_cannot_freeze_and_assumed_range_warns():
    e = estimate("cider", "bottle-12oz", 21, environment=fridge())
    assert not e.can_freeze and "assumed_serving_range" in {w.code for w in e.warnings}

def test_compare_and_towel_effect_shapes():
    m = compare_methods("pilsner", "can-12oz", 21)
    assert [x.label for x in m][0].startswith("Freezer") and len(m) == 4
    rows = towel_effect("pilsner", "bottle-12oz", 21)
    assert [r.airflow for r in rows] == ["restricted", "typical", "fan"]
```

- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** "Add estimate, method comparison and towel effect API".

---

### Task 13: Freezer calibration profiles

**Files:** Modify `src/beverage_chill/calibration.py`; Test `tests/test_calibration.py`

**Interfaces:**
- Produces: `@dataclass(frozen=True) class FreezerProfile: name: str; air_temp_c: float;
  air_speed_m_s: float; placement_factor: float; container_id: str; created: str`;
  `DEFAULT_PROFILES_PATH = Path.home() / ".config" / "beverage-chill" / "profiles.json"`;
  `calibrate(container: str | Container, start_c: float, freezer_temp_c: float, elapsed_s:
  float, measured_c: float, *, beverage: str = "american-lager", name: str = "default") ->
  FreezerProfile` (uses the typical preset's air speed, fits f by reading);
  `save_profile(profile, path: Path | None = None) -> Path` (creates parent dirs, merges by name);
  `load_profile(name: str, path: Path | None = None) -> FreezerProfile` (`KeyError` listing
  saved names; `ValueError` on malformed JSON); `profile_environment(profile) -> AirEnvironment`
  (`airflow="calibrated"`, `range_factor=0.15`, an assumption).

- [ ] **Step 1: Tests**

```python
def test_calibrate_round_trip(tmp_path):
    env = freezer(-18, "typical", placement_factor=0.6)
    s = Setup(get_beverage("american-lager"), get_container("can-12oz"), env, 21.0)
    measured = simulate(s, t_end_s=1800).final_c
    p = calibrate("can-12oz", 21.0, -18.0, 1800, measured, name="home")
    assert p.placement_factor == pytest.approx(0.6, rel=1e-3)
    path = save_profile(p, tmp_path / "x" / "profiles.json")
    assert load_profile("home", path) == p

def test_bad_reading_rejected():
    with pytest.raises(ValueError):
        calibrate("can-12oz", 21.0, -18.0, 1800, 25.0)

def test_missing_profile_lists_names(tmp_path):
    path = save_profile(FreezerProfile("a", -18, 0.3, 1.0, "can-12oz", "2026-12-17"), tmp_path / "p.json")
    with pytest.raises(KeyError, match="a"):
        load_profile("b", path)
```

- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** "Add freezer calibration profiles".

---

### Task 14: Command-line interface

**Files:** Modify `src/beverage_chill/cli.py`; Test `tests/test_cli.py`

**Interfaces:**
- Consumes: Tasks 2, 5, 8, 12, 13.
- Produces: `main(argv: list[str] | None = None) -> int`. Subcommands: `time` (default when the
  first token is not a subcommand), `compare`, `towel`, `calibrate`, `styles`, `containers`.
  Common options: `CONTAINER` positional, `--style/-s` (default `american-lager`), `--from`
  (default `70F`), `--to`, `--units {f,c}` (default f; bare numbers use it), `--json`.
  `time` environment flags (mutually exclusive; default `--freezer 0F`): `--freezer TEMP`,
  `--fridge [TEMP]`, `--ice`, `--salt-ice [TEMP]`, `--ambient TEMP`; plus `--airflow
  {unknown,restricted,typical,fan}|<m/s>`, `--towel`, `--lying`, `--profile NAME`,
  `--profiles-file PATH`. `calibrate`: `--freezer`, `--after DURATION`, `--measured TEMP`,
  `--save NAME`. Before argparse, rewrite `--flag -6F` pairs into `--flag=-6F` when the value
  matches `^-\d*\.?\d+\s*°?[FfCcKk]?$`. `UnknownIdError`, `KeyError`, `ValueError` → message on
  stderr, return 2. Output wording follows the spec's CLI sketch; `towel` prints model rows, the
  word "experimental", and the Butts & Murillo measured comparison from `validation.py`.

- [ ] **Step 1: Tests**

```python
def run(capsys, *args):
    code = main(list(args)); out = capsys.readouterr(); return code, out.out, out.err

def test_default_time(capsys):
    code, out, _ = run(capsys, "can-12oz", "--style", "ipa", "--from", "70F", "--freezer", "0F")
    assert code == 0 and "Ready in about" in out and "First check at" in out

def test_negative_freezer_temperature(capsys):
    assert run(capsys, "time", "bottle-12oz", "--freezer", "-6F")[0] == 0

def test_json(capsys):
    code, out, _ = run(capsys, "can-12oz", "--json")
    d = json.loads(out)
    assert {"minutes", "range_minutes", "freezing_point_c", "warnings"} <= d.keys()

def test_unknown_container(capsys):
    code, _, err = run(capsys, "can-12-oz")
    assert code == 2 and "did you mean" in err

def test_calibrate_then_profile(capsys, tmp_path):
    f = str(tmp_path / "p.json")
    assert run(capsys, "calibrate", "can-12oz", "--from", "70F", "--freezer", "0F", "--after", "30m",
               "--measured", "50F", "--save", "home", "--profiles-file", f)[0] == 0
    assert run(capsys, "can-12oz", "--profile", "home", "--profiles-file", f)[0] == 0

def test_towel_and_lists(capsys):
    code, out, _ = run(capsys, "towel", "bottle-12oz", "--freezer", "-6F")
    assert code == 0 and "experimental" in out and "Butts & Murillo" in out
    assert "ipa" in run(capsys, "styles")[1] and "can-12oz" in run(capsys, "containers")[1]
```

- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS; also run
  `uv run beverage-chill can-12oz --from 70F --freezer 0F` and read the output.
- [ ] **Step 5: Commit** "Add beverage-chill command-line interface".

---

### Task 15: Plotting extra and golden vectors

**Files:** Create `src/beverage_chill/plot.py`, `scripts/make_golden.py`, `tests/golden/cases.json`;
Test `tests/test_golden.py`, `tests/test_plot.py`

**Interfaces:**
- Produces: `plot_curve(est: ChillEstimate, ax: Any = None, units: str = "F") -> Any` (imports
  matplotlib inside; raises `ImportError("install beverage-chill[viz] ...")` if missing).
  `make_golden.py` writes ~8 cases (can/bottle/tallboy × freezer presets, fridge, ice, salt-ice,
  towel) with inputs, `minutes`, `range_minutes`, freezing point, and beverage temperature at
  t = 600, 1200, 2400 s (linear interpolation of the curve).

- [ ] **Step 1: Tests**: `test_golden` reloads `cases.json`, recomputes each case, asserts
  `minutes` and the sampled temperatures with `rel=1e-9`. `test_plot` uses
  `pytest.importorskip("matplotlib")`, Agg backend, asserts the axes has ≥ 1 line.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement**, run `uv run python scripts/make_golden.py`.
- [ ] **Step 4: Run** → PASS. **Step 5: Commit** "Add plotting extra and golden test vectors".

---

### Task 16: MODEL.md, README, docs site, release files

**Files:** Create `MODEL.md`, `README.md` (full), `CHANGELOG.md`, `CITATION.cff`, `mkdocs.yml`,
`docs/index.md`, `docs/cli.md`, `docs/model.md` (includes MODEL.md via `pymdownx.snippets`),
`docs/wet-towel.md`, `docs/freezing.md`, `docs/serving.md`, `docs/api.md` (mkdocstrings);
Modify `pyproject.toml` (urls).

- [ ] **Step 1:** Write MODEL.md: equations, every correlation with its validity range, the fitted
  f values, assumptions list, known biases (wine freezing ~1 °C warm, center probe vs mean,
  density maximum, placement factor meaning), sources with links.
- [ ] **Step 2:** README: what it answers, install, three CLI examples with real output pasted
  from runs, Python example, validation summary table (copied from `docs/validation.md`), towel
  finding in one paragraph, limitations, citation.
- [ ] **Step 3: Run** `uv run --group docs mkdocs build --strict` (add a `docs` dependency group
  mirroring the extra) → exit 0.
- [ ] **Step 4: Run** slopscore from `/Users/johnhodge/Documents/code/slopscore`
  (`uv run --project /Users/johnhodge/Documents/code/slopscore slopscore-lint README.md MODEL.md docs/`)
  and fix flagged prose.
- [ ] **Step 5: Final verification:** `uv run pytest`, `uv run ruff check .`,
  `uv run ruff format --check .`, `uv run mypy`, `uv build`; `git status --ignored` shows
  `background-information.local.md` ignored.
- [ ] **Step 6: Commit** "Add model spec, README and documentation site".

After Task 16: run `/code-review xhigh` (John's request) and address its findings.
