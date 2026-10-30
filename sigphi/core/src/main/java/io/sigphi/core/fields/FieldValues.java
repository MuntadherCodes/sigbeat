package io.sigphi.core.fields;

/**
 * One field's values over the rows of a table: the Java counterpart of the DataFrame fields.py's {@code _cont} and
 * {@code _count} return. Continuous: {@code y = ln P}, {@code lnx}, optional covariate {@code z}; count: {@code n},
 * {@code w}, {@code lnx}. {@code valid} is ktlib's validity; invalid rows hold NaN.
 */
public final class FieldValues {
    public final String kind;      // cont | count
    public final int n;
    public final double[] y;       // cont
    public final double[] z;       // cont (all NaN when the field has no covariate)
    public final double[] count;   // count: n
    public final double[] w;       // count: exposure
    public final double[] lnx;
    public final boolean[] valid;

    FieldValues(String kind, double[] y, double[] z, double[] count, double[] w, double[] lnx, boolean[] valid) {
        this.kind = kind; this.y = y; this.z = z; this.count = count; this.w = w; this.lnx = lnx; this.valid = valid;
        this.n = lnx.length;
    }

    public boolean isCont() { return "cont".equals(kind); }
}
