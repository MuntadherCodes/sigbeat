package io.sigphi.cassandra;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.cassandra.locator.InetAddressAndPort;
import org.junit.jupiter.api.Test;

/** SPEC.md 7.1 cassandra, robustness: a full queue drops and counts; a throwing core never propagates and every method returns the stock result. */
class RobustnessTest {

    @Test
    void fullQueueDropsAndCountsAndNeverBlocks() throws Exception {
        TinyWorld.MockInner inner = new TinyWorld.MockInner();
        int capacity = 1000;
        SigPhiFailureDetector fd = new SigPhiFailureDetector(inner, SigPhiFailureDetector.Mode.SHADOW, new NodeNames(TinyWorld.NODEMAP), null, TinyWorld.stop(8.0), capacity);
        // the core thread is never started: nothing consumes the queue
        InetAddressAndPort c2 = TinyWorld.ep("127.0.0.2");
        int offers = 10 * capacity;
        AtomicLong maxNs = new AtomicLong();
        Thread gossipLike = new Thread(() -> {
            for (int i = 0; i < offers; i++) {
                long t0 = System.nanoTime();
                if (i % 2 == 0) fd.report(c2); else fd.interpret(c2);
                long d = System.nanoTime() - t0;
                maxNs.accumulateAndGet(d, Math::max);
            }
        }, "gossip-like");
        long t0 = System.currentTimeMillis();
        gossipLike.start();
        gossipLike.join(20_000);
        long wall = System.currentTimeMillis() - t0;
        assertTrue(!gossipLike.isAlive(), "every call returned within the test's bound");
        assertTrue(wall < 10_000, "10,000 calls took " + wall + " ms");
        assertTrue(maxNs.get() < 200_000_000L, "the slowest single call took " + maxNs.get() / 1e6 + " ms");
        assertEquals(capacity, fd.coreThread().accepted(), "the queue holds exactly its capacity (the construction's init line took the first slot)");
        assertEquals(offers - (capacity - 1), fd.coreThread().droppedTotal(), "the excess is dropped and counted");
        assertEquals(offers - (capacity - 1), fd.coreThread().droppedByKind().getOrDefault("hb", 0L) + fd.coreThread().droppedByKind().getOrDefault("interp", 0L));
        assertEquals(offers, inner.calls.size(), "the stock detector still saw every call");
        assertEquals(0, fd.wrapperErrorsTotal());
    }

    static final class ThrowingInputs implements SigPhiFailureDetector.Inputs {
        @Override public void heartbeat(String node, long tMs, long tNs) { throw new IllegalStateException("core down"); }
        @Override public void interpret(String node, long tMs, long tNs) { throw new IllegalStateException("core down"); }
        @Override public void remove(String node, long tMs) { throw new IllegalStateException("core down"); }
        @Override public void forceConviction(String node, long tMs) { throw new IllegalStateException("core down"); }
    }

    @Test
    void throwingCoreNeverPropagatesAndEveryMethodReturnsTheStockResult() throws Exception {
        for (SigPhiFailureDetector.Mode mode : SigPhiFailureDetector.Mode.values()) {
            TinyWorld.MockInner inner = new TinyWorld.MockInner();
            SigPhiFailureDetector fd = new SigPhiFailureDetector(inner, mode, new NodeNames(TinyWorld.NODEMAP), new ThrowingInputs(), TinyWorld.stop(8.0), 64);
            InetAddressAndPort c2 = TinyWorld.ep("127.0.0.2");
            List<String> convicted = new java.util.ArrayList<>();
            fd.registerFailureDetectionEventListener((ep, phi) -> convicted.add(ep.toString()));
            inner.alive = true;
            assertTrue(fd.isAlive(c2));
            for (int i = 0; i < 7; i++) fd.report(c2);
            for (int i = 0; i < 5; i++) fd.interpret(c2);
            for (int i = 0; i < 3; i++) fd.remove(c2);
            fd.forceConviction(c2);
            assertEquals(7, fd.wrapperErrorsByCall().get("report"));
            assertEquals(5, fd.wrapperErrorsByCall().get("interpret"));
            assertEquals(3, fd.wrapperErrorsByCall().get("remove"));
            assertEquals(7, inner.calls.stream().filter("report"::equals).count());
            assertEquals(5, inner.calls.stream().filter("interpret"::equals).count());
            assertEquals(3, inner.calls.stream().filter("remove"::equals).count());
            assertEquals(1, inner.calls.stream().filter("forceConviction"::equals).count());
            // the conviction result is the stock one: shadow → the inner's listener convicts on forceConviction; convict → the wrapper's path does
            assertEquals(1, convicted.size(), mode + ": forceConviction reaches the listener exactly once");
            assertTrue(fd.lastError() instanceof IllegalStateException);
        }
    }
}
