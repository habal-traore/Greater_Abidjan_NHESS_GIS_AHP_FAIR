# Controlled ASF D8 flat-routing audit — 10 December 2026

The ASF source, stored terrain derivatives and all adopted AHP results are retained. The original D8 raster differs from fresh routing at 182097 cells (0.736935% of valid routing cells). All disagreements select equal-elevation neighbours in both rasters.

A serial repeat and a 50% parallel run with four logged workers reproduce the fresh raster exactly. The tested parallel setting does not explain history. FORCE outward edge flow does not restore history: only 267 initial differences disappear and 533411 additional disagreements appear. It is not adopted.

Of a deterministic 3000-cell trace sample, each raster reaches lower elevation in 2994 cases and boundary/NoData in six; no cycle or uphill step is observed. Of the paired lower-terrain cases, 2755 share the first-lower destination and 239 differ. This is diagnostic sampling, not independent validation, catchment delineation, estimated prevalence or evidence that either routing is superior. The historical cause is unresolved; no causal software-version claim is made.

`arcgispro/diagnose_d8_flat_routing.py --filled <author-filled-raster> --stored <stored-D8> --fresh <fresh-D8> --output <new-local-output>` reproduces the controlled runs and traces in a licensed ArcGIS environment. It imports the adjacent `rebuild_adopted_terrain.py` comparator. Inputs and generated rasters remain local. The output directory must be new or contain only this diagnostic's unchanged outputs. Notebook 38 inspects the aggregate record and provides the command configuration; its execution does not rerun ArcGIS unless the explicit execution switch is enabled.

Fresh-routing class changes remain 0.635944% (flood) and 0.827191% (landslide), at fixed AHP assumptions. No raw-data redistribution, release, DOI or full historical reconstruction is claimed.

Documentation: [Esri Flow Direction](https://pro.arcgis.com/en/pro-app/3.6/tool-reference/spatial-analyst/flow-direction.htm), accessed 10 December 2026. Flat areas involve routes to lower terrain beyond immediate neighbours; boundary and parallel controls are explicit in the tool documentation.
