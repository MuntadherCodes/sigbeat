package io.sigphi.core;

/** Numerical primitives of ALGORITHM.md §2. Must stay identical to analysis/detectors.py. */
public final class Numerics {
    public static final double LN10 = Math.log(10.0);
    public static final double SQRT2 = Math.sqrt(2.0);
    public static final double PHI_CAP = 50.0;
    public static final double P_FLOOR = 1e-50;

    private Numerics() {}

    /** Numerical Recipes erfcc (Chebyshev), relative error below 1.2e-7. */
    public static double erfc(double z) {
        double t = 1.0 / (1.0 + 0.5 * Math.abs(z));
        double r = t * Math.exp(-z * z - 1.26551223 + t * (1.00002368 + t * (0.37409196 + t * (0.09678418
                + t * (-0.18628806 + t * (0.27886807 + t * (-1.13520398 + t * (1.48851587
                + t * (-0.82215223 + t * 0.17087277)))))))));
        return z >= 0 ? r : 2.0 - r;
    }

    /** Upper tail of the standard normal distribution. */
    public static double q(double z) {
        return 0.5 * erfc(z / SQRT2);
    }

    /** min(50, -log10(max(p, 1e-50))). */
    public static double phiFromTail(double p) {
        return Math.min(PHI_CAP, -Math.log10(Math.max(p, P_FLOOR)));
    }
}
