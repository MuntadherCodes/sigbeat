package io.sigphi.core;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Map;
import org.junit.jupiter.api.Test;

/** The five September baselines, reused as they are: the hand values of the September SelfTest (ALGORITHM.md 3). */
class BaselinesTest {
    static boolean approx(double a, double b, double tol) { return Math.abs(a - b) <= tol; }

    @Test
    void accrualWindowHandValues() {
        NormalAccrual acc = new NormalAccrual(200, 0.1);
        for (int v = 1; v <= 25; v++) acc.append(v);
        assertEquals(13.0, acc.mean(), 0.0);
        assertTrue(approx(acc.sigma(), 7.359800721939872, 1e-9));
        assertTrue(approx(acc.phi(20.0), 0.7675793120691201, 1e-6));
        NormalAccrual small = new NormalAccrual(200, 0.1);
        for (int v = 1; v <= 19; v++) small.append(v);
        assertEquals(0.0, small.phi(100.0), 0.0, "n_min gate");
        assertEquals(0.5, Numerics.q(0.0), 1e-7);
        assertEquals(3.0, Numerics.phiFromTail(1e-3), 1e-12);
    }

    @Test
    void timeoutAndPhiCassandra() {
        Baselines.Timeout to = new Baselines.Timeout(5.0);
        to.evaluate(1000);
        assertEquals(0.0, to.level(), 0.0);
        to.onArrival(1000, null); to.evaluate(3000);
        assertEquals(2.0, to.level(), 0.0);
        to.evaluate(6000);
        assertTrue(to.level() == 5.0 && to.isSuspected());
        Baselines.PhiCassandra pc = new Baselines.PhiCassandra(8.0);
        for (long t : new long[]{0, 1000, 2000, 3000, 4000}) pc.onArrival(t, null);
        assertEquals(1200.0, pc.mean(), 0.0);
        pc.evaluate(9000);
        assertTrue(approx(pc.level(), 1.8095603412635493, 1e-9));
        pc.onArrival(9000, null);
        assertTrue(pc.mean() == 1200.0 && pc.tLast() == 9000, "MAX_INTERVAL ignored");
    }

    @Test
    void phiNormalOobAndIaso() {
        Baselines.PhiNormal pn = new Baselines.PhiNormal(8.0);
        pn.onArrival(0, null); pn.evaluate(5000);
        assertTrue(approx(pn.level(), 2.656851905472509, 1e-9));
        Baselines.PhiNormal pn2 = new Baselines.PhiNormal(1.0);
        pn2.onArrival(0, null); pn2.evaluate(20000);
        assertTrue(pn2.isSuspected());
        int n = pn2.acc.size();
        pn2.onArrival(20000, null);
        assertTrue(pn2.acc.size() == n && !pn2.isSuspected(), "Akka's pre-state gate");
        pn2.onArrival(21000, null);
        assertEquals(n + 1, pn2.acc.size());
        Baselines.PhiOob po = new Baselines.PhiOob(8.0, 1.0);
        po.onArrival(0, null); po.evaluate(1000);
        assertTrue(approx(po.level(), 1000.0 / 2000 / Math.log(10), 1e-12) && !po.oobFlag(1000));
        po.onScrape(2000, true, Map.of("cpu_psi", 50.0)); po.evaluate(2500);
        assertTrue(po.oobFlag(2500) && po.isSuspected());
        po.evaluate(2000 + 15000);
        assertFalse(po.oobFlag(17000) || po.isSuspected());
        Baselines.Iaso ia = new Baselines.Iaso(0.5, 10);
        for (int i = 0; i < 4; i++) ia.onProbe(i * 1000L, true);
        ia.evaluate(3500);
        assertEquals(0.0, ia.level(), 0.0, "fewer than 5 probes");
        ia.onProbe(4000, true); ia.evaluate(4000);
        assertTrue(ia.level() == 1.0 && ia.isSuspected());
    }
}
