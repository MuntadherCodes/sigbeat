package io.sigphi.cassandra;

import io.sigphi.cassandra.tools.FlatModel;
import io.sigphi.core.Config;
import io.sigphi.core.Json;
import io.sigphi.core.codec.Signature;
import io.sigphi.core.data.Table;
import io.sigphi.core.fields.FieldValues;
import io.sigphi.core.fields.Fields;
import io.sigphi.core.live.StopDetector;
import io.sigphi.core.replay.Quantities;
import java.net.InetAddress;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import org.apache.cassandra.gms.FailureDetectorMBean;
import org.apache.cassandra.gms.IFailureDetectionEventListener;
import org.apache.cassandra.gms.IFailureDetector;
import org.apache.cassandra.locator.InetAddressAndPort;

/**
 * A three-node world for the adapter's tests (c1 = 127.0.0.1 is the monitor): a flat model whose levels are the
 * healthy signature's own field values (through the real Fields functions), x100 = 100 req/s so the healthy 500
 * requests per 10 s sit in the 50 % bin, h = k ln 10, and a mock inner detector that records every call.
 */
public final class TinyWorld {
    public static final String[] NODES = {"c1", "c2", "c3"};
    public static final String NODEMAP = "c1=127.0.0.1,c2=127.0.0.2,c3=127.0.0.3";
    public static final double X100 = 100.0;

    /** The fourteen quantities of a healthy interval: 500 requests, 1 CPU-second, 10 ms run-queue wait, no steal, 2 s busy, ... */
    public static double[] healthy() {
        return new double[]{500, 100, 10_000, 0, 200, 0, 100, 100, 1600, 10_000, 10_000, 0, 10, 10_000};
    }

    /** cpuFactor scales the CPU-seconds (F2); retrans the retransmits (F11). */
    public static double[] quantities(double cpuFactor, double retrans) {
        double[] q = healthy();
        q[Signature.F_CPU_CS] = Math.rint(100 * cpuFactor);
        q[Signature.F_TCP_RETRANS] = retrans;
        return q;
    }

    public static String b64(long boundaryS, double[] q) {
        return Signature.encodeBase64(Signature.stampOf(boundaryS), 10_000, new int[]{0, 0, 0, 0}, q);
    }

    public static Config config() { return new Config(Json.parseObject(FlatModel.configJson(List.of(NODES), 50, 10, "lo"))); }

    /** The flat model: levels from the healthy quantities, sigma for the continuous fields, k the threshold in phi. */
    public static String modelJson(double sigma, double k) {
        Config cfg = config();
        Table row = Quantities.rowFromSignature(Signature.decodeBase64(b64(1_700_000_000L, healthy())), 100);
        double h = k * Math.log(10.0), delta0 = cfg.delta0();
        StringBuilder sb = new StringBuilder("{\"meta\": {\"x100\": {");
        for (int i = 0; i < NODES.length; i++) sb.append(i > 0 ? ", " : "").append('"').append(NODES[i]).append("\": ").append(X100);
        sb.append("}, \"delta0\": ").append(delta0).append(", \"clk_tck\": 100, \"stale\": {\"pooled\": {\"mu\": 7.5, \"sd\": 0.2, \"n\": 1000, \"age_p999_ms\": 3000}, \"pairs\": {}, \"k\": 3.0}}, \"arms\": {\"local\": {");
        boolean firstField = true;
        for (String fid : new String[]{"F2", "F3", "F4", "F5", "F7", "F10", "F11"}) {
            Fields.Variant v = Fields.variant(fid, "primary");
            FieldValues fv = v.apply(row, cfg);
            sb.append(firstField ? "" : ", ").append('"').append(fid).append("\": {\"variant\": \"primary\", \"knee\": null, \"parts\": {\"").append(fid)
              .append("\": {\"kind\": \"").append(v.kind).append("\", \"floor_rate\": 0, \"units\": {");
            firstField = false;
            for (int i = 0; i < NODES.length; i++) {
                sb.append(i > 0 ? ", " : "").append('"').append(NODES[i]).append("\": ");
                if (fv.isCont()) sb.append(FlatModel.contUnit(fv.y[0], sigma, h, delta0));
                else { double rate = Math.max(fv.count[0] / fv.w[0], 1e-6); sb.append(FlatModel.countUnit(rate, rate * fv.w[0], h)); }
            }
            sb.append("}}}}");
        }
        sb.append(", \"LINKR\": {\"variant\": \"primary\", \"knee\": null, \"parts\": {\"LINKR\": {\"kind\": \"count\", \"floor_rate\": 0, \"units\": {");
        boolean first = true;
        for (String m : NODES) for (String t : NODES) { if (m.equals(t)) continue; sb.append(first ? "" : ", ").append('"').append(m).append('>').append(t).append("\": ").append(FlatModel.countUnit(0.001, 10, h)); first = false; }
        sb.append("}}}}, \"LINK\": {\"variant\": \"primary\", \"knee\": null, \"parts\": {\"LINK\": {\"kind\": \"cont\", \"floor_rate\": 0, \"units\": {");
        first = true;
        for (String m : NODES) for (String t : NODES) { if (m.equals(t)) continue; sb.append(first ? "" : ", ").append('"').append(m).append('>').append(t).append("\": ").append(FlatModel.contUnit(Math.log(0.4), sigma, h, delta0)); first = false; }
        sb.append("}}}}}}}");
        return sb.toString();
    }

