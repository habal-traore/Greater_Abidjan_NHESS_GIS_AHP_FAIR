> Historical preparation note, retained for workflow detail. Current display revision: notebook 43, see FINAL_FIGURES_AND_RELEASE_20261211.md. Current scope and rights are governed by WORKFLOW_STATUS.md and DATA_ACCESS.md, updated10December2026.

# Carte de la zone d’étude — notebook ArcGIS Pro

## Livrables

- `03_study_area_shapefiles.ipynb` : huit cellules de code exécutées, avec l’aperçu intégré. Les opérations de lecture, projection, contrôle, préparation des géométries, étiquetage et dessin sont visibles dans le notebook.
- `study_area_shapefiles.pdf` : figure vectorielle pour le manuscrit, avec polygones, textes et traits ; `study_area_shapefiles.png` : aperçu à300dpi.
- `study_area_provenance.json` : sources, empreintes des composants des shapefiles, versions, contrôles et limites.
- `study_area_label_dictionary.csv` : correspondance entre noms sources, noms affichés et les dix numéros du détail urbain.
- `study_area_inputs.local.json` : chemins de cette machine, à garder localement ; ne pas déposer ce fichier sur GitHub.

## Ouvrir et modifier

Ouvrir le notebook dans ArcGIS Pro (environnement ArcPy). Créer `config/local/study_area_inputs.local.json` à partir de `config/examples/study_area_inputs.example.json`, puis renseigner les chemins des sources. Le fichier local n’est pas fourni dans le dépôt public. Si le répertoire courant d’ArcGIS Pro diffère, renseigner `CONFIG_PATH` dans la cellule de configuration avec le chemin du fichier local, ou définir `NHESS_STUDY_AREA_INPUTS`. Les chemins sont résolus relativement au fichier de configuration.

Relancer les cellules dans l’ordre. Les couleurs, les cadres des trois panneaux, les tailles de police et les décalages d’étiquettes se règlent dans la cellule de composition. Les positions des noms servent uniquement à la présentation ; les limites sources ne sont pas modifiées. Un contrôle des boîtes de texte signale les chevauchements entre les noms de la vue régionale et le nom de la lagune.

## Sources et signification des limites

La limite SDUGA, les23unités locales et les surfaces en eau proviennent des shapefiles du projet. Les attributs de `Lagune_GA.shp` identifient OpenStreetMap comme source. La couche portant simplement le nom `Lagune.shp` n’est pas utilisée pour l’eau : ses champs et ses géométries correspondent à des découpages administratifs.

Les limites nationale et du District autonome d’Abidjan, ainsi que les points de chefs-lieux, proviennent du CNTIG, diffusés par OCHA/HDX dans COD-AB v01. Les attributs `valid_on` indiquent le6juillet2018. La ressource a été récupérée le4décembre2026 ; cela ne signifie pas que les limites ont été mesurées en2026. Dataset : https://data.humdata.org/dataset/cod-ab-civ . Licence : CC BY3.0IGO selon la notice fournisseur.

La limite de planification SDUGA est distincte du District autonome d’Abidjan et des unités administratives locales du projet. Leur source institutionnelle/version et les droits des couches locales restent à documenter complètement. Les zones humides et bassins artificiels ne sont pas systématiquement représentés comme eau libre. L’eau/mer du fond côtier provient du complément du masque terrestre national dans le cadre local et des polygones d’eau sélectionnés.

## Préparation GitHub/FAIR

Le notebook public ne contient pas les chemins personnels. L’exemple de configuration et les empreintes des données sont fournis séparément. Le script `fetch_official_study_boundaries.py` récupère la ressource officielle épinglée et refuse une version dont le SHA256 a changé. Les shapefiles sources bruts ne sont pas copiés dans la préparation du dépôt. Les crédits et licences des données restent distincts de la licence du code.

Cette carte présente la zone d’étude ; elle ne remplace ni le domaine terrestre de calcul ni les cartes de susceptibilité/exposition. La carte de pluie et l’évaluation présence–surface ont depuis été traitées séparément dans les notebooks 30 et 31. Une ROC classique n’est pas établie.
