// Run as a privileged launcher, never setuid. The interface dies with the process.
#include <fcntl.h>
#include <linux/if.h>
#include <linux/if_tun.h>
#include <stdio.h>
#include <sys/ioctl.h>
#include <unistd.h>

int main(int argc, char **argv) {
    if (argc < 2) return 2;
    struct ifreq req = {.ifr_name = "opal0",
                        .ifr_flags = IFF_TUN | IFF_NO_PI | IFF_TUN_EXCL};
    int fd = open("/dev/net/tun", O_RDWR | O_NONBLOCK);
    if (fd < 0 || ioctl(fd, TUNSETIFF, &req) || dup2(fd, 0) < 0) {
        perror("open opal0");
        return 1;
    }
    if (fd != 0) close(fd);
    execv(argv[1], argv + 1);
    perror("exec");
    return 1;
}
