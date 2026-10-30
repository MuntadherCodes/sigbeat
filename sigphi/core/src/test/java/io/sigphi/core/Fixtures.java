package io.sigphi.core;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;

/** Loading of the ktlib fixtures under src/test/resources/fixtures (written by sigphi/tests/make_fixtures.py). */
public final class Fixtures {
    private Fixtures() {}

    public static Map<String, Object> load(String name) throws IOException {
        try (InputStream in = Fixtures.class.getResourceAsStream("/fixtures/" + name)) {
            if (in == null) throw new IOException("fixture missing: " + name);
            return Json.parseObject(new String(in.readAllBytes(), StandardCharsets.UTF_8));
        }
    }

    @SuppressWarnings("unchecked")
    public static double[] doubles(Object o) {
        List<Object> l = (List<Object>) o;
        double[] v = new double[l.size()];
        for (int i = 0; i < v.length; i++) {
            Object x = l.get(i);
            v[i] = x == null ? Double.NaN : x instanceof Boolean ? (((Boolean) x) ? 1.0 : 0.0) : ((Number) x).doubleValue();
        }
        return v;
    }

    @SuppressWarnings("unchecked")
    public static boolean[] bools(Object o) {
        List<Object> l = (List<Object>) o;
        boolean[] v = new boolean[l.size()];
        for (int i = 0; i < v.length; i++) {
            Object x = l.get(i);
            v[i] = x instanceof Boolean ? (Boolean) x : x != null && ((Number) x).doubleValue() == 1.0;
        }
        return v;
    }

    @SuppressWarnings("unchecked")
    public static int[] ints(Object o) {
        List<Object> l = (List<Object>) o;
        int[] v = new int[l.size()];
        for (int i = 0; i < v.length; i++) v[i] = l.get(i) == null ? -1 : ((Number) l.get(i)).intValue();
        return v;
    }

    @SuppressWarnings("unchecked")
    public static Map<String, Object> map(Object o) { return (Map<String, Object>) o; }

    /** NaN-aware elementwise comparison with absolute and relative tolerance; reports the first mismatch. */
    public static void assertClose(double[] expected, double[] actual, double atol, double rtol, String what) {
        assertEquals(expected.length, actual.length, what + ": length");
        for (int i = 0; i < expected.length; i++) {
            double e = expected[i], a = actual[i];
            if (Double.isNaN(e) || Double.isNaN(a)) {
                assertTrue(Double.isNaN(e) && Double.isNaN(a), what + "[" + i + "]: expected " + e + " got " + a);
                continue;
            }
            double tol = atol + rtol * Math.abs(e);
            assertTrue(Math.abs(e - a) <= tol, what + "[" + i + "]: expected " + e + " got " + a + " (diff " + (a - e) + ")");
        }
    }

    public static void assertSame(boolean[] expected, boolean[] actual, String what) {
        assertEquals(expected.length, actual.length, what + ": length");
        for (int i = 0; i < expected.length; i++) assertEquals(expected[i], actual[i], what + "[" + i + "]");
    }
}
