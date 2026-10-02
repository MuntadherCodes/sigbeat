package io.sigphi.cassandra;

import java.lang.instrument.Instrumentation;

/**
 * Java agent entry point. Added to the Cassandra JVM with
 * {@code -javaagent:/opt/cassandra/lib/sigphi-cassandra-1.0.0-all.jar}.
 * <p>
 * The agent itself touches no Cassandra class: it starts a daemon thread that waits until gossip is
 * enabled ({@link Runtime} reflection keeps class loading lazy) and then hands over to {@link SigPhiRuntime}.
 * <p>
 * System properties (all optional except {@code sigphi.enabled}):
 * <pre>
 *  sigphi.enabled=true            master switch
 *  sigphi.node=n07                this node's short name (default: hostname)
 *  sigphi.out=/var/log/sigphi     directory for trace/events/oob/echo/overhead JSONL
 *  sigphi.mode=shadow|convict     shadow (default): all detectors observe, Cassandra keeps convicting with its own phi
 *  sigphi.metrics.port=9114       HTTP port for /metrics, /status, /control
 *  sigphi.signature=true          publish the signature in gossip X1 (toggle at runtime via /control/signature/on|off)
 *  sigphi.iface=eth0              internode interface for the net counters (default: auto from listen address)
 *  sigphi.datadev=dm-0            block device under the data directory for diskstats (default: auto from /proc/mounts)
 *  sigphi.detectors=timeout,phi-cassandra,phi-normal,phi-oob,iaso,sigphi
 *  sigphi.sigphi=window=200,fusion=max,tau_s=3.0,gamma=0.5,threshold=8.0
 *  sigphi.phi.threshold=8.0  sigphi.timeout_s=5  sigphi.oob.scale=1.0  sigphi.iaso=ratio=0.5,deadline_ms=100,window_s=10
 *  sigphi.poll_ms=25              gossip state poll period of the shadow monitor
 * </pre>
 */
public final class SigPhiAgent {
    private SigPhiAgent() {}

    public static void premain(String args, Instrumentation inst) { start(); }

    public static void agentmain(String args, Instrumentation inst) { start(); }

    private static void start() {
        if (!Boolean.parseBoolean(System.getProperty("sigphi.enabled", "false"))) {
            System.err.println("[sigphi] agent loaded but sigphi.enabled is not true; idle");
            return;
        }
        Thread t = new Thread(() -> {
            try {
                Class<?> rt = Class.forName("io.sigphi.cassandra.SigPhiRuntime");
                rt.getMethod("startWhenGossipIsUp").invoke(null);
            } catch (Throwable e) {
                System.err.println("[sigphi] failed to start: " + e);
                e.printStackTrace();
            }
        }, "sigphi-bootstrap");
        t.setDaemon(true);
        t.start();
    }
}
