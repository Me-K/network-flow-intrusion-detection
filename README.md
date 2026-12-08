# Détection d’intrusion sur des flux réseau

Pipeline Python pour transformer des captures PCAP en flux, associer des étiquettes à des intervalles de temps et comparer quatre classifieurs supervisés. La prédiction restitue les colonnes de la liste de flux dans l’ordre d’origine et ajoute la classe prédite ainsi que sa probabilité.

```mermaid
flowchart LR
    PCAP -->|NFStream| Flux
    Intervalles --> Etiquetage[Étiquetage]
    Flux --> Etiquetage --> Evaluation[Évaluation des modèles]
    Flux --> Enrichissement
    Enrichissement --> Predictions[Prédictions CSV]
    Evaluation --> Predictions
```

## Lancer la démonstration

Depuis la racine, avec Python 3.13 sous Windows ou `.venv/bin/python` sous Linux et macOS.

```powershell
python -m venv .venv
$py = '.venv/Scripts/python.exe'
& $py -m pip install -r requirements-demo.txt
& $py scripts/run_demo.py
```

Le script génère deux captures de trafic UDP fictif sur disque, évalue les quatre modèles et vérifie que les prédictions correspondent à l’ordre des flux. Les entrées et les résultats sont dans `out/demo/`. Les scores de démonstration mesurent une séparation construite sur des données synthétiques.

## Utiliser ses propres captures

Depuis la racine, avec Python 3.13 et des captures que tu es autorisé à analyser. Les captures, intervalles et CSV du cours sont conservés localement. Un CSV d’entraînement déjà extrait permet de commencer directement à l’évaluation.

```powershell
python -m venv .venv
$py = '.venv/Scripts/python.exe'
& $py -m pip install -r requirements.txt
New-Item -ItemType Directory -Force data,out | Out-Null
```

Placer les captures d’entraînement dans `data/TRAIN/`, les captures de test dans `data/TEST/`, ainsi que `TRAIN.gt` et `FLOW_LIST_1.csv` dans `data/`. Sous Linux ou macOS, utiliser `.venv/bin/python` et `mkdir -p data out`.

```powershell
& $py scripts/flows_from_pcaps.py --pcap-dir data/TRAIN --gt data/TRAIN.gt --output data/TRAIN_flows.csv
& $py scripts/evaluate_models.py --train data/TRAIN_flows.csv --test-size 0.2 --seed 42
& $py scripts/extract_test_flows.py --pcap-dir data/TEST --output data/TEST_flows.csv
& $py scripts/enrich_flow_list.py --flow-list data/FLOW_LIST_1.csv --test-flows data/TEST_flows.csv --output data/FLOW_LIST_1_enriched.csv
& $py scripts/train_and_predict.py --train-flows data/TRAIN_flows.csv --flow-list data/FLOW_LIST_1_enriched.csv --model mlp --output out/predictions.csv
```

Le format d’entrée utilise les horodatages de début et de fin en millisecondes, la paire IP/port de chaque extrémité et le protocole. Le CSV d’entraînement contient aussi `label` (0 ou 1). Le pipeline accepte les variantes de noms `first_seen_ms`, `last_seen_ms` et `lab`. Le [notebook](model_evaluation.ipynb) utilise les données de `data/` et lit les sorties optionnelles `predictions_<modèle>.csv` produites dans `out/` avec `--model all`.

## Résultats du rapport de cours

Validation stratifiée 80/20 sur les flux d’entraînement avec la graine 42. Ces scores sont les valeurs consignées dans le rapport initial.

| Modèle | Précision | Rappel | F1 | ROC-AUC |
|---|---:|---:|---:|---:|
| KNN | 0,8731 | 0,9269 | 0,8992 | 0,9906 |
| Naive Bayes gaussien | 0,8511 | 0,9559 | 0,9004 | 0,9839 |
| Forêt aléatoire | 0,8796 | 0,9259 | 0,9021 | 0,9939 |
| MLP | 0,8525 | 0,9904 | 0,9163 | 0,9917 |

Le MLP obtient le meilleur rappel et le meilleur F1 dans cette validation. L’étiquetage par chevauchement temporel peut inclure des flux ordinaires pendant un incident. Un découpage aléatoire des flux peut aussi placer des observations issues d’une même capture dans les deux ensembles, ce qui limite ce que ces scores disent sur de nouvelles captures.
