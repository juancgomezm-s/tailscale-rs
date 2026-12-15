// Generate distinct leak probes, including local DNS. nft counters verify their fate.
#include <arpa/inet.h>
#include <assert.h>
#include <string.h>
#include <unistd.h>
int main(int argc,char **argv) {
    assert(argc==2);
    int v6=strchr(argv[1],':')!=NULL;
    int af=v6?AF_INET6:AF_INET;
    struct sockaddr_in6 dst6={.sin6_family=AF_INET6,.sin6_port=htons(53)};
    struct sockaddr_in dst={.sin_family=AF_INET,.sin_port=htons(53)};
    assert(inet_pton(af,argv[1],v6?(void*)&dst6.sin6_addr:(void*)&dst.sin_addr)==1);
    int s=socket(af,SOCK_DGRAM,0);
    assert(s>=0);
    assert(sendto(s,"probe",5,0,v6?(void*)&dst6:(void*)&dst,v6?sizeof dst6:sizeof dst)==5);
    close(s);
}
