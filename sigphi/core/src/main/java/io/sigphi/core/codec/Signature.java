package io.sigphi.core.codec;

import java.util.Arrays;
import java.util.Base64;

/**
 * The L34 signature of SPEC.md section 3.2: 34 bytes raw, base64 with padding (48 characters), gossip key X1,
 * version nibble 2. Big-endian, bit 0 = most significant bit of byte 0.
 *
 * <pre>
 *   b0 = version &lt;&lt; 4 | stamp &gt;&gt; 8      b1 = stamp &amp; 0xFF          (stamp = (B / 10) mod 4096, B = end boundary, s)
 *   b2 b3 = dt_ms (0..65534; 65535 = unknown)
 *   b4 = age_cpu &lt;&lt; 4 | age_mem         b5 = age_disk &lt;&lt; 4 | age_net   (seconds 0..14; 15 = resource absent)
 *   b(6+2i) b(7+2i) = u16h code of quantity i+1, i = 0..13
 * </pre>
 *
 * Quantities, in order: req, cpu_cs, rq_wait_us, steal_cs, busy_cs, majflt_swapin, dm_ios, dm_ms, dm_sect,
 * tx_pkts, rx_pkts, net_errs_drops, tcp_retrans, tcp_outsegs. Resource groups for the ages: cpu = 2..5,
 * mem = 6, disk = 7..9, net = 10..14; req (1) carries its own absence.
 */
public final class Signature {
    public static final int VERSION = 2;
    public static final int BYTES = 34;
    public static final int B64_LEN = 48;
    public static final int NFIELDS = 14;
    public static final int STAMP_MOD = 4096;
    public static final int INTERVAL_S = 10;
    public static final int AGE_ABSENT = 15;
    public static final int AGE_MAX = 14;
    public static final int DT_UNKNOWN = 65535;

    public static final String[] FIELDS = {
        "req", "cpu_cs", "rq_wait_us", "steal_cs", "busy_cs", "majflt_swapin", "dm_ios", "dm_ms", "dm_sect",
        "tx_pkts", "rx_pkts", "net_errs_drops", "tcp_retrans", "tcp_outsegs"
    };
    public static final String[] RESOURCES = {"cpu", "mem", "disk", "net"};
    /** Resource index per quantity (-1 for req, which carries its own absence). */
    public static final int[] RESOURCE_OF = {-1, 0, 0, 0, 0, 1, 2, 2, 2, 3, 3, 3, 3, 3};

    public static final int F_REQ = 0, F_CPU_CS = 1, F_RQ_WAIT_US = 2, F_STEAL_CS = 3, F_BUSY_CS = 4,
        F_MAJFLT_SWAPIN = 5, F_DM_IOS = 6, F_DM_MS = 7, F_DM_SECT = 8, F_TX_PKTS = 9, F_RX_PKTS = 10,
        F_NET_ERRS_DROPS = 11, F_TCP_RETRANS = 12, F_TCP_OUTSEGS = 13;

    /** Interval stamp, (B / 10) mod 4096. */
    public final int stamp;
    /** dt in ms, or -1 when unknown. */
    public final int dtMs;
    /** Per-resource ages in seconds (0..14), or 15 = absent. */
    public final int[] ages = new int[4];
    /** Raw 16-bit codes as carried. */
    public final int[] codes = new int[NFIELDS];
    /** Decoded quantities; NaN = absent (own absent code, or the resource's age is 15). */
    public final double[] q = new double[NFIELDS];

    private Signature(int stamp, int dtMs) { this.stamp = stamp; this.dtMs = dtMs; }

    public static int stampOf(long boundaryEpochSeconds) {
        long b = Math.floorDiv(boundaryEpochSeconds, INTERVAL_S);
        return (int) Math.floorMod(b, STAMP_MOD);
    }

    /**
     * The end boundary B (Unix seconds) whose stamp is {@code stamp} and which is nearest to {@code nearEpochSeconds}
     * (SPEC 3.4: unambiguous while clock offset plus delivery delay is below 5.7 h).
     */
    public static long boundaryFromStamp(int stamp, long nearEpochSeconds) {
        long period = (long) STAMP_MOD * INTERVAL_S;                       // 40,960 s
        long base = Math.floorDiv(nearEpochSeconds, period) * period + (long) stamp * INTERVAL_S;
        long best = base;
        for (long cand : new long[]{base - period, base, base + period}) {
            if (Math.abs(cand - nearEpochSeconds) < Math.abs(best - nearEpochSeconds)) best = cand;
        }
        return best;
    }

