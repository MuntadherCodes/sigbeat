package io.sigphi.core;

import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.stream.Stream;

/**
 * Offline replay of every detector from a campaign directory (ALGORITHM.md §0), producing
 * nodes/&lt;monitor&gt;/events.jsonl identical to analysis/replay.py.
 * <p>
 * Schedule: trace lines stably sorted by t; ticks at every multiple of 1000 ms with
 * first_t &lt;= tick &lt;= last_t of this monitor's trace; inputs with t &lt;= tick processed before the
 * tick, equal-t order oob, echo, hb, then file order; scrapes and probes never trigger an
 * evaluation; a target is sampled from the first tick after its first arrival; output sorted by
 * (t, target, detector order, transition-before-sample).
 */
public final class Replay {
    public static final long TICK_MS = 1000;

    /** One merged input. order: 0 oob, 1 echo, 2 hb. */
    private static final class Input {
        final long t; final int order; final int idx; final String target;
        final String sig; final boolean ok; final Map<String, Double> metrics; final boolean timeout;
        Input(long t, int order, int idx, String target, String sig, boolean ok, Map<String, Double> metrics, boolean timeout) {
            this.t = t; this.order = order; this.idx = idx; this.target = target; this.sig = sig;
            this.ok = ok; this.metrics = metrics; this.timeout = timeout;
        }
    }

    private static final class Out {
        final long t; final String target; final int detOrder; final int kind; final int seq; final String line;
        Out(long t, String target, int detOrder, int kind, int seq, String line) {
            this.t = t; this.target = target; this.detOrder = detOrder; this.kind = kind; this.seq = seq; this.line = line;
        }
    }

    private static List<String> readLines(Path p) throws IOException {
        List<String> out = new ArrayList<>();
        try (BufferedReader r = Files.newBufferedReader(p, StandardCharsets.UTF_8)) {
            String l;
            while ((l = r.readLine()) != null) { l = l.trim(); if (!l.isEmpty()) out.add(l); }
        }
        return out;
    }

    static List<Input> loadInputs(Path mdir, String monitor, boolean wantOob, boolean wantEcho, Double deadlineMs) throws IOException {
        List<Input> in = new ArrayList<>();
        Path oob = mdir.resolve("oob.jsonl");
        if (wantOob && Files.isRegularFile(oob)) {
            int i = 0;
            for (String l : readLines(oob)) {
                Map<String, Object> r = Json.parseObject(l);
                Map<String, Double> metrics = new LinkedHashMap<>();
                Object mo = r.get("metrics");
                if (mo instanceof Map) {
                    for (Map.Entry<?, ?> e : ((Map<?, ?>) mo).entrySet()) {
                        if (e.getValue() instanceof Number) metrics.put(e.getKey().toString(), ((Number) e.getValue()).doubleValue());
                    }
                }
                in.add(new Input(Json.asLong(r.get("t")), 0, i++, Json.asString(r.get("target")), null, Json.asBool(r.get("ok"), false), metrics, false));
            }
        }
        Path echo = mdir.resolve("echo.jsonl");
        if (wantEcho && Files.isRegularFile(echo)) {
            int i = 0;
            for (String l : readLines(echo)) {
                Map<String, Object> r = Json.parseObject(l);
                String src = r.containsKey("src") ? Json.asString(r.get("src")) : monitor;
                i++;
                if (!monitor.equals(src)) continue;
                boolean to = Json.asBool(r.get("timeout"), false);
                Double rtt = r.get("rtt_ms") instanceof Number ? Json.asDouble(r.get("rtt_ms")) : null;
                if (deadlineMs != null && rtt != null && rtt > deadlineMs) to = true;
                in.add(new Input(Json.asLong(r.get("t")), 1, i - 1, Json.asString(r.get("dst")), null, false, null, to));
            }
        }
        Path trace = mdir.resolve("trace.jsonl");
        int i = 0;
        for (String l : readLines(trace)) {
            Map<String, Object> r = Json.parseObject(l);
            int idx = i++;
            String kind = r.containsKey("kind") ? Json.asString(r.get("kind")) : "hb";
            if (!"hb".equals(kind)) continue;
            in.add(new Input(Json.asLong(r.get("t")), 2, idx, Json.asString(r.get("target")), Json.asString(r.get("sig")), false, null, false));
        }
        in.sort((a, b) -> {
            int c = Long.compare(a.t, b.t);
            if (c != 0) return c;
            c = Integer.compare(a.order, b.order);
            if (c != 0) return c;
            return Integer.compare(a.idx, b.idx);
        });
        return in;
    }

