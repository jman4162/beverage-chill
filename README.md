# beverage-chill

Estimates how long a beer or other drink takes to reach serving temperature in a freezer, fridge,
ice bath or salt-ice bath, warns when it could freeze, and reports its error against published
cooling measurements. The model, data and CLI use only the Python standard library.

```bash
pip install beverage-chill
beverage-chill can-12oz --style ipa --from 70F --freezer 0F
```

Work in progress: see `docs/superpowers/specs/` for the design.