    /** Encode. {@code values[i]} NaN = absent; ages 0..14 or AGE_ABSENT; dtMs -1 or 0..65534 (larger = unknown). */
    public static byte[] encode(int stamp, int dtMs, int[] ages, double[] values) {
        if (stamp < 0 || stamp >= STAMP_MOD) throw new IllegalArgumentException("stamp out of range: " + stamp);
        if (ages.length != 4 || values.length != NFIELDS) throw new IllegalArgumentException("ages[4], values[14]");
        byte[] b = new byte[BYTES];
        b[0] = (byte) ((VERSION << 4) | (stamp >> 8));
        b[1] = (byte) (stamp & 0xFF);
        int dt = (dtMs < 0 || dtMs > 65534) ? DT_UNKNOWN : dtMs;
        b[2] = (byte) (dt >> 8);
        b[3] = (byte) (dt & 0xFF);
        int[] a = new int[4];
        for (int r = 0; r < 4; r++) {
            int v = ages[r];
            a[r] = (v < 0 || v > AGE_MAX) ? AGE_ABSENT : v;
        }
        b[4] = (byte) ((a[0] << 4) | a[1]);
        b[5] = (byte) ((a[2] << 4) | a[3]);
        for (int i = 0; i < NFIELDS; i++) {
            int res = RESOURCE_OF[i];
            int c = (res >= 0 && a[res] == AGE_ABSENT) ? U16h.ABSENT : U16h.encode(values[i]);
            b[6 + 2 * i] = (byte) (c >> 8);
            b[7 + 2 * i] = (byte) (c & 0xFF);
        }
        return b;
    }

    public static String encodeBase64(int stamp, int dtMs, int[] ages, double[] values) {
        return Base64.getEncoder().encodeToString(encode(stamp, dtMs, ages, values));
    }

    /** Decode 34 bytes; throws IllegalArgumentException on a wrong length or version. */
    public static Signature decode(byte[] b) {
        if (b.length != BYTES) throw new IllegalArgumentException("signature must be " + BYTES + " bytes, got " + b.length);
        int version = (b[0] & 0xFF) >> 4;
        if (version != VERSION) throw new IllegalArgumentException("unsupported signature version " + version);
        int stamp = ((b[0] & 0x0F) << 8) | (b[1] & 0xFF);
        int dt = ((b[2] & 0xFF) << 8) | (b[3] & 0xFF);
        Signature s = new Signature(stamp, dt == DT_UNKNOWN ? -1 : dt);
        s.ages[0] = (b[4] & 0xFF) >> 4;
        s.ages[1] = b[4] & 0x0F;
        s.ages[2] = (b[5] & 0xFF) >> 4;
        s.ages[3] = b[5] & 0x0F;
        for (int i = 0; i < NFIELDS; i++) {
            int c = ((b[6 + 2 * i] & 0xFF) << 8) | (b[7 + 2 * i] & 0xFF);
            s.codes[i] = c;
            int res = RESOURCE_OF[i];
            s.q[i] = (res >= 0 && s.ages[res] == AGE_ABSENT) ? Double.NaN : U16h.decode(c);
        }
        return s;
    }

    /** Decode the gossip value; null when undecodable (length not 48, bad base64, wrong version). */
    public static Signature decodeBase64(String value) {
        if (value == null || value.length() != B64_LEN) return null;
        byte[] b;
        try {
            b = Base64.getDecoder().decode(value);
        } catch (IllegalArgumentException e) {
            return null;
        }
        if (b.length != BYTES) return null;
        try {
            return decode(b);
        } catch (IllegalArgumentException e) {
            return null;
        }
    }

    public boolean present(int field) { return !Double.isNaN(q[field]); }

    /** dt valid for ktlib's ok rule: 5,000 .. 15,000 ms. */
    public boolean dtValid() { return dtMs >= 5000 && dtMs <= 15000; }

    @Override public String toString() {
        return "Signature{stamp=" + stamp + ", dtMs=" + dtMs + ", ages=" + Arrays.toString(ages) + ", q=" + Arrays.toString(q) + "}";
    }
}
