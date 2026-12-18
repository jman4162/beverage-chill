# The beverage-chill model

This file states what the code computes, where each equation comes from, which numbers are fitted,
and what is assumed. Units inside the model are SI with temperatures in °C. Source files are
named in brackets.

## Nodes

**Beverage.** One well-mixed node at temperature T_b. Its heat capacity is

C = m_bev·cp_bev + m_container·cp_container

The container's heat capacity is lumped with the drink because the walls are thin. Mass comes from
the fill volume and the drink's density (998 − 1.3·ABV + 3.9·solids, kg/m³); cp from water,
ethanol and dissolved solids. [`beverages.py`, `model.capacitance_j_k`]

**Container wall.** Massless. Each step solves for the inner and outer wall temperatures that
carry the same heat flux through three resistances in series:

q = (T_b − T_∞) / (1/(h_i·A) + t/(k·A) + 1/(h_o·A))

h_i is the liquid-side film, t/k the wall conduction (matters for glass and PET), and h_o the
outside film. h_i and h_o depend on the wall temperatures, so the solve finds the inner-wall
temperature that balances the inside and outside fluxes with a bracketing (Illinois) root search
between the sink and beverage temperatures: at most 100 iterations, stopping when a step moves the
temperature by less than 1e-11 relative. With the film buoyancy described under heat-transfer
coefficients, the balance has one root, so the flux changes smoothly with the drink's temperature.
v0.1 evaluated β at the film's mean temperature instead; near water's density maximum that gave the
balance two roots, and the flux jumped where the solve switched between them (in 0 °C ice water, a
12 oz can's flux rose by about a third as it cooled through 11.2 °C and fell by about a sixth at
6.1 °C). A test checks for one root on a fine grid for each container, environment and
orientation.
[`model.solve_wall`]

The heat-transfer area A is the wetted side (π·D_o·H_liquid) plus the base, plus the lid for cans
(thin metal over a small headspace). Glass and PET bottles lose nothing through the neck in this
model.

**Wet towel (optional, experimental).** A node with enthalpy H, water mass m_w and paper mass m_p.
H is measured from liquid water and paper at 0 °C:

- H ≥ 0: T_t = H / (m_p·cp_p + m_w·cp_water), all liquid
- −m_w·L_f ≤ H < 0: T_t = 0 °C, liquid fraction φ = 1 + H/(m_w·L_f)
- H < −m_w·L_f: T_t = (H + m_w·L_f) / (m_p·cp_p + m_w·cp_ice), all ice

The towel touches the outer wall with no contact resistance. It covers the side and base; a can's
lid still loses heat straight to the air. [`model._simulate_towel`]

dH/dt = q_wall − q_out − ṁ·(L_v + (1−φ)·L_f + h_w)

q_out = f·(h_conv + h_rad)·A_w·(T_t − T_air)

ṁ = h_m·A_w·max(0, ρ_v,sat(T_t) − RH·ρ_v,sat,air(T_air))

h_w is the enthalpy of the water removed, so evaporation from ice costs the latent heat of
sublimation. ρ_v,sat at the towel is over water while any liquid remains, over ice after. The
freezer air is saturated over ice (RH = 1) unless set otherwise.

**Finite ice bath (optional).** Without stated amounts a bath holds its temperature for ever.
With `water_kg`, `ice_kg` and `salt_kg` (mixed and in equilibrium at the start) the bath is one
well-mixed enthalpy node that gains exactly the heat the drink loses: dH/dt = q. H is measured from
liquid water at 0 °C:

H = m_liquid·cp_water·T + m_ice·(cp_ice·T − L_f)

- Ice present, salt all dissolved: T sits on the brine's liquidus. Melting ice dilutes the brine,
  so the bath warms as it works. The liquidus is Bodnar (1993): salinity (wt% NaCl) =
  1.78·θ − 0.0442·θ² + 0.000557·θ³, θ the freezing-point depression in °C, up to the eutectic at
  −21.2 °C and 23.2 wt%.
- Ice present and more salt than the liquid can hold at the eutectic: T stays at −21.2 °C while
  melting ice dissolves more salt.
- No ice left: the liquid warms with cp_water per kg of water.

