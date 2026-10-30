package io.sigphi.core.replay;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.sigphi.core.codec.Signature;
import io.sigphi.core.data.Table;
import org.junit.jupiter.api.Test;

/** The agent-side quantities and the monitor-side reconstruction through the codec (SPEC.md 3, 7.2). */
class QuantitiesTest {

    static Table one(boolean ok) {
        Table iv = new Table(1);
        iv.set("clk_tck", new double[]{100});
        iv.set("dt", new double[]{10.003});
        iv.setFlag("ok", new boolean[]{ok});
        iv.set("req", new double[]{2345});
        iv.set("d_proc_ut", new double[]{1200}); iv.set("d_proc_st", new double[]{300});
        iv.set("d_thr_all_wait", new double[]{4_567_890_123.0});
        iv.set("d_cpu_user", new double[]{900}); iv.set("d_cpu_nice", new double[]{10}); iv.set("d_cpu_sys", new double[]{200}); iv.set("d_cpu_steal", new double[]{7});
        iv.set("d_vm_pgmajfault", new double[]{8600}); iv.set("d_vm_pswpin", new double[]{3});
        iv.set("d_dm_reads", new double[]{3000}); iv.set("d_dm_writes", new double[]{500}); iv.set("d_dm_rms", new double[]{4100}); iv.set("d_dm_wms", new double[]{900});
        iv.set("d_dm_rsect", new double[]{400000}); iv.set("d_dm_wsect", new double[]{100000});
        iv.set("d_net_tx_pkts", new double[]{184000}); iv.set("d_net_rx_pkts", new double[]{150000});
        iv.set("d_net_rx_errs", new double[]{1}); iv.set("d_net_tx_errs", new double[]{0}); iv.set("d_net_rx_drop", new double[]{2}); iv.set("d_net_tx_drop", new double[]{0});
        iv.set("d_tcp_retrans", new double[]{3}); iv.set("d_tcp_outsegs", new double[]{184000});
        iv.set("x_req", new double[]{2345 / 10.003}); iv.set("x_net", new double[]{184000 / 10.003});
        iv.set("d_sl_reads", new double[]{1});
        return iv;
    }

    @Test
    void quantitiesFromRawRound() {
        double[] q = Quantities.fromRaw(one(true), 0);
        assertEquals(2345, q[Signature.F_REQ], 0.0);
        assertEquals(1500, q[Signature.F_CPU_CS], 0.0, "ticks -> centiseconds with CLK_TCK 100");
        assertEquals(4_567_890, q[Signature.F_RQ_WAIT_US], 0.0, "ns -> µs rounded");
        assertEquals(7, q[Signature.F_STEAL_CS], 0.0);
        assertEquals(1117, q[Signature.F_BUSY_CS], 0.0);
        assertEquals(8603, q[Signature.F_MAJFLT_SWAPIN], 0.0);
        assertEquals(3500, q[Signature.F_DM_IOS], 0.0);
        assertEquals(5000, q[Signature.F_DM_MS], 0.0);
        assertEquals(500000, q[Signature.F_DM_SECT], 0.0);
        assertEquals(3, q[Signature.F_NET_ERRS_DROPS], 0.0);
        assertEquals(10003, Quantities.dtMs(10.003));
        assertEquals(-1, Quantities.dtMs(Double.NaN));
    }

    @Test
    void throughCodecRebuildsTheColumnsTheFieldsRead() {
        Table q = Quantities.throughCodec(one(true));
        assertEquals(1500, q.col("d_proc_ut")[0], 0.0);
        assertEquals(0, q.col("d_proc_st")[0], 0.0);
        assertEquals(4_567_890_000.0, q.col("d_thr_all_wait")[0], 3e-4 * 4_567_890_000.0, "within half a u16h step (0.029 %) of the µs value, back in ns");
        assertEquals(7, q.col("d_cpu_steal")[0], 0.0);
        assertEquals(1117 - 7, q.col("d_cpu_user")[0], 0.0);
        assertEquals(8603, q.col("d_vm_pgmajfault")[0], 0.0, "below 32768: exact");
        assertEquals(3500, q.col("d_dm_reads")[0], 0.0);
        assertTrue(Math.abs(q.col("d_dm_rsect")[0] / 500000 - 1) < 3e-4, "rounded above 32768");
        assertTrue(Math.abs(q.col("d_net_tx_pkts")[0] / 184000 - 1) < 3e-4);
        assertEquals(3, q.col("d_tcp_retrans")[0], 0.0);
        assertEquals(10.003, q.col("dt")[0], 0.0, "millisecond dt");
        assertEquals(2345 / 10.003, q.col("x_req")[0], 0.0);
        assertTrue(Double.isNaN(q.col("d_sl_reads")[0]), "the loop device is not carried");
        assertEquals(1.0, q.col("ok")[0], 0.0);
        Table bad = Quantities.throughCodec(one(false));
        assertTrue(Double.isNaN(bad.col("req")[0]), "an invalid interval is sent with every quantity absent");
        assertTrue(Double.isNaN(bad.col("d_proc_ut")[0]));
        assertEquals(10.003, bad.col("dt")[0], 0.0, "dt is still carried");
    }
}
