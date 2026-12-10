# Granollers microclimate

`GRANOLLERS_MICROCLIMATE` in `city_config.py` is an optional configuration of the microclimate submodel. It is off by
default and switched on with `dataclasses.replace(GRANOLLERS, microclimate=GRANOLLERS_MICROCLIMATE)`.

## Source

PALM-4U Input and Output Data for the Granollers Domain, Zenodo 10.5281/zenodo.18328226 (KNOWING D3.4, GeoSphere
Austria).

- **Setup:** one hot summer day (21/22 July 2013, initialised 06 UTC from the Zaragoza sounding, no dynamic driver),
  10 m grid, 12 x 12 km domain (EPSG:25831, origin 434300 E, 4600200 N).
- **Runs:** two, with hourly mean 2 m air temperature.

| Run | Static driver | Use |
|---|---|---|
| Reference_scenario | current state | 2019 |
| Future_scenario | Granollers Connecta Natura B2-B4 (Parc del Congost, naturalised sectors, green connector): 212 paved cells (2.12 ha) turned into grass and shrubs, 18 cells of new trees | measure effect |

`scripts/build_granollers_microclimate.py` reduces the runs to `mc4_cal_granollers.csv` (format of
`mc4_cal_tallinn.csv`).

- **Class:** one, the land of the municipality (GISCO LAU 2021, ES_08096) inside the domain: 1,486 ha, 99 % of the
  city.
- **Temperatures:** tmax is the maximum over 12-17 h local time and tmin the minimum over 4-7 h local time. Both are
  means over open land cells (no buildings, no water).
- **Noise:** the archive has no run with the reference's static driver. A placebo test stands in for it: the mask of
  changed cells is moved to 40 random places of the domain (seed 1), and the same statistic is taken there.
- **Effect:** the change within 50 m of a changed cell. Beyond 50 m the tmin change lies within the placebo spread.

## Results

Change of the future run by distance from the changed cells (open land):

| Distance | tmax (K) | tmin (K) |
|---|---:|---:|
| 0-50 m | +0.09 | -0.13 |
| 50-100 m | +0.19 | +0.01 |
| 100-300 m | +0.18 | +0.02 |
| 300-1000 m | +0.08 | +0.00 |
| beyond 1 km | +0.01 | -0.00 |

Placebo within 50 m: tmax +0.04 ± 0.07 K, tmin 0.00 ± 0.03 K.

- **tmin:** the night cooling at the changed cells (−0.13 K) lies five placebo standard deviations below zero. On the
  municipal land it gives −0.0024 K for −0.14 pp of sealed area, i.e. 0.0167 K per percentage point (Naples
  0.078 K).
- **tmax:** at the changed cells the run does not differ from the placebo. The warming of +0.16 K in the 300 m ring
  lies about two placebo standard deviations above it. The coefficient is set to 0 (decision K40 of
  knowing-city-dashboards).

## Coupling

- **Measure:** the pathway figure unseals 26,880 m² by 2030, 1.268 times the 2.12 ha of the PALM run
  (`policy_unseal` 1.268, built up linearly from 2019) [L]. On the whole city (1,495 ha) the sealed area falls by
  0.18 pp.
- **Trees and shrubs:** the 2,000 trees and 7,300 m² of shrubs of the pathway figure have no coefficient; the run
  adds 18 tree cells only.
- **CDD:** Granollers has a constant CDD of 380 without measure effect, so the cooling applies on top
  (`cdd_includes_pathway = False`). The relative CDD change per K (0.335) is taken over from Naples [T].

Full measure at PI 1 gives the following changes:

| Quantity | Change |
|---|---:|
| City tmin (from 2030) | −0.003 K |
| City tmax | 0 |
| City-average cooling (mean of tmax and tmin) | −0.0015 K |
| CDD (from 2030) | −0.05 % (380 → 379.8) |
