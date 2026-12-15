// Run only the non-enrolling diagnostic. ru_maxrss is already in KiB on Linux.
#include <stdio.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void) {
    pid_t pid = fork();
    if (pid < 0) return 125;
    if (pid == 0) {
        execl("/gateway", "/gateway", "--diagnose", (char *)NULL);
        _exit(127);
    }
    struct rusage usage = {0};
    char path[64], line[160];
    snprintf(path, sizeof path, "/proc/%ld/status", (long)pid);
    int status;
    long high = 0, swap = 0, value;
    for (;;) {
        pid_t done = wait4(pid, &status, WNOHANG, &usage);
        if (done < 0) return 125;
        if (done == pid) break;
        FILE *f = fopen(path, "r");
        if (f) {
            while (fgets(line, sizeof line, f)) {
                if (sscanf(line, "VmHWM: %ld", &value) == 1 && value > high) high = value;
                if (sscanf(line, "VmSwap: %ld", &value) == 1 && value > swap) swap = value;
            }
            fclose(f);
        }
        usleep(50000);
    }
    printf("WAIT4_KiB=%ld\nSAMPLED_HWM_KiB=%ld\nPROCESS_SWAP_KiB=%ld\n",
           usage.ru_maxrss, high, swap);
    return WIFEXITED(status) ? WEXITSTATUS(status) : 126;
}
