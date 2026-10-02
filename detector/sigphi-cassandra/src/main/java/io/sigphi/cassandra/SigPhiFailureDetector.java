package io.sigphi.cassandra;

import io.sigphi.core.Detector;
import io.sigphi.core.SigPhi;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CopyOnWriteArrayList;
import org.apache.cassandra.gms.ApplicationState;
import org.apache.cassandra.gms.EndpointState;
import org.apache.cassandra.gms.Gossiper;
import org.apache.cassandra.gms.IFailureDetectionEventListener;
import org.apache.cassandra.gms.IFailureDetector;
import org.apache.cassandra.gms.VersionedValue;
import org.apache.cassandra.locator.InetAddressAndPort;

/**
 * Drop-in replacement for Cassandra's φ-accrual detector (convict mode, used in the validation run of
 * PROTOCOL.md §9). Same contract as {@code org.apache.cassandra.gms.FailureDetector}: the Gossiper calls
 * {@link #report} when a newer heartbeat is seen and {@link #interpret} once per gossip round; a
 * conviction is delivered to the registered listeners, which mark the endpoint dead.
 * <p>
 * Activation requires the small pluggability patch in {@code cassandra-4.1-pluggable-fd.patch} and
 * {@code -Dcassandra.failuredetector.class=io.sigphi.cassandra.SigPhiFailureDetector}. The SIG-φ parameters
 * come from the same {@code sigphi.sigphi=...} property as shadow mode. The local-pause guard of the
 * original detector is kept so a stop-the-world pause on the monitor does not convict the whole ring.
 */
public final class SigPhiFailureDetector implements IFailureDetector {
    private static final long MAX_LOCAL_PAUSE_NANOS = 5_000_000_000L;
    private final Map<InetAddressAndPort, SigPhi> detectors = new ConcurrentHashMap<>();
    private final CopyOnWriteArrayList<IFailureDetectionEventListener> listeners = new CopyOnWriteArrayList<>();
    private final Map<String, String> params;
    private volatile long lastInterpret = System.nanoTime();
    private volatile long lastPause = 0;

    public SigPhiFailureDetector() {
        this.params = SigPhiRuntime.parseKv(System.getProperty("sigphi.sigphi", ""));
    }

    private SigPhi detector(InetAddressAndPort ep) {
        return detectors.computeIfAbsent(ep, k -> (SigPhi) io.sigphi.core.Detectors.make("sigphi", params));
    }

    @Override
    public boolean isAlive(InetAddressAndPort ep) {
        EndpointState st = Gossiper.instance.getEndpointStateForEndpoint(ep);
        return st != null && st.isAlive();
    }

    @Override
    public void report(InetAddressAndPort ep) {
        String sig = null;
        EndpointState st = Gossiper.instance.getEndpointStateForEndpoint(ep);
        if (st != null) {
            VersionedValue x1 = st.getApplicationState(ApplicationState.X1);
            if (x1 != null) sig = x1.value;
        }
        SigPhi d = detector(ep);
        synchronized (d) { d.onArrival(System.currentTimeMillis(), sig); }
    }

    @Override
    public void interpret(InetAddressAndPort ep) {
        SigPhi d = detectors.get(ep);
        if (d == null) return;
        long now = System.nanoTime();
        long diff = now - lastInterpret;
        lastInterpret = now;
        if (diff > MAX_LOCAL_PAUSE_NANOS) { lastPause = now; return; }
        if (now - lastPause < MAX_LOCAL_PAUSE_NANOS) return;
        boolean suspected;
        double level;
        synchronized (d) {
            d.evaluate(System.currentTimeMillis());
            suspected = d.isSuspected();
            level = d.level();
        }
        if (suspected) for (IFailureDetectionEventListener l : listeners) l.convict(ep, level);
    }

    @Override
    public void remove(InetAddressAndPort ep) { detectors.remove(ep); }

    @Override
    public void forceConviction(InetAddressAndPort ep) {
        for (IFailureDetectionEventListener l : listeners) l.convict(ep, io.sigphi.core.Numerics.PHI_CAP);
    }

    @Override
    public void registerFailureDetectionEventListener(IFailureDetectionEventListener listener) { listeners.add(listener); }

    @Override
    public void unregisterFailureDetectionEventListener(IFailureDetectionEventListener listener) { listeners.remove(listener); }

    /** Current SIG-φ state for an endpoint (diagnostics). */
    public Detector detectorFor(InetAddressAndPort ep) { return detectors.get(ep); }
}
