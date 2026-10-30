package io.sigphi.core.fields;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.sigphi.core.Config;
import io.sigphi.core.Fixtures;
import io.sigphi.core.Json;
import io.sigphi.core.data.Table;
import java.util.LinkedHashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;

/** SPEC.md 7.1 core/fields: every field of section 2 against fixtures exported from fields.py on the archive, to 1e-12. */
class FieldsTest {
    private static final double ATOL = 1e-12, RTOL = 1e-12;

    static Config cfg(Map<String, Object> fx) {
        Map<String, Object> c = Fixtures.map(fx.get("cfg"));
        return new Config(Json.parseObject("{\"analysis\": {\"min_req_per_interval\": " + c.get("min_req_per_interval")
            + ", \"min_ios_per_interval\": " + c.get("min_ios_per_interval") + "}}"));
    }

    static Table table(Map<String, Object> inputs, String... flags) {
        int n = -1;
        Table t = null;
        for (Map.Entry<String, Object> e : inputs.entrySet()) {
            double[] v = Fixtures.doubles(e.getValue());
            if (t == null) { n = v.length; t = new Table(n); }
            t.set(e.getKey(), v);
        }
        return t;
    }

    static void check(FieldValues fv, Map<String, Object> ref, String what) {
        Fixtures.assertSame(Fixtures.bools(ref.get("valid")), fv.valid, what + " valid");
        Fixtures.assertClose(Fixtures.doubles(ref.get("lnx")), fv.lnx, ATOL, RTOL, what + " lnx");
        if (fv.isCont()) {
            Fixtures.assertClose(Fixtures.doubles(ref.get("y")), fv.y, ATOL, RTOL, what + " y");
            Fixtures.assertClose(Fixtures.doubles(ref.get("z")), fv.z, ATOL, RTOL, what + " z");
        } else {
            Fixtures.assertClose(Fixtures.doubles(ref.get("n")), fv.count, ATOL, RTOL, what + " n");
            Fixtures.assertClose(Fixtures.doubles(ref.get("w")), fv.w, ATOL, RTOL, what + " w");
        }
    }

    @Test
    void nodeFieldsMatchKtlibOnTheArchive() throws Exception {
        Map<String, Object> fx = Fixtures.load("fields.json");
        Config cfg = cfg(fx);
        Map<String, Object> nodes = Fixtures.map(fx.get("nodes"));
        int checked = 0;
        for (Map.Entry<String, Object> ne : nodes.entrySet()) {
            Map<String, Object> node = Fixtures.map(ne.getValue());
            Table iv = table(Fixtures.map(node.get("inputs")));
            Map<String, Object> fields = Fixtures.map(node.get("fields"));
            check(Fields.f2Primary(iv, cfg), Fixtures.map(fields.get("F2")), ne.getKey() + " F2");
            check(Fields.f3Primary(iv, cfg), Fixtures.map(fields.get("F3")), ne.getKey() + " F3");
            check(Fields.f4Primary(iv, cfg), Fixtures.map(fields.get("F4")), ne.getKey() + " F4");
            check(Fields.f5Primary(iv, cfg), Fixtures.map(fields.get("F5")), ne.getKey() + " F5");
            check(Fields.f7Primary(iv, cfg), Fixtures.map(fields.get("F7")), ne.getKey() + " F7");
            check(Fields.d7Primary(iv, cfg), Fixtures.map(fields.get("D7")), ne.getKey() + " D7");
            check(Fields.f10Primary(iv, cfg), Fixtures.map(fields.get("F10")), ne.getKey() + " F10");
            check(Fields.f11Primary(iv, cfg), Fixtures.map(fields.get("F11")), ne.getKey() + " F11");
            checked += 8;
        }
        assertEquals(48, checked, "six nodes, eight fields");
    }

    @Test
    void linkFieldsMatchKtlib() throws Exception {
        Map<String, Object> fx = Fixtures.load("links.json");
        Config cfg = new Config(new LinkedHashMap<>());
        for (Map.Entry<String, Object> ue : Fixtures.map(fx.get("units")).entrySet()) {
            Map<String, Object> unit = Fixtures.map(ue.getValue());
            Table lk = table(Fixtures.map(unit.get("inputs")));
            check(Fields.linkRtt(lk, cfg), Fixtures.map(unit.get("LINK")), ue.getKey() + " LINK");
            check(Fields.linkRetrans(lk, cfg), Fixtures.map(unit.get("LINKR")), ue.getKey() + " LINKR");
        }
    }

    @Test
    void validityRulesByHand() {
        Config cfg = new Config(Json.parseObject("{\"analysis\": {\"min_req_per_interval\": 50, \"min_ios_per_interval\": 10}}"));
        Table iv = new Table(4);
        iv.setFlag("ok", new boolean[]{true, true, false, true});
        iv.set("req", new double[]{100, 49, 100, Double.NaN});           // below the minimum; not ok; absent req
        iv.set("x_req", new double[]{10, 4.9, 10, Double.NaN});
        iv.set("clk_tck", new double[]{100, 100, 100, 100});
        iv.set("d_proc_ut", new double[]{200, 200, 200, 200});
        iv.set("d_proc_st", new double[]{100, 100, 100, 100});
        FieldValues f2 = Fields.f2Primary(iv, cfg);
        Fixtures.assertSame(new boolean[]{true, false, false, false}, f2.valid, "F2 valid");
        assertEquals(Math.log(3.0 / 100), f2.y[0], 1e-15);
        assertTrue(Double.isNaN(f2.y[3]), "an absent req never becomes a value");
        // F7: fewer than 10 I/Os is not ok; the 0.01 ms floor; the covariate
        iv.set("dt", new double[]{10, 10, 10, 10});
        iv.set("d_dm_reads", new double[]{5, 100, 100, 100});
        iv.set("d_dm_writes", new double[]{4, 100, 100, 100});
        iv.set("d_dm_rms", new double[]{10, 0, 10, 10});
        iv.set("d_dm_wms", new double[]{10, 0, 10, 10});
        iv.set("d_dm_rsect", new double[]{80, 800, 800, 800});
        iv.set("d_dm_wsect", new double[]{80, 800, 800, 800});
        FieldValues f7 = Fields.f7Primary(iv, cfg);
        Fixtures.assertSame(new boolean[]{false, true, false, true}, f7.valid, "F7 valid");
        assertEquals(Math.log(0.01), f7.y[1], 0.0, "zero latency over 200 I/Os floors at 0.01 ms");
        assertEquals(Math.log(1600 * 512.0 / 200), f7.z[1], 0.0);
        assertEquals(Math.log(200 / 10.0), f7.lnx[1], 0.0);
        assertThrows(IllegalArgumentException.class, () -> Fields.variant("F2", "costmodel"));
        assertEquals("cont", Fields.variant("F7", "peer").kind);
        assertTrue(Fields.variant("F7", "peer").peer);
        assertEquals("link", Fields.variant("LINKR", "primary").scope);
    }
}
