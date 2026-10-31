package io.sigphi.core.live;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

/**
 * SPEC.md 7.1 core/stale (S-A2a, S-A2b; the correction of 31 October 2026): the frozen baseline, the learning setting's
 * age cap, the pre-and-post gate and the hysteresis.
 */
class StaleWindowTest {

    /** The healthy sawtooth of a monitor: signatures 1.5 s after each 10-s boundary, a heartbeat every second → ages 1.5 … 10.5 s. */
    static double[] healthyAges(int n) {
        double[] a = new double[n];
        for (int hb = 0; hb < n; hb++) a[hb] = 1500 + (hb % 10) * 1000;
        return a;
    }

    /** Drive {@code w} through {@code seconds} healthy seconds starting at t0 (boundary every 10 s, signature 1.5 s later). Returns the last boundary. */
    static long healthy(StaleWindow w, long t0, int seconds) {
        long boundary = t0;
        for (int hb = 0; hb < seconds; hb++) {
            long t = t0 + 1500 + hb * 1000L;
            if ((t - 1500) % 10_000 == 0) boundary = t - 1500;
            w.onArrival(t, boundary);
        }
        return boundary;
    }

    static StaleBaseline trainingBaseline() {
        // three "training days" of the sawtooth: the frozen mean and SD of ln(1 + age) and the 99.9th-percentile age
        StaleBaseline b = StaleBaseline.fit(healthyAges(3 * 86_400));
        assertNotNull(b);
        return b;
    }

    @Test
    void frozenBaselineFromTrainingAges() {
        StaleBaseline b = trainingBaseline();
        assertEquals(10_500.0, b.ageP999Ms, 0.0, "the healthy range's upper edge");
        double expectMu = 0.0;
        for (int i = 0; i < 10; i++) expectMu += Math.log(1.0 + 1500 + i * 1000) / 10.0;
        assertEquals(expectMu, b.mu, 1e-9);
        assertTrue(b.sd > 0.5 && b.sd < 0.75, "the sawtooth's log-age SD: " + b.sd);
        assertEquals(3 * 86_400, b.n);
        // φ at the healthy edge and one interval beyond: below k = 3 both (one skipped signature is not staleness)
        assertTrue(b.phi(Math.log(1.0 + 10_500), 0.1) < 1.0);
        assertTrue(b.phi(Math.log(1.0 + 20_500), 0.1) < 3.0, "one interval late: " + b.phi(Math.log(1.0 + 20_500), 0.1));
    }

    @Test
    void frozenSetting_stoppedCollectorSuspectedWithinTwoMinutes_singleLateSignatureNot() {
        StaleBaseline b = trainingBaseline();
        // the frozen setting: no learning, k = 3 (the test's calibrated value), hysteresis 1
        StaleWindow w = StaleWindow.frozen(b, 0.1, 3.0, 1.0);
        assertTrue(w.absent());
        assertFalse(w.onArrival(1000, Long.MIN_VALUE));
        assertTrue(w.absent(), "no signature yet: absent");
        long boundary = healthy(w, 100_000, 600);
        assertFalse(w.suspected());
        assertTrue(w.phi() < 1.5, "healthy: " + w.phi());
        assertEquals(0, w.samples(), "the frozen setting learns nothing");
        double held = w.phi();
        assertEquals(held, w.phi(), 0.0, "held between arrivals");
        // the collector stops: the held boundary ages by a second per heartbeat
        int suspectedAt = -1;
        for (int hb = 1; hb <= 300; hb++) {
            boolean changed = w.onArrival(100_000 + 1500 + 600_000L + hb * 1000L, boundary);
            if (changed && w.suspected()) { suspectedAt = (int) ((100_000 + 1500 + 600_000L + hb * 1000L - boundary) / 1000); break; }
        }
        assertTrue(suspectedAt > 0 && suspectedAt <= 120, "a stopped collector is suspected within 2 minutes at k = 3: age " + suspectedAt + " s");
        assertTrue(w.suspected());
        // a single late signature: the signature of one boundary arrives one interval late (ages 11.5 … 20.5 s for ten heartbeats), then normal
        StaleWindow j = StaleWindow.frozen(b, 0.1, 3.0, 1.0);
        long bj = healthy(j, 100_000, 600);
        long t = 100_000 + 1500 + 600_000L;                       // the boundary at t - 1500 = 700,000 is due, but its signature is late
        int transitions = 0;
        double peak = 0.0;
        for (int hb = 0; hb < 10; hb++) { if (j.onArrival(t + hb * 1000L, bj)) transitions++; peak = Math.max(peak, j.phi()); }
        bj = 700_000 + 10_000;                                    // the next signature arrives on time (its boundary 710,000)
        for (int hb = 10; hb < 30; hb++) { if (j.onArrival(t + hb * 1000L, bj)) transitions++; if ((t + hb * 1000L - 1500) % 10_000 == 0) bj = t + hb * 1000L - 1500; }
        assertEquals(0, transitions, "a single signature one interval late is not suspected (peak φ " + peak + ")");
        assertFalse(j.suspected());
        assertTrue(peak > 1.0 && peak < 3.0, "visible but below k: " + peak);
        // a collector that is suddenly a minute late is a jump: suspected at once (S-A2a: both are arrival evaluations)
        StaleWindow m = StaleWindow.frozen(b, 0.1, 3.0, 1.0);
        long bm = healthy(m, 100_000, 600);
        assertTrue(m.onArrival(100_000 + 1500 + 600_000L, bm - 60_000), "an age of about 70 s: suspected");
        assertTrue(m.suspected() && m.phi() >= 3.0);
    }

