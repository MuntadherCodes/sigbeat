package io.sigphi.core;

import java.util.LinkedHashMap;
import java.util.Map;

/** Builders for events.jsonl lines (DATA_FORMATS.md), shared by the replayer and the online module. */
public final class Events {
    private Events() {}

    public static Map<String, Object> transition(long t, String monitor, String target, Detector d, Detector.Transition tr) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("kind", "transition");
        m.put("t", t);
        m.put("monitor", monitor);
        m.put("target", target);
        m.put("detector", d.key());
        m.put("from", tr.from);
        m.put("to", tr.to);
        m.put("level", tr.level);
        m.put("threshold", tr.threshold);
        m.putAll(tr.extra);
        return m;
    }

    public static Map<String, Object> sample(long t, String monitor, String target, Detector d) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("kind", "sample");
        m.put("t", t);
        m.put("monitor", monitor);
        m.put("target", target);
        m.put("detector", d.key());
        m.put("level", d.level());
        m.put("suspect", d.isSuspected());
        m.putAll(d.extra());
        return m;
    }
}
