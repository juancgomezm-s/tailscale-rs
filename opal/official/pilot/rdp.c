// One TCP connection to the selected RDP service. No login or application data.
#include <arpa/inet.h>
#include <sys/socket.h>
#include <unistd.h>
#include <errno.h>
#include <stdio.h>

int main(int argc, char **argv) {
    struct sockaddr_in to = {.sin_family = AF_INET, .sin_port = htons(3389)};
    if (argc != 2 || inet_pton(AF_INET, argv[1], &to.sin_addr) != 1 ||
        (ntohl(to.sin_addr.s_addr) & 0xffc00000u) != 0x64400000u) return 2;
    int fd = socket(AF_INET, SOCK_STREAM, 0);
    if (fd < 0 || setsockopt(fd, SOL_SOCKET, SO_BINDTODEVICE, "opal0", sizeof "opal0")) return 3;
    alarm(16);
    int rc = connect(fd, (struct sockaddr *)&to, sizeof to);
    int saved = errno;
    close(fd);
    if (!rc) puts("open");
    else if (saved == ECONNREFUSED) puts("refused");
    else puts("unreachable");
    return 0;
}
