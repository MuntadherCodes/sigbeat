package io.sigphi.core.model;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.sigphi.core.Fixtures;
import io.sigphi.core.Json;
import java.util.Map;
import org.junit.jupiter.api.Test;

/** SPEC.md 7.1 core/curves: predict, offset, in_range, slope, winsorise against curves.py on the frozen model's units. */
class CurveTest {
    private static final double TOL = 1e-12;

    @Test
    void frozenCurvesAgreeWithKtlib() throws Exception {
        Map<String, Object> fx = Fixtures.load("curves.json");
        int units = 0;
        for (Map.Entry<String, Object> fe : Fixtures.map(fx.get("fields")).entrySet()) {
            Map<String, Object> field = Fixtures.map(fe.getValue());
            String kind = field.get("kind").toString();
            for (Map.Entry<String, Object> ue : Fixtures.map(field.get("units")).entrySet()) {
                Map<String, Object> u = Fixtures.map(ue.getValue());
                Curve c = Curve.fromJson(Fixtures.map(u.get("curve")));
                String what = fe.getKey() + "/" + ue.getKey();
                assertEquals(kind, c.kind, what);
                double[] lnx = Fixtures.doubles(u.get("lnx"));
                boolean[] inr = Fixtures.bools(u.get("in_range"));
                double[] base = Fixtures.doubles(u.get("base")), off = Fixtures.doubles(u.get("offset")),
                    slope = Fixtures.doubles(u.get("slope")), pred = Fixtures.doubles(u.get("predict"));
                double[] gotBase = new double[lnx.length], gotOff = new double[lnx.length], gotSlope = new double[lnx.length],
                    gotPred = new double[lnx.length];
                boolean[] gotInr = new boolean[lnx.length];
                double[] z = u.containsKey("z") ? Fixtures.doubles(u.get("z")) : null;
                for (int i = 0; i < lnx.length; i++) {
                    gotBase[i] = c.base(lnx[i]);
                    gotOff[i] = c.offset(lnx[i]);
                    gotSlope[i] = c.slope(lnx[i]);
                    gotInr[i] = c.inRange(lnx[i]);
                    gotPred[i] = z != null ? c.predict(lnx[i], z[i]) : c.predict(lnx[i]);
                }
                Fixtures.assertSame(inr, gotInr, what + " in_range");
                Fixtures.assertClose(base, gotBase, TOL, TOL, what + " base");
                Fixtures.assertClose(off, gotOff, TOL, TOL, what + " offset");
                Fixtures.assertClose(slope, gotSlope, 1e-9, 1e-9, what + " slope");
                Fixtures.assertClose(pred, gotPred, TOL, TOL, what + " predict");
                if (z != null) {
                    double[] noz = Fixtures.doubles(u.get("predict_noz"));
                    double[] got = new double[lnx.length];
                    for (int i = 0; i < lnx.length; i++) got[i] = c.predict(lnx[i]);
                    Fixtures.assertClose(noz, got, TOL, TOL, what + " predict(z=None)");
                    double[] e = Fixtures.doubles(u.get("wins_e"));
                    int[] bins = Fixtures.ints(u.get("wins_bins"));
                    Fixtures.assertClose(Fixtures.doubles(u.get("winsorise")), c.winsorise(e, bins), TOL, TOL, what + " winsorise");
                }
                units++;
            }
        }
        assertTrue(units >= 50, "units checked: " + units);
    }

    @Test
    void interpMatchesNumpySemantics() {
        double[] xp = {0.0, 1.0, 3.0}, fp = {10.0, 20.0, 0.0};
        assertEquals(10.0, Curve.interp(-5, xp, fp), 0.0);           // constant beyond the ends
        assertEquals(0.0, Curve.interp(7, xp, fp), 0.0);
        assertEquals(20.0, Curve.interp(1.0, xp, fp), 0.0);          // at a knot
        assertEquals(15.0, Curve.interp(0.5, xp, fp), 0.0);
        assertEquals(10.0, Curve.interp(2.0, xp, fp), 0.0);
        assertTrue(Double.isNaN(Curve.interp(Double.NaN, xp, fp)));
    }

    @Test
    void modelParsingHandlesPythonInfAndNan() {
        Map<String, Object> m = Json.parseObject("{\"kind\": \"count\", \"r0\": 3.0, \"size\": \"inf\", \"mu0\": {\"3\": 6.4, \"7\": 2.0},"
            + " \"weights\": {\"3\": 0.5, \"7\": 0.5}, \"h0\": \"nan\", \"h\": 14.02, \"mu_min\": 0.1}");
        CountModel cm = CountModel.fromJson(m);
        assertTrue(cm.poisson());
        assertTrue(Double.isNaN(cm.h0));
        assertEquals(6.4, cm.mu0.get(3), 0.0);
        assertEquals(14.02 / Math.log(10), cm.k(), 1e-15);
        Map<String, Object> c = Json.parseObject("{\"kind\": \"cont\", \"rho\": 0.3, \"sigma_u\": {\"2\": 0.1, \"5\": 0.2, \"8\": 0.4},"
            + " \"weights\": {\"2\": 0.3, \"5\": 0.4, \"8\": 0.3}, \"df\": \"inf\", \"clip\": 3.0, \"delta0\": 0.2876820724517809,"
            + " \"h0\": 7.5, \"h\": 9.525, \"knee\": null, \"n_innov\": 1000}");
        ContModel cmo = ContModel.fromJson(c);
        double[] sig = cmo.sigmaVec(11);
        // nearest estimated bin, ties to the lower key: bins 0-3 -> 2 (0.1), bin 4 -> tie 2/5 -> 2 (0.1)? |4-2| = 2, |4-5| = 1 -> 5
        assertEquals(0.1, sig[0], 0.0); assertEquals(0.1, sig[3], 0.0); assertEquals(0.2, sig[4], 0.0);
        assertEquals(0.2, sig[6], 0.0);                              // |6-5| = 1 < |6-8| = 2
        assertEquals(0.4, sig[10], 0.0);
        // an exact tie: bins 2 and 8 are equidistant from... none here; build one
        Map<String, Object> t = Json.parseObject("{\"rho\": 0.0, \"sigma_u\": {\"1\": 0.1, \"3\": 0.3}, \"weights\": {}}");
        assertEquals(0.1, ContModel.fromJson(t).sigmaVec(4)[2], 0.0, "tie -> the lower bin");
        assertTrue(Double.isInfinite(cmo.df));
    }
}
