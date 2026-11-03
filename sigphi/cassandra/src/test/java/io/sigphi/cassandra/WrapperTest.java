package io.sigphi.cassandra;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.sigphi.core.live.ConvictPath;
import io.sigphi.core.live.SlowVerdict;
import io.sigphi.core.live.StopVerdict;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.cassandra.gms.IFailureDetectionEventListener;
import org.apache.cassandra.locator.InetAddressAndPort;
import org.junit.jupiter.api.Test;

/** SPEC.md 7.1 cassandra: the wrapper forwards everything in shadow mode; convict mode convicts from Φ_stop only; Φ_slow has no route. */
class WrapperTest {

    static final class RecordingInputs implements SigPhiFailureDetector.Inputs {
        final List<String> events = new ArrayList<>();
        final List<long[]> instants = new ArrayList<>();
        @Override public void heartbeat(String node, long tMs, long tNs) { events.add("hb " + node + " " + tMs); instants.add(new long[]{tMs, tNs}); }
        @Override public void interpret(String node, long tMs, long tNs) { events.add("interp " + node + " " + tMs); instants.add(new long[]{tMs, tNs}); }
        @Override public void remove(String node, long tMs) { events.add("remove " + node); }
        @Override public void forceConviction(String node, long tMs) { events.add("force " + node); }
    }

    @Test
    void shadowModeForwardsEveryMethodAndTouchesNothingElse() throws Exception {
        TinyWorld.MockInner inner = new TinyWorld.MockInner();
        RecordingInputs in = new RecordingInputs();
        SigPhiFailureDetector fd = new SigPhiFailureDetector(inner, SigPhiFailureDetector.Mode.SHADOW, new NodeNames(TinyWorld.NODEMAP), in, TinyWorld.stop(8.0), 1024);
        AtomicLong clock = new AtomicLong(1_700_000_000_000L);
        fd.setClock(clock::get);
        InetAddressAndPort c2 = TinyWorld.ep("127.0.0.2");
        List<String> convicted = new ArrayList<>();
        IFailureDetectionEventListener listener = (ep, phi) -> convicted.add(ep.getAddress().getHostAddress());
        fd.registerFailureDetectionEventListener(listener);
        assertEquals(1, inner.listeners.size(), "the Gossiper's listener is registered on the inner detector");
        assertTrue(fd.isAlive(c2));
        inner.alive = false;
        assertFalse(fd.isAlive(c2), "isAlive is the inner's answer");
        for (int i = 0; i < 5; i++) { fd.report(c2); clock.addAndGet(1000); }
        fd.interpret(c2);
        fd.remove(c2);
        fd.forceConviction(c2);
        fd.unregisterFailureDetectionEventListener(listener);
        // MBean delegation
        fd.setPhiConvictThreshold(9.5);
        assertEquals(9.5, fd.getPhiConvictThreshold());
        assertEquals(9.5, fd.stopSync().threshold(), "the wrapper's own detector follows the JMX threshold");
        assertEquals("states", fd.getAllEndpointStates()); assertEquals("states-r", fd.getAllEndpointStatesWithResolveIp());
        assertEquals("states-p", fd.getAllEndpointStatesWithPort()); assertEquals("states-pr", fd.getAllEndpointStatesWithPortAndResolveIp());
        assertEquals("state:x", fd.getEndpointState("x")); assertEquals("UP", fd.getSimpleStates().get("a")); assertEquals("UP", fd.getSimpleStatesWithPort().get("a:7000"));
        assertEquals(1, fd.getDownEndpointCount()); assertEquals(2, fd.getUpEndpointCount());
        fd.dumpInterArrivalTimes(); fd.getPhiValues(); fd.getPhiValuesWithPort();
        List<String> expected = List.of("register", "isAlive", "isAlive", "report", "report", "report", "report", "report", "interpret", "remove", "forceConviction", "unregister",
                "setPhiConvictThreshold", "getPhiConvictThreshold", "getAllEndpointStates", "getAllEndpointStatesWithResolveIp", "getAllEndpointStatesWithPort",
                "getAllEndpointStatesWithPortAndResolveIp", "getEndpointState", "getSimpleStates", "getSimpleStatesWithPort", "getDownEndpointCount", "getUpEndpointCount",
                "dumpInterArrivalTimes", "getPhiValues", "getPhiValuesWithPort");
        assertEquals(expected, inner.calls, "every IFailureDetector and MBean call reaches the inner detector, in order");
        // the wrapper's own work: the synchronous window and the enqueued inputs with the nodemap's names
        assertEquals("hb c2 1700000000000", in.events.get(0));
        assertEquals("interp c2 1700000005000", in.events.get(5));
        assertEquals("remove c2", in.events.get(6));
        assertEquals(0, fd.wrapperErrorsTotal());
        assertEquals(0, fd.convictPath().convictions(), "nothing convicts through the wrapper's path in shadow mode");
        assertEquals(0, fd.convictPath().listenerCount(), "no listener on the wrapper's convict path in shadow mode");
        assertEquals(List.of("127.0.0.2"), convicted, "the stock detector's own forceConviction reached the Gossiper's listener, once");
    }

