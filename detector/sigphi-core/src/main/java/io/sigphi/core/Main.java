package io.sigphi.core;

import java.util.Arrays;

/** Command-line entry point of sigphi-core.jar. */
public final class Main {
    public static final String VERSION = "1.0.0";

    private Main() {}

    public static void main(String[] args) throws Exception {
        if (args.length == 0) { usage(); System.exit(2); }
        String cmd = args[0];
        String[] rest = Arrays.copyOfRange(args, 1, args.length);
        switch (cmd) {
            case "replay": System.exit(Replay.main(rest)); break;
            case "selftest": System.exit(SelfTest.run() ? 0 : 1); break;
            case "decode": {
                Signature s = Signature.decode(rest[0]);
                if (s == null) { System.out.println("undecodable"); System.exit(1); }
                System.out.println("ts_ms=" + s.tsMs);
                for (int i = 0; i < Signature.NFIELDS; i++)
                    System.out.printf("%-10s raw=%-6d age=%-4d x=%s y=%s%n", Signature.FIELDS[i], s.raw[i], s.ages[i], s.x[i], s.y[i]);
                break;
            }
            case "version": System.out.println("sigphi-core " + VERSION); break;
            default: usage(); System.exit(2);
        }
    }

    private static void usage() {
        System.err.println("usage: java -jar sigphi-core.jar <replay|selftest|decode|version> [args]\n"
                + "  replay --campaign DIR [--out DIR] [--detectors k1,k2] [--sigphi window=200,fusion=max,tau_s=3,gamma=0.5,threshold=8] [--sigphi-rel ...,min_peers=3]\n"
                + "         [--phi-threshold 8] [--timeout-s 5] [--oob-scale 1] [--iaso ratio=0.5,deadline_ms=100,window_s=10] [--no-samples]\n"
                + "  selftest            run the dependency-free hand-value checks (same values as analysis/tests)\n"
                + "  decode <base64>     print a decoded signature");
    }
}
