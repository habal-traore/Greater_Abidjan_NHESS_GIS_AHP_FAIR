Version 0.7.0 is now archived on Zenodo: https://doi.org/10.5281/zenodo.25098991. The checklist below is retained for future updates, the initial DOI assignment is complete.

Current GitHub repository: https://github.com/habal-traore/Greater_Abidjan_NHESS_GIS_AHP_FAIR. The author authorised the initial public source deposit on 11 December 2026. The earlier preparation steps below are retained as a checklist for the final archival release. Repository creation and initial code publication are no longer pending.

# After the initial public source deposit

1. Obtain the author and coauthor review already requested for the revised manuscript. Confirm which people contributed to this software, without assuming manuscript authorship implies software authorship. Confirm the repository name under the author's GitHub account.
2. Review source-specific access/rights. The package excludes all raw inputs, generated maps, source geometry, survey microdata and record-level documentary tables. Unresolved redistribution rights remain in the register, they are not cleared by publishing code.
3. Run `python scripts/verify_package.py`, `python -m unittest discover -s tests -v` and `python scripts/reproduce_portable_checks.py --output results/local_runs/release_check`. Verify hashes and the exact ZIP inventory after packaging. Code guides have cleared outputs.
4. Preserve the documented same-environment frozen-input replay, unresolved historical D8 routing and original classification limits. Do not describe the portable checks as a complete clean-machine GIS rerun or independent scientific validation.
5. The author authorised the initial public source deposit. The actual repository URL is above. Publish later updates only from the checked source tree. Do not publish the parent directory or restricted companion.
6. Confirm contributor/citation metadata, tag a reviewed release and archive it in a repository with persistent identifier. Add the actual repository URL and DOI to CITATION.cff, archive metadata and the manuscript. Never invent them.
7. Recheck the manuscript and response after adding availability links, dates or citations, including pagination and all reviewer locators.
