package io.sigphi.core.replay;

import io.sigphi.core.Config;
import io.sigphi.core.io.JsonlWriter;
import io.sigphi.core.live.Core;
import io.sigphi.core.live.CoreConfig;
import io.sigphi.core.live.EventsSink;
import io.sigphi.core.live.StateFile;
import io.sigphi.core.live.Trace;
import io.sigphi.core.model.ModelFile;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.List;

/**
 * replay-trace (SPEC.md 1.1, 7.6): feed an adapter's recorded trace to a fresh core in recorded order and write
 * events.jsonl. Options: --trace DIR|FILE --model model.json --config config.json --monitor NAME --out DIR
 * [--arm NAME] [--learn --tau-s S --drift-rate R] [--rebase --t-rebase-s S --n-min N --n-bin N] [--stale-in-slow]
 * [--record-intervals] [--no-samples] [--state-in FILE] [--state-out FILE] [--baselines k1,k2].
 */
public final class ReplayTrace {
    private ReplayTrace() {}

    public static int main(String[] a) throws Exception {
        Path trace = null, model = null, config = null, out = null, stateIn = null, stateOut = null;
        String monitor = null, arm = null;
        CoreConfig tweaks = new CoreConfig();
        boolean samples = true, record = false, learn = false, rebase = false, staleInSlow = false;
        double tau = Double.NaN, drift = Double.NaN, tRebase = 600; int nMin = 30, nBin = 6;
        List<String> baselines = List.of();
        for (int i = 0; i < a.length; i++) {
            String k = a[i], v = i + 1 < a.length ? a[i + 1] : null;
            switch (k) {
                case "--trace": trace = Paths.get(v); i++; break;
                case "--model": model = Paths.get(v); i++; break;
                case "--config": config = Paths.get(v); i++; break;
                case "--monitor": monitor = v; i++; break;
                case "--arm": arm = v; i++; break;
                case "--out": out = Paths.get(v); i++; break;
                case "--state-in": stateIn = Paths.get(v); i++; break;
                case "--state-out": stateOut = Paths.get(v); i++; break;
                case "--learn": learn = true; break;
                case "--tau-s": tau = Double.parseDouble(v); i++; break;
                case "--drift-rate": drift = Double.parseDouble(v); i++; break;
                case "--rebase": rebase = true; break;
                case "--t-rebase-s": tRebase = Double.parseDouble(v); i++; break;
                case "--n-min": nMin = Integer.parseInt(v); i++; break;
                case "--n-bin": nBin = Integer.parseInt(v); i++; break;
                case "--stale-in-slow": staleInSlow = true; break;
                case "--record-intervals": record = true; break;
                case "--no-samples": samples = false; break;
                case "--baselines": baselines = List.of(v.split(",")); i++; break;
                default: System.err.println("unknown argument " + k); return 2;
            }
        }
        if (trace == null || model == null || config == null || monitor == null || out == null) {
            System.err.println("--trace, --model, --config, --monitor and --out are required");
            return 2;
        }
        Config cfg = Config.load(config);
        ModelFile mf = ModelFile.load(model);
        if (arm == null) arm = mf.arms.keySet().iterator().next();
        CoreConfig cc = CoreConfig.fromKillTest(cfg, mf);
        cc.learnEnabled = learn; cc.learnTauS = tau; cc.learnDriftRate = drift;
        cc.rebaseEnabled = rebase; cc.tRebaseS = tRebase; cc.rebaseNMin = nMin; cc.rebaseNBin = nBin;
        cc.staleInPhiSlow = staleInSlow; cc.recordIntervals = record; cc.baselines = baselines;
        Files.createDirectories(out);
        try (JsonlWriter ew = new JsonlWriter(out, "events", 0)) {
            Core core = new Core(cc, cfg, mf, arm, monitor, new EventsSink(ew, monitor, samples));
            if (stateIn != null) StateFile.load(core, stateIn);
            long n = Trace.replay(core, Trace.traceFiles(trace));
            if (stateOut != null) StateFile.save(core, stateOut);
            System.err.println("[replay-trace] applied " + n + " lines; events " + ew.lines() + " -> " + out);
        }
        return 0;
    }
}
