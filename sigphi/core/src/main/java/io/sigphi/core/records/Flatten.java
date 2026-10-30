package io.sigphi.core.records;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

/**
 * ingest.flatten: one boundary record -> the flat numeric columns (compact double[] over a shared ColumnIndex) plus
 * the string column dev. Column names and the gauge set are ktlib's, so records_to_intervals can difference exactly
 * the same counters.
 */
public final class Flatten {
    private Flatten() {}

    public static final String[] THREAD_CLASSES = {"request", "netio", "messaging", "compaction", "flush", "repair", "gc", "jit", "jolokia", "other", "all"};
    public static final String[] CPU_NAMES = {"user", "nice", "sys", "idle", "iowait", "irq", "softirq", "steal"};
    public static final String[] VM_KEYS = {"pgfault", "pgmajfault", "pswpin", "pswpout", "workingset_refault_anon", "workingset_refault_file", "pgscan_kswapd", "pgscan_direct"};
    public static final String[] DISK_COLS = {"reads", "rmerged", "rsect", "rms", "writes", "wmerged", "wsect", "wms", "inflight", "ioms", "wtime"};
    public static final Set<String> GAUGES = new TreeSet<>(List.of("s", "t", "pid", "dev", "mem_avail", "mem_cached", "mem_free", "la1",
        "dm_inflight", "sl_inflight", "j_tbl_live_sstables", "j_tbl_pending_compactions", "j_tbl_memtable_live_bytes",
        "j_tbl_live_disk_bytes", "j_cp_pending", "j_tp_read_pending", "j_tp_mutation_pending", "j_heap_used", "j_storage_load",
        "thr_n_request", "thr_n_all"));

    /** A flattened record: the compact numeric row and dev. */
    public static final class Row {
        public final double[] v;
        public final String dev;
        Row(double[] v, String dev) { this.v = v; this.dev = dev; }
    }

    static double num(Object o) { return o instanceof Number ? ((Number) o).doubleValue() : Double.NaN; }

    @SuppressWarnings("unchecked")
    static Object at(Object list, int i) {
        if (!(list instanceof List)) return null;
        List<Object> l = (List<Object>) list;
        return i < l.size() ? l.get(i) : null;
    }

    private static final class Writer {
        final ColumnIndex ci;
        final List<Double> buf = new ArrayList<>(240);
        final List<Integer> idx = new ArrayList<>(240);
        Writer(ColumnIndex ci) { this.ci = ci; }
        void put(String name, double v) { idx.add(ci.indexOf(name)); buf.add(v); }
        double[] row() {
            int n = 0;
            for (int i : idx) n = Math.max(n, i + 1);
            double[] r = new double[n];
            java.util.Arrays.fill(r, Double.NaN);
            for (int k = 0; k < idx.size(); k++) r[idx.get(k)] = buf.get(k);
            return r;
        }
    }

