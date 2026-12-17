# Command line

```text
beverage-chill CONTAINER [options]            # same as: beverage-chill time CONTAINER ...
beverage-chill compare CONTAINER [options]
beverage-chill towel CONTAINER [options]
beverage-chill calibrate CONTAINER --after DURATION --measured TEMP [options]
beverage-chill styles
beverage-chill containers
```

## Options shared by time, compare, towel and calibrate

| Option | Meaning | Default |
|---|---|---|
| `CONTAINER` | container id, e.g. `can-12oz`, `bottle-12oz`, `can-16oz` (`beverage-chill containers`) | required |
| `-s`, `--style` | drink id, e.g. `ipa`, `pilsner`, `cider`, `wine-white` (`beverage-chill styles`) | `american-lager` |
| `--from` | start temperature | `70F` |
| `--to` | target temperature | bottom of the style's serving range |
| `--units f\|c` | display units, and the unit of bare numbers such as `--to 45` | `f` |
| `--json` | print JSON instead of text | off |

Temperatures take `F`, `C` or `K`: `70F`, `21C`, `21 °C`. Negative values work as written:
`--freezer -6F`.

## time (the default)

Choose one environment; the default is `--freezer 0F`.

| Option | Environment |
|---|---|
| `--freezer TEMP` | freezer air at TEMP |
| `--fridge [TEMP]` | fridge, default 4 °C |
| `--ice` | ice water, 0 °C |
| `--salt-ice [TEMP]` | ice, water and salt, default −10 °C |
| `--ambient TEMP` | still room or outdoor air |

Freezer options: `--airflow unknown|restricted|typical|fan|<m/s>` (default `unknown`, which gives
the widest range), `--profile NAME` to use a calibration, `--profiles-file PATH`.

Other options: `--towel` wraps the container in a wet paper towel (experimental), `--lying` lays it
on its side.

```console
$ beverage-chill can-12oz --style ipa --from 70F --freezer 0F
IPA, 12 oz (355 mL) can, freezer 0°F, airflow unknown
  70°F → 45°F (bottom of the IPA serving range 45-50°F (AHA))
  Ready in about 55 min (range 24 min to 1 h 20 min). First check at 20 min.
  Freezes near 27°F. Left in, it can reach that in about 53 min at the fast end of the range.
  Drinks can supercool below their freezing point and then freeze suddenly when opened or bumped, so a predicted freezing time is not a safe deadline.
  Faster: ice water ~8.6 min, salt-ice ~3.2 min.
```

## compare

Freezer (unknown airflow), 4 °C fridge, ice water and a −10 °C salt-ice bath. `--freezer` sets the
freezer temperature.

## towel

Time with and without a wet paper towel at each airflow preset, followed by Butts & Murillo's
measurements and the model's prediction for their setup.

## calibrate

Put a drink in your freezer, note its start temperature, and measure it again after a known time
(a probe thermometer in an open bottle of water works). `calibrate` fits the placement factor that
reproduces that reading:

```console
$ beverage-chill calibrate can-12oz --from 70F --freezer 0F --after 30m --measured 50F --save home
$ beverage-chill can-12oz --style ipa --profile home
```

The profile stores the freezer temperature, the assumed air speed and the fitted factor. Its range
is ±15 % on the factor.

## Exit codes

0 on success; 2 for an unknown id, a bad temperature, a start temperature at or below the drink's
freezing point, or a missing profile. The message names close matches for mistyped ids.
