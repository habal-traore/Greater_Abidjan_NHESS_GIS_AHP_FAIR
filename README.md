# Greater Abidjan - NHESS GIS-AHP reproducibility software

Public source deposit authorised on **11 December 2026**, version `0.7.0`. Repository: https://github.com/habal-traore/Greater_Abidjan_NHESS_GIS_AHP_FAIR. The source code is public. No archival DOI, FAIR certification or complete clean-machine GIS rerun is claimed.

Flood and landslide susceptibility and potential exposure are separate. ASF remains the adopted terrain source. Copernicus is a diagnostic comparison. Survey evaluation uses author-confirmed damage sites excluded from weight/score adjustment; presence-area integrals are not conventional ROC accuracy or landslide-initiation validation.

## Start

```text
python scripts/verify_package.py
python -m unittest discover -s tests -v
python scripts/reproduce_portable_checks.py --output results/local_runs/first_check
```

The first checks need only Python's standard library. The scoring test additionally runs when numpy is installed. `notebooks/00_RUN_ALL.ipynb` is the notebook entry point. See `docs/WORKFLOW_STATUS.md` for the execution scope and `metadata/workflow_registry.json` for current recipes. Inspect a recipe with `python scripts/run_workflow.py WORKFLOW_ID`; execution requires `--execute --config YOUR_EXTERNAL_CONFIG.json` and the populated workspace described in `docs/WORKSPACE.md`.

## Structure and data boundary

- `scripts/python/` and `arcgispro/`: existing portable analysis tools.
- `scripts/workflows/`: current survey, rainfall, ASF, reference-DEM, slope/TWI and AHP audit recipes; numerical logic retained, machine paths externalised.
- `notebooks/`: guides 00-44 with outputs cleared, including the offline entry point. Intermediate 23-27 documentary reviews are included as code-only guides; embedded source records were externalised.
- `config/final/`: adopted reference assumptions, not empirically calibrated truth.
- `metadata/`: source access/rights, workflow/lineage inventories and software versions.
- `tests/`: synthetic checks of tie-aware presence-area integration, matrix weights and score directions.
- `data/`: README placeholders only; sources and generated restricted outputs belong in an external workspace.

No raw data, personal survey responses, GPS coordinates, documentary record inventories, third-party media, model weights, manuscript or reviewer reports are bundled. The separate restricted companion is **outside this repository and outside its ZIP**. An open source licence does not override data restrictions. See `metadata/source_rights_register_20261210.csv` and `docs/DATA_ACCESS.md`.

## Release status and citation

Original code/configurations: MIT. Original documentation: CC BY4.0. Third-party sources retain their terms. The initial code citation credits Habal Kassoum Traoré. Confirm any additional software contributors before a subsequent archival release. An archival DOI remains pending. Adopted frozen-input results were replayed locally in the same GIS environment. A clean-machine rerun and full historical raw-to-output reconstruction are not claimed. The initial GitHub source deposit is authorised. `CITATION.cff` supplies the actual repository URL. Zenodo metadata remain a preparation for a future archive, no DOI has been assigned.

## GIS replay update

See `docs/GIS_REPLAY_20261210.md`. The adopted frozen-input results have now been replayed locally and checked, with an explicit unresolved native D8 discrepancy. This does not establish a complete historical from-raw reconstruction. The original source-classification and runtime limits are disclosed in `metadata/gis_replay_summary_20261210.json`.

Controlled ASF D8 follow-up: [flat-routing audit](docs/D8_FLAT_ANALYSIS_20261210.md) and notebook 38. Serial and parallel routing agree; historical cause remains open.

## Local-unit comparison update

Notebook [39](notebooks/39_communal_susceptibility_comparison.ipynb) and [documentation](docs/COMMUNAL_COMPARISON_20261211.md) add separate flood/landslide area compositions from unchanged reference classes. The local GIS notebook was executed; class totals reconcile after explicit gap/overlap accounting. Generated outputs and source geometry remain external. The synthetic GIS partition test runs when optional GDAL/NumPy dependencies are available. No archival DOI is assigned.

## Workflow and observation-map update

Notebook [40](notebooks/40_workflow_and_observation_map.ipynb) and [documentation](docs/WORKFLOW_OBSERVATIONS_20261211.md) restore the revised diagram and a source-separated, hazard-specific descriptive map. The local notebook was executed; original models and evaluation cohorts remain unchanged. Survey cell centres are binned at 2 km for display only. Source geometries, raw observations, private ledgers and generated maps are excluded from this public preparation. The source code is public, generated data remain external.

## Quantity-specific map palettes

Notebook [41](notebooks/41_differentiated_palettes_accessibility.ipynb) and [documentation](docs/PALETTES_ACCESSIBILITY_20261211.md) supersede earlier uniform figure styling. Blue rainfall, ochre slope, purple TWI, green distance and orange-red ordinal land-cover scores are distinguished from the common cividis susceptibility palette. The authorised local notebook was executed; input hashes and class totals are unchanged. Local CVD and grayscale simulations are documented, without claiming a Coblis run or certification. No generated maps or source geometries are bundled.

## Hierarchical workflow visual revision

Notebook [42](notebooks/42_hierarchical_workflow.ipynb) and [documentation](docs/HIERARCHICAL_WORKFLOW_20261211.md) provide the current five-level vector schematic. Separate flood/landslide criteria, population/asset overlays and evaluation branches are preserved. Matplotlib only; no external GIS input. The local notebook was executed; no numerical model or observation-map change. PDF/SVG/PNG outputs remain external.

## Current manuscript figures and release preparation

Notebooks [43](notebooks/43_study_area_editorial_revision.ipynb) and [44](notebooks/44_grouped_publication_figures.ipynb) provide the current study-area display revision and grouped criterion, susceptibility, local-unit and evaluation plates. Input examples and execution contracts are in [the final-figure guide](docs/FINAL_FIGURES_AND_RELEASE_20261211.md). Latest layout: 8 figure plates, 10 tables, 24-page two-column estimate. Editorial condensation does not change model outputs.

The current initial public source package is version `0.7.0`. See [the FAIR map](docs/FAIR_MAP.md) and [publication checklist](docs/RELEASE_CHECKLIST.md). All raw spatial inputs, survey records and generated outputs remain external. The package does not promise open access to restricted inputs. Repository URL: https://github.com/habal-traore/Greater_Abidjan_NHESS_GIS_AHP_FAIR. No archive DOI or approval of the final scientific manuscript by the coauthors is asserted.

## Cite and access

Use the actual repository URL in CITATION.cff and pin the commit used for a reproduction. A future archival DOI will identify a reviewed immutable snapshot. The public source deposit does not publish private survey data or imply that remaining source licences have been resolved.
