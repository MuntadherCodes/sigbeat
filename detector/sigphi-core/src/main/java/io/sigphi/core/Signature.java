package io.sigphi.core;

import java.nio.ByteBuffer;
import java.util.Base64;

/**
 * Signature wire format (ALGORITHM.md §1): 28-byte packed struct, base64 -> 40 chars.
 * Field order: cpu_psi, cpu_rq, cpu_steal, mem_psi, mem_swap, disk_lat, disk_qd, net_drop, net_rtx.
 * Conventions shared with analysis/sigcodec.py: round-half-up quantisation, u8 saturates at 254
 * (255 = absent), u16 at 65534 (65535 = absent), age 255 = unknown, log decode is pow(2, raw/16) - 1
 * followed by log(1 + x).
 */
public final class Signature {
    public static final int VERSION = 1;
    public static final int SIG_BYTES = 28;
    public static final int SIG_B64_LEN = 40;
    public static final int NFIELDS = 9;
    public static final String[] FIELDS = {
        "cpu_psi", "cpu_rq", "cpu_steal", "mem_psi", "mem_swap", "disk_lat", "disk_qd", "net_drop", "net_rtx"
    };
    public static final String[] RESOURCES = {"cpu", "mem", "disk", "net"};
    public static final int[][] GROUPS = {{0, 1, 2}, {3, 4}, {5, 6}, {7, 8}};
    /** sigma_min per field in y units. */
    public static final double[] SIGMA_MIN = {1.0, 0.2, 1.0, 1.0, 0.1, 0.1, 0.1, 0.1, 0.1};
    private static final char[] KIND = {'b', 'b', 'b', 'b', 'l', 's', 'b', 'l', 'l'}; // b=u8, l=log u8, s=u16
    public static final int ABSENT_U8 = 255;
    public static final int ABSENT_U16 = 65535;
    public static final int AGE_UNKNOWN = 255;
    public static final int AGE_UNIT_MS = 100;

    public final long tsMs;
    /** raw ints, -1 where absent. */
    public final int[] raw = new int[NFIELDS];
    /** ages in 100 ms units, -1 where unknown. */
    public final int[] ages = new int[NFIELDS];
    /** decoded physical values, NaN where absent. */
    public final double[] x = new double[NFIELDS];
    /** model transform of x, NaN where absent. */
    public final double[] y = new double[NFIELDS];

    private Signature(long tsMs) { this.tsMs = tsMs; }

    public boolean present(int i) { return raw[i] >= 0 && ages[i] >= 0; }

    /** Collection time of field i, or Long.MIN_VALUE if the field or its age is absent. */
    public long tCollect(int i) {
        if (!present(i)) return Long.MIN_VALUE;
        return tsMs - (long) AGE_UNIT_MS * ages[i];
    }

    // ------------------------------------------------------------------ encoding

    static int roundHalfUp(double v) { return (int) Math.floor(v + 0.5); }

    public static int logEncode(double v) {
        if (Double.isNaN(v) || v < 0) v = 0.0;
        return Math.min(254, roundHalfUp(16.0 * (Math.log(1.0 + v) / Math.log(2.0))));
    }

    public static double logDecode(int enc) { return Math.pow(2.0, enc / 16.0) - 1.0; }

    /**
     * Quantise physical values (NaN = absent) to raw ints. Units: cpu_psi, cpu_steal, mem_psi in %;
     * cpu_rq runnable per core; mem_swap KiB/s; disk_lat ms; disk_qd in flight; net_drop, net_rtx per s.
     */
    public static int[] quantise(double[] values) {
        int[] out = new int[NFIELDS];
        for (int i = 0; i < NFIELDS; i++) {
            double v = values[i];
            if (Double.isNaN(v)) { out[i] = KIND[i] == 's' ? ABSENT_U16 : ABSENT_U8; continue; }
            switch (KIND[i]) {
                case 'l': out[i] = logEncode(v); break;
                case 's': out[i] = Math.max(0, Math.min(65534, roundHalfUp(v * 10.0))); break;
                default:
                    double scale = (i == 1 || i == 6) ? 10.0 : 1.0;
                    out[i] = Math.max(0, Math.min(254, roundHalfUp(v * scale)));
            }
        }
        return out;
    }

    /** Ages in ms (negative = unknown) to 100 ms units with the 255 marker. */
    public static int[] quantiseAges(long[] agesMs) {
        int[] out = new int[NFIELDS];
        for (int i = 0; i < NFIELDS; i++) {
            long a = agesMs[i];
            out[i] = a < 0 ? AGE_UNKNOWN : Math.max(0, Math.min(254, roundHalfUp(a / (double) AGE_UNIT_MS)));
        }
        return out;
    }

    public static String encodeRaw(long tsMs, int[] raw, int[] ages) {
        ByteBuffer bb = ByteBuffer.allocate(SIG_BYTES);
        bb.put((byte) VERSION);
        bb.putLong(tsMs);
        for (int i = 0; i < NFIELDS; i++) {
            if (KIND[i] == 's') bb.putShort((short) (raw[i] & 0xFFFF));
            else bb.put((byte) (raw[i] & 0xFF));
        }
        for (int i = 0; i < NFIELDS; i++) bb.put((byte) (ages[i] & 0xFF));
        return Base64.getEncoder().encodeToString(bb.array());
    }

    public static String encode(long tsMs, double[] values, long[] agesMs) {
        return encodeRaw(tsMs, quantise(values), quantiseAges(agesMs));
    }

    // ------------------------------------------------------------------ decoding

    public static double decodeValue(int i, int raw) {
        if (KIND[i] == 'l') return logDecode(raw);
        if (i == 1 || i == 5 || i == 6) return raw / 10.0;
        return (double) raw;
    }

    public static double transform(int i, double x) {
        if (i == 0 || i == 1 || i == 2 || i == 3) return x;
        return Math.log(1.0 + x);
    }

    /** Decode a base64 signature; null if undecodable. */
    public static Signature decode(String s) {
        if (s == null || s.length() != SIG_B64_LEN) return null;
        byte[] b;
        try {
            b = Base64.getDecoder().decode(s);
        } catch (IllegalArgumentException e) {
            return null;
        }
        if (b.length != SIG_BYTES) return null;
        ByteBuffer bb = ByteBuffer.wrap(b);
        int version = bb.get() & 0xFF;
        if (version != VERSION) return null;
        Signature sig = new Signature(bb.getLong());
        int[] rv = new int[NFIELDS];
        for (int i = 0; i < NFIELDS; i++) {
            rv[i] = KIND[i] == 's' ? (bb.getShort() & 0xFFFF) : (bb.get() & 0xFF);
        }
        for (int i = 0; i < NFIELDS; i++) {
            int a = bb.get() & 0xFF;
            sig.ages[i] = a == AGE_UNKNOWN ? -1 : a;
            boolean absent = KIND[i] == 's' ? rv[i] == ABSENT_U16 : rv[i] == ABSENT_U8;
            if (absent) {
                sig.raw[i] = -1; sig.x[i] = Double.NaN; sig.y[i] = Double.NaN;
            } else {
                sig.raw[i] = rv[i];
                sig.x[i] = decodeValue(i, rv[i]);
                sig.y[i] = transform(i, sig.x[i]);
            }
        }
        return sig;
    }
}