    /** Writes model.json and config.json into dir; returns their paths. */
    public static Path[] write(Path dir, double sigma, double k) throws Exception {
        Files.createDirectories(dir);
        Path model = dir.resolve("model.json"), config = dir.resolve("config.json");
        Files.writeString(model, modelJson(sigma, k), StandardCharsets.UTF_8);
        Files.writeString(config, FlatModel.configJson(List.of(NODES), 50, 10, "lo"), StandardCharsets.UTF_8);
        return new Path[]{model, config};
    }

    public static InetAddressAndPort ep(String ip) throws Exception { return InetAddressAndPort.getByAddress(InetAddress.getByName(ip)); }

    /** The wrapper's synchronous detector in the test: Cassandra's constants in ns (the tests' scripted ms clocks are scaled by the wrapper). */
    public static StopDetector stop(double threshold) { return new StopDetector(1000, 2_000_000_000L, 2_000_000_000L, 5_000_000_000L, threshold); }

    /** A stock-detector stand-in that records every call and answers with fixed values. */
    public static final class MockInner implements IFailureDetector, FailureDetectorMBean {
        public final List<String> calls = new java.util.concurrent.CopyOnWriteArrayList<>();
        public final List<IFailureDetectionEventListener> listeners = new java.util.concurrent.CopyOnWriteArrayList<>();
        public volatile boolean alive = true;
        public volatile double threshold = 8.0;

        private void rec(String s) { calls.add(s); }
        @Override public boolean isAlive(InetAddressAndPort ep) { rec("isAlive"); return alive; }
        @Override public void interpret(InetAddressAndPort ep) { rec("interpret"); }
        @Override public void report(InetAddressAndPort ep) { rec("report"); }
        @Override public void remove(InetAddressAndPort ep) { rec("remove"); }
        @Override public void forceConviction(InetAddressAndPort ep) { rec("forceConviction"); for (IFailureDetectionEventListener l : listeners) l.convict(ep, threshold); }
        @Override public void registerFailureDetectionEventListener(IFailureDetectionEventListener l) { rec("register"); listeners.add(l); }
        @Override public void unregisterFailureDetectionEventListener(IFailureDetectionEventListener l) { rec("unregister"); listeners.remove(l); }
        @Override public void dumpInterArrivalTimes() { rec("dumpInterArrivalTimes"); }
        @Override public void setPhiConvictThreshold(double phi) { rec("setPhiConvictThreshold"); threshold = phi; }
        @Override public double getPhiConvictThreshold() { rec("getPhiConvictThreshold"); return threshold; }
        @Override public String getAllEndpointStates() { rec("getAllEndpointStates"); return "states"; }
        @Override public String getAllEndpointStatesWithResolveIp() { rec("getAllEndpointStatesWithResolveIp"); return "states-r"; }
        @Override public String getAllEndpointStatesWithPort() { rec("getAllEndpointStatesWithPort"); return "states-p"; }
        @Override public String getAllEndpointStatesWithPortAndResolveIp() { rec("getAllEndpointStatesWithPortAndResolveIp"); return "states-pr"; }
        @Override public String getEndpointState(String address) { rec("getEndpointState"); return "state:" + address; }
        @Override public Map<String, String> getSimpleStates() { rec("getSimpleStates"); return Map.of("a", "UP"); }
        @Override public Map<String, String> getSimpleStatesWithPort() { rec("getSimpleStatesWithPort"); return Map.of("a:7000", "UP"); }
        @Override public int getDownEndpointCount() { rec("getDownEndpointCount"); return 1; }
        @Override public int getUpEndpointCount() { rec("getUpEndpointCount"); return 2; }
        @Override public javax.management.openmbean.TabularData getPhiValues() { rec("getPhiValues"); return null; }
        @Override public javax.management.openmbean.TabularData getPhiValuesWithPort() { rec("getPhiValuesWithPort"); return null; }
    }
}
