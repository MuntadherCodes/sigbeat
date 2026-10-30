package io.sigphi.core.accrual;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.sigphi.core.Fixtures;
import io.sigphi.core.model.ContModel;
import io.sigphi.core.model.CountModel;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

/** SPEC.md 7.1 core/cusum: increments, paths, φ and excursions against cusum.py on the archive's day-7 residuals. */
class CusumTest {

    @Test
    void pathsAndAlarmsMatchKtlib() throws Exception {
        Map<String, Object> fx = Fixtures.load("cusum.json");
        int checked = 0;
        for (Map.Entry<String, Object> ue : Fixtures.map(fx.get("units")).entrySet()) {
            Map<String, Object> u = Fixtures.map(ue.getValue());
            String what = ue.getKey();
            double[] g = Fixtures.doubles(u.get("g")), e = Fixtures.doubles(u.get("e"));
            int[] bins = Fixtures.ints(u.get("bin"));
            boolean[] ok = new boolean[e.length];
            for (int i = 0; i < e.length; i++) ok[i] = !Double.isNaN(e[i]) && bins[i] >= 0;     // unit_series' ok (no knee)
            double[] ell;
            if ("cont".equals(u.get("kind"))) {
                ContModel m = ContModel.fromJson(Fixtures.map(u.get("model")));
                ell = Cusum.contIncrements(e, bins, ok, g, m, 11);
            } else {
                CountModel m = CountModel.fromJson(Fixtures.map(u.get("model")));
                ell = Cusum.countIncrements(Fixtures.doubles(u.get("n")), e, ok, m);
            }
            Fixtures.assertClose(Fixtures.doubles(u.get("ell")), ell, 1e-12, 1e-12, what + " ell");
            double[] path = Cusum.cusumPath(ell);
            Fixtures.assertClose(Fixtures.doubles(u.get("G")), path, 1e-12, 1e-12, what + " G");
            double[] phi = Cusum.phi(path);
            Fixtures.assertClose(Fixtures.doubles(u.get("phi")), phi, 1e-12, 1e-12, what + " phi");
            double k = ((Number) u.get("k")).doubleValue();
            assertArrayEquals(Fixtures.ints(u.get("alarms_k")), Cusum.excursions(phi, k), what + " alarms at k");
            assertArrayEquals(Fixtures.ints(u.get("exc2")), Cusum.excursions(phi, 2.0), what + " k=2");
            assertArrayEquals(Fixtures.ints(u.get("exc3")), Cusum.excursions(phi, 3.0), what + " k=3");
            checked++;
        }
        assertTrue(checked >= 6, "units checked: " + checked);
    }

    @Test
    void countIncrementAgainstChainsPy() throws Exception {
        Map<String, Object> fx = Fixtures.load("count_increment.json");
        for (Object o : (List<?>) fx.get("cases")) {
            Map<String, Object> c = Fixtures.map(o);
            double size = c.get("size") == null ? Double.POSITIVE_INFINITY : ((Number) c.get("size")).doubleValue();
            double[] ab = Cusum.countIncrement(((Number) c.get("mu0")).doubleValue(), ((Number) c.get("r0")).doubleValue(), size);
            assertEquals(((Number) c.get("A")).doubleValue(), ab[0], 1e-14, "A " + c);
            assertEquals(((Number) c.get("B")).doubleValue(), ab[1], 1e-12, "B " + c);
        }
    }

    @Test
    void holdsAdjacencyClipAndHysteresisByHand() {
        // NaN holds the path; a negative sum floors at 0
        double[] path = Cusum.cusumPath(new double[]{1.0, Double.NaN, -3.0, 2.5, Double.NaN});
        assertArrayEquals(new double[]{1.0, 1.0, 0.0, 2.5, 2.5}, path, 0.0);
        // adjacency: g jumps by 2 -> no innovation; not ok neighbour -> no innovation
        double[] g = {10, 11, 13, 14, 15};
        double[] e = {0.1, 0.2, 0.3, Double.NaN, 0.5};
        boolean[] ok = {true, true, true, false, true};
        double[] u = Cusum.innovations(e, ok, g, 0.5);
        assertTrue(Double.isNaN(u[0]) && Double.isNaN(u[2]) && Double.isNaN(u[3]) && Double.isNaN(u[4]));
        assertEquals(0.2 - 0.5 * 0.1, u[1], 1e-15);
        // the clip at ±3 and the nearest-bin σ
        ContModel m = new ContModel(0.0, Map.of(2, 0.1), Map.of(2, 1.0), Double.POSITIVE_INFINITY, 3.0, 0.2876820724517809, 7.0, 8.89, null, 100);
        double[] ell = Cusum.contIncrements(new double[]{0.0, 5.0, -5.0}, new int[]{2, 2, 7}, new boolean[]{true, true, true}, new double[]{1, 2, 3}, m, 11);
        double d = 0.2876820724517809 / 0.1;
        assertTrue(Double.isNaN(ell[0]), "first interval has no innovation");
        assertEquals(d * (3.0 - d / 2), ell[1], 1e-12, "clipped at +3");
        assertEquals(d * (-3.0 - d / 2), ell[2], 1e-12, "clipped at -3, bin 7 takes the nearest σ (bin 2)");
        // excursions re-arm below k - 1
        double[] phi = {0, 6.5, 7.0, 6.0, 5.4, 6.2, 4.9, 6.1};
        assertArrayEquals(new int[]{1, 7}, Cusum.excursions(phi, 6.0));
        // Poisson count branch and the mu_min floor
        CountModel cm = new CountModel(3.0, Double.POSITIVE_INFINITY, Map.of(), Map.of(), 1.0, 1.0, 0.1);
        double[] ce = Cusum.countIncrements(new double[]{2, 0, Double.NaN}, new double[]{0.05, 0.5, 0.5}, new boolean[]{true, true, true}, cm);
        assertEquals(2 * Math.log(3) - 0.1 * 2, ce[0], 1e-15, "mu0 floored at 0.1");
        assertEquals(-0.5 * 2, ce[1], 1e-15);
        assertTrue(Double.isNaN(ce[2]));
    }
}
