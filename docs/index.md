# beverage-chill

How long does a drink take to chill in a freezer, fridge, ice water or a salt-ice bath, and when
could it freeze? `beverage-chill` answers with a heat-transfer model, gives a range and a time to
first check, and reports its error against published measurements.

```console
$ pip install git+https://github.com/jman4162/beverage-chill
$ beverage-chill can-12oz --style ipa --from 70F --freezer 0F
```

- [Command line](cli.md): every command and option.
- [Model](model.md): equations, sources and assumptions.
- [Validation](validation.md): predicted against measured, fitted and out of sample.
- [Wet paper towel](wet-towel.md): does it help? (experimental)
- [Freezing and safety](freezing.md): freezing points, supercooling, glass bottles.
- [Serving temperatures](serving.md): where the default targets come from.
- [Python API](api.md).
