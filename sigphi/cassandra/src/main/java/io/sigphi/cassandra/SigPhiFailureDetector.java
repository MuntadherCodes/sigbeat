package io.sigphi.cassandra;

import io.sigphi.core.live.ConvictPath;
import io.sigphi.core.live.StopDetector;
import io.sigphi.core.live.StopVerdict;
import java.net.UnknownHostException;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;
import javax.management.openmbean.OpenDataException;
import javax.management.openmbean.TabularData;
import org.apache.cassandra.gms.FailureDetector;
import org.apache.cassandra.gms.FailureDetectorMBean;
import org.apache.cassandra.gms.IFailureDetectionEventListener;
import org.apache.cassandra.gms.IFailureDetector;
import org.apache.cassandra.locator.InetAddressAndPort;

/**
 * The failure_detector wrapper (SPEC.md 1.4, 6.2): {@code cassandra.yaml: failure_detector:
 * io.sigphi.cassandra.SigPhiFailureDetector}. The public no-argument constructor creates the stock
 * {@link FailureDetector} as the inner detector (its constructor registers the FailureDetector MBean; this class
 * registers none and implements {@link FailureDetectorMBean} by delegation), reads the {@code -Dsigphi.*} properties and
 * starts the bootstrap thread ({@link SigPhiRuntime}).
 * <p>
 * <b>Shadow</b> (the campaigns): every IFailureDetector and MBean method is forwarded to the inner stock detector,
 * which keeps its listeners and convicts exactly as an unmodified node. Per {@code report()} and {@code interpret()}
 * the wrapper adds the synchronous call on its own Φ_stop detector (the core library's {@link StopDetector}, Cassandra's
 * constants in milliseconds) and one O(1) enqueue to the core thread, nothing else.
 * <b>Convict</b> (one validation run): the wrapper keeps the listeners; {@code interpret()} applies the local-pause
 * guard, computes φ_time at this instant and convicts through the {@link ConvictPath} when it exceeds the threshold;
 * the inner detector has no listeners and cannot convict. Φ_slow never reaches a listener (ConvictPath accepts a
 * StopVerdict only).
 * <p>
 * <b>Never blocks or throws into Cassandra's threads</b>: the queue is bounded (full → dropped and counted); every
 * wrapper action is inside a catch of Throwable that counts the failure by call ({@code wrapper_errors}) and lets the
 * stock delegation proceed, so the result is what the stock detector gives.
 */
public final class SigPhiFailureDetector implements IFailureDetector, FailureDetectorMBean {
    public enum Mode { SHADOW, CONVICT }

    /** Where the wrapper's inputs go: the core thread's queue in production; a test may substitute one that throws. */
    public interface Inputs {
        void heartbeat(String node, long tMs);
        void interpret(String node, long tMs);
        void remove(String node);
    }

    /** The production Inputs: O(1) offers to the core thread. */
    public static final class QueueInputs implements Inputs {
        private final CoreThread q;
        public QueueInputs(CoreThread q) { this.q = q; }
        @Override public void heartbeat(String node, long tMs) { q.offer("hb", r -> r.onHeartbeat(node, tMs)); }
        @Override public void interpret(String node, long tMs) { q.offer("interp", r -> r.onInterpret(node, tMs)); }
        @Override public void remove(String node) { }
    }

    private final IFailureDetector inner;
    private final FailureDetectorMBean innerMBean;
    private final Mode mode;
    private final NodeNames names;
    private final Map<InetAddressAndPort, String> nameCache = new ConcurrentHashMap<>();
    private final Map<String, InetAddressAndPort> epByName = new ConcurrentHashMap<>();
    private final StopDetector stopSync;
    private final ConvictPath convictPath = new ConvictPath();
    private final Map<IFailureDetectionEventListener, ConvictPath.Listener> adapted = new ConcurrentHashMap<>();
    private final CoreThread coreThread;
    private volatile Inputs inputs;
    private final Map<String, LongAdder> wrapperErrors = new ConcurrentHashMap<>();
    private volatile Throwable lastError;
    final LatencyReservoir reportNs = new LatencyReservoir(), interpretNs = new LatencyReservoir();
    private volatile SigPhiRuntime runtime;
    private volatile java.util.function.LongSupplier clock = System::currentTimeMillis;   // tests script the instants

