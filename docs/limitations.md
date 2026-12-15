# Limitations

## Mode choice

- **One adjustment rate for all measures.** The partial adjustment of the mode shares uses one rate per city
  (`logit_adjustment`, at most 0.5 per year) for prices, service and infrastructure alike. The short-run to long-run
  ratios of the literature are measured on demand rather than on mode shares, and the literature reports longer
  ramp-up periods for new infrastructure and services than for price changes (`docs/calibration.md`, section "Adjustment
  rate").

## Parameter sources

Every parameter of `docs/data_provenance.csv` names a source. Some of these sources are assumptions or values taken
over from another model:

- **Granollers mobility parameters of the standalone v8 model** (travel speeds, access times, car cost per km for fuel
  and electric cars, parking cost, public-transport cost): values of `granollers_integrated_model.py`; its authors
  did not document the primary sources.
- **Energy cost per km of electric cars in Naples and South Westphalia** (0.05 EUR/km): an assumption of the port.
  D3.4a and D3.5 give no energy cost per km, only the total running costs per km after Kraus et al. (2021) as a figure.
- **Public-transport cost per trip in South Westphalia** (2 and 3.5 EUR by zone): a placeholder of the port, as D3.5
  gives no fares; it has no effect with the logit mode choice.
- **City area of Tallinn**: the configuration uses 159.2 km2; D3.3 gives 159.37 km2.
