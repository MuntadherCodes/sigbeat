package io.sigphi.core.replay;

import io.sigphi.core.Config;
import io.sigphi.core.Json;
import io.sigphi.core.data.Table;
import io.sigphi.core.fields.Fields;
import io.sigphi.core.model.ModelFile;
import io.sigphi.core.records.Bins;
import io.sigphi.core.records.Intervals;
import io.sigphi.core.records.Links;
import io.sigphi.core.records.RawReader;
import io.sigphi.core.records.Steps;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.zip.GZIPOutputStream;

/**
 * replay-raw (SPEC.md 1.1, 7.2): the collector's raw records -> interval and link tables (the agent's builder) ->
 * every deployed field's frozen CUSUM over the requested days, plus the fault day's T_D and attribution; written as
 * per-unit CSVs and summary.json for the equivalence test. {@code --through-codec} passes every interval through the
 * L34 signature first.
 */
public final class ReplayRaw {
    private ReplayRaw() {}

    static final class Args {
        Path raw, runner, hosts, model, config, out, faults;
        List<Integer> days = new ArrayList<>();
        int faultDay = -1, threads = Math.min(6, Runtime.getRuntime().availableProcessors());
        boolean throughCodec, writeIntervals, writeUnits = true;
        String arm;
        List<String> fields;
        boolean coreMode, learn, rebase;
        double tauS = Double.NaN, driftRate = Double.NaN, tRebaseS = 600;
        int nMin = 30, nBin = 6;
        List<String> monitors;
    }

    static Args parse(String[] a) {
        Args r = new Args();
        for (int i = 0; i < a.length; i++) {
            String k = a[i];
            String v = i + 1 < a.length ? a[i + 1] : null;
            switch (k) {
                case "--raw": r.raw = Paths.get(v); i++; break;
                case "--runner": r.runner = Paths.get(v); i++; break;
                case "--hosts": r.hosts = Paths.get(v); i++; break;
                case "--model": r.model = Paths.get(v); i++; break;
                case "--config": r.config = Paths.get(v); i++; break;
                case "--out": r.out = Paths.get(v); i++; break;
                case "--faults": r.faults = Paths.get(v); i++; break;
                case "--days": for (String d : v.split(",")) if (!d.isBlank()) r.days.add(Integer.parseInt(d.trim())); i++; break;
                case "--fault-day": r.faultDay = Integer.parseInt(v); i++; break;
                case "--threads": r.threads = Integer.parseInt(v); i++; break;
                case "--arm": r.arm = v; i++; break;
                case "--fields": r.fields = Arrays.asList(v.split(",")); i++; break;
                case "--through-codec": r.throughCodec = true; break;
                case "--write-intervals": r.writeIntervals = true; break;
                case "--no-units": r.writeUnits = false; break;
                case "--core": r.coreMode = true; break;
                case "--learn": r.learn = true; break;
                case "--rebase": r.rebase = true; break;
                case "--tau-s": r.tauS = Double.parseDouble(v); i++; break;
                case "--drift-rate": r.driftRate = Double.parseDouble(v); i++; break;
                case "--t-rebase-s": r.tRebaseS = Double.parseDouble(v); i++; break;
                case "--n-min": r.nMin = Integer.parseInt(v); i++; break;
                case "--n-bin": r.nBin = Integer.parseInt(v); i++; break;
                case "--monitors": r.monitors = Arrays.asList(v.split(",")); i++; break;
                default: throw new IllegalArgumentException("unknown argument " + k);
            }
        }
        if (r.raw == null || r.runner == null || r.hosts == null || r.model == null || r.config == null || r.out == null)
            throw new IllegalArgumentException("--raw, --runner, --hosts, --model, --config and --out are required");
        return r;
    }