    /** Cassandra's constructor (FBUtilities.construct on the failure_detector name). */
    public SigPhiFailureDetector() {
        this(new FailureDetector(), modeFromProperties(), new NodeNames(System.getProperty("sigphi.nodemap")), null,
             stopDetectorFromProperties(), Integer.getInteger("sigphi.queue.capacity", 65_536));
        Thread t = new Thread(() -> {
            try {
                SigPhiRuntime.startWhenGossipIsUp(this);
            } catch (Throwable e) {
                System.err.println("[sigphi] failed to start: " + e);
                e.printStackTrace();
            }
        }, "sigphi-bootstrap");
        t.setDaemon(true);
        t.start();
    }

    /** Tests and the runtime: an explicit inner detector, mode, names and inputs (null = the core thread's queue). */
    public SigPhiFailureDetector(IFailureDetector inner, Mode mode, NodeNames names, Inputs inputs, StopDetector stop, int queueCapacity) {
        this.inner = inner;
        this.innerMBean = inner instanceof FailureDetectorMBean ? (FailureDetectorMBean) inner : null;
        this.mode = mode;
        this.names = names;
        this.stopSync = stop;
        this.coreThread = new CoreThread(queueCapacity);
        this.inputs = inputs != null ? inputs : new QueueInputs(coreThread);
    }

    static Mode modeFromProperties() {
        String m = System.getProperty("sigphi.mode", "shadow").trim().toLowerCase();
        return m.equals("convict") ? Mode.CONVICT : Mode.SHADOW;
    }

    /** Cassandra's constants (FailureDetector.java) in milliseconds, and its phi_convict_threshold unless -Dsigphi.phi_threshold overrides. */
    static StopDetector stopDetectorFromProperties() {
        double thr = 8.0;
        String p = System.getProperty("sigphi.phi_threshold");
        if (p != null) thr = Double.parseDouble(p);
        else {
            try { thr = org.apache.cassandra.config.DatabaseDescriptor.getPhiConvictThreshold(); } catch (Throwable ignored) { }
        }
        long initial = Long.getLong("cassandra.fd_initial_value_ms", 2000L);
        long maxInterval = Long.getLong("cassandra.fd_max_interval_ms", 2000L);
        long pause = Long.getLong("cassandra.max_local_pause_in_ms", 5000L);
        return new StopDetector(1000, initial, maxInterval, pause, thr);
    }

    // ------------------------------------------------------------------ names
    String name(InetAddressAndPort ep) {
        String n = nameCache.get(ep);
        if (n == null) {
            n = names.nameFor(ep.getAddress());
            nameCache.put(ep, n);
            epByName.put(n, ep);
        }
        return n;
    }

    private void err(String call, Throwable t) {
        wrapperErrors.computeIfAbsent(call, k -> new LongAdder()).increment();
        lastError = t;
    }

    // ------------------------------------------------------------------ IFailureDetector
    @Override public boolean isAlive(InetAddressAndPort ep) { return inner.isAlive(ep); }

    @Override public void report(InetAddressAndPort ep) {
        long t0 = System.nanoTime();
        long now = clock.getAsLong();
        try {
            String n = name(ep);
            stopSync.report(n, now);
            inputs.heartbeat(n, now);
        } catch (Throwable t) {
            err("report", t);
        } finally {
            reportNs.record(System.nanoTime() - t0);
        }
        inner.report(ep);
    }

    @Override public void interpret(InetAddressAndPort ep) {
        long t0 = System.nanoTime();
        long now = clock.getAsLong();
        try {
            String n = name(ep);
            StopVerdict v = stopSync.interpret(n, now);
            inputs.interpret(n, now);
            if (mode == Mode.CONVICT && v != null) convictPath.consider(v);
        } catch (Throwable t) {
            err("interpret", t);
        } finally {
            interpretNs.record(System.nanoTime() - t0);
        }
        inner.interpret(ep);            // shadow: the stock verdict to the stock listeners; convict: no listeners there, JMX φ kept
    }

