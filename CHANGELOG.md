# Changelog

## 0.2.0 (2026-12-17)

Model fixes after an outside review of the blog post. Every predicted time moved; see
`docs/validation.md` for the errors against v0.1.

- Water films (inside the drink, and outside in water baths) use the largest density difference
  between the bulk and any temperature in the film. In v0.1 the wall balance had two roots near
  water's density maximum and the flux jumped where the solver switched between them. It now has
  one root, checked by a test.
- Finite ice baths: `ice_bath(size=...)`, `salt_ice_bath(temp, size=...)` and `finite_bath` hold
  stated amounts of water, ice and salt and warm as the ice melts (NaCl liquidus from Bodnar
  1993). CLI `--bath-size bucket|bowl`. The defaults still hold a fixed temperature.
- A target at or below the drink's freezing point gets no ready time (status `below_freezing`),
  and `compare_methods` gives no time for it.
- The freeze line gives the wall-ice time and the whole-drink time.
- Displayed times are rounded (5 min from 30 min up, 1 min from 10 min, half a minute below).
- MODEL.md: corrected Butts & Murillo citation (David Butts, Michael Murillo), rewritten wall-solve
  section, bath model, updated known limits.
- Validation: SINTEF ice water +16/+18 % -> +7/+9 %, SINTEF salt-ice +19 % -> +11 %, Schulze
  Grachtrup ice water -13 % -> -19 %, their water-ice-salt bath -58 % -> -61 %.

## 0.1.0 (2026-12-17)

First version.

- Thermal model: well-mixed drink, massless container wall with inside and outside films,
  radiation, optional wet-towel node with evaporation and freezing. Pure-Python Dormand-Prince
  integrator with event location.
- Freezer placement factors fitted to Butts & Murillo (2023): restricted 0.519, typical 0.609,
  fan 0.660.
- Validation against Butts & Murillo, SINTEF (2025) and Schulze Grachtrup et al. (2017), with the
  errors locked in tests.
- Freezing points: brewing rule for beer, colligative sum for other drinks.
- Catalog: 11 containers, 26 drinks with serving ranges.
- `estimate`, `compare_methods`, `towel_effect`, `calibrate` and saved freezer profiles.
- Command line: `time`, `compare`, `towel`, `calibrate`, `styles`, `containers`, `--json`.
- Optional `plot_curve` with the `viz` extra.