    @Test
    void frozenSetting_noBaselineIsAbsent() {
        StaleWindow w = StaleWindow.frozen(null, 0.1, 3.0, 1.0);
        healthy(w, 100_000, 100);
        assertTrue(w.absent(), "without a frozen baseline φ_stale is absent in the frozen setting");
        assertFalse(w.suspected());
    }

    @Test
    void learningSetting_capKeepsAStoppedCollectorUnlearned() {
        StaleBaseline b = trainingBaseline();
        // the learning setting: window 200, σ floor 0.1, n_min 20, cap = the training days' 99.9th-percentile age, k = 3
        StaleWindow w = new StaleWindow(b, true, 200, 0.1, 20, b.ageP999Ms, 3.0, 1.0);
        long boundary = healthy(w, 100_000, 600);
        assertTrue(w.samples() >= 199, "the healthy sawtooth is learned (gated on T before and after): " + w.samples());
        assertEquals(0, w.notLearnedAboveCap());
        assertFalse(w.suspected());
        int n0 = w.samples();
        // the collector stops: ages above the cap are never learned, so φ keeps rising and the state turns S within 2 minutes
        int suspectedAt = -1;
        for (int hb = 1; hb <= 300; hb++) {
            boolean changed = w.onArrival(100_000 + 1500 + 600_000L + hb * 1000L, boundary);
            if (changed && w.suspected()) { suspectedAt = (int) ((100_000 + 1500 + 600_000L + hb * 1000L - boundary) / 1000); break; }
        }
        assertTrue(suspectedAt > 0 && suspectedAt <= 120, "learning setting, stopped collector: suspected at age " + suspectedAt + " s");
        assertEquals(n0, w.samples(), "nothing above the cap entered the window");
        assertTrue(w.notLearnedAboveCap() > 0);
        // the same without the cap (the §3.4 text before the correction): the window follows the growing ages and never suspects at k = 3
        StaleWindow old = new StaleWindow(null, true, 200, 0.1, 20, Double.NaN, 3.0, 1.0);
        long bo = healthy(old, 100_000, 600);
        boolean everS = false; double peak = 0;
        for (int hb = 1; hb <= 300; hb++) { old.onArrival(100_000 + 1500 + 600_000L + hb * 1000L, bo); everS |= old.suspected(); peak = Math.max(peak, old.phi()); }
        assertFalse(everS, "the uncapped window learns the stopped collector's ages (peak φ " + peak + "): the finding the correction fixes");
        // before n_min samples the learning window falls back to the frozen baseline
        StaleWindow early = new StaleWindow(b, true, 200, 0.1, 20, b.ageP999Ms, 3.0, 1.0);
        early.onArrival(101_500, 100_000);
        assertEquals(b.phi(Math.log(1.0 + 1500), 0.1), early.phi(), 1e-12, "frozen baseline until n_min samples");
    }