    @SuppressWarnings("unchecked")
    public static Row flatten(Map<String, Object> rec, Map<String, Object> devicesDefault, String iface, ColumnIndex ci) {
        Map<String, Object> devices = rec.get("_devices") instanceof Map ? (Map<String, Object>) rec.get("_devices") : devicesDefault;
        Writer o = new Writer(ci);
        o.put("s", num(rec.get("s")));
        o.put("t", num(rec.get("t")));
        o.put("pid", num(rec.get("pid")));
        Object dev = devices == null ? null : devices.get("data");
        String devName = dev == null ? null : dev.toString();
        Object cpu = rec.get("cpu");
        for (int i = 0; i < CPU_NAMES.length; i++) o.put("cpu_" + CPU_NAMES[i], num(at(cpu, i)));
        Map<String, Object> psi = rec.get("psi") instanceof Map ? (Map<String, Object>) rec.get("psi") : Map.of();
        String[][] psiKeys = {{"cpu", "cpu"}, {"memory", "mem"}, {"io", "io"}};
        for (String[] rk : psiKeys) {
            Object v = psi.get(rk[0]);
            o.put("psi_" + rk[1] + "_some", num(at(v, 0)));
            o.put("psi_" + rk[1] + "_full", num(at(v, 1)));
        }
        Map<String, Object> vm = rec.get("vm") instanceof Map ? (Map<String, Object>) rec.get("vm") : Map.of();
        for (String k : VM_KEYS) o.put("vm_" + k, num(vm.get(k)));
        Map<String, Object> mem = rec.get("mem") instanceof Map ? (Map<String, Object>) rec.get("mem") : Map.of();
        o.put("mem_avail", num(mem.get("MemAvailable")));
        o.put("mem_cached", num(mem.get("Cached")));
        o.put("mem_free", num(mem.get("MemFree")));
        o.put("la1", num(at(rec.get("la"), 0)));
        Map<String, Object> disk = rec.get("disk") instanceof Map ? (Map<String, Object>) rec.get("disk") : Map.of();
        Object slaves = devices == null ? null : devices.get("slaves");
        Object slave0 = at(slaves, 0);
        String[][] devPre = {{"dm", devName}, {"sl", slave0 == null ? null : slave0.toString()}};
        for (String[] pn : devPre) {
            Object v = pn[1] == null ? null : disk.get(pn[1]);
            for (int i = 0; i < DISK_COLS.length; i++) o.put(pn[0] + "_" + DISK_COLS[i], num(at(v, i)));
        }
        Map<String, Object> net = rec.get("net") instanceof Map ? (Map<String, Object>) rec.get("net") : Map.of();
        Object nv = net.get(iface);
        int[] idx = {1, 2, 3, 9, 10, 11, 0, 8};
        String[] names = {"rx_pkts", "rx_errs", "rx_drop", "tx_pkts", "tx_errs", "tx_drop", "rx_bytes", "tx_bytes"};
        for (int i = 0; i < idx.length; i++) o.put("net_" + names[i], num(at(nv, idx[i])));
        Map<String, Object> tcp = rec.get("tcp") instanceof Map ? (Map<String, Object>) rec.get("tcp") : Map.of();
        o.put("tcp_outsegs", num(tcp.get("OutSegs")));
        o.put("tcp_retrans", num(tcp.get("RetransSegs")));
        o.put("tcp_insegs", num(tcp.get("InSegs")));
        Map<String, Object> pr = rec.get("proc") instanceof Map ? (Map<String, Object>) rec.get("proc") : Map.of();
        o.put("proc_ut", num(pr.get("ut")));
        o.put("proc_st", num(pr.get("st")));
        o.put("proc_majflt", num(pr.get("majflt")));
        Map<String, Object> cg = rec.get("cg") instanceof Map ? (Map<String, Object>) rec.get("cg") : Map.of();
        o.put("cg_usage_us", num(cg.get("usage_usec")));
        o.put("cg_throttled_us", num(cg.get("throttled_usec")));
        o.put("cg_cpu_some_us", num(at(cg.get("cpu_psi"), 0)));
        o.put("cg_mem_some_us", num(at(cg.get("memory_psi"), 0)));
        Map<String, Object> ms = cg.get("ms") instanceof Map ? (Map<String, Object>) cg.get("ms") : Map.of();
        o.put("cg_pgmajfault", num(ms.get("pgmajfault")));
        o.put("cg_ws_ref_file", num(ms.get("workingset_refault_file")));
        o.put("cg_ws_ref_anon", num(ms.get("workingset_refault_anon")));
        Map<String, Object> thr = rec.get("thr") instanceof Map ? (Map<String, Object>) rec.get("thr") : null;
        boolean hasThr = thr != null && !thr.isEmpty();
        String[] sub = {"ut", "st", "run", "wait"};
        for (String cls : THREAD_CLASSES) {
            Object v = thr == null ? null : thr.get(cls);
            for (int i = 0; i < sub.length; i++) {
                double x = v != null ? num(at(v, i)) : (hasThr ? 0.0 : Double.NaN);
                o.put("thr_" + cls + "_" + sub[i], x);
            }
        }
        o.put("thr_n_request", hasThr ? (thr.get("request") != null ? num(at(thr.get("request"), 5)) : 0.0) : Double.NaN);
        o.put("thr_n_all", hasThr ? (thr.get("all") != null ? num(at(thr.get("all"), 5)) : 0.0) : Double.NaN);
        Map<String, Object> jmx = rec.get("jmx") instanceof Map ? (Map<String, Object>) rec.get("jmx") : Map.of();
        for (Map.Entry<String, Object> e : jmx.entrySet()) o.put("j_" + e.getKey(), num(e.getValue()));
        Object me = rec.get("self");
        o.put("self_ut", me == null ? Double.NaN : num(at(me, 0)));
        o.put("self_st", me == null ? Double.NaN : num(at(me, 1)));
        return new Row(o.row(), devName);
    }
}
