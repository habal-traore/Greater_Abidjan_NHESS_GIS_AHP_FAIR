> Historical preparation note, retained for workflow detail. Current scope and rights are governed by WORKFLOW_STATUS.md and DATA_ACCESS.md, updated10December2026.

# Third-party exposure data: access, version evidence and attribution

Verified 4 December 2026. This is a provenance record, not a blanket relicensing of input data.

## Population: Meta / CIESIN via HDX

Dataset: https://data.humdata.org/dataset/highresolutionpopulationdensitymaps-civ
HDX dataset ID: 55da8db5-f23a-489d-8bf4-324fa309c87c.
Resource ID: f14b9e0e-c057-46e0-8732-30d14b9239ee; civ_general_2020_geotiff.zip; catalogue last_modified 2022-08-15T14:15:22.420897.
The downloaded official ZIP is SHA256-identical to the local original ZIP. The active 5,080,723,724-byte TIFF is SHA256-identical to its archived member. The member timestamp is 2022-08-12 11:31:30. This is not a census date or a local download date; 2020 is the population product label.
The HDX catalogue states Creative Commons Attribution International (CC BY), with licence alias http://www.opendefinition.org/licenses/cc-by. Do not silently convert this alias into a particular licence version. Retain the product citation and source-imagery notices. Meta's documentation recommends credit to Facebook Connectivity Lab and CIESIN, with source imagery credit to DigitalGlobe. Exact citation/version wording will be reconciled in the archival release.

## Building polygons: historical OSM archive

Active SHP, SHX, DBF and PRJ files match the archived members by SHA256. The packaged members are timestamped 17 March 2024. The naming and schema are consistent with Geofabrik free shapefiles, but this does not independently establish a particular download URL or OSM snapshot instant. Use the exact archived fingerprints; never replace the inputs with today's ivory-coast-latest-free.shp.zip.
ODbL-1.0 and attribution to © OpenStreetMap contributors apply to OSM data: https://www.openstreetmap.org/copyright and https://opendatacommons.org/licenses/odbl/1-0/ . Provider documentation: https://www.geofabrik.de/data/download.html . Preserve the applicable database terms if redistributing source or derived databases. A current provider page is an access route, not a byte-identical historical release.

## Health-site records: HOT OSM export

The original ZIP README identifies the HOT Export Tool and explicitly supplies ODbL 1.0 plus the Database Contents License for individual contents. Selection: healthcare IS NOT NULL OR amenity IN ('doctors','dentist','clinic','hospital','pharmacy'). These are broad health-related source records, not all hospitals, confirmed unique facilities or measured service capacity.
The packaged GPKG member timestamp is 9 March 2023; gpkg_contents.last_change is 2023-03-09T15:58:27.925Z. These are export/container metadata, not dates when every feature was observed. The active container has an additional gpkg_extensions table and a different binary SHA256, but all 2182 feature rows, attributes and geometry blobs match the archive under the documented canonical row hash. Do not claim binary identity of the two containers.
The current HDX catalogue is updated and does not establish the historical 2023 file identity. The local archive and its README provide the historical evidence. Attribution: © OpenStreetMap contributors, ODbL 1.0. No automatic attribution to the separate Global Healthsites Mapping Project extract is made.

## WorldPop comparison

2020 constrained UN-adjusted population counts, DOI 10.5258/SOTON/WP00683; product page https://hub.worldpop.org/geodata/summary?id=49693 . This product page identifies 3-arc-second cells, production date 12 September 2020 and CC BY 4.0 terms. Its NoData denotes mapped unsettled areas; our comparison uses valid-support bins and does not convert missing support into observed zero population. The pinned URL and checksum are in source_access_manifest.json.

## Package scope

Original code remains MIT; original project documentation remains CC BY 4.0. Those statements do not license OSM databases, provider notices, source imagery, the manuscript or the Copernicus template. No raw survey coordinates or raw exposure geometry are added to this preparation. Historical OSM archives still need a persistent access/archive arrangement before a fully reproducible public release. The source versions and observations are not contemporaneous: population product label 2020, health export metadata 2023, building member timestamps 2024.