    @Test
    void preAndPostGateAndHysteresis() {
        StaleWindow w = new StaleWindow(null, true, 50, 0.1, 5, 20_000, 2.0, 1.0);
        for (int i = 0; i < 40; i++) w.onArrival(10_000 + i * 1000L, 10_000 + i * 1000L - 300);     // ages 300 ms
        int n = w.samples();
        assertTrue(w.onArrival(60_000, 10_000));               // an age of 50 s: alarms; not learned (state after is S, and above the cap)
        assertTrue(w.suspected());
        assertEquals(n, w.samples());
        assertTrue(w.onArrival(61_000, 60_700));               // age 300 ms again: phi drops below k - 1 -> T; not learned (state before was S)
        assertFalse(w.suspected());
        assertEquals(n, w.samples(), "the first trusted evaluation after a suspicion is not learned (gate before)");
        assertFalse(w.onArrival(62_000, 61_700));
        assertEquals(n + 1, w.samples(), "learned once trusted before and after");
        // the September scenario (SPEC 7.5): a signature 200 ms before each arrival, no tick evaluation -> no transition
        StaleWindow s = new StaleWindow(null, true, 200, 0.1, 20, 20_000, 8.0, 1.0);
        int transitions = 0;
        for (int i = 0; i < 300; i++) { long t = 1_000_000 + i * 1000L; if (s.onArrival(t, t - 200)) transitions++; }
        assertEquals(0, transitions, "constant 200 ms arrival age: no stale transition");
        assertTrue(s.phi() < 1.0);
    }

    @Test
    void kProcedureAndPooling() {
        // three pairs' φ series: the budget allows one excursion over the pair-weeks → the smallest k ≥ 3 with at most one
        List<double[]> series = new ArrayList<>();
        series.add(new double[]{0, 1, 3.4, 0, 0, 5.2, 0});      // excursions at k ≤ 3.4: 2; at 3.5 … 5.2: 1
        series.add(new double[]{0, 2.9, 0, 0});
        series.add(new double[]{0, 0, 0});
        assertEquals(3.5, StaleBaseline.chooseK(series, 1.0 / 9.0, 9.5, 1.0, 50), 1e-9);    // floor(1.055) = 1 allowed
        assertEquals(5.3, StaleBaseline.chooseK(series, 1.0 / 9.0, 8.0, 1.0, 50), 1e-9);    // floor(0.89) = 0 allowed
        assertEquals(3.0, StaleBaseline.chooseK(series, 1.0 / 9.0, 27.0, 1.0, 50), 1e-9);   // 3 allowed: the floor k = 3
        assertTrue(Double.isNaN(StaleBaseline.chooseK(series, 1.0 / 9.0, 8.0, 1.0, 5.0)), "no k up to k_max");
        assertEquals(2, StaleBaseline.excursions(new double[]{0, 3, 2.5, 2.1, 1.9, 3, 0}, 3.0, 1.0), "re-arm only below k − 1");
        // pooling: a single pair pools to itself; two equal pairs pool to the same mean and SD
        StaleBaseline a = StaleBaseline.fit(healthyAges(1000));
        StaleBaseline p = StaleBaseline.pool(List.of(a, a));
        assertEquals(a.mu, p.mu, 1e-12); assertEquals(a.sd, p.sd, 1e-3); assertEquals(2000, p.n); assertEquals(a.ageP999Ms, p.ageP999Ms, 0.0);
        // the model entry: a pair with enough samples gets its own baseline, others the pooled one
        StaleBaseline.Model m = new StaleBaseline.Model(p, java.util.Map.of("n1>n2", a), 3.5);
        assertEquals(a, m.forPair("n1", "n2", 20));
        assertEquals(p, m.forPair("n1", "n3", 20));
        StaleBaseline.Model back = StaleBaseline.Model.fromJson(m.toJson());
        assertEquals(3.5, back.k, 0.0);
        assertEquals(a.mu, back.pairs.get("n1>n2").mu, 0.0);
    }
}
