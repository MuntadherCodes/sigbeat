package io.sigphi.core;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * SIG-φ, peer-relative variant (ALGORITHM.md §4.5): each resource component has the median of the peers'
 * base components (as seen by the same monitor) subtracted, floored at zero, before fusion and attribution.
 * Removes the common mode of a cluster-wide load change; a single degraded node keeps its full deviation.
 */
public final class SigPhiRel extends SigPhi {
    public static final long PEER_MAX_AGE_MS = 5000;

    private final int minPeers;
    private final PeerRegistry registry;
    private final String target;
    private final double[] resBase = new double[4];

    public SigPhiRel(int window, String fusion, double tauS, double gamma, double threshold, int minPeers,
                     PeerRegistry registry, String target) {
        super(window, fusion, tauS, gamma, threshold);
        this.minPeers = minPeers;
        this.registry = registry != null ? registry : new PeerRegistry();
        this.target = target != null ? target : "";
    }

    @Override public String key() { return "sigphi-rel"; }

    @Override
    protected double computeLevel(long t, Map<String, Object> extra) {
        components(t);
        for (int r = 0; r < 4; r++) resBase[r] = comp[1 + r];
        Map<String, Object> peerMedian = new LinkedHashMap<>();
        for (int r = 0; r < 4; r++) {
            if (Double.isNaN(comp[1 + r])) continue;
            List<Double> vals = registry.peers(target, r, t, PEER_MAX_AGE_MS);
            if (vals.size() >= minPeers) {
                double m = PeerRegistry.median(vals);
                peerMedian.put(Signature.RESOURCES[r], Math.round(m * 1000.0) / 1000.0);
                comp[1 + r] = Math.max(0.0, comp[1 + r] - m);
            }
        }
        registry.put(target, t, resBase);
        double phi = finish(t, extra);
        extra.put("peer_median", peerMedian);
        return phi;
    }
}
