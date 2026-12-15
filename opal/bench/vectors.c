#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <time.h>
extern bool accept_peer(uint32_t, uint16_t);

extern uint32_t read_mtu(const uint8_t *, unsigned);
int main(void) {
    uint32_t hits = 0;
    for (uint32_t i = 0; i < 65536; ++i) {
        for (unsigned j = 0; j < 2; ++j) {
            uint32_t ip = (i << 16) | (j ? 65535 : 0);
            bool expected = i >= 25664 && i < 25728;
            if (accept_peer(ip, 0) || accept_peer(ip, 443) != expected)
                return 1;
            hits += expected;
        }
    }
    printf("262144 checks, %u valid endpoints\n", hits);
    uint8_t data[16] = {5,0,3,0,1,0,0,0,8,0,4,0,220,5,0,0};
    if (read_mtu(data, 16) != 1500) return 2;
    for (unsigned n=0; n<16; ++n) if (read_mtu(data,n)) return 3;
    for (unsigned n=0; n<65536; ++n) {
        data[0]=n; data[1]=n>>8;
        if (read_mtu(data,16) != ((n>=5 && n<=8) ? 1500u : 0u)) return 4;
    }
    puts("65553 MTU checks passed");
    data[0] = 5; data[1] = 0;
    for (int trial = 0; trial < 5; ++trial) {
        uint32_t sum = 0;
        clock_t start = clock();
        for (uint32_t n = 0; n < 2000000; ++n) {
            data[4] = (uint8_t)n;
            sum += read_mtu(data, 16);
        }
        double elapsed = 1000.0 * (clock() - start) / CLOCKS_PER_SEC;
        if (sum != 3000000000u) return 5;
        printf("MTU CPU %.3f ms\n", elapsed);
    }
    return hits != 128;
}
