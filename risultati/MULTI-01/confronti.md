# Confronti MULTI-01

Le differenze in USD confrontano il saldo di liquidazione con i due PAC dopo commissioni. Sviluppo 2019–2022, validazione storica 2023–2025 e periodo 2019–2025 hanno conti distinti. Per Xetra-Gold lo sviluppo comprende solo il 2022 e il conto continuo parte dal 2022. Ciascuno parte da 10.000 USD e riceve 500 USD al mese a partire dal secondo mese. Sull’ETF globale i due PAC coincidono.

| Insieme | Finestra | Costo | Sopra PAC proprio | Sopra PAC globale | Sopra entrambi | Tutti gli anni e DD ≤35% |
|---|---|---|---:|---:|---:|---:|
| 96 iniziali | 2023–25 | base | 2 | 23 | 1 | 0 |
| 96 iniziali | 2019–25 | base | 2 | 38 | 2 | 0 |
| 96 iniziali | 2023–25 | stress | 2 | 21 | 1 | 0 |
| 96 iniziali | 2019–25 | stress | 7 | 38 | 1 | 0 |
| 22 successive | 2023–25 | base | 1 | 5 | 1 | 0 |
| 22 successive | 2019–25 | base | 0 | 13 | 0 | 0 |
| 22 successive | 2023–25 | stress | 1 | 4 | 1 | 0 |
| 22 successive | 2019–25 | stress | 0 | 13 | 0 | 0 |
| Tutte (118) | 2023–25 | base | 3 | 28 | 2 | 0 |
| Tutte (118) | 2019–25 | base | 2 | 51 | 2 | 0 |
| Tutte (118) | 2023–25 | stress | 3 | 25 | 2 | 0 |
| Tutte (118) | 2019–25 | stress | 7 | 51 | 1 | 0 |

## Tutte le configurazioni

Il segno dei due eccessi identifica quali battono ciascun PAC. La tabella è ordinata per strumento e identificativo. La dashboard permette di cambiare periodo e costi e di aprire la curva di ogni regola.