    public static int main(String[] argv) throws Exception {
        Args a;
        try {
            a = parse(argv);
        } catch (IllegalArgumentException e) {
            System.err.println(e.getMessage());
            return 2;
        }
        long t0 = System.nanoTime();
        Config cfg = Config.load(a.config);
        ModelFile model = ModelFile.load(a.model);
        String arm = a.arm != null ? a.arm : model.arms.keySet().iterator().next();
        List<String> nodes = cfg.nodesOf(arm);
        Map<String, Object> hostsJ = Json.parseObject(Files.readString(a.hosts, StandardCharsets.UTF_8));
        Map<String, String> ipToNode = new LinkedHashMap<>();
        for (Map.Entry<String, Object> e : hostsJ.entrySet()) ipToNode.put(String.valueOf(e.getValue()), e.getKey());
        Map<String, Double> x100 = model.x100();
        List<Steps.Step> steps = Steps.loadSteps(a.runner);
        List<Steps.Repair> repairs = Steps.loadRepairs(a.runner);
        List<Integer> allDays = new ArrayList<>(a.days);
        if (a.faultDay >= 0 && !allDays.contains(a.faultDay)) allDays.add(a.faultDay);
        Files.createDirectories(a.out);
        log("replay-raw: arm=" + arm + " nodes=" + nodes + " days=" + a.days + " faultDay=" + a.faultDay + " codec=" + a.throughCodec);

        // ---------------------------------------------------------------- 1. the interval builder, per node in parallel
        ExecutorService pool = Executors.newFixedThreadPool(Math.max(1, a.threads));
        Map<String, Future<Object[]>> futures = new LinkedHashMap<>();
        for (String node : nodes) {
            futures.put(node, pool.submit(() -> {
                List<Path> files = RawReader.nodeFiles(a.raw, node);
                RawReader.Loaded ld = RawReader.loadNodeRecords(files, Double.NaN, cfg.iface());
                Table iv = Intervals.build(ld);
                Intervals.deriveBasic(iv);
                Steps.attach(iv, steps, repairs, arm, node, cfg.transientS());
                Double x = x100.get(node);
                Bins.assign(iv, x == null ? Double.NaN : x, cfg.loadBinsPct());
                Bins.flags(iv);
                List<Links.Row> links = Links.linkIntervals(ld.snaps, node, ipToNode, cfg.internodePort());
                links = Links.keepKnownG(links, iv);
                log(node + ": files=" + files.size() + " lines=" + ld.lines + " boundary=" + ld.boundary + " intervals=" + iv.n() + " links=" + links.size());
                return new Object[]{iv, links};
            }));
        }
        Map<String, Table> intervals = new LinkedHashMap<>();
        List<Links.Row> allLinks = new ArrayList<>();
        for (String node : nodes) {
            Object[] r = futures.get(node).get();
            intervals.put(node, (Table) r[0]);
            @SuppressWarnings("unchecked") List<Links.Row> l = (List<Links.Row>) r[1];
            allLinks.addAll(l);
        }
        pool.shutdown();
        if (a.writeIntervals) {
            for (Map.Entry<String, Table> e : intervals.entrySet()) writeTable(e.getValue(), a.out.resolve("intervals-" + e.getKey() + ".csv.gz"));
            writeLinks(allLinks, a.out.resolve("links.csv.gz"));
        }
        // restrict to the requested days (ArmData) and apply the hotspot rule
        Map<String, Table> ivDays = new LinkedHashMap<>();
        for (Map.Entry<String, Table> e : intervals.entrySet()) {
            Table t = selectDays(e.getValue(), allDays);
            Bins.hotspotRule(t, cfg.excludeHotspotCoordinator());
            ivDays.put(e.getKey(), t);
        }
        if (a.throughCodec) {
            Map<String, Table> q = new LinkedHashMap<>();
            for (Map.Entry<String, Table> e : ivDays.entrySet()) {
                Table t = Quantities.throughCodec(e.getValue());
                Double x = x100.get(e.getKey());
                Bins.assign(t, x == null ? Double.NaN : x, cfg.loadBinsPct());     // bins from the decoded req and dt
                q.put(e.getKey(), t);
            }
            ivDays = q;
        }
        Table linkFrame = Links.linkFrame(allLinks, ivDays);
        linkFrame = selectDays(linkFrame, allDays);
        log("tables ready in " + ((System.nanoTime() - t0) / 1e9) + " s; link rows=" + linkFrame.n());

        if (a.coreMode) {
            // SPEC 1.5: the archive's FA-set intervals streamed through the live core, one core per monitor
            io.sigphi.core.live.CoreConfig cc = io.sigphi.core.live.CoreConfig.fromKillTest(cfg, model);
            cc.recordIntervals = true;
            cc.learnEnabled = a.learn; cc.learnTauS = a.tauS; cc.learnDriftRate = a.driftRate;
            cc.rebaseEnabled = a.rebase; cc.tRebaseS = a.tRebaseS; cc.rebaseNMin = a.nMin; cc.rebaseNBin = a.nBin;
            List<String> monitors = a.monitors != null ? a.monitors : nodes;
            Map<String, Object> cs = CoreReplay.run(cfg, model, arm, ivDays, allLinks, allDays, cc, monitors, a.threads, a.out);
            cs.put("arm", arm); cs.put("days", allDays); cs.put("through_codec", a.throughCodec); cs.put("core", true);
            cs.put("setting", Map.of("learn", a.learn, "tau_s", a.tauS, "drift_rate", a.driftRate, "rebase", a.rebase, "t_rebase_s", a.tRebaseS, "n_min", a.nMin, "n_bin", a.nBin));
            cs.put("seconds", (System.nanoTime() - t0) / 1e9);
            CoreReplay.writeSummary(cs, a.out.resolve("summary.json"));
            log("core mode done in " + String.format("%.1f", (System.nanoTime() - t0) / 1e9) + " s -> " + a.out);
            return 0;
        }

        // ---------------------------------------------------------------- 2. the fields' CUSUMs over the test days
        Map<String, Object> summary = new LinkedHashMap<>();
        summary.put("arm", arm); summary.put("days", a.days); summary.put("through_codec", a.throughCodec);
        Map<String, Object> fieldsOut = new LinkedHashMap<>();
        List<String> judged = cfg.judgedFields();
        if (a.fields != null) judged = a.fields;
        int nBins = cfg.loadBinsPct().length;
        Map<String, UnitSet> setsTest = new LinkedHashMap<>();
        for (String fid : judged) {
            ModelFile.Field fm = model.arms.get(arm).get(fid);
            if (fm == null || fm.variant == null) continue;
            Fields.Variant v = Fields.variant(fid, fm.variant);
            for (ModelFile.Part part : fm.parts.values()) {
                UnitSet us = UnitSet.build(v, part, cfg, ivDays, linkFrame, a.days);
                us.residuals(cfg.peerMin());
                us.paths(nBins);
                setsTest.put(fid + "/" + part.name, us);
                Map<String, Object> fo = new LinkedHashMap<>();
                fo.put("variant", v.name); fo.put("kind", v.kind); fo.put("scope", v.scope); fo.put("peer", v.peer);
                Map<String, Object> unitsOut = new LinkedHashMap<>();
                for (UnitSet.Unit u : us.units.values()) {
                    if (u.phi == null) continue;
                    Map<String, Object> uo = new LinkedHashMap<>();
                    uo.put("rows", u.rows()); uo.put("h", u.h); uo.put("k", u.k);
                    List<Double> alarmsG = new ArrayList<>();
                    for (int i : u.alarms) alarmsG.add(u.g[i]);
                    uo.put("alarms_g", alarmsG); uo.put("alarms", u.alarms.length); uo.put("k2", u.exc2.length); uo.put("k3", u.exc3.length);
                    int evidence = 0;
                    for (double x : u.ell) if (!Double.isNaN(x)) evidence++;
                    uo.put("exposure", evidence);
                    unitsOut.put(u.name, uo);
                    if (a.writeUnits) writeUnit(us, u, a.out.resolve("units").resolve(fid + "__" + part.name + "__" + u.name.replace(">", "-") + ".csv.gz"));
                }
                fo.put("units", unitsOut);
                fieldsOut.put(fid + "/" + part.name, fo);
                log(fid + "/" + part.name + ": units=" + us.units.size());
            }
        }
        summary.put("fields", fieldsOut);

        // ---------------------------------------------------------------- 3. the fault day
        if (a.faultDay >= 0 && a.faults != null) {
            List<Faults.Episode> eps = Faults.load(a.faults, a.faultDay);
            List<Integer> fdays = List.of(a.faultDay);
            Map<String, UnitSet> setsFault = new LinkedHashMap<>();
            Map<String, Fields.Variant> variants = new LinkedHashMap<>();
            for (String fid : cfg.judgedFields()) {
                ModelFile.Field fm = model.arms.get(arm).get(fid);
                if (fm == null || fm.variant == null) continue;
                Fields.Variant v = Fields.variant(fid, fm.variant);
                for (ModelFile.Part part : fm.parts.values()) {
                    UnitSet us = UnitSet.build(v, part, cfg, ivDays, linkFrame, fdays);
                    us.residuals(cfg.peerMin());
                    setsFault.put(fid + "/" + part.name, us);
                    variants.put(fid + "/" + part.name, v);
                }
            }
            boolean below = "below_at_onset".equals(cfg.tdRule());
            List<Object> episodesOut = new ArrayList<>(), attrOut = new ArrayList<>();
            for (Faults.Episode ep : eps) {
                if (!ep.arm.equals(arm)) continue;
                Faults.Window win = Faults.windows(ep, cfg);
                Map<String, Object> rec = new LinkedHashMap<>();
                rec.put("n", ep.n); rec.put("fault", ep.fault); rec.put("level_pct", ep.levelPct); rec.put("node", ep.node);
                Map<String, Object> fieldsRec = new LinkedHashMap<>();
                Map<String, Map<String, Faults.TdUnit>> tdByField = new LinkedHashMap<>();
                for (Map.Entry<String, UnitSet> se : setsFault.entrySet()) {
                    UnitSet us = se.getValue();
                    String fid = se.getKey().split("/")[0], pn = se.getKey().split("/")[1];
                    Map<String, Faults.TdUnit> td = new LinkedHashMap<>();
                    Map<String, Object> tdOut = new LinkedHashMap<>();
                    for (UnitSet.Unit u : us.units.values()) {
                        boolean mine = "node".equals(us.variant.scope) ? u.name.equals(ep.node) : u.name.endsWith(">" + ep.node);
                        if (!mine) continue;
                        ModelFile.Unit mu = us.part.units.get(u.name);
                        if (mu == null) continue;
                        Faults.TdUnit x = Faults.tdUnit(u, mu, win, nBins, below);
                        if (x == null) continue;
                        td.put(u.name, x);
                        Map<String, Object> xo = new LinkedHashMap<>();
                        xo.put("td_s", x.tdS); xo.put("alarm_at_onset", x.alarmAtOnset); xo.put("alarm_in_fault", x.alarmInFault);
                        xo.put("max_excess_phi", Double.isNaN(x.maxExcessPhi) ? null : x.maxExcessPhi);
                        tdOut.put(u.name, xo);
                    }
                    tdByField.put(fid, td);
                    Map<String, Object> f = new LinkedHashMap<>();
                    f.put("field", fid); f.put("td_unit", tdOut);
                    fieldsRec.put(pn, f);
                }
                rec.put("fields", fieldsRec);
                episodesOut.add(rec);
                attrOut.add(Faults.attribution(ep, tdByField, cfg));
            }
            Map<String, Object> fo = new LinkedHashMap<>();
            fo.put("day", a.faultDay); fo.put("episodes", episodesOut); fo.put("attribution", attrOut);
            summary.put("faults", fo);
            log("fault day " + a.faultDay + ": episodes=" + episodesOut.size());
        }
        summary.put("seconds", (System.nanoTime() - t0) / 1e9);
        Files.writeString(a.out.resolve("summary.json"), Json.write(summary) + "\n", StandardCharsets.UTF_8);
        log("done in " + String.format("%.1f", (System.nanoTime() - t0) / 1e9) + " s -> " + a.out);
        return 0;
    }

