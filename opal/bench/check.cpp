#include <stdint.h>

extern "C" bool accept_peer(uint32_t ip, uint16_t port) noexcept {
    return port != 0 && ip >= 0x64400000u && ip <= 0x647fffffu;
}

extern "C" uint32_t read_mtu(const uint8_t *p, unsigned len) noexcept {
    while (len >= 4) {
        unsigned n = p[0] | (p[1] << 8);
        unsigned step = (n + 3u) & ~3u;
        if (n < 4 || step > len) return 0;
        if (((p[2] | (p[3] << 8)) & 0x3fff) == 4) {
            if (n != 8) return 0;
            return p[4] | (p[5] << 8) | (p[6] << 16) | (uint32_t(p[7]) << 24);
        }
        len -= step;
        p += step;
    }
    return 0;
}
