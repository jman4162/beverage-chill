
## Reading the misses

The freezer placement factors were fitted to three bottles in an industrial walk-in freezer.
Applied unchanged to SINTEF's home freezer, they predict the 330 mL can within 1 %. They predict
the two bottles in home freezers 20 % and 39 % too slow. Both bottles carry assumed dimensions
(the 1.5 L bottle's material and size, the 0.5 L bottle's height and mass), and both papers report
a single run, so the miss could come from the model, the assumed geometry, or the freezer.

All three fitted factors are below 1 (0.52 to 0.66): textbook correlations overstate heat transfer
from a drink in a freezer by a factor of 1.5 to 1.9, about equally at every airflow. A single cause
that scales all convection and radiation, such as the drink resting on a shelf, other food
blocking the view to cold walls, or a center thermocouple lagging the mean temperature, fits that
pattern better than wrong air-speed assumptions.

The wet-towel runs use the same fitted placement factors and towel inputs fixed before the
comparison. The model matches the two low-airflow runs (−1 %, +2 %) and is 25 % fast in front of
the fan, where Butts & Murillo measured almost no towel benefit. See the wet-towel page.

Bath and fridge cases use no fitted number. Ice water, salt-ice and the fridge land within 13-19 %.
Two groups miss by more:

- 8 °C water baths (+32 %, +46 %). Water near 4-8 °C barely changes density with temperature, so
  the model's buoyancy-driven convection is weak there. The measured baths cooled faster; they may
  have been stirred or mixed by handling, which the model does not include.
- Schulze Grachtrup's water-ice-salt bath (−58 %). Their bath held about 0.5 L of ice and 0.25 kg of
  salt around a 0.5 L bottle. A bath that small warms as it absorbs the bottle's heat, and the model
  holds bath temperature constant, so it predicts too fast a cool-down. Their measured ice-salt time
  (8.3 min) is only 1.7 times faster than their ice water, against 4.7 times in SINTEF's larger bath.

These errors are locked in `tests/golden/validation_errors.json` so a code change that moves them
shows up in the test suite. They are not tuned away.
