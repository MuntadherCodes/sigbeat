package io.sigphi.core.codec;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Base64;
import org.junit.jupiter.api.Test;

/** SPEC.md 7.1 core/codec: u16h, the L34 byte layout, worked examples, absent and age-15 rules, version and length. */
class CodecTest {

    @Test
    void u16hRoundTripOnEveryCode() {
        for (int c = 0; c <= U16h.MAX_CODE; c++) {
            double v = U16h.decode(c);
            assertEquals(c, U16h.encode(v), "code " + c);
        }
        assertTrue(Double.isNaN(U16h.decode(U16h.ABSENT)));
        assertEquals(U16h.ABSENT, U16h.encode(Double.NaN));
        assertEquals(U16h.ABSENT, U16h.encode(-1));
        assertEquals(U16h.ABSENT, U16h.encode(Double.POSITIVE_INFINITY));
    }

    @Test
    void u16hExactBelowAndStepAbove() {
        for (int v = 0; v < 32768; v += 7) assertEquals(v, U16h.decode(U16h.encode(v)), 0.0);
        assertEquals(32767, U16h.decode(U16h.encode(32767)), 0.0);
        // worked example of SPEC 3.2: tcp_outsegs = 184,000 -> code 35755 -> 183,977 (-0.013 %)
        assertEquals(35755, U16h.encode(184000));
        assertEquals(183977.0, U16h.decode(35755), 1.0);
        // relative error above E is at most half a step: 2^(1/2400) - 1 = 0.029 %
        double maxRel = 0;
        for (double v = 32768; v < 4e12; v *= 1.0137) {
            double r = Math.abs(U16h.roundTrip(v) / v - 1.0);
            maxRel = Math.max(maxRel, r);
        }
        assertTrue(maxRel <= Math.pow(2, 1.0 / 2400) - 1 + 1e-12, "max rel " + maxRel);
        assertTrue(U16h.MAX_VALUE > 5.0e12 && U16h.MAX_VALUE < 5.5e12);
        assertEquals(U16h.MAX_CODE, U16h.encode(1e15));
    }

    @Test
    void layoutAgainstHandPackedVector() {
        double[] v = new double[Signature.NFIELDS];
        for (int i = 0; i < v.length; i++) v[i] = i * 1000 + 1;      // all below 32768: exact codes
        v[Signature.F_TCP_OUTSEGS] = 184000;                            // code 35755
        int[] ages = {0, 1, 2, 14};
        byte[] b = Signature.encode(1139, 10003, ages, v);
        assertEquals(Signature.BYTES, b.length);
        assertEquals((2 << 4) | (1139 >> 8), b[0] & 0xFF);
        assertEquals(1139 & 0xFF, b[1] & 0xFF);
        assertEquals(0x27, b[2] & 0xFF);                                // 10003 = 0x2713
        assertEquals(0x13, b[3] & 0xFF);
        assertEquals(0x01, b[4] & 0xFF);
        assertEquals(0x2E, b[5] & 0xFF);
        for (int i = 0; i < Signature.NFIELDS; i++) {
            int code = ((b[6 + 2 * i] & 0xFF) << 8) | (b[7 + 2 * i] & 0xFF);
            assertEquals(U16h.encode(v[i]), code, "field " + Signature.FIELDS[i]);
        }
        assertEquals(35755, ((b[32] & 0xFF) << 8) | (b[33] & 0xFF));
        String s = Base64.getEncoder().encodeToString(b);
        assertEquals(Signature.B64_LEN, s.length());
        assertTrue(s.endsWith("=="));
        Signature d = Signature.decodeBase64(s);
        assertNotNull(d);
        assertEquals(1139, d.stamp);
        assertEquals(10003, d.dtMs);
        assertArrayEquals(ages, d.ages);
        for (int i = 0; i < Signature.NFIELDS; i++) assertEquals(U16h.roundTrip(v[i]), d.q[i], 0.0);
    }

