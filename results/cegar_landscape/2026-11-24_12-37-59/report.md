# Energy landscape of the CEGAR QUBOs

> Presumably, each cycle term trades a removed trap for a more rugged energy landscape, which pays off for the few short terms of the cell encoding but not for the many long terms of the edge encoding.

## Verdict (criteria fixed in README.md before the run)

```
variant                                                                                        cascade             log         log_allcolors
arm                                                                                            sa_cell sa_edge sa_cell sa_edge       sa_edge
V0 trap lifted by at least P in every run                                                         True    True    True    True          True
V1a trap no longer a 1-flip local minimum in >= 90 % of runs (strict removal)                    False   False   False   False         False
V1 trap basin weakened: descents after 8 random flips return to the trap less often (p < 0.01)   False   False   False    True         False
V2 more rugged: funnel (k=8) lower with the cycle terms (p < 0.01)                               False   False   False   False         False
V2b more rugged: autocorrelation length per variable shorter (p < 0.01)                          False    True   False   False         False
V3 funnel drop k=8 (base - cegar): larger for edge than cell (p < 0.05)                            NaN    True     NaN    True           NaN
V3 corr. length drop (base - cegar): larger for edge than cell (p < 0.05)                          NaN    True     NaN   False           NaN
```

## A Existing data (last iteration, per instance, two-sided Wilcoxon)

```
         variant      arm                                metric  cegar  control  p_two_sided  instances
0        cascade  sa_cell                        arpd_mean_read   12.9     11.4     1.25e-12         69
1        cascade  sa_cell  lowest_energy_reads_n_distinct_reads   2.54     3.86     0.000382         69
2        cascade  sa_edge                        arpd_mean_read   2.48     2.03     2.33e-10         33
3        cascade  sa_edge  lowest_energy_reads_n_distinct_reads   6.04     17.5      1.7e-05         33
4            log  sa_cell                        arpd_mean_read   12.9     11.4     7.74e-13         69
5            log  sa_cell  lowest_energy_reads_n_distinct_reads   2.47     3.86     0.000141         69
6            log  sa_edge                        arpd_mean_read   2.71     2.03     5.82e-09         33
7            log  sa_edge  lowest_energy_reads_n_distinct_reads   4.07     17.5     3.15e-05         33
8  log_allcolors  sa_edge                        arpd_mean_read   3.18     2.03     6.98e-10         33
9  log_allcolors  sa_edge  lowest_energy_reads_n_distinct_reads   3.55     17.5     1.18e-05         33
```

Mean number of cycle terms added after the trigger per run:

```
                       terms_after_trigger
cycle_variant arm                         
cascade       sa_cell                 23.5
              sa_edge                   38
log           sa_cell                 23.6
              sa_edge                 29.5
log_allcolors sa_edge                 52.6
```

## B Trap state (lowest-energy read of iteration 1 with a genuine cycle)

`trap_lift_over_P` = energy increase of the trap by the first cycle terms in units of P; `*_end_*` = class of the 1-flip local minimum reached by steepest descent from the trap (control: base QUBO; CEGAR: QUBO with the trigger terms).

```
variant                   cascade             log         log_allcolors
arm                       sa_cell sa_edge sa_cell sa_edge       sa_edge
runs                          555     201     555     201           201
trap_lift_over_P             2.68    2.19    2.68    2.19          2.19
trap_local_min_base             1       1       1       1             1
trap_local_min_cegar            1       1       1   0.995         0.995
ctrl_end_solution               0       0       0       0             0
ctrl_end_cycle              0.996       1   0.996       1             1
cegar_end_solution              0       0       0       0             0
cegar_end_cycle             0.996       1   0.996       1             1
cegar_end_other            0.0036       0  0.0036       0             0
cegar_end_lower_than_trap       0       0       0       0             0
cegar_moved_vars                0       0       0 0.00498       0.00498
```

### B2 Basin of the trap (k random logical flips from the trap, then steepest descent; means over instances, paired Wilcoxon)

`return` = back in the trap state, `lower` = below the base energy of the trap, `solution` = at E_min.

