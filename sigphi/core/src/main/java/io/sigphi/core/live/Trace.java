package io.sigphi.core.live;

import io.sigphi.core.Json;
import io.sigphi.core.codec.Signature;
import io.sigphi.core.data.Table;
import io.sigphi.core.io.JsonlWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Base64;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.zip.GZIPInputStream;

/**
 * Exact replay (SPEC.md 1.1): {@link Recorder} wraps a core and writes every input, in the order it is consumed,
 * as trace.jsonl lines (init, hb, interp, sig, row, link, tick, scrape, probe); {@link #replay} feeds such lines to a
 * fresh core in recorded order, never re-sorted, so the replayed verdicts are the live ones (SPEC 7.6). {@code hb} and
 * {@code interp} lines carry {@code t} (wall ms, the label) and {@code tn} (the monotonic ns instant the adapter's
 * synchronous Φ_stop window saw; absent in a replay-raw trace, where the ms instant scaled by 1e6 is used).
 */
public final class Trace {
    private Trace() {}

    /** Wraps a core: applies each input and records it. */
    public static final class Recorder {
        private final Core core;
        private final JsonlWriter w;

        public Recorder(Core core, JsonlWriter w) { this.core = core; this.w = w; }

        private Map<String, Object> line(String k, long t, String target) {
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("k", k); m.put("t", t);
            if (target != null) m.put("target", target);
            return m;
        }

        /** The stock detector's construction instant: wall ms and monotonic ns (the guard's start; review finding 6). */
        public void init(long tMs, long tNs) { Map<String, Object> m = line("init", tMs, null); m.put("tn", tNs); w.write(tMs, m); core.onInit(tMs, tNs); }

        public void onHeartbeat(String target, long tMs) { w.write(tMs, line("hb", tMs, target)); core.onHeartbeat(target, tMs); }

        /** A heartbeat with the monotonic instant the adapter's synchronous window saw ({@code tn}, review finding 2) and the gossip generation and version (audit). */
        public void onHeartbeat(String target, long tMs, long tNs, long generation, long version) {
            Map<String, Object> m = line("hb", tMs, target); m.put("tn", tNs); m.put("gen", generation); m.put("ver", version); w.write(tMs, m);
            core.onHeartbeat(target, tMs, tNs);
        }

        public void onHeartbeat(String target, long tMs, long tNs) {
            Map<String, Object> m = line("hb", tMs, target); m.put("tn", tNs); w.write(tMs, m);
            core.onHeartbeat(target, tMs, tNs);
        }

        /** A heartbeat with the gossip generation and version it carried (recorded for audit; the core needs only the instant). */
        public void onHeartbeat(String target, long tMs, long generation, long version) {
            Map<String, Object> m = line("hb", tMs, target); m.put("gen", generation); m.put("ver", version); w.write(tMs, m);
            core.onHeartbeat(target, tMs);
        }

        public StopVerdict onInterpret(String target, long tMs) { w.write(tMs, line("interp", tMs, target)); return core.onInterpret(target, tMs); }

        public StopVerdict onInterpret(String target, long tMs, long tNs) {
            Map<String, Object> m = line("interp", tMs, target); m.put("tn", tNs); w.write(tMs, m);
            return core.onInterpret(target, tMs, tNs);
        }

        /** The gossip X1 value as received, with the decoded fields and the reconstructed boundary (SPEC 1.1). */
        public void onSignature(String target, long tMs, String b64) {
            Map<String, Object> m = line("sig", tMs, target); m.put("b64", b64);
            Signature s = Signature.decodeBase64(b64);
            if (s != null) {
                m.put("stamp", s.stamp); m.put("B", Signature.boundaryFromStamp(s.stamp, tMs / 1000)); m.put("dt_ms", s.dtMs);
                List<Object> q = new ArrayList<>(); for (double v : s.q) q.add(Double.isNaN(v) ? null : v);
                m.put("q", q);
                List<Object> ages = new ArrayList<>(); for (int a : s.ages) ages.add(a);
                m.put("ages", ages);
            } else m.put("decodable", false);
            w.write(tMs, m);
            if (s != null) core.onSignature(target, tMs, s);
        }

