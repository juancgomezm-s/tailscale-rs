// Fixed DNS fixtures, only for the isolated network namespaces in router-test.
#include <arpa/inet.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/time.h>

static unsigned word(const unsigned char *p) {
    return ((unsigned)p[0] << 8) | p[1];
}

int main(int argc, char **argv) {
    if (argc != 4) return 2;
    int tcp = !strcmp(argv[1], "tcp");
    int nx = !strcmp(argv[3], "nx");
    int blocked = !strcmp(argv[3], "blocked");
    if ((!tcp && strcmp(argv[1], "udp")) || (!nx && !blocked && strcmp(argv[3], "ok"))) return 2;
    unsigned char q[] = {0,32,0x45,0x22,1,0,0,1,0,0,0,0,0,0,
        4,'e','c','h','o',4,'o','p','a','l',4,'t','e','s','t',0,0,1,0,1};
    if (nx) memcpy(q+15,"none",4);
    struct sockaddr_in dst = {.sin_family=AF_INET,.sin_port=htons(53)};
    if (inet_pton(AF_INET,argv[2],&dst.sin_addr)!=1) return 2;
    int fd = socket(AF_INET,tcp?SOCK_STREAM:SOCK_DGRAM,0);
    struct timeval t = {.tv_sec=3};
    if (fd<0 || setsockopt(fd,SOL_SOCKET,SO_RCVTIMEO,&t,sizeof t) ||
        setsockopt(fd,SOL_SOCKET,SO_SNDTIMEO,&t,sizeof t)) return 2;
    if (connect(fd,(void *)&dst,sizeof dst))
        return blocked && (errno==ETIMEDOUT || errno==EINPROGRESS || errno==ENETUNREACH ||
                           errno==EHOSTUNREACH || errno==ECONNREFUSED) ? 0:3;
    int offset = tcp ? 0 : 2;
    int len = sizeof q-offset;
    if (send(fd,q+offset,len,0)!=len) return 4;
    unsigned char b[512];
    if (tcp) {
        if (recv(fd,b,2,MSG_WAITALL)!=2) return 5;
        len = word(b);
        if (len > (int)sizeof b || len<32 || recv(fd,b,len,MSG_WAITALL)!=len) return 6;
    } else {
        for (int i=0;;i++) {
            len = recv(fd,b,sizeof b,0);
            if (len>=0 || blocked || errno!=EAGAIN || i==2) break;
            printf("DNS_RETRY dst=%s\n",argv[2]);
            if (send(fd,q+2,sizeof q-2,0)!=sizeof q-2) return 4;
        }
        if (len<0 && blocked && (errno==EAGAIN || errno==EHOSTUNREACH ||
                  errno==ENETUNREACH || errno==ECONNREFUSED)) return 0;
    }
    if (len<0) { perror("DNS recv"); return 9; }
    if (blocked || len<32 || word(b)!=word(q+2) || (b[2]&0xfa)!=0x80 ||
        (b[3]&15)!=(nx?3:0) || word(b+4)!=1 || word(b+6)!=(nx?0:1) ||
        memcmp(b+12,q+14,20)) {
            printf("BAD_DNS len=%d rcode=%d\n",len,len>=4 ? b[3]&15:-1);
            return 7;
        }
    // dnsmasq emits the name as a pointer to the single question.
    if (!nx && (len<48 || word(b+32)!=0xc00c || word(b+34)!=1 ||
        word(b+36)!=1 || word(b+42)!=4 || memcmp(b+44,"\306\022\000\012",4))) return 8;
    printf("DNS %s dst=%s %s\n",argv[1],argv[2],nx?"NXDOMAIN":"198.18.0.10");
    return 0;
}
