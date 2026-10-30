package io.sigphi.core.records;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.sigphi.core.Json;
import io.sigphi.core.data.Table;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

/** SPEC.md 7.1: the interval builder (records_to_intervals), steps, bins and link rows on hand-made records. */
class RecordsTest {

    static Map<String, Object> rec(long s, double t, long pid, long cpuUser, long steal, long ut, long wait, long tx, long retrans, long tblRead, List<Map<String, Object>> ss) {
        String j = "{\"s\": " + s + ", \"t\": " + t + ", \"pid\": " + pid + ", \"cpu\": [" + cpuUser + ", 1, 2, 3, 4, 0, 5, " + steal + "],"
            + " \"psi\": {\"cpu\": [10, 0], \"memory\": [1, 1], \"io\": [2, 1]}, \"vm\": {\"pgmajfault\": 7, \"pswpin\": 1},"
            + " \"mem\": {\"MemAvailable\": 1000, \"Cached\": 10, \"MemFree\": 5}, \"la\": [0.5, 0.4, 0.3],"
            + " \"disk\": {\"dm-0\": [100, 0, 800, 50, 10, 0, 80, 5, 0, 60, 55], \"loop0\": [90, 0, 700, 40, 10, 0, 80, 5, 0, 50, 45]},"
            + " \"net\": {\"eth1\": [1000, 500, 0, 0, 0, 0, 0, 0, 2000, " + tx + ", 0, 0, 0, 0, 0, 0]},"
            + " \"tcp\": {\"OutSegs\": 400, \"RetransSegs\": " + retrans + ", \"InSegs\": 300},"
            + " \"proc\": {\"ut\": " + ut + ", \"st\": 5, \"majflt\": 1}, \"cg\": {\"usage_usec\": 9},"
            + " \"thr\": {\"all\": [10, 5, 100, " + wait + ", 3, 20], \"gc\": [1, 1, 1, 1, 1, 2]},"
            + " \"jmx\": {\"tbl_read_count\": " + tblRead + ", \"tbl_write_count\": 10, \"cr_read_count\": 20, \"cr_write_count\": 5, \"heap_used\": 123},"
            + " \"self\": [1, 1]}";
        Map<String, Object> m = Json.parseObject(j);
        if (ss != null) m.put("ss", ss);
        m.put("_devices", Json.parseObject("{\"data\": \"dm-0\", \"slaves\": [\"loop0\"], \"disks\": [\"vda\"]}"));
        return m;
    }

    @Test
    void intervalsDeltasFlagsAndGauges() {
        List<Map<String, Object>> recs = new ArrayList<>();
        recs.add(rec(1000, 1000.0, 42, 100, 3, 50, 1_000_000_000L, 10, 1, 100, null));
        recs.add(rec(1010, 1010.002, 42, 130, 4, 70, 3_000_000_000L, 25, 1, 160, null));
        recs.add(rec(1010, 1010.003, 42, 131, 4, 71, 3_100_000_000L, 26, 1, 161, null));   // duplicate s: keep the last
        recs.add(rec(1020, 1020.0, 43, 90, 5, 10, 3_500_000_000L, 40, 0, 200, null));      // pid changed, cpu reset, retrans reset
        recs.add(rec(1040, 1040.0, 43, 190, 6, 20, 4_000_000_000L, 45, 3, 250, null));     // dt 20 s: not ok
        RawReader.Loaded ld = new RawReader.Loaded("eth1");
        ld.hdr = Json.parseObject("{\"clk_tck\": 100, \"devices\": {\"data\": \"dm-0\", \"slaves\": [\"loop0\"]}}");
        for (Map<String, Object> r : recs) ld.add(r);
        ld.sortByT();
        Table iv = Intervals.build(ld);
        assertEquals(3, iv.n(), "4 unique boundaries -> 3 intervals");
        assertArrayEquals(new double[]{100, 101, 102}, iv.col("g"), 0.0);
        assertEquals(10.003, iv.col("dt")[0], 1e-9);
        assertArrayEquals(new double[]{1, 0, 0}, iv.col("ok"), 0.0, "pid change and dt 20 s are not ok");
        assertEquals(31, iv.col("d_cpu_user")[0], 0.0, "delta to the kept duplicate (131 - 100)");
        assertTrue(Double.isNaN(iv.col("d_cpu_user")[1]), "a counter reset (131 -> 90) is NaN");
        assertEquals(100, iv.col("d_cpu_user")[2], 0.0);
        assertEquals(21, iv.col("d_proc_ut")[0], 0.0);
        assertEquals(2_100_000_000.0, iv.col("d_thr_all_wait")[0], 0.0);
        assertTrue(Double.isNaN(iv.col("d_tcp_retrans")[1]), "retrans 1 -> 0 is a reset");
        assertEquals(61, iv.col("d_j_tbl_read_count")[0], 0.0);
        assertEquals(1000, iv.col("mem_avail")[0], 0.0, "a gauge carries the end value");
        assertFalse(iv.has("d_mem_avail"), "gauges are not differenced");
        assertEquals(100.0, iv.col("clk_tck")[0], 0.0);
        assertEquals("dm-0", iv.strCol("dev")[0]);
        Intervals.deriveBasic(iv);
        assertEquals(61 + 0 + 0 + 0, iv.col("req")[0], 0.0, "req = tbl_read + tbl_write + cr_read + cr_write deltas");
        assertEquals(61 / 10.003, iv.col("x_req")[0], 1e-12);
        assertEquals(16 / 10.003, iv.col("x_net")[0], 1e-12);
    }

