# Appendice operativa GOLD-01, tranche 17–20

Ogni voce è una lettura transazionale distinta degli stessi job. Le istantanee possono sovrapporsi. Per l’unione usare gli ID univoci nel campo `proposals[].job`. Il checkpoint precedente conserva 251 configurazioni e 1.506 scenari. [Checkpoint dei 251](../GOLD-01/README.md)

- [20261128T131639Z](20261128T131639Z/README.md)
- [20261128T131850Z](20261128T131850Z/README.md)

Per verificare una cartella dalla radice del repository, eseguire

```bash
python3 -S -m lean.gold.astra_continuation --repo . --verify risultati/GOLD-01-LOTTI-17-20/20261128T131850Z
python3 -S -m lean.gold.astra_export --repo . --verify-only
```
