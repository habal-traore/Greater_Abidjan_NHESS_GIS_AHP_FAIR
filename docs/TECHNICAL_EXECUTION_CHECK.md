> Historical preparation note, retained for workflow detail. Current scope and rights are governed by WORKFLOW_STATUS.md and DATA_ACCESS.md, updated10December2026.

# Technical execution check

Four notebooks were executed in order from a clean copy of the repository, with the notebook directory as the working directory. All 14 code cells completed. Notebooks 00–02 read and check packaged aggregate tables and metadata; notebook 03 regenerated the study-area figure from external shapefiles using a separate local configuration outside the repository. No scientific parameters were changed.

The exact observed runtime is recorded in metadata/runtime_versions_observed.json. This tests a clean directory with the existing licensed ArcGIS environment, not a newly installed environment or independent predictive validation. ArcPy is supplied by ArcGIS Pro and must not be installed via pip. Optional add-ons are not a complete environment lock. Independent validation/ROC and rainfall-map work remain deferred.

The Git ignore rule now excludes *.local.json at every depth. Third-party source files and local configurations are not included. Acquisition rights and a complete environment recreation remain release requirements.