Salt carries no heat capacity and no heat of solution (about 6 % of the latent heat at the eutectic
composition), the bath gains no heat from the room, and its outside film uses the brine properties
below whatever the salt fraction. `ice_bath(size=...)` and `salt_ice_bath(temp_c, size=...)` take a
size preset from `data/bath_sizes.json` (assumptions: "bucket" 2 kg of ice and 2 L of water, "bowl"
0.5 kg and 0.5 L); the salt is whatever puts the water on the liquidus at `temp_c`. A non-terminal
event records when the last ice melts. [`bath.py`, `model._simulate_bath`]

Two published baths state amounts, so the validation runs them as finite baths. These inputs were
fixed before the comparison:

- Schulze Grachtrup et al., water-ice-salt: "about 0,5 l ice cubes and 0,25 kg household salt"
  with the gaps filled with water. Assumed 0.6 packing (0.28 kg of ice) and 0.2 kg of water. The
  salt is more than the water can dissolve, so the bath starts and stays at the eutectic, −21.2 °C,
  against the paper's ≈ −20 °C.
- SINTEF salt-ice: "5 liters of water and 1.25 kg of salt" (assumed to describe the salt-ice
  bath), plus an assumed 1 kg of ice. The amounts put the bath at −16.7 °C; a photo caption says
  −16 °C.

Every other bath states no amounts and stays at a fixed temperature.

## Heat-transfer coefficients

All in [`correlations.py`]. Properties are evaluated at the film temperature.

| Path | Correlation | Validity |
|---|---|---|
| Inside film, upright | Churchill & Chu (1975) vertical plate, length = liquid height: Nu = {0.825 + 0.387·Ra^(1/6) / [1 + (0.492/Pr)^(9/16)]^(8/27)}² | all Ra |
| Inside film, lying | Churchill & Chu (1975) horizontal cylinder, length = inner diameter: Nu = {0.60 + 0.387·Ra^(1/6) / [1 + (0.559/Pr)^(9/16)]^(8/27)}² | Ra ≤ 1e12 |
| Outside, natural | same two forms in air or bath liquid, outer diameter or liquid height | as above |
| Outside, forced (air speed or stirred bath) | Churchill & Bernstein (1977): Nu = 0.3 + 0.62·Re^(1/2)·Pr^(1/3) / [1 + (0.4/Pr)^(2/3)]^(1/4) · [1 + (Re/282000)^(5/8)]^(4/5) | Re·Pr > 0.2 |
| Mixed | h = (h_n³ + h_f³)^(1/3) (Churchill-Usagi blending) | assumption |
| Radiation (air only) | h_r = ε·σ·(T_s² + T_∞²)·(T_s + T_∞), surroundings at air temperature | gray, view factor 1 |
| Evaporation (towel) | Chilton-Colburn: h_m = h_conv / (ρ_air·cp_air·Le^(2/3)) | analogy |

**Buoyancy in water films.** For the film inside the drink and the film outside a container in a
water bath, the Rayleigh number uses the largest density difference between the bulk fluid and any
temperature in the film, in place of β·ΔT:

Ra = g·(Δρ_eff/ρ)·L³/(ν·α), Δρ_eff = max(ρ_max − ρ_bulk, ρ_bulk − ρ_min)

where ρ_max and ρ_min are the largest and smallest water densities between the wall and bulk
temperatures. ρ_max is the density at 3.99 °C when the film spans that temperature. Away from the
density maximum this is the ordinary density difference ρ(T_wall) − ρ(T_bulk). When the film spans
3.99 °C, the densest water in it sets the buoyancy, so Δρ_eff never shrinks as the wall gets colder
and the wall balance has one root. This is a modeling choice made for that property, not a
published correlation. It leaves out the weaker heat transfer of a two-way boundary layer, which
forms near the density maximum when water next to the wall rises while water farther out sinks
(Carey, Gebhart & Mollendorf 1980), so it can overstate convection there. Water densities come from
a fit with its maximum at 3.99 °C, evaluated at no less than −5 °C. Below −5 °C both the density
difference and the temperature span it is divided by use −5 °C, so Δρ_eff/(ρ·ΔT) extrapolates
linearly there; it is floored at 1e-6 1/K. Beer's density maximum sits a little lower; the model uses pure water. Brine and air films
use β at the film temperature. [`properties.water_film_beta`]

