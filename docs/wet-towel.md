# Does a wet paper towel help?

**Status: experimental.** The towel model has been compared with one set of measurements
(Butts & Murillo 2023), and its inputs were fixed before that comparison. It has not been tuned.

## What the model does

A wet towel wrapped around the side and base of the container is treated as one more thermal
node, in perfect contact with the outer wall:

- Heat flows from the beverage through the wall into the towel.
- The towel loses heat to the freezer air by convection and radiation (emissivity 0.95), with the
  same placement factor as an unwrapped container in that spot.
- Water evaporates from the towel (or sublimes once it is frozen). The mass-transfer coefficient
  comes from the Chilton-Colburn analogy, and the driving force is the difference between
  saturated vapor density at the towel temperature and the freezer air (saturated over ice).
- The towel's enthalpy includes the latent heat of its water, so it holds at 0 °C while it
  freezes.

Inputs, committed before the comparison below and not changed since:

| Input | Value | Basis |
|---|---|---|
| Water in the towel | 0.73 mm layer over side and base (21.5 g on the Butts & Murillo bottle) | Butts & Murillo's own towel-layer thickness |
| Paper | 3 g | assumption: one sheet |
| Towel emissivity | 0.95 | assumption: wet paper |
| Towel start temperature | the beverage start temperature | assumption |
| Freezer air humidity | saturated over ice at the air temperature | assumption |

## Compared with Butts & Murillo

Butts & Murillo cooled glass bottles in a walk-in freezer at −21.1 °C from 70 °F to 45 °F, with
and without a wet paper towel, at three positions. The model's placement factors were fitted to
the three unwrapped times, so the unwrapped columns match by construction. The towel columns are
predictions.

| Airflow | Measured, no towel (min) | Measured, towel (min) | Model, towel (min) | Model error | Water evaporated (g) |
|---|---|---|---|---|---|
| None (lidded bin) | 74.1 | 57.0 | 56.5 | −1 % | 2.7 |
| Low (floor) | 50.9 | 37.3 | 38.0 | +2 % | 2.9 |
| High (in line with the fan) | 23.0 | 22.7 | 17.0 | −25 % | 3.2 |

In still and low airflow the model reproduces the measured saving of about a quarter of the time.
In front of the fan the model predicts a 26 % saving where the measurements show 1 %. Butts &
Murillo report a time constant of 30.0 ± 9.4 min for that condition, a ±31 % spread between
bottles, so their measured 1 % difference is not well resolved either. The model's 25 % miss is
reported as is. One cause the model leaves out: in a fast airstream a paper towel can dry
unevenly or lift off the glass, and the model assumes perfect contact.

### Sensitivity: placement factor on evaporation

The placement factor (0.52 to 0.66 here) scales heat transfer from the container to the air. By
default it also scales the evaporation coefficient, on the reasoning that the heat-mass analogy
holds for whatever boundary layer is really there. Without that scaling, evaporation is faster:

| Airflow | Measured, towel (min) | Model, h_m scaled (default) | Model, h_m unscaled |
|---|---|---|---|
| None | 57.0 | 56.5 | 45.9 |
| Low | 37.3 | 38.0 | 32.5 |
| High | 22.7 | 17.0 | 15.0 |

The default matches the two low-airflow runs; the unscaled variant overstates the benefit in all
three.

## Where the towel's benefit comes from

About 3 g of water evaporates before the target, which removes roughly 7 kJ, about a third of the
heat taken out of a 12 oz bottle between 70 °F and 45 °F. The towel stays above 0 °C until
the drink is cold (2.7 to 5.7 °C at the target), so in this range its freezing plays no part.

Left in longer, the towel freezes first (after 35 to 131 min depending on airflow), and the model
still has the wrapped bottle reaching its freezing point 5 to 8 min sooner than an unwrapped one.
A towel does not protect the drink from freezing.

Use `beverage-chill towel <container> --freezer <temp>` to see the comparison for your own setup.
