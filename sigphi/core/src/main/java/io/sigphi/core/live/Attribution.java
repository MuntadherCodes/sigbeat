package io.sigphi.core.live;

import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Attribution, A10 §6 online (SPEC.md 5.3): the candidate fields are those of the Φ_slow set that were below their
 * threshold at the onset of the current suspicion (a field already alarming at onset does not attribute); the
 * component of a resource is the largest excess φ − k among its candidate fields since onset; the named resource is
 * the largest component when it exceeds the runner-up by at least the margin, otherwise {@code unattributed}.
 */
public final class Attribution {
    public static final String UNATTRIBUTED = "unattributed";

    private Attribution() {}

    /** One field of the Φ_slow set: its resource, its peak excess since onset, and the alarm-at-onset flag. */
    public static final class Candidate {
        public final String field, resource;
        public final double peakExcess;
        public final boolean alarmAtOnset;
        public Candidate(String field, String resource, double peakExcess, boolean alarmAtOnset) {
            this.field = field; this.resource = resource; this.peakExcess = peakExcess; this.alarmAtOnset = alarmAtOnset;
        }
    }

    public static final class Result {
        public final Map<String, Double> components = new LinkedHashMap<>();   // resource -> max excess among candidates
        public final List<String> excluded = new ArrayList<>();               // fields excluded as alarm-at-onset
        public String resource = UNATTRIBUTED;
        public String top = null, runnerUp = null;
        public double topValue = Double.NEGATIVE_INFINITY, runnerUpValue = Double.NEGATIVE_INFINITY;
    }

    public static Result name(Collection<Candidate> candidates, double margin) {
        Result r = new Result();
        for (Candidate c : candidates) {
            if (c.resource == null) continue;
            if (c.alarmAtOnset) { r.excluded.add(c.field); continue; }
            if (Double.isNaN(c.peakExcess)) continue;
            r.components.merge(c.resource, c.peakExcess, Math::max);
        }
        for (Map.Entry<String, Double> e : r.components.entrySet()) {
            double v = e.getValue();
            if (v > r.topValue) { r.runnerUpValue = r.topValue; r.runnerUp = r.top; r.topValue = v; r.top = e.getKey(); }
            else if (v > r.runnerUpValue) { r.runnerUpValue = v; r.runnerUp = e.getKey(); }
        }
        r.resource = (r.top != null && r.topValue - r.runnerUpValue >= margin) ? r.top : UNATTRIBUTED;
        return r;
    }

    /**
     * The offline scoring rule (SPEC 5.3): an unattributed detection is wrong; a memory episode is correct only when
     * memory is named; a contention episode scores as disk.
     */
    public static boolean correct(String named, String episodeResource) {
        if (named == null || UNATTRIBUTED.equals(named) || episodeResource == null) return false;
        String want = "contention".equals(episodeResource) ? "disk" : episodeResource;
        return named.equals(want);
    }
}
