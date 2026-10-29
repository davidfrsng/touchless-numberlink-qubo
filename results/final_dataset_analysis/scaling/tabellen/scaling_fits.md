# Fits of solution quality vs. N and L (QA at 400 us)

Success rate: binomial logistic regression over all 103 instances (not embeddable = 0 of 10 runs), fit quality = McFadden R^2, x50 = size at 50 % fitted success. ARPD of the best read: LOWESS (frac 2/3, no robustness iterations; QA only embeddable), fit quality = R^2 of the smoothed values. TTS99 [s] (per read; SA CPU time, QA QPU access time, so not comparable between the solvers): least squares of log10 TTS on x over the solved instances only, slope = decades per unit of x, fit quality = R^2 on log10. Spearman rho for reference. 95% CIs (and the bands in the plots): percentile bootstrap over the instances, 1000 resamples, seed 0.

| metric | x | solver | encoding | model | n | slope [95% CI] | intercept | x50 [95% CI] | fit quality | Spearman rho |
|---|---|---|---|---|---|---|---|---|---|---|
| success | N | SA | cell | logistic | 103 | -0.1978 [-0.3020, -0.1496] | 7.396 | 37.39 [35.25, 39.61] | 0.389 | -0.74 |
| success | N | SA | edge | logistic | 103 | -0.1393 [-0.2014, -0.1024] | 7.848 | 56.32 [52.70, 60.67] | 0.368 | -0.63 |
| success | N | QA | cell | logistic | 103 | -0.2021 [-0.3293, -0.1316] | 5.171 | 25.59 [20.54, 28.65] | 0.309 | -0.50 |
| success | N | QA | edge | logistic | 103 | -0.2141 [-0.3515, -0.1326] | 6.255 | 29.22 [25.60, 31.54] | 0.357 | -0.60 |
| success | L | SA | cell | logistic | 103 | -2.6178 [-3.6943, -2.0552] | 12.716 | 4.86 [4.70, 5.03] | 0.541 | -0.81 |
| success | L | SA | edge | logistic | 103 | -0.9936 [-1.4198, -0.7387] | 7.363 | 7.41 [6.85, 8.15] | 0.339 | -0.70 |
| success | L | QA | cell | logistic | 103 | -3.0760 [-5.4673, -2.1916] | 11.358 | 3.69 [3.41, 3.95] | 0.535 | -0.61 |
| success | L | QA | edge | logistic | 103 | -2.3209 [-3.9786, -1.5817] | 9.212 | 3.97 [3.63, 4.25] | 0.448 | -0.64 |
| arpd | N | SA | cell | lowess | 103 | – | – | – | 0.568 | 0.75 |
| arpd | N | SA | edge | lowess | 103 | – | – | – | 0.448 | 0.61 |
| arpd | N | QA | cell | lowess | 98 | – | – | – | 0.715 | 0.80 |
| arpd | N | QA | edge | lowess | 97 | – | – | – | 0.766 | 0.84 |
| arpd | L | SA | cell | lowess | 103 | – | – | – | 0.744 | 0.81 |
| arpd | L | SA | edge | lowess | 103 | – | – | – | 0.527 | 0.71 |
| arpd | L | QA | cell | lowess | 98 | – | – | – | 0.520 | 0.75 |
| arpd | L | QA | edge | lowess | 97 | – | – | – | 0.211 | 0.53 |
| tts | N | SA | cell | log-linear | 58 | 0.1088 [0.0819, 0.1397] | -2.828 | – | 0.381 | 0.65 |
| tts | N | SA | edge | log-linear | 94 | 0.1006 [0.0869, 0.1136] | -3.563 | – | 0.592 | 0.75 |
| tts | N | QA | cell | log-linear | 19 | 0.0491 [-0.0644, 0.1689] | -2.283 | – | 0.039 | 0.19 |
| tts | N | QA | edge | log-linear | 26 | 0.0066 [-0.0890, 0.0917] | -1.546 | – | 0.001 | 0.08 |
| tts | L | SA | cell | log-linear | 58 | 1.1199 [0.8930, 1.4390] | -4.048 | – | 0.588 | 0.73 |
| tts | L | SA | edge | log-linear | 94 | 0.7102 [0.5809, 0.8627] | -3.293 | – | 0.582 | 0.81 |
| tts | L | QA | cell | log-linear | 19 | 1.3506 [0.3927, 2.1602] | -5.630 | – | 0.303 | 0.59 |
| tts | L | QA | edge | log-linear | 26 | 2.0080 [1.5182, 2.6805] | -9.033 | – | 0.532 | 0.74 |
