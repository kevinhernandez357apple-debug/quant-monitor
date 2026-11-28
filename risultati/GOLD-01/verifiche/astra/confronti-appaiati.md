# Effetto delle modifiche rispetto ai controlli

GOLD-01, dal 21 maggio 2010 al 13 novembre 2026. I valori sono differenze fra la configurazione e il controllo appaiato indicato. Ciascun confronto conserva il PAC originale, con identici costi e flussi per quel caso. L’identificativo identifica una specifica congelata; i job, le versioni, le differenze annuali di TWR e tutti e sei gli scenari figurano nel [registro JSON](confronti-appaiati.json).

Nel caso base con 500 USD mensili, lo scarto finale si riconcilia con la differenza di risultato lordo delle posizioni meno la differenza di attriti e la variazione della riserva finale di liquidazione. Il risultato lordo dipende anche da quando si è esposti. L’esposizione media da sola non identifica un effetto causale.

| Lotto | Configurazione | Controllo | Δ saldo USD | Δ anni sopra PAC | Δ drawdown pp | Δ esposizione pp | Δ lordo USD | Δ costi USD | Δ turnover USD | Δ esecuzioni |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | [G099-01-LF](../../jobs/1e8c3c90aa4aed72dbcd09e2/result.json) | [G088-01-LF](../../jobs/1e958480a509f0503781bb25/result.json) | -3010.58 | -4 | +8.18 | +2.59 | -4655.13 | -1644.55 | -432679.94 | +10 |
| 1 | [G099-02-LF](../../jobs/d335ac9b7e7ec8bc0d0359a3/result.json) | [G088-01-LF](../../jobs/1e958480a509f0503781bb25/result.json) | -34006.23 | -3 | +10.46 | -1.51 | -38272.02 | -4265.79 | -1367734.41 | -12 |
| 1 | [G100-01-LF](../../jobs/9714b1050583428db1086453/result.json) | [G074-01-LF](../../jobs/c8d29f68a4126b3a501121f5/result.json) | -8486.45 | -5 | -7.32 | -23.89 | -25809.70 | -17312.96 | +4496580.15 | +1403 |
| 1 | [G101-01-LF](../../jobs/1e397da38ae2a8c01ea40f96/result.json) | [G101-CTRL-MEAN-01-LF](../../jobs/006ed0da057b171a9194bf3d/result.json) | -29965.28 | -2 | +9.61 | +4.82 | -32261.36 | -2296.08 | -896127.56 | -9 |
| 1 | [G102-01-LF](../../jobs/af73090a267ddee80c06b578/result.json) | [G009-01-LF](../../jobs/b0a4c82e8ad3e14dd62c9b9b/result.json) | +56549.26 | -1 | -7.05 | +1.72 | +61800.95 | +5251.69 | -1407107.70 | -42 |
| 1 | [G103-01-LF](../../jobs/a6465e840a1b29abfbfb7b10/result.json) | [G103-CTRL-STD-01-LF](../../jobs/f3f7c00ecd862f1b1e984390/result.json) | -109.20 | -1 | -6.93 | +1.12 | +828.50 | +959.02 | +1282435.07 | +12 |
| 1 | [G104-01-LF](../../jobs/18678a5a38716465d46dd6c4/result.json) | [G022-01-LF](../../jobs/37a4186f03f29072cfb97c74/result.json) | +47092.40 | +3 | -62.43 | -4.59 | +25058.15 | -22034.25 | -120108278.97 | -3148 |
| 1 | [G105-01-LF](../../jobs/1c5cdbd570d279bdb54df931/result.json) | [G069-01-LF](../../jobs/9ee9b08c58808486307c00a9/result.json) | -4736.11 | +0 | -24.67 | -24.66 | -12723.89 | -7995.86 | -21317.71 | +105 |
| 2 | [G099-03-LF](../../jobs/59add56040a330b6c9e9f584/result.json) | [G088-01-LF](../../jobs/1e958480a509f0503781bb25/result.json) | -25293.60 | +0 | +10.11 | +5.74 | -26164.30 | -870.70 | -543026.48 | +18 |
| 2 | [G100-02-LF](../../jobs/04134a46bbaacfaa7bb9b6f3/result.json) | [G077-01-LF](../../jobs/bc45815a61da06e2bc0bca63/result.json) | -15731.35 | -2 | -3.17 | -15.45 | -28081.02 | -12349.67 | +1094556.63 | +78 |
| 2 | [G100-03-LF](../../jobs/ecd44632bd135ef11ae10b55/result.json) | [G074-01-LF](../../jobs/c8d29f68a4126b3a501121f5/result.json) | +4675.23 | -3 | -4.11 | -7.92 | -2052.70 | -6721.32 | +2751152.25 | +630 |
| 2 | [G101-02-LF](../../jobs/f322d9c00015bb78300e3ea8/result.json) | [G101-CTRL-MEAN-02-LF](../../jobs/099f79e7b3b7381971966877/result.json) | -25432.01 | +1 | -7.26 | +6.05 | -21941.92 | +3490.09 | -45671.69 | -3 |
| 2 | [G102-02-LF](../../jobs/2d9869cb93717fbbf42cd003/result.json) | [G009-01-LF](../../jobs/b0a4c82e8ad3e14dd62c9b9b/result.json) | +51848.94 | -1 | -0.51 | -0.26 | +55295.20 | +3446.25 | -2220676.33 | -49 |
| 2 | [G103-02-LF](../../jobs/3d74f39fbd64452c3b15a91e/result.json) | [G103-CTRL-STD-02-LF](../../jobs/f89d56042146b1f4453b7426/result.json) | +16153.96 | +0 | -15.14 | +2.85 | +18302.41 | +2148.45 | +3267881.82 | +56 |
| 2 | [G104-02-LF](../../jobs/0edf10b44aeb25f33d9fc46e/result.json) | [G022-01-LF](../../jobs/37a4186f03f29072cfb97c74/result.json) | +47005.75 | +3 | -59.28 | -4.42 | +24901.16 | -22104.59 | -120271690.53 | -3148 |
| 2 | [G106-01-LF](../../jobs/d5e0c93dd9008f7f8601b561/result.json) | [G070-02-LF](../../jobs/05c2b33c831d5863fc75473e/result.json) | -89.90 | +1 | -0.34 | -0.51 | -361.00 | -270.36 | -273203.50 | -114 |
| 3 | [G099-04-LF](../../jobs/cc4cda34854bd9da48e86d16/result.json) | [G088-01-LF](../../jobs/1e958480a509f0503781bb25/result.json) | -14658.33 | -2 | +3.13 | -5.32 | -20177.48 | -5519.14 | -652861.71 | -1 |
| 3 | [G099-05-LF](../../jobs/2eebba6c2accc31e13e341cc/result.json) | [G088-01-LF](../../jobs/1e958480a509f0503781bb25/result.json) | -4025.22 | -1 | +4.32 | +0.38 | -5273.98 | -1248.76 | -481327.94 | +12 |
| 3 | [G100-04-LF](../../jobs/ad78b5eda464e50f471e078a/result.json) | [G077-01-LF](../../jobs/bc45815a61da06e2bc0bca63/result.json) | -2368.57 | -3 | -0.71 | -5.33 | -7503.61 | -5135.03 | +911034.74 | +34 |
| 3 | [G101-03-LF](../../jobs/fb588a40dc92bc05c42c6239/result.json) | [G101-CTRL-MEAN-03-LF](../../jobs/3fe30d0a4507aba20157327f/result.json) | -30989.22 | +0 | +15.54 | +3.60 | -35882.14 | -4892.92 | -292827.74 | +17 |
| 3 | [G102-03-LF](../../jobs/17499b54b53c8d18789be78d/result.json) | [G009-01-LF](../../jobs/b0a4c82e8ad3e14dd62c9b9b/result.json) | +44991.87 | -2 | +5.38 | +7.45 | +51207.13 | +6215.26 | -4271441.44 | -78 |
| 3 | [G103-03-LF](../../jobs/74246eb01b185b813bfaf247/result.json) | [G103-CTRL-STD-03-LF](../../jobs/9400831a7b1f0d2b5912ab73/result.json) | +5208.87 | +1 | +4.42 | +0.96 | +5445.90 | +237.03 | +408793.03 | +22 |
| 3 | [G105-02-LF](../../jobs/1723bdc118604ea347e5a1b6/result.json) | [G069-01-LF](../../jobs/9ee9b08c58808486307c00a9/result.json) | -7220.53 | -1 | -21.55 | -22.06 | -13439.27 | -6226.82 | -181392.61 | +101 |
| 3 | [G106-02-LF](../../jobs/163ab9918c53d95f22409b00/result.json) | [G070-02-LF](../../jobs/05c2b33c831d5863fc75473e/result.json) | -835.50 | +0 | -0.55 | -1.20 | -1319.90 | -483.67 | -295063.45 | -130 |
| 4 | [G099-06-LF](../../jobs/882c49d1b639071d0231e5e4/result.json) | [G088-01-LF](../../jobs/1e958480a509f0503781bb25/result.json) | +6812.78 | -2 | +4.88 | +0.71 | +6336.98 | -475.79 | -417796.91 | -6 |
| 4 | [G100-05-LF](../../jobs/291c8d64860f85fecfee2e25/result.json) | [G074-01-LF](../../jobs/c8d29f68a4126b3a501121f5/result.json) | -1367.39 | -2 | -10.91 | -27.04 | -19559.81 | -18182.86 | +1073207.27 | +744 |
| 4 | [G100-06-LF](../../jobs/874fcb8601ac28865fa21531/result.json) | [G077-01-LF](../../jobs/bc45815a61da06e2bc0bca63/result.json) | -13682.98 | -2 | -6.29 | -17.90 | -27531.99 | -13849.01 | +339786.74 | +75 |
| 4 | [G101-04-LF](../../jobs/9d7bbc08c79d230af9afb0a7/result.json) | [G101-CTRL-MEAN-04-LF](../../jobs/a29d7be3d3275415f1ee6f70/result.json) | -13354.57 | +0 | +5.17 | +5.66 | -16094.87 | -2740.30 | -461044.34 | -6 |
| 4 | [G102-04-LF](../../jobs/bdc98b32b59ad116df56265d/result.json) | [G009-01-LF](../../jobs/b0a4c82e8ad3e14dd62c9b9b/result.json) | +46375.07 | -1 | -0.03 | +5.16 | +51901.00 | +5525.93 | -4662260.27 | -84 |
| 4 | [G104-03-LF](../../jobs/c964710eea5c6826f02360c6/result.json) | [G022-01-LF](../../jobs/37a4186f03f29072cfb97c74/result.json) | +46786.25 | +3 | -62.81 | -4.62 | +24203.38 | -22582.87 | -123321692.66 | -3200 |
| 4 | [G105-RES-01-LF](../../jobs/996e7a5bb1cd20d70a421455/result.json) | [G105-01-LF](../../jobs/1c5cdbd570d279bdb54df931/result.json) | +7787.22 | +0 | +2.51 | +1.23 | +8954.53 | +1166.58 | +112963.65 | +40 |
| 4 | [G106-03-LF](../../jobs/c8bba3bb8cc6682a143c876f/result.json) | [G070-01-LF](../../jobs/a4bbd1e0a9b4277e20125321/result.json) | +756.15 | +0 | -0.56 | -0.69 | +433.21 | -322.93 | -202920.38 | -99 |
| 5 | [G099-07-LF](../../jobs/b2708eda1b1c963f5955afbc/result.json) | [G088-01-LF](../../jobs/1e958480a509f0503781bb25/result.json) | -3263.20 | -1 | +2.49 | +1.54 | -3494.41 | -231.20 | +188801.32 | +7 |
| 5 | [G099-08-LF](../../jobs/27612202802606e55de49291/result.json) | [G088-01-LF](../../jobs/1e958480a509f0503781bb25/result.json) | +3689.86 | +1 | -0.17 | +0.01 | +3716.37 | +26.51 | -216324.53 | +25 |
| 5 | [G100-07-LF](../../jobs/c59e4c458c4167bf611eb2d5/result.json) | [G074-01-LF](../../jobs/c8d29f68a4126b3a501121f5/result.json) | +16219.06 | -2 | -3.97 | -8.51 | +9336.28 | -6877.64 | +884674.04 | +357 |
| 5 | [G100-08-LF](../../jobs/20e9e0789ebc0350a82739c1/result.json) | [G077-01-LF](../../jobs/bc45815a61da06e2bc0bca63/result.json) | +6168.56 | -3 | -1.77 | -5.77 | +1032.97 | -5135.58 | +406249.58 | +39 |
| 5 | [G103-04-LF](../../jobs/af6c9dcfaf5cee499178b908/result.json) | [G103-CTRL-STD-04-LF](../../jobs/17bba4f13097a141c3481ce7/result.json) | +21518.25 | +0 | -3.54 | +2.84 | +23454.03 | +1935.78 | +2669611.67 | +55 |
| 5 | [G104-04-LF](../../jobs/ac4195f6342427ed996d8d73/result.json) | [G022-01-LF](../../jobs/37a4186f03f29072cfb97c74/result.json) | +46295.47 | +3 | -60.70 | -4.49 | +23692.42 | -22603.05 | -123424025.82 | -3200 |
| 5 | [G105-RES-02-LF](../../jobs/c76af1d3f4105854a257c2d1/result.json) | [G105-01-LF](../../jobs/1c5cdbd570d279bdb54df931/result.json) | -14019.55 | +0 | -2.46 | -2.13 | -16261.15 | -2240.13 | +712791.17 | +65 |
| 5 | [G106-04-LF](../../jobs/0f1403c025fc86e03d17672a/result.json) | [G070-01-LF](../../jobs/a4bbd1e0a9b4277e20125321/result.json) | -86.69 | +0 | -0.91 | -1.63 | -710.83 | -624.14 | -223633.06 | -120 |

Configurazioni ammesse nel ciclo: 40. Confronti appaiati principali disponibili: 40. Confronti primari o aggiuntivi ancora privi di un esito: 0.