    @Test
    void stepsAttachBinsAndFlags() {
        Table iv = new Table(5);
        iv.set("t0", new double[]{100, 110, 160, 500, 900});
        iv.set("t1", new double[]{110, 120, 170, 510, 910});
        iv.set("x_req", new double[]{95, 50, 5.5, Double.NaN, 0});
        iv.setFlag("ok", new boolean[]{true, true, true, true, true});
        Steps.Step s1 = new Steps.Step(); s1.arm = "a"; s1.day = 7; s1.seq = 3; s1.seg = "block"; s1.mix = "normal"; s1.levelPct = 60; s1.start = 100; s1.end = 400; s1.plannedEnd = 400; s1.hotspot = true; s1.hotspotNode = "d02";
        Steps.Step s2 = new Steps.Step(); s2.arm = "a"; s2.day = 7; s2.seq = 4; s2.seg = "buffer"; s2.mix = "normal"; s2.levelPct = 50; s2.start = 400; s2.end = 600; s2.plannedEnd = 600;
        Steps.Step other = new Steps.Step(); other.arm = "b"; other.day = 7; other.seq = 1; other.seg = "block"; other.mix = "normal"; other.start = 0; other.end = 2000;
        Steps.Repair r = new Steps.Repair(); r.arm = "a"; r.day = 7; r.node = "d01"; r.start = 165; r.end = Double.NaN;
        Steps.attach(iv, List.of(s1, s2, other), List.of(r), "a", "d02", 60);
        assertArrayEquals(new double[]{7, 7, 7, 7, -1}, iv.col("day"), 0.0, "midpoint 905 is outside every step of arm a");
        assertArrayEquals(new String[]{"block", "block", "block", "buffer", "none"}, iv.strCol("seg"));
        assertArrayEquals(new double[]{1, 1, 0, 0, 0}, iv.col("transient"), 0.0, "within 60 s of the step start");
        assertArrayEquals(new double[]{0, 0, 0, 1, 1}, iv.col("excluded"), 0.0, "buffer and none are excluded");
        assertArrayEquals(new double[]{1, 1, 1, 0, 0}, iv.col("hot"), 0.0, "d02 is the hotspot coordinator of step 3");
        assertArrayEquals(new double[]{0, 0, 1, 1, 1}, iv.col("in_repair"), 0.0, "a repair without an end flags two hours (165 .. 7365)");
        Bins.assign(iv, 100.0, new double[]{5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 95});
        assertArrayEquals(new double[]{10, 5, 0, -1, 0}, iv.col("bin"), 0.0, "nearest level on the log scale; NaN -> -1; 0 -> bin 0");
        Bins.flags(iv);
        assertArrayEquals(new double[]{0, 0, 1, 0, 0}, iv.col("usable"), 0.0);
        assertArrayEquals(new double[]{1, 1, 1, 0, 0}, iv.col("fa_set"), 0.0, "transients and hotspots stay in the FA set");
        Bins.hotspotRule(iv, true);
        assertArrayEquals(new double[]{0, 0, 0, 0, 0}, iv.col("usable"), 0.0, "A7 removes the coordinator's own intervals from usable");
    }

