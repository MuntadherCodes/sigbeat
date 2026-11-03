package io.sigphi.core.live;

import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

/**
 * The only route to a conviction (SPEC.md 5.4): it accepts a {@link StopVerdict} and nothing else. There is no
 * overload for {@link SlowVerdict}, so a capacity verdict cannot reach a listener by construction; the adapter's
 * convict mode registers Cassandra's listeners here.
 */
public final class ConvictPath {
    /** What Cassandra's IFailureDetectionEventListener.convict(ep, phi) does, abstracted from Cassandra's types. */
    public interface Listener { void convict(String target, double phi); }

    private final List<Listener> listeners = new CopyOnWriteArrayList<>();
    private long convictions = 0;

    public void register(Listener l) { listeners.add(l); }

    public void unregister(Listener l) { listeners.remove(l); }

    /**
     * Deliver a conviction when, and only when, the stop verdict is suspected and not under the pause guard. The
     * listeners get the unscaled {@code t / mean}, as {@code FailureDetector.interpret} hands it (review finding 6).
     */
    public boolean consider(StopVerdict v) {
        if (v == null || v.pauseGuard || !v.suspected) return false;
        for (Listener l : listeners) l.convict(v.target, v.phiRaw);
        convictions++;
        return true;
    }

    /** FailureDetector.forceConviction: every listener, at the threshold. */
    public void force(String target, double threshold) {
        for (Listener l : listeners) l.convict(target, threshold);
        convictions++;
    }

    public long convictions() { return convictions; }

    public int listenerCount() { return listeners.size(); }
}