        /** An interval given as a row (replay-raw's exact path records the row's columns). */
        public void onInterval(String target, long tMs, long g, Table row) {
            Map<String, Object> m = line("row", tMs, target); m.put("g", g);
            Map<String, Object> cols = new LinkedHashMap<>();
            for (String c : row.numColumns()) { double v = row.col(c)[0]; cols.put(c, Double.isNaN(v) ? null : v); }
            m.put("cols", cols);
            w.write(tMs, m);
            core.onInterval(target, tMs, g, row);
        }

        public void onLink(String target, long tMs, long g, double rtt, double dRetrans, double dSegs) {
            Map<String, Object> m = line("link", tMs, target); m.put("g", g); m.put("rtt_ms", nz(rtt)); m.put("d_retrans", nz(dRetrans)); m.put("d_segs", nz(dSegs));
            w.write(tMs, m);
            core.onLink(target, tMs, g, rtt, dRetrans, dSegs);
        }

        public void tick(long tMs) { w.write(tMs, line("tick", tMs, null)); core.tick(tMs); }

        /** Cassandra's remove(ep) and forceConviction(ep), forwarded to the core (SPEC 1.4). */
        public void onRemove(String target, long tMs) { w.write(tMs, line("remove", tMs, target)); core.onRemove(target, tMs); }

        public void onForceConviction(String target, long tMs) { w.write(tMs, line("force", tMs, target)); core.onForceConviction(target, tMs); }

        /** The adapter's observation of its own hook (two consecutive misses) and agent link, as core inputs so the replay carries them (SPEC 1.2). */
        public void onHookSilent(long tMs, boolean silent) { Map<String, Object> m = line("hook", tMs, null); m.put("silent", silent); w.write(tMs, m); core.onHookSilent(tMs, silent); }

        public void onAgentLink(long tMs, boolean connected) { Map<String, Object> m = line("agent_link", tMs, null); m.put("connected", connected); w.write(tMs, m); core.onAgentLink(tMs, connected); }

        public void onScrape(String target, long tMs, boolean ok, Map<String, Double> metrics) {
            Map<String, Object> m = line("scrape", tMs, target); m.put("ok", ok); m.put("metrics", metrics); w.write(tMs, m);
            core.onScrape(target, tMs, ok, metrics);
        }

        public void onProbe(String target, long tMs, boolean timeout) {
            Map<String, Object> m = line("probe", tMs, target); m.put("timeout", timeout); w.write(tMs, m);
            core.onProbe(target, tMs, timeout);
        }

        /** The host's own work report to the agent (audit only; not a core input). */
        public void work(long tMs, long s, Map<String, Object> counters, long lateMs) {
            Map<String, Object> m = line("work", tMs, null); m.put("s", s); m.put("late_ms", lateMs); m.put("counters", counters); w.write(tMs, m);
        }

        public Core core() { return core; }

        private static Object nz(double d) { return Double.isNaN(d) ? null : d; }
    }

    /** All trace files of a directory in name order (hourly rotation) or one file. */
    public static List<Path> traceFiles(Path dirOrFile) throws IOException {
        if (Files.isRegularFile(dirOrFile)) return List.of(dirOrFile);
        List<Path> out = new ArrayList<>();
        try (var ds = Files.newDirectoryStream(dirOrFile)) {
            for (Path p : ds) {
                String n = p.getFileName().toString();
                if (n.startsWith("trace") && (n.endsWith(".jsonl") || n.endsWith(".jsonl.gz") || n.endsWith(".jsonl.gz.part"))) out.add(p);
            }
        }
        Collections.sort(out);
        return out;
    }

