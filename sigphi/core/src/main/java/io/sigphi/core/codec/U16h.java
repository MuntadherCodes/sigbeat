package io.sigphi.core.codec;

/**
 * The u16h code of SPEC.md section 3.1: a 16-bit code for a non-negative integer quantity, exact below
 * {@code E = 32768} and logarithmic above with {@code R = 1200} codes per octave; the all-ones code is "absent".
 *
 * <pre>
 *   c = 65535            -> absent
 *   c &lt; 32768            -> v = c                                   (exact)
 *   32768 &lt;= c &lt;= 65534  -> v = 2^(15 + (c - 32768) / 1200)        (logarithmic)
 *   encode(v): v &lt; 32768 -> c = round(v);  else c = min(65534, 32768 + round(1200 * (log2(v) - 15)))
 * </pre>
 *
 * Largest encodable value: 2^(15 + 32766/1200) ~ 5.4e12. Relative step above E: 2^(1/1200) - 1 = 0.058 %.
 * Rounding is half-to-even in both places (Python's numpy.round, Java's Math.rint), so the agent and the
 * reference agree code for code.
 */
public final class U16h {
    private U16h() {}

    public static final int BITS = 16;
    public static final int EXACT_BELOW = 32768;
    public static final int CODES_PER_OCTAVE = 1200;
    public static final int MAX_CODE = 65534;
    public static final int ABSENT = 65535;
    private static final double LOG2_E = 15.0;            // log2(EXACT_BELOW)
    private static final double LN2 = Math.log(2.0);

    /** Largest value the code can carry (decode(MAX_CODE)). */
    public static final double MAX_VALUE = decode(MAX_CODE);

    /** Encode a non-negative quantity; NaN, infinities and negative values encode as absent. */
    public static int encode(double v) {
        if (Double.isNaN(v) || Double.isInfinite(v) || v < 0) return ABSENT;
        if (v < EXACT_BELOW) {
            long r = Math.round(Math.rint(v));
            return (int) Math.min(r, EXACT_BELOW - 1);
        }
        double log2 = Math.log(v) / LN2;
        long c = EXACT_BELOW + Math.round(Math.rint(CODES_PER_OCTAVE * (log2 - LOG2_E)));
        return (int) Math.min(c, MAX_CODE);
    }

    /** Decode a code; ABSENT decodes to NaN. */
    public static double decode(int c) {
        if (c < 0 || c > ABSENT) throw new IllegalArgumentException("u16h code out of range: " + c);
        if (c == ABSENT) return Double.NaN;
        if (c < EXACT_BELOW) return c;
        return Math.pow(2.0, LOG2_E + (c - EXACT_BELOW) / (double) CODES_PER_OCTAVE);
    }

    /** encode then decode: what the monitor sees for a quantity the agent measured as {@code v}. */
    public static double roundTrip(double v) { return decode(encode(v)); }
}
