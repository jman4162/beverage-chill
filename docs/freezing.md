# Freezing and safety

## Freezing points

Beer uses the brewing rule of thumb FP = −(0.42·A + 0.04·E + 0.2) °C, with A the alcohol by
weight and E the original extract in °P. Other drinks sum the depressions from ethanol (Lange's
Handbook), sugars (Goff's sucrose table with sucrose equivalents) and dissolved CO₂. See
[the model](model.md#freezing-point) for sources.

| Drink | Freezing point |
|---|---|
| American light lager | −1.7 °C (29 °F) |
| American lager | −2.2 °C (28 °F) |
| IPA | −3.0 °C (27 °F) |
| Belgian tripel | −3.8 °C (25 °F) |
| Cola | −1.5 °C (29 °F) |
| White wine, 12 % ABV | −4.7 °C (23 °F) |

Strong spirits (above 22 % alcohol by weight, about 27 % ABV) are outside the ethanol table and
raise an error.

## What the warnings mean

- **This can freeze it.** The cooling medium is colder than the drink's freezing point. Two times
  are shown at the fast end of the range: when the inside wall reaches the freezing point, so ice
  can start there, and when the whole drink does. The wall comes first.
- **It would start to freeze first.** The target is at or below the drink's freezing point. There
  is no ready time, because the model does not follow a drink that is freezing.
- **Ice can start at the wall.** The inside wall reaches the freezing point before the drink
  reaches the target. This happens in salt-ice baths, where the outside film is strong.
- **Supercooling.** A sealed drink can cool below its freezing point without freezing, then freeze
  within seconds when it is opened or bumped and CO₂ bubbles nucleate ice. A predicted time to
  freezing is therefore not a deadline you can rely on.

## Glass and cans

Water expands about 9 % when it freezes. A frozen can bulges or splits; a frozen glass bottle can
crack or burst. Set a timer for the "first check at" time and take the drink out when it is cold
enough.
