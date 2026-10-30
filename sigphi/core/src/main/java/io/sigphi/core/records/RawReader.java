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
 * records (those carrying "thr" or "jmx") and the per-file header are kept; each boundary record remembers its
 * file's header devices ("_devices"). A truncated tail (collector crash, file in progress) ends that file quietly.
 */
public final class RawReader {
    private RawReader() {}

    public static final class Loaded {
        public Map<String, Object> hdr;                  // the first file's header
        public final List<Map<String, Object>> records = new ArrayList<>();
        public int lines, boundary;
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

    /** load_node_records: boundary records of one node, sorted by t; with tMax, later files and records are skipped. */
    @SuppressWarnings("unchecked")
    public static Loaded loadNodeRecords(List<Path> files, double tMax) throws IOException {
        Loaded out = new Loaded();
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
                    out.records.add(rec);
                    out.boundary++;
                }
            }
        }
        out.records.sort(Comparator.comparingDouble(r -> ((Number) r.get("t")).doubleValue()));   // stable, as list.sort
        return out;
    }
}
