# Détection d’intrusion sur des flux réseau

Projet individuel réalisé par [Me-K](https://github.com/Me-K). Ce pipeline Python extrait des flux de captures PCAP, les étiquette à partir d’intervalles annotés et compare quatre classifieurs supervisés. La démonstration génère ses propres captures et produit un CSV de prédictions.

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

Prérequis de la procédure ci-dessous sous Windows : Python 3.13 et PowerShell.

```powershell
git clone https://github.com/Me-K/network-flow-intrusion-detection.git
cd network-flow-intrusion-detection
python -m venv .venv
$py = '.venv/Scripts/python.exe'
& $py -m pip install -r requirements-demo.txt
& $py scripts/run_demo.py
```

Le script génère deux captures UDP synthétiques, évalue les quatre modèles et vérifie l’ordre des 24 prédictions dans `out/demo/predictions.csv`. Les scores de cette démonstration reflètent la séparation construite dans les données synthétiques.

## Utiliser ses propres captures

Le dépôt contient le code et la démonstration synthétique. Les captures, annotations et CSV du projet de cours sont conservés localement. Un CSV d’entraînement déjà extrait permet de commencer directement à l’évaluation.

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
& $py scripts/format_checker.py out/predictions.csv --flow-list data/FLOW_LIST_1.csv
```

| Fichier | Format |
|---|---|
| `TRAIN.gt` | CSV d’intervalles avec `first_timestamp_ms` et `last_timestamp_ms` en millisecondes |
| `FLOW_LIST_1.csv` | Début et fin, IP et port de chaque extrémité, protocole |
| `TRAIN_flows.csv` | Flux extraits avec une colonne `label` valant `0` ou `1` |
| `predictions.csv` | Flux d’entrée dans le même ordre, avec la classe `label` et la probabilité `proba_1` |

Le pipeline accepte également `first_seen_ms`, `last_seen_ms` et `lab` comme noms de colonnes d’entrée. Pour utiliser le [notebook d’évaluation](model_evaluation.ipynb), installer JupyterLab et Matplotlib dans l’environnement Python, puis ouvrir le notebook depuis la racine. Il lit `data/TRAIN_flows.csv` et les sorties optionnelles `out/predictions_<modèle>.csv` produites avec `--model all`.

## Résultats du rapport de cours

Validation stratifiée 80/20 sur les flux d’entraînement avec la graine 42. Ces scores sont les valeurs consignées dans le rapport initial.

| Modèle | Précision | Rappel | F1 | ROC-AUC |
|---|---:|---:|---:|---:|
| KNN | 0,8731 | 0,9269 | 0,8992 | 0,9906 |
| Naive Bayes gaussien | 0,8511 | 0,9559 | 0,9004 | 0,9839 |
| Forêt aléatoire | 0,8796 | 0,9259 | 0,9021 | 0,9939 |
| MLP | 0,8525 | 0,9904 | 0,9163 | 0,9917 |

Le MLP obtient le meilleur rappel et le meilleur F1 dans cette validation. L’étiquetage par chevauchement temporel peut inclure des flux ordinaires pendant un incident. Un découpage aléatoire des flux peut aussi placer des observations issues d’une même capture dans les deux ensembles, ce qui limite ce que ces scores disent sur de nouvelles captures.