    static Table selectDays(Table t, List<Integer> days) {
        double[] day = t.colOrNaN("day");
        List<Integer> keep = new ArrayList<>();
        for (int i = 0; i < t.n(); i++) if (!Double.isNaN(day[i]) && days.contains((int) day[i])) keep.add(i);
        int[] idx = new int[keep.size()];
        for (int i = 0; i < idx.length; i++) idx[i] = keep.get(i);
        return t.select(idx);
    }

    static void log(String s) { System.err.println("[replay-raw] " + s); }

    static BufferedWriter gz(Path p) throws IOException {
        Files.createDirectories(p.getParent());
        return new BufferedWriter(new java.io.OutputStreamWriter(new GZIPOutputStream(Files.newOutputStream(p)), StandardCharsets.UTF_8), 1 << 16);
    }

    static String fmt(double d) {
        if (Double.isNaN(d)) return "";
        if (d == Math.rint(d) && Math.abs(d) < 1e15) return Long.toString((long) d);
        return Double.toString(d);
    }

    static void writeTable(Table t, Path p) throws IOException {
        List<String> cols = new ArrayList<>(t.numColumns());
        List<String> scols = new ArrayList<>(t.strColumns());
        try (BufferedWriter w = gz(p)) {
            StringBuilder sb = new StringBuilder();
            for (String c : cols) sb.append(c).append(',');
            for (String c : scols) sb.append(c).append(',');
            sb.setLength(sb.length() - 1);
            w.write(sb.toString()); w.newLine();
            for (int i = 0; i < t.n(); i++) {
                sb.setLength(0);
                for (String c : cols) sb.append(fmt(t.col(c)[i])).append(',');
                for (String c : scols) { String s = t.strCol(c)[i]; sb.append(s == null ? "" : s).append(','); }
                sb.setLength(sb.length() - 1);
                w.write(sb.toString()); w.newLine();
            }
        }
    }

