package io.sigphi.core;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

/** Review finding 8: the configuration defaults the SPEC 1.1 table gives. */
class ConfigTest {
    @Test
    void peerMinDefaultsToThree() {
        assertEquals(3, new Config(Json.parseObject("{}")).peerMin(), "SPEC 1.1: peer_min 3 when the configuration says nothing");
        assertEquals(1, new Config(Json.parseObject("{\"analysis\": {\"peer_min\": 1}}")).peerMin(), "an explicit value is kept");
        assertEquals(1, new Config(Json.parseObject("{\"analysis\": {\"peer_min\": 0}}")).peerMin(), "floored at 1 as ktlib floors it");
    }
}
