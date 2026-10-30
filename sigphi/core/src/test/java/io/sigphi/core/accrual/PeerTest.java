package io.sigphi.core.accrual;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.sigphi.core.Fixtures;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

/** SPEC.md 7.1 core/peer: peer_transform against checks.PartSet on the archive (F2 and F7 peer, six nodes). */
class PeerTest {

    @Test
    void peerTransformMatchesKtlib() throws Exception {
        Map<String, Object> fx = Fixtures.load("peer.json");
        int fields = 0;
        for (Map.Entry<String, Object> fe : fx.entrySet()) {
            Map<String, Object> f = Fixtures.map(fe.getValue());
            int peerMin = ((Number) f.get("peer_min")).intValue();
            Map<String, double[]> e = new LinkedHashMap<>(), g = new LinkedHashMap<>(), want = new LinkedHashMap<>();
            for (Map.Entry<String, Object> ue : Fixtures.map(f.get("units")).entrySet()) {
                Map<String, Object> u = Fixtures.map(ue.getValue());
                e.put(ue.getKey(), Fixtures.doubles(u.get("e")));
                g.put(ue.getKey(), Fixtures.doubles(u.get("g")));
                want.put(ue.getKey(), Fixtures.doubles(u.get("e_rel")));
            }
            Map<String, List<String>> groups = Peer.groups(new ArrayList<>(e.keySet()), "node");
            Map<String, double[]> got = Peer.transform(e, g, groups, peerMin);
            for (String u : want.keySet()) Fixtures.assertClose(want.get(u), got.get(u), 1e-12, 1e-12, fe.getKey() + "/" + u);
            fields++;
        }
        assertTrue(fields >= 2);
    }

    @Test
    void alignmentAndMinimumByHand() {
        double[] gU = {1, 2, 3, 5}, gV = {2, 3, 4, 5};
        assertArrayEquals(new int[]{-1, 0, 1, 3}, Peer.alignIndex(gV, gU));
        assertArrayEquals(new int[]{-1, -1, -1, -1}, Peer.alignIndex(new double[0], gU));
        Map<String, double[]> e = new LinkedHashMap<>(), g = new LinkedHashMap<>();
        e.put("a", new double[]{1.0, 1.0, 1.0}); g.put("a", new double[]{1, 2, 3});
        e.put("b", new double[]{0.0, Double.NaN, 2.0}); g.put("b", new double[]{1, 2, 3});
        e.put("c", new double[]{2.0, 4.0}); g.put("c", new double[]{1, 3});
        e.put("d", new double[]{0.5}); g.put("d", new double[]{2});
        Map<String, List<String>> groups = Peer.groups(List.of("a", "b", "c", "d"), "node");
        Map<String, double[]> r2 = Peer.transform(e, g, groups, 2);
        assertEquals(1.0 - 1.0, r2.get("a")[0], 0.0);                 // g = 1: mean(0, 2) = 1
        assertTrue(Double.isNaN(r2.get("a")[1]), "only one finite peer (d) at g = 2 with peer_min 2");
        assertEquals(1.0 - 3.0, r2.get("a")[2], 0.0);                 // g = 3: mean(2, 4) = 3
        Map<String, double[]> r1 = Peer.transform(e, g, groups, 1);
        assertEquals(1.0 - 0.5, r1.get("a")[1], 0.0, "with peer_min 1 the single peer counts");
        assertTrue(Double.isNaN(Peer.transform(e, g, groups, 3).get("a")[2]), "two peers are not three");
        // link scope: the same monitor's other links only
        Map<String, List<String>> lg = Peer.groups(List.of("m1>t1", "m1>t2", "m2>t1"), "link");
        assertEquals(List.of("m1>t2"), lg.get("m1>t1"));
        assertEquals(List.of(), lg.get("m2>t1"));
        assertArrayEquals(new int[]{2, 1, 2}, Peer.peersUsed("a", e, g, groups));
    }
}