    static void writeLinks(List<Links.Row> rows, Path p) throws IOException {
        try (BufferedWriter w = gz(p)) {
            w.write("monitor,target,g,t0,t1,rtt_ms,d_retrans,d_segs"); w.newLine();
            for (Links.Row r : rows) {
                w.write(r.monitor + "," + r.target + "," + fmt(r.g) + "," + Double.toString(r.t0) + "," + Double.toString(r.t1) + "," + fmt(r.rttMs) + "," + fmt(r.dRetrans) + "," + fmt(r.dSegs));
                w.newLine();
            }
        }
    }

    static void writeUnit(UnitSet us, UnitSet.Unit u, Path p) throws IOException {
        boolean cont = us.variant.kind.equals("cont");
        try (BufferedWriter w = gz(p)) {
            w.write("g,day,bin,valid," + (cont ? "y,lnx,z" : "n,w,lnx") + ",e_raw,e,ell,G,phi,alarm,peers_used"); w.newLine();
            boolean[] alarm = new boolean[u.rows()];
            for (int i : u.alarms) alarm[i] = true;
            StringBuilder sb = new StringBuilder();
            for (int i = 0; i < u.rows(); i++) {
                sb.setLength(0);
                sb.append(fmt(u.g[i])).append(',').append(fmt(u.day[i])).append(',').append(u.bin[i]).append(',').append(u.valid[i] ? 1 : 0).append(',');
                if (cont) sb.append(fmt(u.y[i])).append(',').append(fmt(u.lnx[i])).append(',').append(fmt(u.z[i]));
                else sb.append(fmt(u.n[i])).append(',').append(fmt(u.w[i])).append(',').append(fmt(u.lnx[i]));
                sb.append(',').append(fmt(u.eRaw[i])).append(',').append(fmt(u.e[i])).append(',').append(fmt(u.ell[i])).append(',')
                  .append(fmt(u.path[i])).append(',').append(fmt(u.phi[i])).append(',').append(alarm[i] ? 1 : 0).append(',')
                  .append(u.peersUsed == null ? "" : Integer.toString(u.peersUsed[i]));
                w.write(sb.toString()); w.newLine();
            }
        }
    }
}
