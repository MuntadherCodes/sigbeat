package io.sigphi.core.live;

import io.sigphi.core.model.ModelFile;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/**
 * The live state of one CUSUM: a unit (node or m>t link) and a field (SPEC.md 1.1 "State"): the path G, the armed
 * flag (state S iff not armed), the suspicion bookkeeping for attribution, the AR(1) adjacency memory, the live
 * baseline's per-bin offsets (S-A3a) and the shadow baseline (S-A3b), and the last evaluated row (for the
 * re-evaluation at a re-baselining).
 */
public final class FieldState {
    public final String unit, field;
    public final boolean cont, peer;
    public final ModelFile.Unit model;             // frozen curve + CUSUM model of this unit
    public final double h, k;
    public double G = 0.0;
    public boolean armed = true;
    public double phi = 0.0;
    public long suspicionStartMs = Long.MIN_VALUE;
    public double peakExcess = Double.NEGATIVE_INFINITY;   // since the target's suspicion onset (attribution)
    public boolean alarmAtOnset = false;                   // S before the evaluation that opened the suspicion: not a candidate
    public boolean preState = false;                       // the state before the last step, and that step's g
    public long preStateG = Long.MIN_VALUE;
    // AR(1) adjacency (cusum.consecutive): the previous evaluated row of this unit
    public double lastG = Double.NaN, lastE = Double.NaN;
    public boolean lastOk = false;
    public long evaluated = 0, evidence = 0;
    public long lastEvidenceG = Long.MIN_VALUE;
    // live baseline offsets per load bin (log units), S-A3a
    public final double[] offsets;
    public long learnUpdates = 0;
    public double learnMaxStep = 0;
    // shadow per bin (S-A3b): cont -> deployed residuals; count -> sums of n and mu0
    public final List<Double>[] shadowE;
    public final double[] shadowSumN, shadowSumMu;
    public final int[] shadowCount;
    // the last evaluated row, for the re-evaluation after adoption
    public double lastY = Double.NaN, lastLnx = Double.NaN, lastZ = Double.NaN, lastN = Double.NaN, lastW = Double.NaN;
    public boolean lastValid = false;
    public int lastBin = -1;
    public double lastEll = Double.NaN;

    @SuppressWarnings("unchecked")
    public FieldState(String unit, String field, boolean cont, boolean peer, ModelFile.Unit model, int nBins) {
        this.unit = unit; this.field = field; this.cont = cont; this.peer = peer; this.model = model;
        this.h = model.h(); this.k = h / Math.log(10.0);
        this.offsets = new double[nBins];
        this.shadowE = new List[nBins];
        for (int i = 0; i < nBins; i++) shadowE[i] = new ArrayList<>();
        this.shadowSumN = new double[nBins]; this.shadowSumMu = new double[nBins]; this.shadowCount = new int[nBins];
    }

    public boolean suspected() { return !armed; }

    public double offset(int bin) { return bin >= 0 && bin < offsets.length ? offsets[bin] : 0.0; }

    public int shadowTotal() {
        int s = 0;
        for (int c : shadowCount) s += c;
        return s;
    }

    public void clearShadow() {
        for (List<Double> l : shadowE) l.clear();
        Arrays.fill(shadowSumN, 0); Arrays.fill(shadowSumMu, 0); Arrays.fill(shadowCount, 0);
    }

    /** Push an observed interval into the shadow of its bin (S-A3b): the deployed residual, or the (n, mu0) pair. */
    public void shadow(int bin, double e, double n, double mu0) {
        if (bin < 0 || bin >= shadowCount.length) return;
        if (cont) { if (Double.isNaN(e)) return; shadowE[bin].add(e); }
        else { if (Double.isNaN(n) || Double.isNaN(mu0)) return; shadowSumN[bin] += n; shadowSumMu[bin] += mu0; }
        shadowCount[bin]++;
    }

    /** Reset the CUSUM after adoption (S-A3d): G = 0, armed, no adjacency, no suspicion bookkeeping. */
    public void resetAfterAdoption() {
        G = 0.0; phi = 0.0; armed = true; suspicionStartMs = Long.MIN_VALUE; peakExcess = Double.NEGATIVE_INFINITY; alarmAtOnset = false;
        lastOk = false; lastE = Double.NaN; lastEll = Double.NaN;
    }
}
