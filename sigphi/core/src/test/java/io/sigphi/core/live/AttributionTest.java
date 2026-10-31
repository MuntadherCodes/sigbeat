package io.sigphi.core.live;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.Test;

/** SPEC.md 7.1 core/attribution: A10 §6 cases — margin met, tie, alarm-at-onset exclusion, memory scoring. */
class AttributionTest {

    @Test
    void marginMetTieAndExclusion() {
        Attribution.Result r = Attribution.name(List.of(
            new Attribution.Candidate("F2", "cpu", 3.0, false), new Attribution.Candidate("F3", "cpu", 1.0, false),
            new Attribution.Candidate("F11", "network", 1.5, false), new Attribution.Candidate("F5", "memory", -2.0, false)), 1.0);
        assertEquals("cpu", r.resource, "largest component exceeds the runner-up by 1.5 >= margin");
        assertEquals(3.0, r.components.get("cpu"), 0.0, "component = max excess among the resource's fields");
        assertEquals(1.5, r.components.get("network"), 0.0);
        assertEquals(-2.0, r.components.get("memory"), 0.0);
        // tie within the margin
        r = Attribution.name(List.of(new Attribution.Candidate("F2", "cpu", 3.0, false), new Attribution.Candidate("F11", "network", 2.5, false)), 1.0);
        assertEquals(Attribution.UNATTRIBUTED, r.resource);
        // exactly the margin: named
        r = Attribution.name(List.of(new Attribution.Candidate("F2", "cpu", 3.0, false), new Attribution.Candidate("F11", "network", 2.0, false)), 1.0);
        assertEquals("cpu", r.resource);
        // alarm-at-onset exclusion: the network field was already alarming at onset, so cpu is named although network's excess is larger
        r = Attribution.name(List.of(new Attribution.Candidate("F2", "cpu", 2.0, false), new Attribution.Candidate("F11", "network", 5.0, true)), 1.0);
        assertEquals("cpu", r.resource);
        assertEquals(List.of("F11"), r.excluded);
        assertFalse(r.components.containsKey("network"));
        // a single component is named; no component at all is unattributed
        assertEquals("disk", Attribution.name(List.of(new Attribution.Candidate("F7", "disk", 0.2, false)), 1.0).resource);
        assertEquals(Attribution.UNATTRIBUTED, Attribution.name(List.of(), 1.0).resource);
        assertEquals(Attribution.UNATTRIBUTED, Attribution.name(List.of(new Attribution.Candidate("F11", "network", 5.0, true)), 1.0).resource);
    }

    @Test
    void memoryScoring() {
        assertTrue(Attribution.correct("memory", "memory"));
        assertFalse(Attribution.correct("cpu", "memory"), "memory episodes are correct only when memory is named");
        assertFalse(Attribution.correct(Attribution.UNATTRIBUTED, "cpu"), "an unattributed detection is wrong");
        assertFalse(Attribution.correct(null, "cpu"));
        assertTrue(Attribution.correct("disk", "contention"), "contention episodes score as disk");
        assertFalse(Attribution.correct("cpu", "contention"));
        assertTrue(Attribution.correct("network", "network"));
    }
}