    /** Replay one monitor; writes events.jsonl into outDir/nodes/monitor/. */
    public static void replayMonitor(Path campaign, String monitor, Path outDir, List<String> keys,
                                     Map<String, Map<String, String>> params, boolean emitSamples) throws IOException {
        Path mdir = campaign.resolve("nodes").resolve(monitor);
        boolean haveOobFile = Files.isRegularFile(mdir.resolve("oob.jsonl"));
        boolean haveEchoFile = Files.isRegularFile(mdir.resolve("echo.jsonl"));
        Double deadline = null;
        Map<String, String> ip = params.get("iaso");
        if (ip != null && ip.get("deadline_ms") != null) deadline = Double.parseDouble(ip.get("deadline_ms"));
        List<Input> inputs = loadInputs(mdir, monitor, keys.contains("phi-oob"), keys.contains("iaso"), deadline);
        boolean haveOob = false, haveEcho = false;
        long tFirst = Long.MAX_VALUE, tLast = Long.MIN_VALUE;
        for (Input x : inputs) {
            if (x.order == 0) haveOob = true;
            if (x.order == 1) haveEcho = true;
            if (x.order == 2) { if (x.t < tFirst) tFirst = x.t; if (x.t > tLast) tLast = x.t; }
        }
        List<String> useKeys = new ArrayList<>();
        for (String k : keys) {
            if (k.equals("phi-oob") && !(haveOobFile && haveOob)) continue;
            if (k.equals("iaso") && !(haveEchoFile && haveEcho)) continue;
            useKeys.add(k);
        }
        Path odir = outDir.resolve("nodes").resolve(monitor);
        Files.createDirectories(odir);
        try (BufferedWriter w = Files.newBufferedWriter(odir.resolve("events.jsonl"), StandardCharsets.UTF_8)) {
            if (tFirst == Long.MAX_VALUE) return;  // no heartbeat lines
            long tick = (long) Math.ceil(tFirst / (double) TICK_MS) * TICK_MS;
            Map<String, Map<String, Detector>> dets = new LinkedHashMap<>();
            PeerRegistry registry = new PeerRegistry();   // shared by this monitor's sigphi-rel instances
            TreeSet<String> sampled = new TreeSet<>();
            List<Out> buf = new ArrayList<>();
            long[] bufT = {Long.MIN_VALUE};
            int[] seq = {0};
            int n = inputs.size(), j = 0;
            while (j < n || tick <= tLast) {
                if (j < n && (tick > tLast || inputs.get(j).t <= tick)) {
                    Input x = inputs.get(j++);
                    Map<String, Detector> d = dets.computeIfAbsent(x.target, tg -> {
                        Map<String, Detector> m = new LinkedHashMap<>();
                        for (String k : useKeys) m.put(k, Detectors.make(k, params.get(k), registry, tg));
                        return m;
                    });
                    if (x.order == 2) {
                        sampled.add(x.target);
                        for (String k : useKeys) {
                            Detector dd = d.get(k);
                            Detector.Transition tr = dd.onArrival(x.t, x.sig);
                            if (tr != null) add(buf, bufT, seq, w, x.t, x.target, k, 0, Json.write(Events.transition(x.t, monitor, x.target, dd, tr)));
                        }
                    } else if (x.order == 0) {
                        Detector dd = d.get("phi-oob");
                        if (dd != null) dd.onScrape(x.t, x.ok, x.metrics);
                    } else {
                        Detector dd = d.get("iaso");
                        if (dd != null) dd.onProbe(x.t, x.timeout);
                    }
                } else {
                    long t = tick;
                    for (String target : sampled) {
                        Map<String, Detector> d = dets.get(target);
                        for (String k : useKeys) {
                            Detector dd = d.get(k);
                            Detector.Transition tr = dd.evaluate(t);
                            if (tr != null) add(buf, bufT, seq, w, t, target, k, 0, Json.write(Events.transition(t, monitor, target, dd, tr)));
                            if (emitSamples) add(buf, bufT, seq, w, t, target, k, 1, Json.write(Events.sample(t, monitor, target, dd)));
                        }
                    }
                    tick += TICK_MS;
                }
            }
            flush(buf, w);
        }
    }

