package org.apache.cassandra.gms;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.sigphi.core.live.StopDetector;
import io.sigphi.core.live.StopWindow;
import java.util.Random;
import org.apache.cassandra.config.DatabaseDescriptor;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;

/**
 * SPEC.md 5.1: the core's StopWindow against Cassandra 4.1.9's own ArrivalWindow (package-private, hence this
 * package), driven on identical arrival instants: means and φ must be bit-identical. FailureDetector.interpret's
 * threshold rule and pause guard read the process clock and cannot be driven on chosen instants, so they are tested
 * against the copied formula in StopDetectorTest; the default threshold and the scaling constant are read from
 * Cassandra here.
 */
class ArrivalWindowCrossCheckTest {

    @BeforeAll
    static void initCassandraClient() {
        System.setProperty("org.apache.cassandra.disable_mbean_registration", "true");
        DatabaseDescriptor.clientInitialization();
    }

    @Test
    void meansAndPhiAreIdenticalOnTheSameInstants() {
        long initial = FailureDetector.INITIAL_VALUE_NANOS;              // 2 s in ns: Cassandra's seed and its MAX_INTERVAL default
        assertEquals(2_000_000_000L, initial);
        Random rnd = new Random(20261031);
        int compared = 0, ignored = 0;
        for (int trial = 0; trial < 300; trial++) {
            int size = trial % 3 == 0 ? 7 : 1000;                          // a tiny ring exercises the wrap-around
            ArrivalWindow w = new ArrivalWindow(size);
            StopWindow s = new StopWindow(size, initial, initial);
            long t = 1_700_000_000_000_000_000L + rnd.nextInt(1_000_000);
            int n = 1 + rnd.nextInt(40);
            for (int i = 0; i < n; i++) {
                w.add(t, null);
                s.add(t);
                assertEquals(w.mean(), s.mean(), 0.0, "mean after " + (i + 1) + " arrivals");
                long later = t + 1 + rnd.nextInt(2_000_000_000);
                assertEquals(w.phi(later), s.phi(later), 0.0, "phi");
                compared++;
                // intervals around the gossip period, one in ten above MAX_INTERVAL (ignored by both)
                long gap;
                if (rnd.nextInt(10) == 0) { gap = 2_000_000_001L + rnd.nextInt(2_000_000_000); ignored++; }
                else gap = 500_000_000L + rnd.nextInt(1_500_000_000);
                t += gap;
            }
        }
        assertTrue(compared > 5000 && ignored > 100, "compared " + compared + ", above MAX_INTERVAL " + ignored);
    }

    @Test
    void defaultConvictThresholdAndScaling() {
        assertEquals(8.0, DatabaseDescriptor.getPhiConvictThreshold(), 0.0, "Config.phi_convict_threshold default");
        assertEquals(1.0 / Math.log(10.0), StopDetector.PHI_FACTOR, 0.0, "FailureDetector.PHI_FACTOR");
        StopDetector d = StopDetector.cassandraDefaults(DatabaseDescriptor.getPhiConvictThreshold());
        assertEquals(8.0, d.threshold(), 0.0);
    }
}
