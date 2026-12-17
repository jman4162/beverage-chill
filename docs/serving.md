# Serving temperatures

When no `--to` is given, the target is the bottom of the drink's serving range, because a drink
warms in the glass.

Beer ranges come from the American Homebrewers Association (after Randy Mosher, *Tasting Beer*):
for example light lager 33-40 °F, pilsner 38-45 °F, wheat beer 40-50 °F, IPA 45-50 °F, stout
45-55 °F. The Brewers Association disputes the rule that stronger beers should be served warmer;
the ranges here follow the AHA table as published.

Wine ranges come from Wine Spectator: sparkling, light whites and rosé 40-50 °F, fuller whites and
light reds 50-60 °F, full reds 60-65 °F.

Cider, soda, seltzer and water have no published range in the catalog. Their defaults are marked
"assumed" in `beverage-chill styles`, and the output says so. Give `--to` to set your own.
