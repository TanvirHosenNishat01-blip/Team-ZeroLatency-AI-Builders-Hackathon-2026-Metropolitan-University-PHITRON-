# Dataset

The benchmark file is the ULB Machine Learning Group credit-card fraud dataset (Dal Pozzolo et al.).

This workspace downloaded the public CSV mirror:

`https://storage.googleapis.com/download.tensorflow.org/data/creditcard.csv`

Kaggle (`mlg-ulb/creditcardfraud`) requires an account, so it was not used. The mirror matches the published schema (`Time`, `V1`–`V28`, `Amount`, `Class`) and the published fraud count of 492 out of 284,807 rows before deduplication.

The CSV is gitignored because it is about 150 MB. Restore it with:

```bash
curl -fsSL -o datasets/creditcard.csv \
  https://storage.googleapis.com/download.tensorflow.org/data/creditcard.csv
```

PowerShell:

```powershell
Invoke-WebRequest -Uri "https://storage.googleapis.com/download.tensorflow.org/data/creditcard.csv" -OutFile "datasets/creditcard.csv"
```

Expected SHA-256: `76274b691b16a6c49d3f159c883398e03ccd6d1ee12d9d8ee38f4b4b98551a89`

Do not describe this file as live card traffic. `V1`–`V28` are anonymized principal components.
