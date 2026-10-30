package io.sigphi.core.data;

import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;

/**
 * A column store: the Java counterpart of the pandas interval and link tables of ktlib (ingest.py). Numeric columns
 * are double[] (NaN = missing); flag columns are 0/1 doubles; a few columns are strings (seg, mix, dev).
 */
public final class Table {
    private final int n;
    private final LinkedHashMap<String, double[]> num = new LinkedHashMap<>();
    private final LinkedHashMap<String, String[]> str = new LinkedHashMap<>();

    public Table(int n) { this.n = n; }

    public int n() { return n; }

    public boolean has(String c) { return num.containsKey(c); }

    public boolean hasStr(String c) { return str.containsKey(c); }

    /** The column, or null when absent. */
    public double[] col(String c) { return num.get(c); }

    /** The column, or an all-NaN column when absent (ktlib's {@code _col}). */
    public double[] colOrNaN(String c) {
        double[] v = num.get(c);
        return v != null ? v : nan(n);
    }

    public void set(String c, double[] v) {
        if (v.length != n) throw new IllegalArgumentException(c + ": " + v.length + " rows, table has " + n);
        num.put(c, v);
    }

    public void setFlag(String c, boolean[] v) {
        double[] d = new double[n];
        for (int i = 0; i < n; i++) d[i] = v[i] ? 1.0 : 0.0;
        set(c, d);
    }

    public boolean[] flag(String c) {
        double[] v = num.get(c);
        boolean[] b = new boolean[n];
        if (v == null) return b;
        for (int i = 0; i < n; i++) b[i] = v[i] == 1.0;
        return b;
    }

    public String[] strCol(String c) { return str.get(c); }

    public void setStr(String c, String[] v) {
        if (v.length != n) throw new IllegalArgumentException(c + ": " + v.length + " rows, table has " + n);
        str.put(c, v);
    }

    public Set<String> numColumns() { return num.keySet(); }

    public Set<String> strColumns() { return str.keySet(); }

    /** A new table holding the given rows, in the given order. */
    public Table select(int[] idx) {
        Table t = new Table(idx.length);
        for (Map.Entry<String, double[]> e : num.entrySet()) {
            double[] src = e.getValue(), dst = new double[idx.length];
            for (int i = 0; i < idx.length; i++) dst[i] = src[idx[i]];
            t.num.put(e.getKey(), dst);
        }
        for (Map.Entry<String, String[]> e : str.entrySet()) {
            String[] src = e.getValue(), dst = new String[idx.length];
            for (int i = 0; i < idx.length; i++) dst[i] = src[idx[i]];
            t.str.put(e.getKey(), dst);
        }
        return t;
    }

    public static double[] nan(int n) {
        double[] v = new double[n];
        Arrays.fill(v, Double.NaN);
        return v;
    }

    /** Elementwise sum where every operand is finite, else NaN (pandas semantics of a + b). */
    public static double[] add(double[]... cols) {
        int n = cols[0].length;
        double[] out = new double[n];
        for (int i = 0; i < n; i++) {
            double s = 0;
            for (double[] c : cols) s += c[i];
            out[i] = s;
        }
        return out;
    }
}