Property fits: air from the ideal-gas law and Sutherland's law; water density from a Thiesen-type
fit, viscosity from a Vogel-type equation, conductivity quadratic in T; saturation vapor pressure
from Buck's equations over water and ice. Salt-ice brine uses constant properties for about
20 wt% NaCl near −10 °C (ρ 1150 kg/m³, cp 3300 J/(kg K), k 0.52 W/(m K), μ 3e-3 Pa s,
β 3.5e-4 1/K), an assumption.

## The placement factor

f multiplies the outside air coefficient (convection plus radiation). It stands in for everything
the correlations leave out: shelf contact, neighbors blocking the view to cold walls, the probe in
the center reading warmer than the mean. It is the only fitted number in the model.

One value per freezer airflow preset, fitted to Butts & Murillo's unwrapped bottles
(walk-in freezer, −21.1 °C, 70 °F to 45 °F) [`scripts/fit_placement.py`]:

| Preset | Assumed air speed | Fitted f | Fitted to |
|---|---|---|---|
| restricted | 0 m/s (lidded bin) | 0.519 | 74.1 min |
| typical | 0.3 m/s (floor, away from the fan) | 0.609 | 50.9 min |
| fan | 2.5 m/s (in line with the fan) | 0.660 | 23.0 min |

The air speeds are assumptions; Butts & Murillo describe positions, not speeds. All three factors
are below 1 by a similar amount, so the textbook correlations overstate heat loss from a drink in
a freezer by a factor of 1.5 to 1.9. Fridges, room air and baths use f = 1.

By default f also scales the towel's mass-transfer coefficient, on the reasoning that the analogy
holds for whatever boundary layer is really there. `Setup(h_m_uses_placement=False)` turns that
off; the wet-towel docs page shows both.

## Integration

Pure-Python Dormand-Prince 5(4) with an embedded error estimate, rtol 1e-6, absolute tolerance
1e-5 K on the drink (1e-2 J on towel or bath enthalpy, 1e-7 g on towel water), largest step 60 s
(20 s with a towel). Events (target reached, inner wall at the freezing point, bulk at the freezing
point, towel fully frozen, towel dry, last bath ice melted) are located by bisection on single
steps. Results are
deterministic, so a port to another language can match `tests/golden/cases.json`.
[`integrate.py`]

`newton.py` holds the closed form t = τ·ln((T_0 − T_∞)/(T − T_∞)). The model reports the τ that
reproduces its own predicted time ("equivalent time constant"); it does not predict with it.

## Ranges

The range is a sensitivity range, not a statistical interval:

- Freezer with unknown airflow: from the fan-preset time to the restricted-preset time.
- Known preset or custom air speed: f·(1 ± 0.25).
- Fridge and room air: f·(1 ± 0.25). Baths: the outside coefficient times (1 ± 0.2).
- Calibrated profile: f·(1 ± 0.15).

The spreads 0.25, 0.2 and 0.15 are assumptions. "First check at" is the fast end of the range,
rounded down to 5 min (to 1 min below 10 min). The CLI rounds other displayed times to 5 min from
30 min up, to 1 min from 10 to 30 min and to half a minute below that; `--json` keeps full
precision.

## Freezing point

[`freezing.py`]

- **Beer** with a known original gravity: the brewing rule of thumb FP = −(0.42·A + 0.04·E + 0.2)
  °C, A = alcohol % by weight, E = original extract °P. The only readable statement of it is US
  patent 9,903,644, which prints the sign wrong; its Table 1 values fit the negated form. The ASBC
  method it probably comes from could not be accessed.
- **Everything else**: the sum of colligative depressions. Ethanol-water from Lange's Handbook
  (1967) up to 22.11 % w/w (stronger drinks raise an error), sugars as sucrose equivalents from
  Goff (University of Guelph): high-fructose corn syrup 1.8, fructose 1.9, beer extract and wine
  dry extract 1.0 (assumption), plus 0.2 °C for dissolved CO₂ in carbonated drinks.
- The two methods agree within 0.5 °C for every beer style in the catalog (a test).
- Wine against Purdue FS-54-W: the model gives 25.2, 23.8 and 22.5 °F for 10, 12 and 14 % ABV
  where Purdue gives 25, 23 and 21 °F, so it runs up to 0.8 °C warm for strong wine.

Freeze warnings start 1 °C above the computed point. Drinks can supercool below their freezing
point and freeze when opened or bumped, so a predicted time to freezing is never a safe deadline.
Freeze times are reported from the fast end of the range, as two numbers: when the inner wall
reaches the freezing point (ice can start there) and when the whole drink does. The wall comes
first. A target at or below the freezing point gets no ready time: the drink would start to
freeze before reaching it, and the model stops at the freezing point without following ice
growth.