    private static void add(List<Out> buf, long[] bufT, int[] seq, BufferedWriter w, long t, String target, String key, int kind, String line) throws IOException {
        if (bufT[0] != Long.MIN_VALUE && t != bufT[0]) flush(buf, w);
        bufT[0] = t;
        buf.add(new Out(t, target, Detectors.order(key), kind, ++seq[0], line));
    }

    private static void flush(List<Out> buf, BufferedWriter w) throws IOException {
        if (buf.isEmpty()) return;
        buf.sort((a, b) -> {
            int c = a.target.compareTo(b.target);
            if (c != 0) return c;
            c = Integer.compare(a.detOrder, b.detOrder);
            if (c != 0) return c;
            c = Integer.compare(a.kind, b.kind);
            if (c != 0) return c;
            return Integer.compare(a.seq, b.seq);
        });
        for (Out o : buf) { w.write(o.line); w.write('\n'); }
        buf.clear();
    }

    public static List<String> monitors(Path campaign) throws IOException {
        Path nodes = campaign.resolve("nodes");
        if (!Files.isDirectory(nodes)) return Collections.emptyList();
        List<String> out = new ArrayList<>();
        try (Stream<Path> s = Files.list(nodes)) {
            s.forEach(p -> { if (Files.isRegularFile(p.resolve("trace.jsonl"))) out.add(p.getFileName().toString()); });
        }
        Collections.sort(out);
        return out;
    }

    /** CLI: replay --campaign DIR [--out DIR] [--detectors k1,k2] [--sigphi k=v,..] [--phi-threshold X] [--timeout-s X] [--oob-scale X] [--iaso k=v,..] [--no-samples] */
    public static int main(String[] args) throws IOException {
        Path campaign = null, out = null;
        List<String> keys = new ArrayList<>(Arrays.asList(Detectors.KEYS));
        Map<String, Map<String, String>> params = Detectors.defaults();
        boolean samples = true;
        for (int i = 0; i < args.length; i++) {
            switch (args[i]) {
                case "--campaign": campaign = Path.of(args[++i]); break;
                case "--out": out = Path.of(args[++i]); break;
                case "--detectors": keys = new ArrayList<>(Arrays.asList(args[++i].split("[, ]+"))); break;
                case "--sigphi": params.get("sigphi").putAll(kv(args[++i])); break;
                case "--sigphi-rel": params.get("sigphi-rel").putAll(kv(args[++i])); break;
                case "--iaso": params.get("iaso").putAll(kv(args[++i])); break;
                case "--phi-threshold": {
                    String v = args[++i];
                    params.get("phi-cassandra").put("threshold", v);
                    params.get("phi-normal").put("threshold", v);
                    params.get("phi-oob").put("threshold", v);
                    break;
                }
                case "--timeout-s": params.get("timeout").put("timeout_s", args[++i]); break;
                case "--oob-scale": params.get("phi-oob").put("scale", args[++i]); break;
                case "--no-samples": samples = false; break;
                default: System.err.println("unknown argument " + args[i]); return 2;
            }
        }
        if (campaign == null) { System.err.println("--campaign is required"); return 2; }
        if (out == null) out = campaign.resolve("replay");
        List<String> mons = monitors(campaign);
        if (mons.isEmpty()) { System.err.println("no nodes/*/trace.jsonl under " + campaign); return 2; }
        for (String m : mons) replayMonitor(campaign, m, out, keys, params, samples);
        System.out.println("replayed " + mons.size() + " monitors -> " + out + "/nodes/<monitor>/events.jsonl");
        return 0;
    }

    static Map<String, String> kv(String s) {
        Map<String, String> m = new TreeMap<>();
        for (String item : s.split(",")) {
            if (item.isBlank()) continue;
            int eq = item.indexOf('=');
            m.put(item.substring(0, eq).trim(), item.substring(eq + 1).trim());
        }
        return m;
    }
}
