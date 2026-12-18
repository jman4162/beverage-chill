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

Bath option: `--bath-size bucket|bowl` gives the ice bath a fixed amount of ice (bucket: 2 kg of
ice and 2 L of water; bowl: 0.5 kg and 0.5 L, both assumptions), so it warms as the drink melts
the ice. A salt-ice bath gets the salt that puts it at its stated temperature. Without the option
the bath holds its temperature.

Other options: `--towel` wraps the container in a wet paper towel (experimental), `--lying` lays it
on its side.

Displayed times are rounded: to 5 min from 30 min up, to 1 min from 10 to 30 min, to half a minute
below that. `--json` gives full precision.

The freeze line gives two times at the fast end of the range: when ice can start at the inside
wall, and when the whole drink reaches its freezing point. The wall comes first. A target at or
below the freezing point gets no ready time:

```console
$ beverage-chill can-12oz --salt-ice 14F --to 20F
American lager, 12 oz (355 mL) can, salt-ice bath 14°F
  70°F → 20°F (your target)
  It would start to freeze first: 20°F is at or below its freezing point of about 28°F.
  Freezes near 28°F. Ice can start at the wall after about 1.5 min, and the whole drink reaches its freezing point after about 7 min, at the fast end of the range.
  Drinks can supercool below their freezing point and then freeze suddenly when opened or bumped, so a predicted freezing time is not a safe deadline.
```

```console
$ beverage-chill can-12oz --style ipa --from 70F --freezer 0F
IPA, 12 oz (355 mL) can, freezer 0°F, airflow unknown
  70°F → 45°F (bottom of the IPA serving range 45-50°F (AHA))
  Ready in about 55 min (range 24 min to 1 h 20 min). First check at 20 min.
  Freezes near 27°F. Ice can start at the wall after about 50 min, and the whole drink reaches its freezing point after about 55 min, at the fast end of the range.
  Drinks can supercool below their freezing point and then freeze suddenly when opened or bumped, so a predicted freezing time is not a safe deadline.
  Faster: ice water ~8 min, salt-ice ~3 min.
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
freezing point, a missing profile, or `--bath-size` without `--ice` or `--salt-ice`. The message names close matches for mistyped ids.