    @Test
    void absentNeverZeroAndAgeFifteen() {
        double[] v = new double[Signature.NFIELDS];
        v[Signature.F_REQ] = Double.NaN;                                 // the host did not report: absent, not zero
        v[Signature.F_TCP_RETRANS] = 0;                                  // a genuine zero stays zero
        int[] ages = {0, 15, 0, 0};                                      // mem counters not read
        Signature d = Signature.decode(Signature.encode(7, 10000, ages, v));
        assertTrue(Double.isNaN(d.q[Signature.F_REQ]));
        assertEquals(U16h.ABSENT, d.codes[Signature.F_REQ]);
        assertEquals(0.0, d.q[Signature.F_TCP_RETRANS], 0.0);
        assertTrue(Double.isNaN(d.q[Signature.F_MAJFLT_SWAPIN]), "age 15 blanks the resource's fields");
        assertEquals(U16h.ABSENT, d.codes[Signature.F_MAJFLT_SWAPIN]);
        assertFalse(d.present(Signature.F_REQ));
        assertTrue(d.present(Signature.F_CPU_CS));
    }

    @Test
    void dtCodingAndValidity() {
        double[] v = new double[Signature.NFIELDS];
        int[] ages = {0, 0, 0, 0};
        assertEquals(-1, Signature.decode(Signature.encode(0, -1, ages, v)).dtMs);
        assertEquals(-1, Signature.decode(Signature.encode(0, 70000, ages, v)).dtMs);
        assertEquals(65534, Signature.decode(Signature.encode(0, 65534, ages, v)).dtMs);
        assertTrue(Signature.decode(Signature.encode(0, 5000, ages, v)).dtValid());
        assertTrue(Signature.decode(Signature.encode(0, 15000, ages, v)).dtValid());
        assertFalse(Signature.decode(Signature.encode(0, 4999, ages, v)).dtValid());
        assertFalse(Signature.decode(Signature.encode(0, 15001, ages, v)).dtValid());
        assertFalse(Signature.decode(Signature.encode(0, -1, ages, v)).dtValid());
    }

    @Test
    void versionAndLengthDispatch() {
        double[] v = new double[Signature.NFIELDS];
        byte[] b = Signature.encode(1, 10000, new int[]{0, 0, 0, 0}, v);
        b[0] = (byte) ((1 << 4) | (b[0] & 0x0F));                        // version 1 (the rejected L26): undecodable
        assertThrows(IllegalArgumentException.class, () -> Signature.decode(b));
        assertNull(Signature.decodeBase64(Base64.getEncoder().encodeToString(b)));
        assertNull(Signature.decodeBase64(Base64.getEncoder().encodeToString(new byte[26])));   // 36 characters
        assertNull(Signature.decodeBase64("not base64 at all, forty-eight characters long!!"));
        assertNull(Signature.decodeBase64(null));
        String ok = Signature.encodeBase64(1, 10000, new int[]{0, 0, 0, 0}, v);
        assertEquals(48, ok.length());
        assertNotNull(Signature.decodeBase64(ok));
        assertNull(Signature.decodeBase64(ok.substring(0, 46)), "unpadded 46-character form is rejected");
    }

    @Test
    void stampReconstructionAcrossTheWrap() {
        long period = 40960L;
        for (long b = 1_793_000_000L; b < 1_793_000_000L + 3 * period; b += 10 * 37) {
            int stamp = Signature.stampOf(b);
            assertEquals(b, Signature.boundaryFromStamp(stamp, b + 3));          // arrival 3 s after the boundary
            assertEquals(b, Signature.boundaryFromStamp(stamp, b + 12));         // 12 s after
            assertEquals(b, Signature.boundaryFromStamp(stamp, b - 2));          // a clock 2 s behind
        }
        // exactly at the wrap: stamp 4095 then 0
        long b = 1_793_000_000L;
        long w = Math.floorDiv(b, period) * period + period - 10;                 // last boundary of a period
        assertEquals(4095, Signature.stampOf(w));
        assertEquals(0, Signature.stampOf(w + 10));
        assertEquals(w, Signature.boundaryFromStamp(4095, w + 4));
        assertEquals(w + 10, Signature.boundaryFromStamp(0, w + 14));
    }
}