    @Override public void remove(InetAddressAndPort ep) {
        try {
            String n = name(ep);
            stopSync.remove(n);
            inputs.remove(n);
        } catch (Throwable t) {
            err("remove", t);
        }
        inner.remove(ep);
    }

    @Override public void forceConviction(InetAddressAndPort ep) {
        if (mode == Mode.CONVICT) {
            try { convictPath.force(name(ep), stopSync.threshold()); } catch (Throwable t) { err("forceConviction", t); }
        }
        inner.forceConviction(ep);
    }

    @Override public void registerFailureDetectionEventListener(IFailureDetectionEventListener l) {
        if (mode == Mode.SHADOW) { inner.registerFailureDetectionEventListener(l); return; }
        ConvictPath.Listener a = (node, phi) -> { InetAddressAndPort e = epByName.get(node); if (e != null) l.convict(e, phi); };
        adapted.put(l, a);
        convictPath.register(a);
    }

    @Override public void unregisterFailureDetectionEventListener(IFailureDetectionEventListener l) {
        if (mode == Mode.SHADOW) { inner.unregisterFailureDetectionEventListener(l); return; }
        ConvictPath.Listener a = adapted.remove(l);
        if (a != null) convictPath.unregister(a);
    }

    // ------------------------------------------------------------------ FailureDetectorMBean, by delegation
    private FailureDetectorMBean mbean() {
        if (innerMBean == null) throw new UnsupportedOperationException("the inner detector is not a FailureDetectorMBean");
        return innerMBean;
    }
    @Override public void dumpInterArrivalTimes() { mbean().dumpInterArrivalTimes(); }
    @Override public void setPhiConvictThreshold(double phi) { stopSync.setThreshold(phi); mbean().setPhiConvictThreshold(phi); }
    @Override public double getPhiConvictThreshold() { return mbean().getPhiConvictThreshold(); }
    @Override public String getAllEndpointStates() { return mbean().getAllEndpointStates(); }
    @Override public String getAllEndpointStatesWithResolveIp() { return mbean().getAllEndpointStatesWithResolveIp(); }
    @Override public String getAllEndpointStatesWithPort() { return mbean().getAllEndpointStatesWithPort(); }
    @Override public String getAllEndpointStatesWithPortAndResolveIp() { return mbean().getAllEndpointStatesWithPortAndResolveIp(); }
    @Override public String getEndpointState(String address) throws UnknownHostException { return mbean().getEndpointState(address); }
    @Override public Map<String, String> getSimpleStates() { return mbean().getSimpleStates(); }
    @Override public Map<String, String> getSimpleStatesWithPort() { return mbean().getSimpleStatesWithPort(); }
    @Override public int getDownEndpointCount() { return mbean().getDownEndpointCount(); }
    @Override public int getUpEndpointCount() { return mbean().getUpEndpointCount(); }
    @Override public TabularData getPhiValues() throws OpenDataException { return mbean().getPhiValues(); }
    @Override public TabularData getPhiValuesWithPort() throws OpenDataException { return mbean().getPhiValuesWithPort(); }

    // ------------------------------------------------------------------ accessors
    public Mode mode() { return mode; }
    public NodeNames names() { return names; }
    public CoreThread coreThread() { return coreThread; }
    public StopDetector stopSync() { return stopSync; }
    public ConvictPath convictPath() { return convictPath; }
    public IFailureDetector inner() { return inner; }
    public Throwable lastError() { return lastError; }
    public void setInputs(Inputs in) { this.inputs = in; }
    void setClock(java.util.function.LongSupplier c) { this.clock = c; }
    public Map<InetAddressAndPort, String> nameCache() { return nameCache; }
    void setRuntime(SigPhiRuntime rt) { this.runtime = rt; }
    public SigPhiRuntime runtime() { return runtime; }

    public long wrapperErrorsTotal() { long n = 0; for (LongAdder a : wrapperErrors.values()) n += a.sum(); return n; }

    public Map<String, Long> wrapperErrorsByCall() {
        Map<String, Long> m = new TreeMap<>();
        for (Map.Entry<String, LongAdder> e : wrapperErrors.entrySet()) m.put(e.getKey(), e.getValue().sum());
        return m;
    }
}
