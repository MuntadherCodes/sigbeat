import io.sigphi.core.io.JsonlWriter;
import java.nio.file.*;
import java.util.*;
import java.util.zip.GZIPInputStream;

/** Two writer lifetimes inside the same UTC hour (a JVM restart, clean or crashed): what survives on disk? */
public class WriterRestartDemo {
    static List<String> readGz(Path p) throws Exception {
        java.io.ByteArrayOutputStream b = new java.io.ByteArrayOutputStream();
        try (GZIPInputStream in = new GZIPInputStream(Files.newInputStream(p))) { in.transferTo(b); } catch (java.io.EOFException e) { }
        List<String> out = new ArrayList<>();
        for (String l : new String(b.toByteArray(), "UTF-8").split("\n")) if (!l.isEmpty()) out.add(l);
        return out;
    }
    static Map<String,Object> line(long t, int i) { Map<String,Object> m = new LinkedHashMap<>(); m.put("k","tick"); m.put("t",t); m.put("i",i); return m; }
    public static void main(String[] a) throws Exception {
        long t0 = 1_793_444_400_000L;   // 2026-10-31T11:00:00Z exactly (1793444400 = 498179 * 3600)
        // case 1: clean restart inside the hour (shutdown hook closes the writer, the new JVM opens the same hour)
        Path d1 = Files.createTempDirectory("restart-clean");
        try (JsonlWriter w = new JsonlWriter(d1, "trace", 60)) { for (int i = 0; i < 600; i++) w.write(t0 + i * 1000L, line(t0 + i * 1000L, i)); }
        try (JsonlWriter w = new JsonlWriter(d1, "trace", 60)) { for (int i = 0; i < 5; i++) w.write(t0 + 900_000L + i * 1000L, line(t0 + 900_000L + i * 1000L, 100000 + i)); }
        List<String> names = new ArrayList<>(); try (var ds = Files.newDirectoryStream(d1)) { for (Path p : ds) names.add(p.getFileName().toString()); }
        Collections.sort(names);
        System.out.println("clean restart: files " + names);
        for (String n : names) System.out.println("  " + n + ": " + readGz(d1.resolve(n)).size() + " lines (first run wrote 600 (11:00-11:10), second run wrote 5 (11:15))");
        // case 2: crash (kill -9) then restart inside the hour: the .part of the first life is still there
        Path d2 = Files.createTempDirectory("restart-crash");
        JsonlWriter w1 = new JsonlWriter(d2, "trace", 60);
        for (int i = 0; i < 600; i++) w1.write(t0 + i * 1000L, line(t0 + i * 1000L, i));
        w1.flush();   // the sync flush of the last second; the process now dies without close()
        List<String> before = new ArrayList<>(); try (var ds = Files.newDirectoryStream(d2)) { for (Path p : ds) before.add(p.getFileName() + "=" + readGz(p).size()); }
        System.out.println("crash: on disk before the restart " + before);
        try (JsonlWriter w2 = new JsonlWriter(d2, "trace", 60)) { for (int i = 0; i < 5; i++) w2.write(t0 + 900_000L + i * 1000L, line(t0 + 900_000L + i * 1000L, 100000 + i)); }
        List<String> after = new ArrayList<>(); try (var ds = Files.newDirectoryStream(d2)) { for (Path p : ds) after.add(p.getFileName() + "=" + readGz(p).size()); }
        System.out.println("crash: on disk after the restart and its close " + after);
    }
}