    @Test
    void linkRowsFromSocketSnapshots() {
        List<Map<String, Object>> ssA = new ArrayList<>(), ssB = new ArrayList<>();
        ssA.add(Json.parseObject("{\"peer\": \"10.0.0.2\", \"lport\": 40000, \"rport\": 7000, \"dir\": \"out\", \"rtt\": 1.0, \"retrans\": 5, \"segs_out\": 100}"));
        ssA.add(Json.parseObject("{\"peer\": \"10.0.0.2\", \"lport\": 40001, \"rport\": 7000, \"dir\": \"out\", \"rtt\": 3.0, \"retrans\": 0, \"segs_out\": 50}"));
        ssA.add(Json.parseObject("{\"peer\": \"10.0.0.2\", \"lport\": 7000, \"rport\": 50000, \"dir\": \"in\", \"rtt\": 9.0, \"retrans\": 0, \"segs_out\": 1}"));
        ssA.add(Json.parseObject("{\"peer\": \"10.0.0.9\", \"lport\": 40002, \"rport\": 7000, \"dir\": \"out\", \"rtt\": 1.0, \"retrans\": 0, \"segs_out\": 1}"));
        ssB.add(Json.parseObject("{\"peer\": \"10.0.0.2\", \"lport\": 40000, \"rport\": 7000, \"dir\": \"out\", \"rtt\": 2.0, \"retrans\": 7, \"segs_out\": 130}"));
        ssB.add(Json.parseObject("{\"peer\": \"10.0.0.2\", \"lport\": 40001, \"rport\": 7000, \"dir\": \"out\", \"rtt\": 4.0, \"retrans\": 0, \"segs_out\": 50}"));
        ssB.add(Json.parseObject("{\"peer\": \"10.0.0.2\", \"lport\": 40003, \"rport\": 7000, \"dir\": \"out\", \"rtt\": 8.0, \"retrans\": 0, \"segs_out\": 10}"));
        ssB.add(Json.parseObject("{\"peer\": \"10.0.0.2\", \"lport\": 7000, \"rport\": 50000, \"dir\": \"in\", \"rtt\": 9.5, \"retrans\": 0, \"segs_out\": 5}"));
        List<Map<String, Object>> recs = new ArrayList<>();
        recs.add(rec(1000, 1000.0, 1, 1, 0, 1, 1, 1, 0, 1, ssA));
        recs.add(rec(1010, 1010.0, 1, 1, 0, 1, 1, 1, 0, 1, ssB));
        List<Links.Snapshot> snaps = new ArrayList<>();
        for (Map<String, Object> r : recs) snaps.add(Links.snapshot(r));
        List<Links.Row> rows = Links.linkIntervals(snaps, "d01", Map.of("10.0.0.2", "d02", "10.0.0.1", "d01"), 7000);
        assertEquals(1, rows.size(), "one peer (10.0.0.9 is unknown), one interval");
        Links.Row r = rows.get(0);
        assertEquals("d02", r.target);
        assertEquals(100, r.g, 0.0);
        assertEquals(2.0, r.dRetrans, 0.0, "common outbound sockets only: 7 - 5 (the inbound one is ignored, 40003 is new)");
        assertEquals(30.0, r.dSegs, 0.0);
        assertEquals(2.0, r.rttMs, 0.0, "mean rtt over sockets that sent data: only 40000 did");
        // the join with the target's interval row
        Table T = new Table(1);
        T.set("g", new double[]{100}); T.set("x_net", new double[]{123.4}); T.setFlag("ok", new boolean[]{true});
        T.setFlag("usable", new boolean[]{true}); T.setFlag("fa_set", new boolean[]{true}); T.set("bin", new double[]{4});
        T.set("day", new double[]{7}); T.set("seq", new double[]{3}); T.set("level_pct", new double[]{60}); T.set("step_start", new double[]{990});
        T.set("load_pct", new double[]{60}); T.setFlag("transient", new boolean[]{false}); T.setFlag("in_repair", new boolean[]{false}); T.setFlag("hot_any", new boolean[]{false});
        Table lf = Links.linkFrame(rows, Map.of("d02", T));
        assertEquals(123.4, lf.col("x_target")[0], 0.0);
        assertEquals(1.0, lf.col("ok_target")[0], 0.0);
        assertEquals(4, lf.col("bin")[0], 0.0);
        assertEquals(7, lf.col("day")[0], 0.0);
        Table lf2 = Links.linkFrame(rows, Map.of());
        assertEquals(0.0, lf2.col("ok_target")[0], 0.0, "no target row: ok_target false");
        assertEquals(-1, lf2.col("bin")[0], 0.0);
        assertTrue(Double.isNaN(lf2.col("day")[0]));
    }
}
