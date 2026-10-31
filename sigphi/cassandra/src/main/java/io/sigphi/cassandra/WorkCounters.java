package io.sigphi.cassandra;

import java.lang.management.ManagementFactory;
import java.util.LinkedHashMap;
import java.util.Map;
import javax.management.MBeanServer;
import javax.management.ObjectName;
import javax.management.openmbean.CompositeData;

/**
 * The host's work counters for the agent's {@code work} message (SPEC.md 1.2, 2.1): the same MBeans and attributes
 * kt_collector.py read through Jolokia, under the same keys, so the agent's records and {@code req} are what the kill
 * test's collector produced. Read in-process from the platform MBean server. A bean the server does not have (the
 * table before it exists) yields no key: the agent's derived delta is then absent, never zero.
 * <p>
 * {@code reqFactor} is a test knob (SPEC 7.4 check 4: "req inflated by the stub"): the four request counters are
 * multiplied by it before they are sent; 1.0 in any real deployment.
 */
public final class WorkCounters {
    private static final String M = "org.apache.cassandra.metrics";
    private final Map<String, String[]> items = new LinkedHashMap<>();     // key -> {objectName, attribute}
    private final MBeanServer server;
    private volatile double reqFactor = 1.0;
    private volatile int lastMissing = 0;
    private static final java.util.Set<String> REQ_KEYS = java.util.Set.of("tbl_read_count", "tbl_write_count", "cr_read_count", "cr_write_count");

    public WorkCounters(String keyspace, String table) { this(ManagementFactory.getPlatformMBeanServer(), keyspace, table); }

    public WorkCounters(MBeanServer server, String keyspace, String table) {
        this.server = server;
        String T = M + ":type=Table,keyspace=" + keyspace + ",scope=" + table;
        add("tbl_read_count", T + ",name=ReadLatency", "Count");
        add("tbl_write_count", T + ",name=WriteLatency", "Count");
        add("tbl_read_total_us", T + ",name=ReadTotalLatency", "Count");
        add("tbl_write_total_us", T + ",name=WriteTotalLatency", "Count");
        add("tbl_live_sstables", T + ",name=LiveSSTableCount", "Value");
        add("tbl_pending_compactions", T + ",name=PendingCompactions", "Value");
        add("tbl_memtable_live_bytes", T + ",name=MemtableLiveDataSize", "Value");
        add("tbl_live_disk_bytes", T + ",name=LiveDiskSpaceUsed", "Count");
        add("cr_read_count", M + ":type=ClientRequest,scope=Read,name=Latency", "Count");
        add("cr_write_count", M + ":type=ClientRequest,scope=Write,name=Latency", "Count");
        add("cr_read_total_us", M + ":type=ClientRequest,scope=Read,name=TotalLatency", "Count");
        add("cr_write_total_us", M + ":type=ClientRequest,scope=Write,name=TotalLatency", "Count");
        add("cr_read_timeouts", M + ":type=ClientRequest,scope=Read,name=Timeouts", "Count");
        add("cr_write_timeouts", M + ":type=ClientRequest,scope=Write,name=Timeouts", "Count");
        add("tp_read_completed", M + ":type=ThreadPools,path=request,scope=ReadStage,name=CompletedTasks", "Value");
        add("tp_mutation_completed", M + ":type=ThreadPools,path=request,scope=MutationStage,name=CompletedTasks", "Value");
        add("tp_ntr_completed", M + ":type=ThreadPools,path=transport,scope=Native-Transport-Requests,name=CompletedTasks", "Value");
        add("tp_read_pending", M + ":type=ThreadPools,path=request,scope=ReadStage,name=PendingTasks", "Value");
        add("tp_mutation_pending", M + ":type=ThreadPools,path=request,scope=MutationStage,name=PendingTasks", "Value");
        add("cp_bytes", M + ":type=Compaction,name=BytesCompacted", "Count");
        add("cp_pending", M + ":type=Compaction,name=PendingTasks", "Value");
        add("cp_completed", M + ":type=Compaction,name=CompletedTasks", "Value");
        add("drop_mutation", M + ":type=DroppedMessage,scope=MUTATION,name=Dropped", "Count");
        add("drop_read", M + ":type=DroppedMessage,scope=READ,name=Dropped", "Count");
        add("hints_ok", M + ":type=HintsService,name=HintsSucceeded", "Count");
        add("kc_hits", M + ":type=Cache,scope=KeyCache,name=Hits", "Count");
        add("kc_requests", M + ":type=Cache,scope=KeyCache,name=Requests", "Count");
        add("storage_load", M + ":type=Storage,name=Load", "Count");
        add("heap_used", "java.lang:type=Memory", "HeapMemoryUsage.used");
    }

    private void add(String key, String name, String attr) { items.put(key, new String[]{name, attr}); }

    public void setReqFactor(double f) { this.reqFactor = f; }
    public double reqFactor() { return reqFactor; }
    public int lastMissing() { return lastMissing; }
    public int size() { return items.size(); }

    /** Read every counter the server has; keys of missing beans are left out. Numbers only. */
    public Map<String, Object> read() {
        Map<String, Object> out = new LinkedHashMap<>();
        int missing = 0;
        double f = reqFactor;
        for (Map.Entry<String, String[]> e : items.entrySet()) {
            try {
                ObjectName on = new ObjectName(e.getValue()[0]);
                String attr = e.getValue()[1];
                Object v;
                int dot = attr.indexOf('.');
                if (dot > 0) {
                    Object c = server.getAttribute(on, attr.substring(0, dot));
                    v = c instanceof CompositeData ? ((CompositeData) c).get(attr.substring(dot + 1)) : null;
                } else {
                    v = server.getAttribute(on, attr);
                }
                if (v instanceof Number) {
                    Number n = (Number) v;
                    if (f != 1.0 && REQ_KEYS.contains(e.getKey())) out.put(e.getKey(), Math.round(n.doubleValue() * f));
                    else out.put(e.getKey(), n);
                } else missing++;
            } catch (Exception ex) {
                missing++;
            }
        }
        lastMissing = missing;
        return out;
    }
}
