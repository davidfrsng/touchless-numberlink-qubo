"""Weak-Strong-Cluster-Positivkontrolle fuer das SA-vs-SQA-Experiment.

Eine synthetische Ising-Instanz nach Denchev et al. 2016 ("What is the
computational value of finite-range tunneling?"): zwei ferromagnetisch starre
Cluster - ein STARKER (grosses lokales Feld) und ein SCHWACHER (kleines lokales
Feld in Gegenrichtung), inter-Cluster ferromagnetisch gekoppelt. Der
Grundzustand verlangt, den GESAMTEN schwachen Block GEMEINSAM umzuklappen; der
Zwischenzustand (halb geklappt) zerbricht die starre Intra-Kopplung -> eine
HOHE, SCHMALE Energiebarriere proportional zur Blockgroesse.

Genau hier hilft Quanten-Tunneln (Amplitude ~ exp(-Breite*sqrt(Hoehe))) gegen
thermisches Hopping (~ exp(-Hoehe/T)). SQA (Pfadintegral-QMC) bildet das Tunneln
klassisch nach -> auf dieser Instanz MUSS SQA deutlich besser sein als SA. Das
belegt, dass der SQA-Sampler funktioniert, und macht das Negativergebnis auf den
Flow-Free-Instanzen ("SQA ~ SA -> Tunneln hilft hier nicht") aussagekraeftig.

Diese Instanz ist KEIN Flow-Free-Puzzle: sie wird NICHT gefiltert, nicht
ueber CEGAR/verify ausgewertet, sondern nur am bekannten (geplanten)
Grundzustand gemessen (Trefferrate / TTS zum Grundzustand).
"""
import dimod


def weak_strong_cluster_bqm(block_size=8, n_pairs=2, h_strong=1.0,
                            h_weak=0.44, J_intra=-1.0, J_inter=-1.0):
    """Baut eine Ising-BQM aus n_pairs starr gekoppelten (Stark, Schwach)-
    Cluster-Paaren. Gibt (bqm, ground_state, ground_energy, meta).

    block_size  Spins pro Cluster (Barrierenhoehe ~ block_size)
    n_pairs     Anzahl unabhaengiger Cluster-Paare (mehr -> haerter)
    h_strong    lokales Feld des starken Clusters (favorisiert +1)
    h_weak      lokales Feld des schwachen Clusters (favorisiert -1, klein)
    J_intra     Intra-Cluster-Kopplung (<0 ferromagnetisch, macht den Block starr)
    J_inter     Inter-Cluster-Kopplung (<0, zieht den schwachen Block auf +1)
    """
    h, J = {}, {}
    K = block_size
    for p in range(n_pairs):
        strong = [f"s{p}_{i}" for i in range(K)]
        weak = [f"w{p}_{i}" for i in range(K)]
        # lokale Felder: H = sum h_i s_i  -> h<0 favorisiert s=+1
        for v in strong:
            h[v] = -h_strong          # stark nach +1 gedrueckt
        for v in weak:
            h[v] = +h_weak            # schwach nach -1 gedrueckt (gegen den GS)
        # starre Intra-Cluster-Kopplung (vollstaendiger Graph je Cluster)
        for cluster in (strong, weak):
            for i in range(K):
                for j in range(i + 1, K):
                    J[(cluster[i], cluster[j])] = J_intra
        # Inter-Cluster: perfektes Matching strong[i] <-> weak[i], ferromagnetisch
        for i in range(K):
            J[(strong[i], weak[i])] = J_inter

    bqm = dimod.BinaryQuadraticModel.from_ising(h, J)
    # geplanter Grundzustand: ALLE Spins +1 (starkes Feld + Inter-Kopplung
    # ueberstimmen das schwache Feld des weichen Blocks).
    ground = {v: 1 for v in bqm.variables}
    ground_energy = bqm.energy(ground)
    meta = {"block_size": K, "n_pairs": n_pairs, "num_spins": len(bqm.variables),
            "h_strong": h_strong, "h_weak": h_weak,
            "J_intra": J_intra, "J_inter": J_inter,
            "barrier_height_proxy": K,
            "metastable_note": "schwacher Block = -1, starker Block = +1"}
    return bqm, ground, ground_energy, meta
