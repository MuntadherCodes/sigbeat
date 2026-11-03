package io.sigphi.cassandra;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.LinkedHashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;

/** Confirmation item 1 (REVIEW-sigphi.md): hook_silent counts a boundary only when the host's work message was missing, not when a report arrived without the table's counters. */
class HookSilenceRuleTest {
    static Map<String, Object> sig(boolean reqAbsent, Boolean hookAbsent) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("k", "sig"); m.put("req_absent", reqAbsent);
        if (hookAbsent != null) { Map<String, Object> h = new LinkedHashMap<>(); h.put("absent", hookAbsent); h.put("late_ms", hookAbsent ? null : 12.0); m.put("hook", h); }
        return m;
    }

    @Test
    void onlyAMissingWorkMessageCountsAsHookSilence() {
        assertTrue(SigPhiRuntime.workMissing(sig(true, true)), "no report by the deadline: missed");
        assertFalse(SigPhiRuntime.workMissing(sig(true, false)), "a report without the table's counters: req absent, the hook is not silent");
        assertFalse(SigPhiRuntime.workMissing(sig(false, false)));
        assertFalse(SigPhiRuntime.workMissing(sig(true, null)), "no hook object at all: not a miss");
    }
}
