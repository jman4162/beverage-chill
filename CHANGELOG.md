# Changelog

## 0.1.0 (unreleased)

First version.

- Thermal model: well-mixed drink, massless container wall with inside and outside films,
  radiation, optional wet-towel node with evaporation and freezing. Pure-Python Dormand-Prince
  integrator with event location.
- Freezer placement factors fitted to Butts & Murillo (2023): restricted 0.519, typical 0.609,
  fan 0.660.
- Validation against Butts & Murillo, SINTEF (2025) and Schulze Grachtrup et al. (2017), with the
  errors locked in tests.
- Freezing points: brewing rule for beer, colligative sum for other drinks.
- Catalog: 11 containers, 25 drinks with serving ranges.
- `estimate`, `compare_methods`, `towel_effect`, `calibrate` and saved freezer profiles.
- Command line: `time`, `compare`, `towel`, `calibrate`, `styles`, `containers`, `--json`.
- Optional `plot_curve` with the `viz` extra.