    /**
     * The lines of one trace file. A file left by a killed writer has no gzip trailer: GZIPInputStream throws EOFException
     * at the cut, and a reader that decodes on the fly loses the chunk it was decoding, so the bytes are drained first
     * (every byte before the cut counts) and split into lines afterwards.
     */
    public static List<String> readLines(Path p) throws IOException {
        boolean gz = p.toString().endsWith(".gz") || p.toString().endsWith(".gz.part");
        byte[] bytes;
        if (!gz) bytes = Files.readAllBytes(p);
        else {
            java.io.ByteArrayOutputStream buf = new java.io.ByteArrayOutputStream();
            try (GZIPInputStream in = new GZIPInputStream(Files.newInputStream(p), 1 << 16)) {
                byte[] b = new byte[1 << 16];
                int n;
                while ((n = in.read(b)) > 0) buf.write(b, 0, n);
            } catch (java.io.EOFException cut) {
                // the writer died before closing the file: everything inflated so far is kept
            }
            bytes = buf.toByteArray();
        }
        List<String> out = new ArrayList<>();
        int start = 0;
        for (int i = 0; i < bytes.length; i++) {
            if (bytes[i] == '\n') { out.add(new String(bytes, start, i - start, StandardCharsets.UTF_8)); start = i + 1; }
        }
        if (start < bytes.length) out.add(new String(bytes, start, bytes.length - start, StandardCharsets.UTF_8));   // a last line cut by the kill: parsed if whole, skipped if not
        return out;
    }

    /** Feed recorded lines to the core in recorded order. Returns the number of lines applied. */
    @SuppressWarnings("unchecked")
    public static long replay(Core core, List<Path> files) throws IOException {
        long n = 0;
        for (Path p : files) {
            for (String line : readLines(p)) {
                    line = line.trim();
                    if (line.isEmpty()) continue;
                    Map<String, Object> m;
                    try {
                        m = Json.parseObject(line);
                    } catch (RuntimeException e) {
                        continue;       // a line cut by the kill (the last partial line of a dead writer's file)
                    }
                    long t = Json.asLong(m.get("t"));
                    String target = Json.asString(m.get("target"));
                    Object tn = m.get("tn");
                    switch (String.valueOf(m.get("k"))) {
                        case "init": core.onInit(t, tn == null ? t * Core.NS_PER_MS : Json.asLong(tn)); break;
                        case "hb": if (tn == null) core.onHeartbeat(target, t); else core.onHeartbeat(target, t, Json.asLong(tn)); break;
                        case "interp": if (tn == null) core.onInterpret(target, t); else core.onInterpret(target, t, Json.asLong(tn)); break;
                        case "sig": { Signature s = Signature.decodeBase64(Json.asString(m.get("b64"))); if (s != null) core.onSignature(target, t, s); break; }
                        case "row": {
                            Map<String, Object> cols = (Map<String, Object>) m.get("cols");
                            Table row = new Table(1);
                            for (Map.Entry<String, Object> e : cols.entrySet()) row.set(e.getKey(), new double[]{e.getValue() == null ? Double.NaN : ((Number) e.getValue()).doubleValue()});
                            core.onInterval(target, t, Json.asLong(m.get("g")), row);
                            break;
                        }
                        case "link": core.onLink(target, t, Json.asLong(m.get("g")), d(m.get("rtt_ms")), d(m.get("d_retrans")), d(m.get("d_segs"))); break;
                        case "tick": core.tick(t); break;
                        case "remove": core.onRemove(target, t); break;
                        case "force": core.onForceConviction(target, t); break;
                        case "hook": core.onHookSilent(t, Json.asBool(m.get("silent"), false)); break;
                        case "agent_link": core.onAgentLink(t, Json.asBool(m.get("connected"), true)); break;
                        case "scrape": {
                            Map<String, Double> metrics = new LinkedHashMap<>();
                            Object mo = m.get("metrics");
                            if (mo instanceof Map) for (Map.Entry<String, Object> e : ((Map<String, Object>) mo).entrySet()) if (e.getValue() instanceof Number) metrics.put(e.getKey(), ((Number) e.getValue()).doubleValue());
                            core.onScrape(target, t, Json.asBool(m.get("ok"), false), metrics);
                            break;
                        }
                        case "probe": core.onProbe(target, t, Json.asBool(m.get("timeout"), false)); break;
                        case "work": break;
                        default: break;
                    }
                    n++;
            }
        }
        return n;
    }

    private static double d(Object o) { return o == null ? Double.NaN : ((Number) o).doubleValue(); }

    /** base64 of a signature for the trace (the adapter records the gossip value as received). */
    public static String b64(byte[] sig) { return Base64.getEncoder().encodeToString(sig); }
}