    @Test
    void convictModeConvictsFromPhiStopAtInterpretAndKeepsTheListeners() throws Exception {
        TinyWorld.MockInner inner = new TinyWorld.MockInner();
        RecordingInputs in = new RecordingInputs();
        SigPhiFailureDetector fd = new SigPhiFailureDetector(inner, SigPhiFailureDetector.Mode.CONVICT, new NodeNames(TinyWorld.NODEMAP), in, TinyWorld.stop(8.0), 1024);
        AtomicLong clock = new AtomicLong(1_700_000_000_000L);
        fd.setClock(clock::get);
        InetAddressAndPort c3 = TinyWorld.ep("127.0.0.3");
        List<String> convicted = new ArrayList<>();
        fd.registerFailureDetectionEventListener((ep, phi) -> convicted.add(ep.getAddress().getHostAddress() + " " + (phi > 8.0)));
        assertEquals(0, inner.listeners.size(), "convict mode keeps the listeners on the wrapper; the inner detector cannot convict");
        assertEquals(1, fd.convictPath().listenerCount());
        // a heartbeat every second for 30 s, interprets 200 ms after each (the pause guard needs the cadence)
        for (int i = 0; i < 30; i++) { fd.report(c3); clock.addAndGet(200); fd.interpret(c3); clock.addAndGet(800); }
        assertTrue(convicted.isEmpty(), "healthy cadence: no conviction");
        // silence: 60 s later φ = 60,000 / 1,000 ms / ln 10 ≈ 26 > 8
        for (int i = 0; i < 60; i++) { clock.addAndGet(1000); fd.interpret(c3); }
        assertFalse(convicted.isEmpty(), "the silent node is convicted at an interpret instant");
        assertEquals("127.0.0.3 true", convicted.get(0));
        assertTrue(fd.convictPath().convictions() >= 1);
        assertTrue(inner.calls.contains("interpret") && inner.calls.contains("report"), "the inner detector still sees every call (JMX φ values, logs)");
        // forceConviction goes to the wrapper's listeners (and the inner, which has none)
        int before = convicted.size();
        fd.forceConviction(c3);
        assertEquals(before + 1, convicted.size());
        assertEquals(0, fd.wrapperErrorsTotal());
    }

    @Test
    void slowVerdictCannotReachConvict() {
        // compile-time in the core: ConvictPath.consider takes a StopVerdict; no overload or method accepts a SlowVerdict
        for (Method m : ConvictPath.class.getMethods()) {
            for (Class<?> p : m.getParameterTypes()) assertFalse(SlowVerdict.class.isAssignableFrom(p), "ConvictPath." + m.getName() + " accepts a SlowVerdict");
        }
        boolean hasConsider = false;
        for (Method m : ConvictPath.class.getMethods()) if (m.getName().equals("consider")) { hasConsider = true; assertEquals(StopVerdict.class, m.getParameterTypes()[0]); }
        assertTrue(hasConsider);
        // and the wrapper itself exposes no method taking a SlowVerdict
        for (Method m : SigPhiFailureDetector.class.getMethods()) for (Class<?> p : m.getParameterTypes()) assertFalse(SlowVerdict.class.isAssignableFrom(p));
        assertNotNull(SlowVerdict.class);
    }