| Regola | Lotto | Eccesso su proprio, continuo USD | Eccesso su globale, continuo USD | Eccesso su proprio 2023–25 USD | Eccesso su globale 2023–25 USD | DD 2023–25 | Anni vinti su entrambi 2023–25 |
|---|---:|---:|---:|---:|---:|---:|---:|
| [`GLOBAL-breakout-1`](batches/003.json) | 3 | -31.793,96 | -31.793,96 | -9.912,89 | -9.912,89 | 7.3% | 0/3 |
| [`GLOBAL-breakout-2`](batches/003.json) | 3 | -27.737,52 | -27.737,52 | -9.778,19 | -9.778,19 | 12.2% | 0/3 |
| [`GLOBAL-consensus-1`](batches/008.json) | 8 | -16.378,47 | -16.378,47 | -3.295,23 | -3.295,23 | 10.0% | 0/3 |
| [`GLOBAL-drawdown-1`](batches/008.json) | 8 | -18.465,00 | -18.465,00 | -4.803,29 | -4.803,29 | 17.0% | 0/3 |
| [`GLOBAL-ema_cross-1`](batches/006.json) | 6 | -16.000,91 | -16.000,91 | -4.788,66 | -4.788,66 | 9.2% | 0/3 |
| [`GLOBAL-ema_cross-2`](batches/007.json) | 7 | -21.100,39 | -21.100,39 | -7.699,32 | -7.699,32 | 16.3% | 0/3 |
| [`GLOBAL-momentum-1`](batches/002.json) | 2 | -12.043,06 | -12.043,06 | -1.591,98 | -1.591,98 | 10.5% | 0/3 |
| [`GLOBAL-momentum-2`](batches/002.json) | 2 | -16.662,93 | -16.662,93 | -2.758,20 | -2.758,20 | 15.5% | 0/3 |
| [`GLOBAL-reversion-1`](batches/004.json) | 4 | -33.703,86 | -33.703,86 | -9.467,29 | -9.467,29 | 13.7% | 0/3 |
| [`GLOBAL-reversion-2`](batches/005.json) | 5 | -27.114,72 | -27.114,72 | -7.055,03 | -7.055,03 | 4.9% | 0/3 |
| [`GLOBAL-sma-1`](batches/001.json) | 1 | -17.870,62 | -17.870,62 | -5.092,21 | -5.092,21 | 14.7% | 0/3 |
| [`GLOBAL-sma-2`](batches/001.json) | 1 | -14.184,98 | -14.184,98 | -4.015,48 | -4.015,48 | 16.5% | 0/3 |
| [`GLOBAL-vol_budget-1`](batches/005.json) | 5 | -20.238,79 | -20.238,79 | -5.588,99 | -5.588,99 | 10.4% | 0/3 |
| [`GLOBAL-vol_budget-2`](batches/006.json) | 6 | -13.911,49 | -13.911,49 | -3.757,00 | -3.757,00 | 16.3% | 0/3 |
| [`SP500-breakout-1`](batches/003.json) | 3 | -38.958,45 | -27.463,42 | -9.734,98 | -8.141,84 | 8.6% | 0/3 |
| [`SP500-breakout-2`](batches/004.json) | 4 | -29.050,55 | -17.555,52 | -9.224,71 | -7.631,58 | 8.4% | 0/3 |
| [`SP500-consensus-1`](batches/008.json) | 8 | -20.643,31 | -9.148,28 | -3.070,77 | -1.477,63 | 10.5% | 0/3 |
| [`SP500-drawdown-1`](batches/008.json) | 8 | -23.097,23 | -11.602,20 | -5.364,52 | -3.771,38 | 18.6% | 0/3 |
| [`SP500-ema_cross-1`](batches/006.json) | 6 | -17.349,40 | -5.854,37 | -4.050,16 | -2.457,02 | 8.4% | 0/3 |
| [`SP500-ema_cross-2`](batches/007.json) | 7 | -14.716,34 | -3.221,32 | -3.275,56 | -1.682,42 | 10.0% | 0/3 |
| [`SP500-momentum-1`](batches/002.json) | 2 | -22.619,83 | -11.124,81 | -4.685,52 | -3.092,38 | 11.7% | 0/3 |
| [`SP500-momentum-2`](batches/002.json) | 2 | -16.123,48 | -4.628,45 | -2.919,84 | -1.326,71 | 19.2% | 0/3 |
| [`SP500-reversion-1`](batches/004.json) | 4 | -42.611,74 | -31.116,71 | -11.703,34 | -10.110,20 | 16.0% | 0/3 |
| [`SP500-reversion-2`](batches/005.json) | 5 | -37.962,96 | -26.467,94 | -9.561,61 | -7.968,47 | 7.3% | 0/3 |
| [`SP500-sma-1`](batches/001.json) | 1 | -19.417,03 | -7.922,00 | -4.870,51 | -3.277,37 | 11.9% | 0/3 |
| [`SP500-sma-2`](batches/001.json) | 1 | -23.852,89 | -12.357,87 | -6.766,89 | -5.173,75 | 18.7% | 0/3 |
| [`SP500-vol_budget-1`](batches/005.json) | 5 | -25.963,29 | -14.468,26 | -6.892,49 | -5.299,35 | 13.4% | 0/3 |
| [`SP500-vol_budget-2`](batches/006.json) | 6 | -16.056,63 | -4.561,60 | -3.876,17 | -2.283,04 | 18.4% | 0/3 |
| [`NASDAQ100-breakout-1`](batches/003.json) | 3 | -43.771,96 | -10.951,97 | -12.314,99 | -4.363,95 | 11.8% | 0/3 |
| [`NASDAQ100-breakout-2`](batches/004.json) | 4 | -46.550,85 | -13.730,86 | -15.230,05 | -7.279,01 | 16.3% | 0/3 |
| [`NASDAQ100-consensus-1`](batches/008.json) | 8 | -21.099,97 | 11.720,02 | -7.223,88 | 727,16 | 14.4% | 0/3 |
| [`NASDAQ100-drawdown-1`](batches/008.json) | 8 | -21.845,17 | 10.974,82 | -10.547,20 | -2.596,16 | 23.0% | 1/3 |
| [`NASDAQ100-ema_cross-1`](batches/007.json) | 7 | -38.867,48 | -6.047,49 | -11.248,80 | -3.297,76 | 19.2% | 0/3 |
| [`NASDAQ100-ema_cross-2`](batches/007.json) | 7 | -8.935,73 | 23.884,25 | -5.808,06 | 2.142,98 | 13.5% | 1/3 |
| [`NASDAQ100-momentum-1`](batches/002.json) | 2 | -16.371,87 | 16.448,12 | -7.111,34 | 839,70 | 13.5% | 1/3 |
| [`NASDAQ100-momentum-2`](batches/002.json) | 2 | -11.088,55 | 21.731,44 | -6.292,98 | 1.658,06 | 23.7% | 1/3 |
| [`NASDAQ100-reversion-1`](batches/004.json) | 4 | -64.837,80 | -32.017,81 | -18.163,86 | -10.212,82 | 17.8% | 0/3 |
| [`NASDAQ100-reversion-2`](batches/005.json) | 5 | -60.547,63 | -27.727,64 | -14.898,70 | -6.947,66 | 9.5% | 0/3 |
| [`NASDAQ100-sma-1`](batches/001.json) | 1 | -15.949,77 | 16.870,22 | -5.783,09 | 2.167,95 | 13.5% | 1/3 |
| [`NASDAQ100-sma-2`](batches/001.json) | 1 | -16.445,62 | 16.374,37 | -8.616,32 | -665,28 | 22.8% | 1/3 |
| [`NASDAQ100-vol_budget-1`](batches/005.json) | 5 | -41.601,87 | -8.781,88 | -11.150,29 | -3.199,25 | 9.8% | 0/3 |
| [`NASDAQ100-vol_budget-2`](batches/006.json) | 6 | -36.096,11 | -3.276,12 | -9.151,66 | -1.200,62 | 18.0% | 0/3 |
| [`BTC-breakout-1`](batches/003.json) | 3 | -183.676,60 | 142.274,69 | -41.105,62 | 462,94 | 30.7% | 0/3 |
| [`BTC-breakout-2`](batches/004.json) | 4 | -225.458,48 | 100.492,81 | -52.931,07 | -11.362,51 | 34.2% | 0/3 |
| [`BTC-consensus-1`](batches/008.json) | 8 | -193.383,21 | 132.568,09 | -35.214,42 | 6.354,15 | 34.2% | 0/3 |
| [`BTC-drawdown-1`](batches/008.json) | 8 | -270.663,76 | 55.287,53 | -50.552,86 | -8.984,30 | 40.4% | 0/3 |
| [`BTC-ema_cross-1`](batches/007.json) | 7 | -212.601,28 | 113.350,02 | -43.317,45 | -1.748,89 | 44.1% | 0/3 |
| [`BTC-ema_cross-2`](batches/007.json) | 7 | -217.535,21 | 108.416,08 | -31.588,14 | 9.980,42 | 37.3% | 0/3 |
| [`BTC-momentum-1`](batches/002.json) | 2 | -206.149,29 | 119.802,01 | -36.151,53 | 5.417,04 | 31.5% | 0/3 |
| [`BTC-momentum-2`](batches/003.json) | 3 | -56.001,58 | 269.949,72 | -18.481,20 | 23.087,36 | 34.2% | 0/3 |
| [`BTC-reversion-1`](batches/004.json) | 4 | -385.244,52 | -59.293,22 | -57.233,35 | -15.664,78 | 28.5% | 0/3 |
| [`BTC-reversion-2`](batches/005.json) | 5 | -359.495,90 | -33.544,60 | -47.321,70 | -5.753,14 | 20.2% | 0/3 |
| [`BTC-sma-1`](batches/001.json) | 1 | -264.606,72 | 61.344,58 | -46.720,76 | -5.152,19 | 41.0% | 0/3 |
| [`BTC-sma-2`](batches/001.json) | 1 | -269.024,06 | 56.927,24 | -48.539,74 | -6.971,17 | 39.6% | 0/3 |
| [`BTC-vol_budget-1`](batches/005.json) | 5 | -367.701,91 | -41.750,61 | -54.125,01 | -12.556,45 | 14.8% | 0/3 |
| [`BTC-vol_budget-2`](batches/006.json) | 6 | -347.365,31 | -21.414,01 | -45.826,72 | -4.258,16 | 13.0% | 0/3 |
| [`M09-turnover-BTC-sma-1`](batches/009.json) | 9 | -228.318,59 | 97.632,70 | -42.801,25 | -1.232,68 | 47.0% | 0/3 |
| [`M10-risk-BTC-momentum-1`](batches/010.json) | 10 | -259.875,88 | 66.075,42 | -40.768,19 | 800,37 | 24.3% | 0/3 |
| [`M12-turnover-BTC-reversion-1`](batches/012.json) | 12 | -376.033,24 | -50.081,95 | -52.874,25 | -11.305,69 | 17.4% | 0/3 |
| [`M13-turnover-BTC-reversion-2`](batches/013.json) | 13 | -370.372,83 | -44.421,53 | -50.533,86 | -8.965,30 | 23.2% | 0/3 |
| [`M14-risk-BTC-vol_budget-2`](batches/014.json) | 14 | -347.365,31 | -21.414,01 | -45.826,72 | -4.258,16 | 13.0% | 0/3 |
| [`M15-risk-BTC-ema_cross-2`](batches/015.json) | 15 | -262.825,73 | 63.125,57 | -37.709,69 | 3.858,88 | 28.9% | 0/3 |
| [`M16-risk-BTC-consensus-1`](batches/016.json) | 16 | -228.546,50 | 97.404,80 | -35.623,94 | 5.944,62 | 25.6% | 0/3 |
| [`M17-risk-M09-turnover-BTC-sma-1`](batches/017.json) | 17 | -272.327,96 | 53.623,34 | -45.154,30 | -3.585,73 | 37.3% | 0/3 |
| [`M20-risk-M12-turnover-BTC-reversion-1`](batches/020.json) | 20 | -373.286,95 | -47.335,65 | -53.214,92 | -11.646,36 | 13.2% | 0/3 |
| [`ETH-breakout-1`](batches/003.json) | 3 | -55.845,96 | 270.233,15 | -2.901,84 | 2.033,63 | 33.1% | 0/3 |
| [`ETH-breakout-2`](batches/004.json) | 4 | -212.653,17 | 113.425,95 | -2.469,60 | 2.465,88 | 44.1% | 1/3 |
| [`ETH-consensus-1`](batches/008.json) | 8 | -199.227,55 | 126.851,57 | -19.058,38 | -14.122,90 | 57.1% | 0/3 |
| [`ETH-drawdown-1`](batches/008.json) | 8 | -238.712,61 | 87.366,51 | -18.885,02 | -13.949,54 | 43.4% | 0/3 |
| [`ETH-ema_cross-1`](batches/007.json) | 7 | 8.354,57 | 334.433,68 | 10.693,31 | 15.628,79 | 40.3% | 1/3 |
| [`ETH-ema_cross-2`](batches/007.json) | 7 | -112.022,67 | 214.056,44 | -12.441,52 | -7.506,04 | 57.8% | 0/3 |
| [`ETH-momentum-1`](batches/002.json) | 2 | -177.378,92 | 148.700,19 | -23.033,88 | -18.098,40 | 60.6% | 0/3 |
| [`ETH-momentum-2`](batches/003.json) | 3 | -288.103,83 | 37.975,29 | -27.550,38 | -22.614,90 | 70.5% | 0/3 |
| [`ETH-reversion-1`](batches/004.json) | 4 | -388.580,65 | -62.501,54 | -21.871,90 | -16.936,42 | 47.7% | 0/3 |
| [`ETH-reversion-2`](batches/005.json) | 5 | -372.984,22 | -46.905,10 | -7.817,04 | -2.881,56 | 40.5% | 0/3 |
| [`ETH-sma-1`](batches/001.json) | 1 | -160.463,31 | 165.615,81 | -9.469,62 | -4.534,14 | 49.0% | 0/3 |
| [`ETH-sma-2`](batches/001.json) | 1 | -284.945,05 | 41.134,07 | -23.699,78 | -18.764,30 | 65.6% | 0/3 |
| [`ETH-vol_budget-1`](batches/006.json) | 6 | -364.747,67 | -38.668,55 | -18.452,07 | -13.516,59 | 13.6% | 0/3 |
| [`ETH-vol_budget-2`](batches/006.json) | 6 | -364.445,80 | -38.366,68 | -17.992,95 | -13.057,47 | 19.9% | 0/3 |
| [`M09-risk-ETH-sma-2`](batches/009.json) | 9 | -297.684,63 | 28.394,48 | -21.177,84 | -16.242,36 | 53.9% | 0/3 |
| [`M10-turnover-ETH-momentum-1`](batches/010.json) | 10 | -131.893,67 | 194.185,45 | -22.431,76 | -17.496,28 | 58.2% | 0/3 |
| [`M11-risk-ETH-momentum-2`](batches/011.json) | 11 | -304.804,62 | 21.274,49 | -24.682,77 | -19.747,29 | 58.4% | 0/3 |
| [`M11-turnover-ETH-breakout-1`](batches/011.json) | 11 | -253.071,45 | 73.007,66 | -7.762,01 | -2.826,53 | 31.8% | 0/3 |
| [`M12-risk-ETH-reversion-1`](batches/012.json) | 12 | -383.893,30 | -57.814,18 | -20.644,51 | -15.709,03 | 37.3% | 0/3 |
| [`M13-risk-ETH-reversion-2`](batches/013.json) | 13 | -370.747,59 | -44.668,47 | -10.278,25 | -5.342,78 | 31.6% | 0/3 |
| [`M14-turnover-ETH-vol_budget-2`](batches/014.json) | 14 | -361.760,86 | -35.681,74 | -17.050,10 | -12.114,62 | 18.0% | 0/3 |
| [`M15-turnover-ETH-ema_cross-1`](batches/015.json) | 15 | -53.627,73 | 272.451,38 | 3.739,45 | 8.674,93 | 46.7% | 1/3 |
| [`M16-turnover-ETH-consensus-1`](batches/016.json) | 16 | -186.700,70 | 139.378,42 | -18.655,01 | -13.719,53 | 55.3% | 0/3 |
| [`M18-risk-M10-turnover-ETH-momentum-1`](batches/018.json) | 18 | -205.175,01 | 120.904,11 | -20.221,01 | -15.285,53 | 47.0% | 0/3 |
| [`M20-turnover-M12-risk-ETH-reversion-1`](batches/020.json) | 20 | -387.261,45 | -61.182,34 | -24.315,16 | -19.379,68 | 49.7% | 0/3 |
| [`M21-turnover-M13-risk-ETH-reversion-2`](batches/021.json) | 21 | -370.606,45 | -44.527,34 | -22.098,61 | -17.163,13 | 43.6% | 0/3 |
| [`M23-risk-M15-turnover-ETH-ema_cross-1`](batches/023.json) | 23 | -168.238,36 | 157.840,76 | -1.697,43 | 3.238,05 | 37.1% | 1/3 |
| [`GOLD_ETC-breakout-1`](batches/003.json) | 3 | -19.893,50 | 2.096,75 | -16.143,27 | -1.875,84 | 11.9% | 0/3 |
| [`GOLD_ETC-breakout-2`](batches/004.json) | 4 | 728,42 | 22.718,67 | -392,15 | 13.875,27 | 10.1% | 0/3 |
| [`GOLD_ETC-drawdown-1`](batches/008.json) | 8 | -1.168,11 | 20.822,14 | 0,00 | 14.267,43 | 12.2% | 0/3 |
| [`GOLD_ETC-ema_cross-1`](batches/007.json) | 7 | -1.881,63 | 20.108,62 | -2.315,40 | 11.952,03 | 10.8% | 0/3 |
| [`GOLD_ETC-ema_cross-2`](batches/007.json) | 7 | -1.337,88 | 20.652,37 | -1.562,92 | 12.704,50 | 10.8% | 0/3 |
| [`GOLD_ETC-momentum-1`](batches/002.json) | 2 | -3.503,74 | 18.486,51 | -1.165,71 | 13.101,72 | 10.1% | 0/3 |
| [`GOLD_ETC-momentum-2`](batches/003.json) | 3 | -3.922,57 | 18.067,68 | -725,14 | 13.542,29 | 12.2% | 0/3 |
| [`GOLD_ETC-reversion-1`](batches/004.json) | 4 | -28.669,89 | -6.679,64 | -21.125,44 | -6.858,01 | 5.2% | 0/3 |
| [`GOLD_ETC-reversion-2`](batches/005.json) | 5 | -34.140,81 | -12.150,56 | -26.053,34 | -11.785,91 | 3.1% | 0/3 |
| [`GOLD_ETC-sma-1`](batches/001.json) | 1 | -4.136,41 | 17.853,84 | -1.541,51 | 12.725,92 | 10.8% | 0/3 |
| [`GOLD_ETC-sma-2`](batches/002.json) | 2 | -7.907,60 | 14.082,65 | -3.691,36 | 10.576,07 | 13.1% | 0/3 |
| [`GOLD_ETC-vol_budget-1`](batches/006.json) | 6 | -11.263,41 | 10.726,84 | -7.566,15 | 6.701,27 | 10.9% | 0/3 |
| [`GOLD_ETC-vol_budget-2`](batches/006.json) | 6 | -2.536,88 | 19.453,37 | -2.212,68 | 12.054,74 | 12.2% | 0/3 |
| [`EURUSD-breakout-1`](batches/003.json) | 3 | -2.013,64 | -40.365,08 | -1.512,43 | -12.404,65 | 8.0% | 0/3 |
| [`EURUSD-breakout-2`](batches/004.json) | 4 | -550,04 | -38.901,48 | -1.243,08 | -12.135,30 | 7.6% | 0/3 |
| [`EURUSD-drawdown-1`](batches/008.json) | 8 | 0,00 | -38.351,44 | 0,00 | -10.892,21 | 9.4% | 0/3 |
| [`EURUSD-ema_cross-1`](batches/007.json) | 7 | -699,75 | -39.051,19 | -1.159,66 | -12.051,88 | 8.6% | 0/3 |
| [`EURUSD-ema_cross-2`](batches/007.json) | 7 | -652,10 | -39.003,54 | -1.264,23 | -12.156,45 | 10.0% | 0/3 |
| [`EURUSD-momentum-1`](batches/002.json) | 2 | -2.036,22 | -40.387,66 | -2.433,46 | -13.325,68 | 12.7% | 0/3 |
| [`EURUSD-momentum-2`](batches/003.json) | 3 | -2.286,28 | -40.637,71 | -1.863,82 | -12.756,04 | 9.8% | 0/3 |
| [`EURUSD-reversion-1`](batches/005.json) | 5 | -3.287,69 | -41.639,13 | -1.760,25 | -12.652,47 | 7.9% | 0/3 |
| [`EURUSD-reversion-2`](batches/005.json) | 5 | -2.333,73 | -40.685,17 | -2.088,98 | -12.981,20 | 6.8% | 0/3 |
| [`EURUSD-sma-1`](batches/001.json) | 1 | -276,82 | -38.628,26 | -1.559,24 | -12.451,45 | 11.5% | 0/3 |
| [`EURUSD-sma-2`](batches/002.json) | 2 | -4.213,98 | -42.565,42 | -3.329,28 | -14.221,50 | 16.6% | 0/3 |
| [`EURUSD-vol_budget-1`](batches/006.json) | 6 | -767,41 | -39.118,85 | 40,49 | -10.851,73 | 9.4% | 0/3 |
| [`EURUSD-vol_budget-2`](batches/006.json) | 6 | 0,00 | -38.351,44 | 0,00 | -10.892,21 | 9.4% | 0/3 |

## Verifica separata del 2026

Ultima data comune 2026-11-27. Una regola per strumento, selezionata sui soli risultati di sviluppo (2019–2022, solo 2022 per l’ETC). I controlli diagnostici sono identificati nella tabella.

| Regola scelta | Motivo | Δ proprio USD | Δ globale USD | Drawdown |
|---|---|---:|---:|---:|
| GLOBAL-ema_cross-2 | Controllo diagnostico | -204,38 | -204,38 | 12.3% |
| SP500-breakout-2 | Controllo diagnostico | 109,16 | 277,85 | 4.5% |
| NASDAQ100-momentum-2 | Supera il filtro di sviluppo | 0,00 | -115,92 | 19.9% |
| BTC-breakout-2 | Controllo diagnostico | 3.462,15 | -1.377,82 | 12.5% |
| M10-turnover-ETH-momentum-1 | Controllo diagnostico | 324,97 | -5.948,53 | 41.7% |
| GOLD_ETC-breakout-1 | Supera il filtro di sviluppo | 2.320,71 | -778,89 | 19.0% |
| EURUSD-momentum-1 | Controllo diagnostico | 195,37 | -1.317,98 | 6.3% |
