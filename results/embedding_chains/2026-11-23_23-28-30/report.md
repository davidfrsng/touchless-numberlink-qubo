# Chain lengths of the QA embeddings: cell vs. edge

Check of the sentence in Sec. 6.3 (not reported in the paper):

> Its mean chain length is higher only because two thirds of the cell variables are auxiliary variables with mostly single-qubit chains, while the cell variables themselves need longer chains than the edge variables.

Instances embeddable in both encodings in the main run (QA 400 us): 97. `original` = embedding of the main run (best of seeds 0-4 by maximum chain length); `seedN` = new minorminer embedding with the parameters of the main run (tries=20, chainlength_patience=30, timeout=100 s, Advantage2_system1 graph of the main run), every seed kept.

## Verdict per part of the sentence

```
source                                       original  seed100  seed101  seed102  seed103  seed104
edge mean chain > cell mean chain (p<0.001)      True     True     True     True     True     True
aux share 0.6-0.73 ('two thirds')                True     True     True     True     True     True
aux single-qubit share > 0.5 ('mostly')          True     True     True     True     True     True
cell logical > edge in every instance            True     True     True     True     True     True
cell logical > edge (p<0.001)                    True     True     True     True     True     True
max chain cell >= edge in every instance         True    False     True     True    False    False
```

## Paired comparison per instance

Means over instances of per-embedding values; `n_*` = number of instances; `p_*` = one-sided Wilcoxon signed-rank test over instances.

```
source                     original  seed100  seed101  seed102  seed103  seed104
instances                        97       89       91       90       91       91
frac_aux                      0.659    0.655    0.656    0.656    0.656    0.657
frac_aux_min                  0.556    0.556    0.556    0.556    0.556    0.556
frac_aux_max                  0.717    0.717    0.717    0.717    0.717    0.717
frac_aux_len1                 0.939    0.943    0.937    0.936    0.931    0.929
frac_aux_len1_min             0.779    0.802    0.791    0.746    0.781    0.778
mean_chain_cell                2.17     2.18     2.21     2.22     2.24     2.24
mean_chain_cell_logical        4.44     4.46     4.56     4.55     4.63      4.6
mean_chain_cell_aux            1.07     1.07     1.08     1.08     1.08     1.09
mean_chain_edge                3.04     3.01     3.05     3.01     3.09     3.03
n_edge_mean_above_cell           93       83       89       87       86       86
p_edge_mean_above_cell     1.07e-17 5.99e-16 9.17e-17  1.3e-16 1.19e-16 1.61e-16
n_cell_logical_above_edge        97       89       91       90       91       91
p_cell_logical_above_edge  6.09e-18 1.28e-16 5.96e-17 8.72e-17 5.96e-17 5.96e-17
max_chain_cell                 8.73     8.79     9.19     9.18     9.41     9.25
max_chain_edge                 5.37      5.7     5.74     5.81     5.97     5.78
n_cell_max_above_edge            87       79       80       77       79       83
n_cell_max_equal_edge            10        8       11       13       11        7
p_cell_max_above_edge      2.18e-16 6.06e-14 3.35e-15 1.01e-14 4.57e-15 1.02e-15
n_longest_chain_is_aux            1        2        0        0        3        2
qubits_cell                     958      792      847      830      862      860
qubits_edge                     689      555      593      568      606      591
```

## All five seeds of the main run

From `embeddings.per_seed` of the dataset (mean and maximum chain length only, no split by variable type), every (instance, seed) pair with both encodings embedded:

```
   pairs  n_edge_mean_above_cell  n_cell_max_above_or_equal_edge
0    452                     427                             450
```

## QUBO graphs (original embeddings, means over instances)

```
enc                     cell     edge
n_vars                   376      181
n_logical                122      181
n_aux                    254        0
n_couplings         1.43e+03 2.08e+03
density               0.0291    0.118
mean_degree             7.04     18.4
mean_degree_logical       15     18.4
mean_degree_aux         3.08      NaN
max_degree              24.6     28.4
physical_qubits          958      689
```

## Regression of the chain length per variable (original embeddings)

OLS, reference = edge variable; `cell_logical` and `cell_aux` = extra chain length of a cell variable at equal degree; 95 % CI from a cluster bootstrap over instances (300 resamples).

```
                                          coef  ci_lo  ci_hi
model                      term                             
degree + type              intercept     -0.12 -0.278 0.0958
                           degree        0.171  0.157   0.18
                           cell_logical    2.8   2.41   3.15
                           cell_aux      0.687  0.498   0.83
degree + type + graph size intercept        -3  -3.38  -2.62
                           degree        0.145  0.134  0.154
                           cell_logical   2.18   1.84   2.49
                           cell_aux     -0.318  -0.42 -0.207
                           log2_n_vars   0.445  0.408  0.477
```

Spearman correlation of degree and chain length: cell (all) 0.787, cell logical 0.744, cell aux -0.011, edge 0.770

## Mean chain length at equal degree (degrees with at least 30 variables of a kind)

```
kind  cell aux  cell logical  edge
D                                 
1         1.14           NaN     1
2         1.07           NaN  1.06
3         1.12           NaN  1.12
4         1.09          1.04  1.51
5          NaN          1.38  1.61
6          NaN          1.42  1.69
7          NaN          1.88  1.94
8          NaN          2.01  1.97
9          NaN          2.59  1.96
10         NaN          2.88  2.03
11         NaN          3.21  2.44
12         NaN          3.57  2.47
13         NaN          4.14  2.62
14         NaN          4.43  2.75
15         NaN          4.87  2.71
16         NaN          5.08  3.05
17         NaN          5.21  2.97
18         NaN          5.96  3.22
19         NaN          6.37  3.34
20         NaN          7.04  3.45
21         NaN           7.2  3.36
22         NaN          8.08   3.7
23         NaN          7.69   3.6
24         NaN          8.14  3.95
25         NaN          8.21  3.85
26         NaN          9.18     4
27         NaN          9.95  4.16
28         NaN          10.3  4.19
29         NaN          11.5   4.6
30         NaN          11.5  4.66
31         NaN           NaN  4.44
32         NaN           NaN  4.73
33         NaN           NaN  5.07
34         NaN           NaN  5.24
35         NaN           NaN  5.14
36         NaN           NaN  5.75
37         NaN           NaN  5.73
38         NaN           NaN  5.25
39         NaN           NaN  6.21
40         NaN           NaN  5.92
41         NaN           NaN  6.38
42         NaN           NaN  6.54
43         NaN           NaN  6.48
44         NaN           NaN   6.1
45         NaN           NaN  6.46
46         NaN           NaN   6.2
47         NaN           NaN  7.63
48         NaN           NaN  7.59
```

## New embeddings

Failed (no complete embedding within the timeout): 51 {'cell': 23, 'edge': 28}

```
      count  mean  std   min  25%  50%  75%  max
enc                                             
cell    485  39.7 34.5 0.242 6.39 32.2 62.3  107
edge    485  27.6 33.5 0.121 3.45 13.5   37  114
```

## Files

- `embeddings_summary.csv`: one row per embedding (source, instance, encoding)
- `paired_tests.csv`, `regression.csv`, `chain_vs_degree.csv`: tables above
- `new_embeddings.jsonl.gz`: new embeddings (summary, chain length, degree and type per variable)
- `1_chain_length_distribution.png`
- `2_degree_distribution.png`
- `3_chain_vs_degree.png`
- `4_paired_per_instance.png`
- `5_robustness_over_seeds.png`