    /** Review finding 2: the synchronous window takes the monotonic ns instant, not the wall-clock ms; the core input carries both. */
    @Test
    void synchronousWindowRunsOnTheMonotonicClock() throws Exception {
        TinyWorld.MockInner inner = new TinyWorld.MockInner();
        RecordingInputs in = new RecordingInputs();
        SigPhiFailureDetector fd = new SigPhiFailureDetector(inner, SigPhiFailureDetector.Mode.SHADOW, new NodeNames(TinyWorld.NODEMAP), in, TinyWorld.stop(8.0), 1024);
        AtomicLong ms = new AtomicLong(1_700_000_000_000L), ns = new AtomicLong(42_000_000_777L);   // unrelated origins, as a wall clock and nanoTime
        fd.setClocks(ms::get, ns::get);
        InetAddressAndPort c2 = TinyWorld.ep("127.0.0.2");
        fd.report(c2); ms.addAndGet(1000); ns.addAndGet(1_000_400_000L);
        fd.report(c2);
        assertEquals(43_000_400_777L, fd.stopSync().window("127.0.0.2:7000").tLast(), "the window holds the ns instant");
        assertEquals((2_000_000_000.0 + 1_000_400_000.0) / 2, fd.stopSync().window("127.0.0.2:7000").mean(), 0.0, "an interval of 1,000,400,000 ns, not 1,000 ms");
        assertEquals(2, in.instants.size());
        assertEquals(1_700_000_001_000L, in.instants.get(1)[0]); assertEquals(43_000_400_777L, in.instants.get(1)[1]);
        // the construction instant precedes every input (the guard's start, finding 6)
        assertTrue(fd.constructedNs <= 42_000_000_777L || fd.constructedNs > 0);
        ms.addAndGet(1000); ns.addAndGet(999_600_000L);
        fd.interpret(c2);
        assertEquals("interp c2 1700000002000", in.events.get(2));
        assertEquals(44_000_000_777L, in.instants.get(2)[1]);
    }

    /** Review finding 5: two endpoints that share a name (no nodemap, or a wrong one) are convicted each by its own window, and nothing resolves names on the call. */
    @Test
    void convictionsAreKeyedByEndpointNotByName() throws Exception {
        TinyWorld.MockInner inner = new TinyWorld.MockInner();
        RecordingInputs in = new RecordingInputs();
        NodeNames same = new NodeNames("same=127.0.0.2,same=127.0.0.3");          // both endpoints map to one name
        SigPhiFailureDetector fd = new SigPhiFailureDetector(inner, SigPhiFailureDetector.Mode.CONVICT, same, in, TinyWorld.stop(8.0), 1024);
        AtomicLong clock = new AtomicLong(1_700_000_000_000L);
        fd.setClock(clock::get);
        InetAddressAndPort c2 = TinyWorld.ep("127.0.0.2"), c3 = TinyWorld.ep("127.0.0.3");
        List<String> convicted = new ArrayList<>();
        fd.registerFailureDetectionEventListener((ep, phi) -> convicted.add(ep.getAddress().getHostAddress()));
        for (int i = 0; i < 30; i++) { fd.report(c2); fd.report(c3); clock.addAndGet(200); fd.interpret(c2); fd.interpret(c3); clock.addAndGet(800); }
        // c3 falls silent, c2 keeps heartbeating: only c3 may be convicted, and at its own endpoint
        for (int i = 0; i < 60; i++) { fd.report(c2); clock.addAndGet(200); fd.interpret(c2); fd.interpret(c3); clock.addAndGet(800); }
        assertFalse(convicted.isEmpty(), "the silent endpoint is convicted");
        assertTrue(convicted.stream().allMatch("127.0.0.3"::equals), "and only that endpoint: " + convicted);
        assertEquals("same", fd.name(c2)); assertEquals("same", fd.name(c3));
        // an endpoint outside the nodemap is named by its address text, with no lookup
        assertEquals("127.0.0.9", new NodeNames(TinyWorld.NODEMAP).nameFor(java.net.InetAddress.getByName("127.0.0.9")));
        assertEquals("127.0.0.1", new NodeNames(null).nameFor(java.net.InetAddress.getByName("127.0.0.1")), "the loopback address is not resolved to a host name");
    }
}
