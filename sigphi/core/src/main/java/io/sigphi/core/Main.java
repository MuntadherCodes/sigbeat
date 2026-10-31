package io.sigphi.core;

import java.util.Arrays;

/** Command-line entry point of sigphi-core.jar (SPEC.md section 1.1). */
public final class Main {
    public static final String VERSION = "0.1.0";

    private Main() {}

    public static void main(String[] args) throws Exception {
        if (args.length == 0) { usage(); System.exit(2); }
        String cmd = args[0];
        String[] rest = Arrays.copyOfRange(args, 1, args.length);
        switch (cmd) {
            case "replay-raw": System.exit(io.sigphi.core.replay.ReplayRaw.main(rest)); break;
            case "replay-trace": System.exit(io.sigphi.core.replay.ReplayTrace.main(rest)); break;
            case "calibrate-stale": System.exit(io.sigphi.core.replay.StaleCalibration.main(rest)); break;
            case "decode": {
                io.sigphi.core.codec.Signature s = io.sigphi.core.codec.Signature.decodeBase64(rest[0]);
                if (s == null) { System.out.println("undecodable"); System.exit(1); }
                System.out.println("stamp=" + s.stamp + " dt_ms=" + s.dtMs + " ages=" + Arrays.toString(s.ages));
                for (int i = 0; i < io.sigphi.core.codec.Signature.NFIELDS; i++)
                    System.out.printf("%-15s code=%-6d value=%s%n", io.sigphi.core.codec.Signature.FIELDS[i], s.codes[i], s.q[i]);
                break;
            }
            case "version": System.out.println("sigphi-core " + VERSION); break;
            default: usage(); System.exit(2);
        }
    }

    private static void usage() {
        System.err.println("usage: java -jar sigphi-core.jar <replay-raw|replay-trace|calibrate-stale|decode|version> [args]\n"
            + "  replay-raw --raw DIR --runner DIR --hosts hosts.json --model model.json --config confirm.yaml\n"
            + "             --days 7,8,9,10 [--fault-day 11 --faults faults.jsonl] --out DIR [--through-codec] [--threads N]\n"
            + "  calibrate-stale --trace MONITOR=DIR[,MONITOR=DIR...] --out stale.json [--budget 0.1111] [--sigma-min 0.1]\n"
            + "             phi_stale's frozen baseline per pair and pooled, and stale.k, from the training days' traces (SPEC 3.4)\n"
            + "  decode <48-character base64>   print a decoded L34 signature");
    }
}
