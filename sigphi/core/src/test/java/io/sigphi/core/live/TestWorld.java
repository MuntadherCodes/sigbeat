package io.sigphi.core.live;

import io.sigphi.core.Config;
import io.sigphi.core.Json;
import io.sigphi.core.data.Table;
import io.sigphi.core.model.ModelFile;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * A six-node synthetic world for the live core's tests: flat frozen curves (F2 peer-relative, F11, LINKR, LINK
 * report-only), rows built from a few quantities, and a scripted driver (monitor n1). x100 = 100 req/s, so the
 * healthy row (500 requests per 10 s = 50 req/s) sits at 50 % load, load bin {@link #BIN} = 5.
 */
public final class TestWorld {
    public static final String[] NODES = {"n1", "n2", "n3", "n4", "n5", "n6"};
    public static final double P0 = 0.002;          // healthy CPU-seconds per request
    public static final double RATE = 0.001;        // healthy retransmits per segment
    public static final double RTT0 = 0.4;          // healthy link RTT ms
    public static final int BIN = 5;                // the load bin of the healthy row (50 % of x100)
    public static final double X100 = 100.0;

    public static String modelJson(double hCont, double hCount) {
        StringBuilder sb = new StringBuilder();
        sb.append("{\"meta\": {\"x100\": {");
        for (int i = 0; i < NODES.length; i++) sb.append(i > 0 ? ", " : "").append("\"").append(NODES[i]).append("\": ").append(X100);
        sb.append("}, \"delta0\": 0.2876820724517809, \"clk_tck\": 100}, \"arms\": {\"a\": {");
        sb.append("\"F2\": {\"variant\": \"peer\", \"knee\": null, \"parts\": {\"F2\": {\"kind\": \"cont\", \"floor_rate\": 0, \"units\": {");
        for (int i = 0; i < NODES.length; i++) sb.append(i > 0 ? ", " : "").append("\"").append(NODES[i]).append("\": ").append(contUnit(Math.log(P0), hCont));
        sb.append("}}}}, \"F11\": {\"variant\": \"primary\", \"knee\": null, \"parts\": {\"F11\": {\"kind\": \"count\", \"floor_rate\": 0, \"units\": {");
        for (int i = 0; i < NODES.length; i++) sb.append(i > 0 ? ", " : "").append("\"").append(NODES[i]).append("\": ").append(countUnit(RATE, hCount));
        sb.append("}}}}, \"LINKR\": {\"variant\": \"primary\", \"knee\": null, \"parts\": {\"LINKR\": {\"kind\": \"count\", \"floor_rate\": 0, \"units\": {");
        boolean first = true;
        for (String m : NODES) for (String t : NODES) { if (m.equals(t)) continue; sb.append(first ? "" : ", ").append("\"").append(m).append(">").append(t).append("\": ").append(countUnit(RATE, hCount)); first = false; }
        sb.append("}}}}, \"LINK\": {\"variant\": \"primary\", \"knee\": null, \"parts\": {\"LINK\": {\"kind\": \"cont\", \"floor_rate\": 0, \"units\": {");
        first = true;
        for (String m : NODES) for (String t : NODES) { if (m.equals(t)) continue; sb.append(first ? "" : ", ").append("\"").append(m).append(">").append(t).append("\": ").append(contUnit(Math.log(RTT0), hCont)); first = false; }
        sb.append("}}}}}}}");
        return sb.toString();
    }

    static String contUnit(double level, double h) {
        return "{\"curve\": {\"kind\": \"cont\", \"centers\": [-5.0, 15.0], \"values\": [" + level + ", " + level + "], \"counts\": [100, 100], \"lo\": -6.0, \"hi\": 16.0,"
            + " \"beta\": 0.0, \"zref\": 0.0, \"increasing\": true, \"nb_size\": \"inf\", \"floor_rate\": 0.0, \"off_x\": [], \"off_v\": [], \"win_bins\": [], \"win_lo\": [], \"win_hi\": []},"
            + " \"model\": {\"kind\": \"cont\", \"rho\": 0.0, \"sigma_u\": {\"5\": 0.1}, \"weights\": {\"5\": 1.0}, \"df\": \"inf\", \"clip\": 3.0, \"delta0\": 0.2876820724517809,"
            + " \"h0\": " + (h / 1.27) + ", \"h\": " + h + ", \"knee\": null, \"n_innov\": 1000}}";
    }

    static String countUnit(double rate, double h) {
        return "{\"curve\": {\"kind\": \"count\", \"centers\": [-5.0, 15.0], \"values\": [" + rate + ", " + rate + "], \"counts\": [100, 100], \"lo\": -6.0, \"hi\": 16.0,"
            + " \"beta\": 0.0, \"zref\": 0.0, \"increasing\": true, \"nb_size\": \"inf\", \"floor_rate\": 0.0, \"off_x\": [], \"off_v\": [], \"win_bins\": [], \"win_lo\": [], \"win_hi\": []},"
            + " \"model\": {\"kind\": \"count\", \"r0\": 3.0, \"size\": \"inf\", \"mu0\": {\"5\": 10.0}, \"weights\": {\"5\": 1.0}, \"h0\": " + (h / 1.27) + ", \"h\": " + h + ", \"mu_min\": 0.1}}";
    }

    public static Config config() {
        return new Config(Json.parseObject("{\"interval_s\": 10, \"arms\": {\"a\": {\"nodes\": [\"n1\", \"n2\", \"n3\", \"n4\", \"n5\", \"n6\"]}},"
            + " \"analysis\": {\"min_req_per_interval\": 50, \"min_ios_per_interval\": 10, \"peer_min\": 3, \"cusum_fields\": [\"F2\", \"F11\", \"LINKR\"],"
            + " \"report_only_fields\": [\"LINK\"], \"fixed_variants\": {\"F2\": \"peer\"}, \"load_bins_pct\": [5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 95],"
            + " \"attribution\": {\"resources\": {\"cpu\": [\"F2\"], \"network\": [\"F11\", \"LINKR\"]}, \"margin\": 1.0}}}"));
    }

    public static ModelFile model(double hCont, double hCount) { return new ModelFile(Json.parseObject(modelJson(hCont, hCount))); }

    /** A node's interval row: req requests in 10 s (x_req = req / 10; 500 -> 50 % load, bin 5; 50 -> 5 %, bin 0), cpuFactor × the healthy CPU, retrans per 10,000 segments. */
    public static Table row(double req, double cpuFactor, double retrans) {
        Table r = new Table(1);
        r.set("dt", new double[]{10.0});
        r.setFlag("ok", new boolean[]{true});
        r.set("clk_tck", new double[]{100});
        r.set("req", new double[]{req});
        r.set("x_req", new double[]{req / 10.0});
        r.set("d_proc_ut", new double[]{Math.rint(P0 * 100 * req * cpuFactor)});
        r.set("d_proc_st", new double[]{0});
        r.set("d_net_tx_pkts", new double[]{10000});
        r.set("x_net", new double[]{1000});
        r.set("d_tcp_retrans", new double[]{retrans});
        r.set("d_tcp_outsegs", new double[]{10000});
        return r;
    }

    public static Table healthy() { return row(500, 1.0, 10); }

    /** Collects everything the core emits. */
    public static final class Collector implements VerdictSink {
        public final List<StopVerdict> stops = new ArrayList<>();
        public final List<SlowVerdict> slows = new ArrayList<>();
        public final List<Records.Transition> transitions = new ArrayList<>();
        public final List<Records.IntervalRecord> intervals = new ArrayList<>();
        public final List<Records.Rebaseline> rebaselines = new ArrayList<>();
        public final List<Records.LearnSummary> learns = new ArrayList<>();
        public int samples = 0;
        @Override public void stop(StopVerdict v) { stops.add(v); }
        @Override public void slow(SlowVerdict v) { slows.add(v); }
        @Override public void transition(Records.Transition t) { transitions.add(t); }
        @Override public void interval(Records.IntervalRecord r) { intervals.add(r); }
        @Override public void rebaseline(Records.Rebaseline r) { rebaselines.add(r); }
        @Override public void learn(Records.LearnSummary s) { learns.add(s); }
        @Override public void sample(String target, long tMs, double phiStop, boolean stopSuspected, double phiStale, boolean staleSuspected,
                                     double phiProc, double phiSlow, boolean slowSuspected, String resource, String scope, int peersUsed, int peersExpected) { samples++; }
        /** The last complete (not partial) verdict of a target. */
        public SlowVerdict lastSlow(String target) { for (int i = slows.size() - 1; i >= 0; i--) if (slows.get(i).target.equals(target) && !slows.get(i).partial) return slows.get(i); return null; }
        public List<SlowVerdict> slowsOf(String target) { List<SlowVerdict> l = new ArrayList<>(); for (SlowVerdict v : slows) if (v.target.equals(target)) l.add(v); return l; }
        public SlowVerdict verdictFor(String target, long g, boolean partial) { for (SlowVerdict v : slows) if (v.target.equals(target) && v.g == g && v.partial == partial) return v; return null; }
        public int intervalRecords(String target, String field, long g) { int n = 0; for (Records.IntervalRecord r : intervals) if (r.target.equals(target) && r.field.equals(field) && r.g == g) n++; return n; }
    }

    /** Monitor n1's core with the default (frozen) configuration unless changed by the caller. */
    public static Core core(CoreConfig cc, Collector sink, double hCont, double hCount) {
        Config cfg = config();
        ModelFile mf = model(hCont, hCount);
        CoreConfig c = cc == null ? CoreConfig.fromKillTest(cfg, mf) : cc;
        return new Core(c, cfg, mf, "a", "n1", sink);
    }

    public static CoreConfig defaults(double hCont, double hCount) {
        CoreConfig c = CoreConfig.fromKillTest(config(), model(hCont, hCount));
        c.recordIntervals = true;
        return c;
    }

    /** Boundary time (ms) of interval g's end, and the arrival time of its signatures (1.5 s later). */
    public static long boundaryMs(long g) { return (g + 1) * 10_000L; }

    public static long arrivalMs(long g) { return boundaryMs(g) + 1500; }

    /** Feed interval g for every node (healthy unless overridden); links from the monitor to every other node healthy. */
    public static void feedAll(Core core, long g, Map<String, Table> overrides, boolean links) {
        for (String n : NODES) {
            Table r = overrides != null && overrides.containsKey(n) ? overrides.get(n) : healthy();
            core.onInterval(n, arrivalMs(g), g, r);
        }
        if (links) for (String t : NODES) if (!t.equals("n1")) core.onLink(t, arrivalMs(g) + 100, g, RTT0, 10, 10000);
    }

    /** Ticks at every whole second in (fromMs, toMs]. */
    public static void tickThrough(Core core, long fromMs, long toMs) {
        for (long t = (fromMs / 1000 + 1) * 1000; t <= toMs; t += 1000) core.tick(t);
    }

    /** Ticks at every whole second in (fromMs, toMs], with Cassandra's interpret of {@code target} 200 ms before each tick (the pause guard needs the cadence). */
    public static void tickThroughInterpreting(Core core, long fromMs, long toMs, String target) {
        for (long t = (fromMs / 1000 + 1) * 1000; t <= toMs; t += 1000) { core.onInterpret(target, t - 200); core.tick(t); }
    }
}
