package io.sigphi.core;

import java.util.Map;

/**
 * Dependency-free hand-value checks; the same numbers are asserted by analysis/tests/test_detectors.py,
 * so passing here and there means both implementations agree on the reference cases.
 * Run with {@code java -jar sigphi-core.jar selftest}. The JUnit tests under src/test mirror these.
 */
public final class SelfTest {
    private static int failures = 0;

    private SelfTest() {}

    static void check(String name, boolean ok) {
        if (!ok) { failures++; System.out.println("FAIL " + name); } else System.out.println("ok   " + name);
    }

    static boolean approx(double a, double b, double tol) { return Math.abs(a - b) <= tol; }

    public static boolean run() {
        failures = 0;
        // §2 primitives
        check("Q(0)=0.5", approx(Numerics.q(0.0), 0.5, 1e-7));
        check("phiFromTail(1e-3)=3", approx(Numerics.phiFromTail(1e-3), 3.0, 1e-12));
        check("phiFromTail(0)=50", Numerics.phiFromTail(0.0) == 50.0);
        check("erfc(1)", approx(Numerics.erfc(1.0), 0.15729920705028513, 1e-7));

        // NormalAccrual hand values (window 1..25, query 20)
        NormalAccrual acc = new NormalAccrual(200, 0.1);
        for (int v = 1; v <= 25; v++) acc.append(v);
        check("accrual mean 13", acc.mean() == 13.0);
        check("accrual sigma", approx(acc.sigma(), 7.359800721939872, 1e-9));
        check("accrual phi(20)=0.767579", approx(acc.phi(20.0), 0.7675793120691201, 1e-6));
        NormalAccrual small = new NormalAccrual(200, 0.1);
        for (int v = 1; v <= 19; v++) small.append(v);
        check("n_min gate", small.phi(100.0) == 0.0);
        small.append(20.0);
        check("n_min passed", small.phi(100.0) > 0);
        NormalAccrual cst = new NormalAccrual(50, 1.0);
        for (int i = 0; i < 30; i++) cst.append(5.0);
        check("sigma floor", cst.mean() == 5.0 && cst.sigma() == 1.0 && approx(cst.phi(5.0), -Math.log10(0.5), 1e-6));
        NormalAccrual w = new NormalAccrual(10, 0.1);
        for (int v = 0; v < 100; v++) w.append(v);
        double[] vals = w.values();
        check("window eviction", vals.length == 10 && vals[0] == 90 && vals[9] == 99);

        // timeout
        Baselines.Timeout to = new Baselines.Timeout(5.0);
        to.evaluate(1000);
        check("timeout before arrival", to.level() == 0.0 && !to.isSuspected());
        to.onArrival(1000, null);
        to.evaluate(3000);
        check("timeout 2s", to.level() == 2.0 && !to.isSuspected());
        to.evaluate(6000);
        check("timeout 5s suspects", to.level() == 5.0 && to.isSuspected());
        to.onArrival(6500, null);
        check("timeout recovers", !to.isSuspected());

        // phi-cassandra
        Baselines.PhiCassandra pc = new Baselines.PhiCassandra(8.0);
        pc.evaluate(0);
        check("phi-cassandra 0 before arrival", pc.level() == 0.0);
        for (long t : new long[]{0, 1000, 2000, 3000, 4000}) pc.onArrival(t, null);
        check("phi-cassandra mean 1200", pc.mean() == 1200.0);
        pc.evaluate(9000);
        check("phi-cassandra level 1.80956", approx(pc.level(), 1.8095603412635493, 1e-9));
        pc.onArrival(9000, null);
        check("phi-cassandra MAX_INTERVAL ignored", pc.mean() == 1200.0 && pc.tLast() == 9000);
        Baselines.PhiCassandra pc2 = new Baselines.PhiCassandra(1.0);
        pc2.onArrival(0, null);
        pc2.evaluate((long) (2000 * Math.log(10)));
        check("phi-cassandra strict inequality", pc2.level() <= 1.0 && !pc2.isSuspected());

        // phi-normal
        Baselines.PhiNormal pn = new Baselines.PhiNormal(8.0);
        pn.onArrival(0, null);
        pn.evaluate(5000);
        check("phi-normal level 2.656852", approx(pn.level(), 2.656851905472509, 1e-9));
        pn.evaluate(0);
        check("phi-normal at 0", approx(pn.level(), 0.0, 1e-12));
        Baselines.PhiNormal pn2 = new Baselines.PhiNormal(1.0);
        pn2.onArrival(0, null);
        pn2.evaluate(20000);
        check("phi-normal suspects", pn2.isSuspected());
        int n = pn2.acc.size();
        pn2.onArrival(20000, null);
        check("phi-normal trust gate", pn2.acc.size() == n && !pn2.isSuspected());
        pn2.onArrival(21000, null);
        check("phi-normal learns when trusted", pn2.acc.size() == n + 1);

        // phi-oob
        Baselines.PhiOob po = new Baselines.PhiOob(8.0, 1.0);
        po.onArrival(0, null);
        po.evaluate(1000);
        check("phi-oob level", approx(po.level(), 1000.0 / 2000 / Math.log(10), 1e-12) && !po.oobFlag(1000));
        po.onScrape(1000, true, Map.of("cpu_psi", 49.9, "mem_psi", 0.0, "disk_lat", 1.0, "net_rtx", 0.0));
        check("phi-oob below threshold", !po.oobFlag(1500));
        po.onScrape(2000, true, Map.of("cpu_psi", 50.0));
        po.evaluate(2500);
        check("phi-oob trips", po.oobFlag(2500) && po.isSuspected());
        check("phi-oob age 14999", po.oobFlag(2000 + 14999));
        po.evaluate(2000 + 15000);
        check("phi-oob age 15000 expires", !po.oobFlag(17000) && !po.isSuspected());
        po.onScrape(20000, false, Map.of("cpu_psi", 99.0));
        check("phi-oob failed scrape", !po.oobFlag(20001));
        Baselines.PhiOob half = new Baselines.PhiOob(8.0, 0.5);
        half.onScrape(0, true, Map.of("net_rtx", 2.5));
        check("phi-oob scale", half.oobFlag(1));

        // iaso
        Baselines.Iaso ia = new Baselines.Iaso(0.5, 10);
        for (int i = 0; i < 4; i++) ia.onProbe(i * 1000L, true);
        ia.evaluate(3500);
        check("iaso <5 probes", ia.level() == 0.0);
        ia.onProbe(4000, true);
        ia.evaluate(4000);
        check("iaso ratio 1", ia.level() == 1.0 && ia.isSuspected());
        for (int i = 5; i < 10; i++) ia.onProbe(i * 1000L, false);
        ia.evaluate(9000);
        check("iaso ratio 0.5", approx(ia.level(), 0.5, 1e-12) && ia.isSuspected());
        ia.evaluate(10000);
        check("iaso window slide 4/9", approx(ia.level(), 4.0 / 9, 1e-12) && !ia.isSuspected());

        // fusion and attribution
        double NaN = Double.NaN;
        check("fisher k=2", approx(SigPhi.fuse(new double[]{2.0, 1.0, NaN, NaN, NaN, NaN}, SigPhi.Fusion.FISHER), 2.1019467792452864, 1e-9));
        check("wsum", approx(SigPhi.fuse(new double[]{2.0, 1.0, NaN, NaN, NaN, NaN}, SigPhi.Fusion.WSUM), (0.4 * 2 + 0.125 * 1) / 0.525, 1e-12));
        check("max", SigPhi.fuse(new double[]{2.0, 1.0, NaN, NaN, NaN, 3.0}, SigPhi.Fusion.MAX) == 3.0);
        check("fisher k=1 zero", approx(SigPhi.fuse(new double[]{0.0, NaN, NaN, NaN, NaN, NaN}, SigPhi.Fusion.FISHER), 0.0, 1e-12));
        check("fisher cap", SigPhi.fuse(new double[]{50.0, 50.0, 50.0, NaN, NaN, NaN}, SigPhi.Fusion.FISHER) == 50.0);
        check("attr cpu", SigPhi.attribute(new double[]{NaN, 9.0, 7.5, 0.1, NaN, NaN}, true, 1.0).equals("cpu"));
        check("attr margin", SigPhi.attribute(new double[]{NaN, 9.0, 8.5, NaN, NaN, NaN}, true, 1.0).equals("unattributed"));
        check("attr margin exact", SigPhi.attribute(new double[]{NaN, 9.0, 8.0, NaN, NaN, NaN}, true, 1.0).equals("cpu"));
        check("attr tie", SigPhi.attribute(new double[]{NaN, 9.0, 9.0, NaN, NaN, NaN}, true, 1.0).equals("unattributed"));
        check("attr single", SigPhi.attribute(new double[]{NaN, 9.0, NaN, NaN, NaN, NaN}, true, 1.0).equals("cpu"));
        check("attr not suspect", SigPhi.attribute(new double[]{NaN, 9.0, 7.5, NaN, NaN, NaN}, false, 1.0).equals("unattributed"));
        check("attr none", SigPhi.attribute(new double[]{40.0, NaN, NaN, NaN, NaN, NaN}, true, 1.0).equals("unattributed"));
        check("attr disk/net tie", SigPhi.attribute(new double[]{NaN, 1.0, NaN, 3.0, 3.0, NaN}, true, 1.0).equals("unattributed"));

        // signature codec round trip
        double[] fv = {2.0, 0.8, 0.0, 0.0, 8.0, 2.0, 0.5, 0.0, 1.5};
        long[] ages = {100, 100, 100, 100, 100, 100, 100, 100, 100};
        String s = Signature.encode(123456789L, fv, ages);
        Signature sg = Signature.decode(s);
        check("codec length 40", s.length() == 40);
        check("codec ts", sg != null && sg.tsMs == 123456789L);
        check("codec cpu_psi", sg.raw[0] == 2 && sg.x[0] == 2.0 && sg.y[0] == 2.0);
        check("codec disk_lat", sg.raw[5] == 20 && sg.x[5] == 2.0 && approx(sg.y[5], Math.log(3.0), 1e-12));
        check("codec net_rtx log", sg.raw[8] == Signature.logEncode(1.5) && approx(sg.x[8], Signature.logDecode(sg.raw[8]), 1e-12));
        check("codec ages", sg.ages[0] == 1 && sg.tCollect(0) == 123456789L - 100);
        double[] absent = fv.clone(); absent[3] = Double.NaN;
        long[] ages2 = ages.clone(); ages2[7] = -1;
        Signature sa = Signature.decode(Signature.encode(1L, absent, ages2));
        check("codec absent field", !sa.present(3) && sa.raw[3] == -1 && Double.isNaN(sa.y[3]));
        check("codec unknown age", !sa.present(7) && sa.ages[7] == -1);
        check("codec reject length", Signature.decode("AAAA") == null);
        check("codec reject version", Signature.decode(s.replaceFirst("^AQ", "Ag")) == null);

        // SIG-phi end to end with trust gate and staleness
        SigPhi d = new SigPhi(200, "max", 3.0, 0.5, 8.0);
        boolean noTr = true;
        for (int i = 0; i < 40; i++) {
            long t = i * 1000L;
            if (d.onArrival(t + 300, sig(t, 2.0 + (i % 3), 1.5, 100)) != null) noTr = false;
        }
        check("sigphi warmup no transition", noTr && !d.isSuspected() && d.level() < 8);
        int nCpu = d.accF[0].size();
        Detector.Transition tr = d.onArrival(40300, sig(40000, 80.0, 1.5, 100));
        check("sigphi detects cpu", tr != null && tr.from.equals("T") && tr.to.equals("S"));
        check("sigphi attribution cpu", tr != null && "cpu".equals(tr.extra.get("attribution")));
        @SuppressWarnings("unchecked") Map<String, Object> cm = tr == null ? null : (Map<String, Object>) tr.extra.get("components");
        check("sigphi cpu component discounted", cm != null && approx((Double) cm.get("cpu"), 50.0 * Math.exp(-400 / 3000.0), 1e-3));
        check("sigphi sig_age_ms", tr != null && Long.valueOf(300).equals(tr.extra.get("sig_age_ms")));
        check("sigphi tripping sample not learned", d.accF[0].size() == nCpu);
        d.onArrival(41300, sig(41000, 80.0, 1.5, 100));
        check("sigphi trust gate", d.accF[0].size() == nCpu && d.isSuspected());
        d.evaluate(41300 + 10000 + 1);
        check("sigphi field ages out", Double.isNaN(d.component("cpu")) && !Double.isNaN(d.component("stale")));

        System.out.println(failures == 0 ? "ALL OK" : failures + " FAILURE(S)");
        return failures == 0;
    }

    static String sig(long ts, double cpuPsi, double netRtx, long age) {
        double[] v = {cpuPsi, 0.8, 0.0, 0.0, 8.0, 2.0, 0.5, 0.0, netRtx};
        long[] a = new long[9];
        java.util.Arrays.fill(a, age);
        return Signature.encode(ts, v, a);
    }
}
