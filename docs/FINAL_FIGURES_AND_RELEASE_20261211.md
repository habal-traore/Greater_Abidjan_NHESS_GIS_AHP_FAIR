# Current figure recipes and preparation

Notebook 43 draws the three-panel location map from six external vector layers using GDAL/OGR, NumPy and Matplotlib. The display revision retains the study perimeter and small water features, standardises urban numbering, adjusts labels and clips the displayed district boundary. It does not change analytical geometries. Relative input paths resolve against the external JSON file.

Notebook 44 draws four composite plates from adopted external rasters, configurations and aggregate CSVs. It checks hashes, native-grid class counts and curve integrals. Paths in its JSON are interpreted by the unchanged renderer relative to the process working directory, use absolute external paths in the populated private copy. Display subsampling is not a new analytical resampling.

```text
python scripts/python/render_study_area_editorial.py EXTERNAL_STUDY_CONFIG.json EXTERNAL_OUTPUT_DIRECTORY
python scripts/python/grouped_publication_figures.py EXTERNAL_GROUP_CONFIG.json EXTERNAL_OUTPUT_DIRECTORY
```

The example configurations are schemas of required paths, not bundled datasets. Grouped inputs include the domain/state masks, five criterion rasters, two class rasters, two adopted configs, one aggregate local-unit summary and five aggregate curve files. The documentary curve file and four individual survey curve roles must follow the exact CSV column requirements visible in the renderer. Do not substitute individual survey records or rebuild evaluation cohorts for display.

The corresponding private notebooks 43 and 44 were executed locally. Public guides have cleared outputs and production execution remains conditional on externally authorised inputs. No GIS production chain is executed by portable package checks.

The current manuscript has 8 plates and 10 tables. Its 24-page journal-layout estimate is not publisher pagination. Neither the manuscript, reviewer reports nor generated figures are distributed in this source-only package. The author revision and its condensation do not modify AHP matrices, scores, reference rasters or evaluation membership.

## Aggregate CSV contract for notebook 44

- Documentary curve: `fraction_terrestrial_area`, `five_confirmed_sites`, `five_sites_one_road`.
- Four survey curves: first two numerical columns are area fraction and damage-cell fraction. All original vertices are read in order.
- Local-unit summary: `hazard`, `display_name`, `class_1_percent` through `class_5_percent`, `upper_km2`, `upper_percent`. Exactly 23 rows per hazard are required. No individual survey coordinates are needed by this renderer.

Populated external inputs must have compatible grids, masks, category mappings and reference class counts. Configurations under config/final are the adopted assumptions, not empirically calibrated values.
