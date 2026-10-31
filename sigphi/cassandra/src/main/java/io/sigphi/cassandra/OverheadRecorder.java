package io.sigphi.cassandra;

import io.sigphi.core.io.JsonlWriter;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

/**
 * Every 10 s (overhead.jsonl, September's kinds plus the wrapper's counters of SPEC 1.4): the signature's bytes against
 * the local gossip state, the wrapper's dropped_inputs and wrapper_errors, the core thread's queue and errors, the
 * report()/interpret() latencies, and the agent's hook_late / hook_absent as last reported over the hook.
 */
public final class OverheadRecorder {
    private final String node;
    private final GossipView gossip;
    private final SigPhiRuntime rt;
    private final JsonlWriter out;
    private final ScheduledExecutorService exec = Executors.newSingleThreadScheduledExecutor(r -> {
        Thread t = new Thread(r, "sigphi-overhead"); t.setDaemon(true); return t;
    });

    public OverheadRecorder(String node, GossipView gossip, SigPhiRuntime rt, JsonlWriter out) {
        this.node = node; this.gossip = gossip; this.rt = rt; this.out = out;
    }

    public void start() { exec.scheduleAtFixedRate(this::record, 10, 10, TimeUnit.SECONDS); }

    void record() {
        try {
            long t = System.currentTimeMillis();
            String sig = rt.lastSignature();
            Map<String, Object> a = new LinkedHashMap<>();
            a.put("kind", "sig_bytes"); a.put("t", t); a.put("node", node);
            a.put("bytes", sig == null ? 0 : sig.length());
            a.put("gossip_state_bytes", gossip.localStateSerializedSize());
            a.put("signature_enabled", rt.publishing());
            out.write(t, a);

            SigPhiFailureDetector fd = rt.detector();
            Map<String, Object> w = new LinkedHashMap<>();
            w.put("kind", "wrapper"); w.put("t", t); w.put("node", node); w.put("mode", fd.mode().name().toLowerCase());
            w.put("dropped_inputs", fd.coreThread().droppedByKind()); w.put("dropped_total", fd.coreThread().droppedTotal());
            w.put("wrapper_errors", fd.wrapperErrorsByCall()); w.put("wrapper_errors_total", fd.wrapperErrorsTotal());
            w.put("core_errors", fd.coreThread().coreErrors()); w.put("queue_depth", fd.coreThread().depth()); w.put("queue_capacity", fd.coreThread().capacity());
            w.put("inputs_accepted", fd.coreThread().accepted()); w.put("inputs_applied", fd.coreThread().applied());
            long[] r = fd.reportNs.percentiles(), i = fd.interpretNs.percentiles();
            w.put("report_ns_p50", r[0]); w.put("report_ns_p99", r[1]); w.put("report_ns_max", r[2]); w.put("report_calls", r[3]);
            w.put("interpret_ns_p50", i[0]); w.put("interpret_ns_p99", i[1]); w.put("interpret_ns_max", i[2]); w.put("interpret_calls", i[3]);
            w.put("convictions", fd.convictPath().convictions());
            out.write(t, w);

            Map<String, Object> g = new LinkedHashMap<>();
            g.put("kind", "agent"); g.put("t", t); g.put("node", node);
            g.putAll(rt.agentSummary());
            out.write(t, g);
        } catch (Throwable e) {
            System.err.println("[sigphi] overhead: " + e);
        }
    }

    public void stop() { exec.shutdownNow(); }
}
