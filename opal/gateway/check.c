#ifdef NDEBUG
#undef NDEBUG
#endif
// Offline TCP/UDP source and payload check. Each reply starts with observed source IP.
#include <arpa/inet.h>
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <signal.h>
#include <poll.h>
#include <sys/wait.h>

static struct sockaddr_in dst;
static int tcp;
static void serve(int fd) {
    assert(bind(fd,(void*)&dst,sizeof dst)==0);
    if (tcp) assert(listen(fd,32)==0);
    signal(SIGCHLD,SIG_IGN);
    for (;;) {
        struct sockaddr_in from;
        socklen_t len=sizeof from;
        int s=tcp?accept(fd,(void*)&from,&len):fd;
        assert(s>=0);
        if (tcp && fork()!=0) {close(s); continue;}
        char b[1028];
        do {
            ssize_t n=tcp?recv(s,b+4,1024,MSG_WAITALL):recvfrom(s,b+4,1024,0,(void*)&from,&len);
            if(n!=1024) break;
            memcpy(b,&from.sin_addr,4);
            if(tcp) {if(send(s,b,sizeof b,0)!=sizeof b) break;}
            else sendto(s,b,sizeof b,0,(void*)&from,len);
        } while(tcp);
        if(tcp) _exit(0);
    }
}
int main(int argc,char**argv) {
    assert(argc==4 || argc==5);
    tcp=!strcmp(argv[1],"tcp");
    dst.sin_family=AF_INET;
    dst.sin_addr.s_addr=inet_addr(argc==5 ? argv[4] : "198.18.0.10");
    dst.sin_port=htons(9321);
    int s=socket(AF_INET,tcp?SOCK_STREAM:SOCK_DGRAM,0);
    assert(s>=0);
    if(!strcmp(argv[2],"serve")) serve(s);
    alarm(150);
    int retries=0;
    assert(connect(s,(void*)&dst,sizeof dst)==0);
    struct in_addr ip={.s_addr=inet_addr(argv[2])};
    for(int i=0;i<atoi(argv[3]);i++){
        char b[1028],p[1024];
        memset(p,i+getpid(),sizeof p);
        for(int attempt=0;;attempt++){
            assert(attempt<6);
            assert(send(s,p,sizeof p,0)==sizeof p);
            if(!tcp) {
                struct pollfd r={s,POLLIN,0};
                if(poll(&r,1,2000)==0){retries++; continue;}
            }
            assert(recv(s,b,sizeof b,MSG_WAITALL)==sizeof b);
            if(!tcp && i && b[4]==(char)(i-1+getpid())){retries++;continue;}
            break;
        }
        assert(!memcmp(b,&ip,4)&&!memcmp(b+4,p,sizeof p));
    }
    printf("PASS %s source=%s frames=%s retries=%d\n",argv[1],argv[2],argv[3],retries);
}