```
variant            cascade               log          log_allcolors
arm                sa_cell  sa_edge  sa_cell  sa_edge       sa_edge
instances               69       33       69       33            33
k4_return_base       0.972    0.931    0.972    0.933         0.935
k4_return_cegar      0.974    0.938    0.974    0.928         0.935
k4_return_p        1.5e-05 7.83e-05 1.23e-05 0.000497         0.596
k4_lower_base     2.17e-05        0 2.17e-05        0             0
k4_lower_cegar    2.17e-05        0 2.17e-05        0             0
k4_lower_p             NaN      NaN      NaN      NaN           NaN
k4_solution_base         0        0        0        0             0
k4_solution_cegar        0        0        0        0             0
k4_solution_p          NaN      NaN      NaN      NaN           NaN
k8_return_base       0.878    0.792    0.875    0.795         0.789
k8_return_cegar      0.886    0.821    0.884    0.781         0.791
k8_return_p       3.56e-12 1.17e-06 1.79e-08 0.000249         0.427
k8_lower_base     2.17e-05        0  2.9e-05        0             0
k8_lower_cegar    2.17e-05        0  2.9e-05        0             0
k8_lower_p             NaN      NaN      NaN      NaN           NaN
k8_solution_base         0        0        0        0             0
k8_solution_cegar        0        0        0        0             0
k8_solution_p          NaN      NaN      NaN      NaN           NaN
```

## C Ruggedness: base QUBO vs. final CEGAR QUBO (means over instances, paired Wilcoxon)

`funnel_k*` = fraction of steepest descents from the solution with k random logical flips that return to the solution; `corr_len` = random-walk autocorrelation length per variable; `random_*` = descents from random states (ARPD of the local minimum on the base QUBO, logical variables moved, fraction of distinct minima).

```
variant                cascade               log          log_allcolors
arm                    sa_cell  sa_edge  sa_cell  sa_edge       sa_edge
instances                   69       33       69       33            33
qubo_growth               1.13     2.03     1.04     1.27          1.47
cycle_terms               26.2     56.2     26.3       48          95.1
funnel_k4_base           0.974    0.979    0.975    0.977         0.979
funnel_k4_cegar          0.979     0.98    0.991    0.979         0.984
funnel_k4_p            3.5e-12   0.0229 7.63e-13   0.0298      0.000198
funnel_k8_base           0.888    0.889    0.889    0.886         0.888
funnel_k8_cegar          0.907    0.901    0.957    0.905         0.912
funnel_k8_p           7.62e-13 0.000285 5.21e-13 1.17e-06      1.17e-06
funnel_k16_base          0.608    0.565    0.611    0.565         0.564
funnel_k16_cegar          0.66    0.603    0.826    0.631          0.65
funnel_k16_p          7.64e-13 2.13e-06 5.21e-13 1.17e-06      2.33e-10
corr_len_base            0.292     0.44    0.292    0.432         0.436
corr_len_cegar           0.292    0.402    0.295    0.432         0.423
corr_len_p               0.869  0.00354    0.936    0.596        0.0307
random_arpd_base           155     10.9      155     10.9          10.9
random_arpd_cegar          178     15.7      148     14.1          15.6
random_arpd_p         5.45e-13 2.33e-10 1.04e-11 2.33e-10      2.33e-10
random_dist_base          56.8      143     56.8      143           143
random_dist_cegar         57.5      147     57.1      145           145
random_dist_p          5.1e-11 2.33e-10 1.02e-05 2.33e-10      4.42e-09
random_distinct_base         1        1        1        1             1
random_distinct_cegar        1        1        1        1             1
random_distinct_p          NaN      NaN      NaN      NaN           NaN
```

### Cell vs. edge (per instance, Mann-Whitney, one-sided: larger drop for edge)

```
   variant                            metric      cell      edge  p_edge_greater
0  cascade    funnel drop k=8 (base - cegar)   -0.0188   -0.0121        9.81e-06
1  cascade  corr. length drop (base - cegar) -0.000134    0.0386          0.0005
2      log    funnel drop k=8 (base - cegar)   -0.0685   -0.0195         6.2e-11
3      log  corr. length drop (base - cegar)   -0.0031 -0.000141           0.184
```

## Files

- `1_existing_data_arpd_mean_read.png`
- `2_trap_descent.png`
- `3_funnel.png`
- `4_correlation_length.png`
- `A_iteration_curves.csv`
- `A_last_iteration_tests.csv`
- `B2_trap_basin.csv`
- `B_trap.csv`
- `C_cell_vs_edge.csv`
- `C_per_instance.csv`
- `C_ruggedness.csv`
- `config.json`
- `runs.jsonl.gz`
