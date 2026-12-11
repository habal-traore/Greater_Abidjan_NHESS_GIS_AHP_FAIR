# FAIR preparation and remaining publication steps

| Principle | Included now | Still required before a public archival release |
|---|---|---|
| Findable | CITATION.cff, draft Zenodo metadata, source catalogue and workflow registry | Confirm software contributors and repository name, assign real persistent identifiers and add them to the manuscript |
| Accessible | Provider URLs, source fingerprints, rights register and documented restrictions | Check each intended release file and its access terms, never promise access to survey microdata or rights-pending inputs |
| Interoperable | JSON configurations, CSV metadata, Jupyter notebooks, Python scripts and explicit CRS/grid conventions | Validate the populated external workspace in the intended environment |
| Reusable | Separate code/documentation licences, provenance, execution scope, tests and numerical contracts | Author review and a reviewed archive tag, preserve third-party terms and residual reproducibility limits |

This is preparation, not a FAIR certification. Metadata and access routes may be public while underlying inputs remain restricted. The MIT code licence and CC BY 4.0 documentation licence do not cover third-party datasets, trained model weights or rights-pending outputs. Check DATA_ACCESS.md and the source-specific register before redistribution.

The initial source repository is public at https://github.com/habal-traore/Greater_Abidjan_NHESS_GIS_AHP_FAIR. Version 0.7.0 is archived at https://doi.org/10.5281/zenodo.25098991. The archive was downloaded and compared byte-for-byte with the deposited GitHub snapshot. Keep the restricted companion outside both Git and the archive.
