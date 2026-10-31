package io.sigphi.core.live;

import io.sigphi.core.Config;
import io.sigphi.core.model.ModelFile;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** The core's parameters (SPEC.md 1.1 configuration table); defaults are the spec's. */
public final class CoreConfig {
    public int intervalS = 10;
    public int tickMs = 1000;
    public int peerMin = 3;
    public int peerWaitIntervals = 1;
    public int peerExpectIntervals = 3;
    public double attrMargin = 1.0;
    public double hysteresis = 1.0;
    public double[] loadBinsPct = {5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 95};
    // Φ_stop (Cassandra's constants, ms)
    public double stopThreshold = 8.0;
    public int stopSampleSize = 1000;
    public long stopInitialMs = 2000, stopMaxIntervalMs = 2000, stopMaxLocalPauseMs = 5000;
    // φ_stale (SPEC 3.4: frozen baseline from the model's meta.stale; learning only in the learning setting), φ_proc
    public double staleK = 8.0;                      // replaced by meta.stale.k when the model carries it
    public int staleWindow = 200, staleNMin = 20;
    public double staleSigmaMin = 0.1;
    public double staleMu = Double.NaN, staleSd = Double.NaN;   // an explicit frozen baseline when the model carries none (tests, local runs)
    public double staleAgeMaxMs = 20_000;            // the learning setting's cap when the model carries no p999 age
    public boolean staleInPhiSlow = false;
    public StaleBaseline.Model staleModel = null;    // meta.stale
    public double procK = 3.0;
    // learning and re-baselining (off by default: the frozen setting)
    public boolean learnEnabled = false;
    public double learnDriftRate = Double.NaN;      // log units per hour
    public double learnTauS = Double.NaN;
    public boolean rebaseEnabled = false;
    public double tRebaseS = 600;
    public int rebaseNMin = 30, rebaseNBin = 6;
    // fields
    public List<String> slowFields = new ArrayList<>();      // the Φ_slow set (cusum_fields)
    public List<String> reportOnlyFields = new ArrayList<>();
    public Map<String, String> variantOf = new LinkedHashMap<>();
    public Map<String, List<String>> attributionResources = new LinkedHashMap<>();
    public double clkTck = 100;
    public Map<String, Double> x100 = new LinkedHashMap<>();
    public boolean recordIntervals = false;
    public List<String> baselines = new ArrayList<>();       // e.g. timeout, phi-cassandra, phi-normal, phi-oob, iaso
    public double timeoutS = 5.0, oobScale = 1.0, iasoRatio = 0.5, iasoWindowS = 10;

    /** From the kill-test configuration and the frozen model: the fields, variants, bins, x100, clk_tck. */
    public static CoreConfig fromKillTest(Config cfg, ModelFile model) {
        CoreConfig c = new CoreConfig();
        c.intervalS = cfg.intervalS();
        c.peerMin = cfg.peerMin();
        c.loadBinsPct = cfg.loadBinsPct();
        c.attrMargin = cfg.attributionMargin();
        c.slowFields = new ArrayList<>(cfg.cusumFields());
        c.reportOnlyFields = new ArrayList<>(cfg.reportOnlyFields());
        for (String f : cfg.judgedFields()) c.variantOf.put(f, cfg.variantOf(f));
        c.attributionResources = cfg.attributionResources();
        c.clkTck = model.clkTck();
        c.x100 = model.x100();
        c.staleModel = model.stale();
        if (c.staleModel != null && !Double.isNaN(c.staleModel.k)) c.staleK = c.staleModel.k;
        return c;
    }

    public List<String> judgedFields() {
        List<String> out = new ArrayList<>(slowFields);
        for (String f : reportOnlyFields) if (!out.contains(f)) out.add(f);
        return out;
    }

    /** The resource a field attributes to, or null (LINK: report-only; unknown fields). */
    public String resourceOf(String field) {
        for (Map.Entry<String, List<String>> e : attributionResources.entrySet()) if (e.getValue().contains(field)) return e.getKey();
        return null;
    }
}