## Serving temperatures

Beer styles use the American Homebrewers Association table (after Mosher, *Tasting Beer*); wine
uses Wine Spectator. Cider, soda and seltzer have no published source in the catalog and are
marked as assumptions. The default target is the bottom of the range, since a drink warms in the
glass. [`serving.py`, `data/beverages.json`]

## Known biases and limits

- Bath and fridge predictions use no fitted number. SINTEF's ice water and salt-ice come out
  7-10 % slow and fridges 15-16 % fast; see `docs/validation.md`.
- 8 °C water baths come out 33-46 % slow. Natural convection in water near its density maximum
  is weak in the model; the measured baths may have been mixed by handling.
- Schulze Grachtrup's baths come out fast: −19 % in ice water and −61 % in a water-ice-salt bath
  that undissolved salt holds near −21 °C, so bath warming does not explain it. Their bottle sat
  in packed ice cubes; the model uses convection in open liquid.
- A bath warms only when it has stated amounts (a `size` preset or `finite_bath`); the default
  holds its temperature. The size presets are assumptions.
- Near 4 °C the water-film buoyancy uses the largest density difference across the film. It
  ignores the weaker heat transfer when buoyancy reverses inside the film (Carey, Gebhart &
  Mollendorf 1980), so convection there is overstated.
- Home freezers with bottles: +20 % and +39 % against SINTEF and Schulze Grachtrup, with assumed
  bottle dimensions in both.
- Each freezer preset's placement factor and assumed air speed cannot be separated: the fit to
  one run per preset fixes only their combined effect. The three wrapped runs that test the fit
  come from the same study and freezer.
- The drink is one well-mixed node. A center thermocouple, as in all three sources, reads warmer
  than the mean once the drink stratifies near 4 °C.
- Lying versus upright compares one container alone; neighbours and shelf contact are not modelled.
- Wet towel: matched two of three wrapped runs and was 25 % fast in front of a fan. SINTEF reports
  that wet paper made no difference in their freezer, without numbers.
- No shelf contact, no stacking, no door openings, no spinning, no snow.

## Sources

- Butts, D. & Murillo, M. (2023). Cooling Beer with a Wet Paper Towel. *Qeios* 5. doi:10.32388/AARDLP.2
- SINTEF (Thinn, 2025). What's the most efficient way to cool a drink? Blog post with Datawrapper
  data: datawrapper.dwcdn.net/MDjWk/1 (can), datawrapper.dwcdn.net/2LPQr/1 (bottle).
- Schulze Grachtrup, D., Kraken, M., van Elten, N. & Süllow, S. (2017). A setup for fast cooling
  of liquids in sealed containers and at intermediate temperatures. arXiv:1702.07014.
- Churchill, S. W. & Chu, H. H. S. (1975). Correlating equations for laminar and turbulent free
  convection from a vertical plate; ... from a horizontal cylinder. *Int. J. Heat Mass Transfer*
  18, 1323-1329 and 1049-1053.
- Bodnar, R. J. (1993). Revised equation and table for determining the freezing point
  depression of H2O-NaCl solutions. *Geochim. Cosmochim. Acta* 57, 683-684.
- Carey, V. P., Gebhart, B. & Mollendorf, J. C. (1980). Buoyancy force reversals in vertical
  natural convection flows in cold water. *J. Fluid Mech.* 97, 279-297.
- Churchill, S. W. & Bernstein, M. (1977). A correlating equation for forced convection from gases
  and liquids to a circular cylinder in crossflow. *J. Heat Transfer* 99, 300-306.
- Lange's Handbook of Chemistry (1967), ethanol-water freezing points.
- Goff, H. D. Freezing point depression of sucrose solutions, University of Guelph Dairy Science
  and Technology Education Series.
- Purdue University Extension FS-54-W, wine freezing points.
- US patent 9,903,644 (beer freezing-point rule, Table 1).
- American Homebrewers Association, beer serving temperatures; Wine Spectator serving guide.
- Container dimensions: Crown beverage-can specifications, Cary Company glass-bottle
  specifications, Aluminum Association can mass. Unsourced dimensions are marked in
  `data/containers.json`.
