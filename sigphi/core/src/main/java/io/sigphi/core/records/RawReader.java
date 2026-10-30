package io.sigphi.core.records;

import io.sigphi.core.Json;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.zip.GZIPInputStream;

/**
 * Reads kt-collector raw files (ingest.py: node_files, file_start, iter_records, load_node_records). Only boundary
 * records (those carrying "thr" or "jmx") and the per-file header are kept; each boundary record is flattened on the
 * fly into a compact row (Flatten) and its socket table into a compact snapshot (Links), so a node's day of records
 * costs a few hundred MB, not the parsed JSON. A truncated tail (collector crash, file in progress) ends that file
 * quietly.
 */
public final class RawReader {
    private RawReader() {}

    /** One node's boundary records: header, column index, rows (sorted by t), dev per row, socket snapshots. */
    public static final class Loaded {
        public Map<String, Object> hdr;                  // the first file's header
        public final ColumnIndex cols = new ColumnIndex();
        public final List<double[]> rows = new ArrayList<>();
        public final List<String> dev = new ArrayList<>();
        public final List<Links.Snapshot> snaps = new ArrayList<>();   // null entries where the record had no "ss"
        public int lines, boundary;
        private final String iface;
        private Map<String, Object> devicesDefault;

        public Loaded(String iface) { this.iface = iface; }

        /** Flatten one parsed boundary record (also used by tests). */
        @SuppressWarnings("unchecked")
        public void add(Map<String, Object> rec) {
            if (hdr != null && devicesDefault == null && hdr.get("devices") instanceof Map) devicesDefault = (Map<String, Object>) hdr.get("devices");
            Flatten.Row r = Flatten.flatten(rec, devicesDefault, iface, cols);
            rows.add(r.v);
            dev.add(r.dev);
            snaps.add(Links.snapshot(rec));
            boundary++;
        }

        /** Sort rows, dev and snapshots by t (stable, as list.sort(key=t)). */
        public void sortByT() {
            int tc = cols.indexOf("t");
            Integer[] order = new Integer[rows.size()];
            for (int i = 0; i < order.length; i++) order[i] = i;
            java.util.Arrays.sort(order, Comparator.comparingDouble(i -> ColumnIndex.get(rows.get(i), tc)));
            List<double[]> r2 = new ArrayList<>(rows.size());
            List<String> d2 = new ArrayList<>(rows.size());
            List<Links.Snapshot> s2 = new ArrayList<>(rows.size());
            for (int i : order) { r2.add(rows.get(i)); d2.add(dev.get(i)); s2.add(snaps.get(i)); }
            rows.clear(); rows.addAll(r2); dev.clear(); dev.addAll(d2); snaps.clear(); snaps.addAll(s2);
        }

        public double t(int i) { return ColumnIndex.get(rows.get(i), cols.indexOf("t")); }
    }

    private static final Pattern START = Pattern.compile("-(\\d{8}T\\d{6})\\.jsonl\\.gz");
    private static final DateTimeFormatter FMT = DateTimeFormatter.ofPattern("yyyyMMdd'T'HHmmss");

    /** raw/<node>/*.jsonl.gz, raw/<node>-*.jsonl.gz, raw/<node>/*.jsonl.gz.part, sorted and unique. */
    public static List<Path> nodeFiles(Path rawDir, String node) throws IOException {
        TreeSet<Path> out = new TreeSet<>(Comparator.comparing(Path::toString));
        Path sub = rawDir.resolve(node);
        if (Files.isDirectory(sub)) {
            try (DirectoryStream<Path> ds = Files.newDirectoryStream(sub)) {
                for (Path p : ds) {
                    String n = p.getFileName().toString();
                    if (n.endsWith(".jsonl.gz") || n.endsWith(".jsonl.gz.part")) out.add(p);
                }
            }
        }
        try (DirectoryStream<Path> ds = Files.newDirectoryStream(rawDir)) {
            for (Path p : ds) {
                String n = p.getFileName().toString();
                if (n.startsWith(node + "-") && n.endsWith(".jsonl.gz")) out.add(p);
            }
        }
        return new ArrayList<>(out);
    }

    /** UTC start time encoded in the file name, or NaN. */
    public static double fileStart(Path p) {
        Matcher m = START.matcher(p.getFileName().toString());
        if (!m.find()) return Double.NaN;
        return LocalDateTime.parse(m.group(1), FMT).toEpochSecond(ZoneOffset.UTC);
    }

    /** load_node_records: boundary records of one node, flattened, sorted by t; with tMax, later files and records are skipped. */
    @SuppressWarnings("unchecked")
    public static Loaded loadNodeRecords(List<Path> files, double tMax, String iface) throws IOException {
        Loaded out = new Loaded(iface);
        for (Path p : files) {
            double fs = fileStart(p);
            if (!Double.isNaN(tMax) && !Double.isNaN(fs) && fs > tMax) continue;
            Object hdrFileDevices = null;
            boolean sawHeaderFile = false;
            try (BufferedReader r = new BufferedReader(new InputStreamReader(new GZIPInputStream(Files.newInputStream(p), 1 << 16), StandardCharsets.UTF_8), 1 << 20)) {
                String line;
                while (true) {
                    try {
                        line = r.readLine();
                    } catch (IOException e) {               // truncated gzip tail: the file ends here
                        break;
                    }
                    if (line == null) break;
                    out.lines++;
                    line = line.trim();
                    if (line.isEmpty()) continue;
                    boolean isHdr = !sawHeaderFile && line.startsWith("{\"hdr\"");
                    boolean isBoundary = line.contains("\"thr\"") || line.contains("\"jmx\"");
                    if (!isHdr && !isBoundary) continue;
                    Map<String, Object> rec;
                    try {
                        rec = Json.parseObject(line);
                    } catch (RuntimeException e) {          // a cut line: the file ends here (iter_records returns)
                        break;
                    }
                    if (rec.containsKey("hdr")) {
                        Map<String, Object> hdr = (Map<String, Object>) rec.get("hdr");
                        if (out.hdr == null) out.hdr = hdr;
                        hdrFileDevices = hdr.get("devices");
                        sawHeaderFile = true;
                        continue;
                    }
                    if (!rec.containsKey("thr") && !rec.containsKey("jmx")) continue;
                    if (!Double.isNaN(tMax)) {
                        Object t = rec.get("t");
                        if (t instanceof Number && ((Number) t).doubleValue() > tMax + 10) break;
                    }
                    if (hdrFileDevices != null) rec.put("_devices", hdrFileDevices);
                    out.add(rec);
                }
            }
        }
        out.sortByT();
        return out;
    }
}
