# External workspace contract

Keep production data and generated files outside the public repository. Copy `config/workspace.example.json` to an external local file, replace the workspace root and path overrides, and populate the named sibling folders from authorised source data/provenance.

Recipes preserve the original sibling-folder layout recorded in `metadata/workflow_registry.json`: the group folder contains its input metadata and receives its outputs. They are **not standalone downloads of every required input**. Read the script's input calls before running. Some read private CSV/JSON schemas and exact historical ArcGIS metadata; do not substitute a current provider file for a checksum-pinned historical one. Use working copies, not the only copy of historical inputs: some original recipes overwrite their own generated products.

The author's restricted companion has the original executed notebooks/scripts and a private path map for reconciliation. It is not a distributable dataset or a license grant. Other users must obtain their own authorised inputs, fill the corresponding metadata and rerun the documented steps. GIS dependencies and source rights are prerequisites, not bypassed by the portable runner.

Chronological dependencies: questionnaire audit -> survey grid crossing -> confirmed damage-site evaluation; CHIRPS downloads -> native climatology -> display; ASF inventory/function inspection -> Clip/Fill replay; reference downloads -> native-post DEM comparison -> common 30m grids -> matched terrain chains -> derivative comparison. AHP traceability uses the adopted matrix configurations and sensitivity aggregate table. No recipe should be interpreted as changing the adopted AHP models.
