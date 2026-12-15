"""Run two network-isolated QEMU guests over a private socketpair, no host forwarding."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

label = sys.argv[1]
base = ["-nodefaults", "-display", "none", "-serial", "stdio", "-no-reboot"]
x = ["qemu-system-x86_64","-machine","pc,accel=tcg","-cpu","max","-m","768","-smp","2",
     "-kernel",os.environ["X_KERNEL"],"-initrd","xi","-append","console=ttyS0 quiet panic=-1 random.trust_cpu=on"]
m = ["qemu-system-mipsel","-M","malta","-cpu","24Kf","-m","128",
     "-kernel",os.environ["M_KERNEL"],"-initrd","mi.gz","-append","console=ttyS0,115200 rdinit=/init panic=1 random.trust_cpu=on quiet"]
if "QEMU_ROM" in os.environ:
    base.extend(["-L",os.environ["QEMU_ROM"]])
if "X_BIOS" in os.environ:
    x.extend(["-bios",os.environ["X_BIOS"]])


def start(cmd, sock, mac, log):
    with open(log,"wb") as out:
        return subprocess.Popen(cmd+base+["-netdev",f"socket,id=lab,fd={sock.fileno()}",
            "-device",f"e1000,netdev=lab,romfile=,mac=52:54:00:23:45:{mac}"],
            stdout=out,stderr=subprocess.STDOUT,pass_fds=(sock.fileno(),))


a,b = socket.socketpair()
with a,b:
    peer = start(x,a,"01",label+".x")
    try:
        for _ in range(120):
            if b"PEER_READY" in Path(label+".x").read_bytes():
                break
            if peer.poll() is not None:
                raise RuntimeError("peer boot")
            time.sleep(1)
        else:
            raise RuntimeError("peer timeout")
        router = start(m,b,"02",label+".m")
        try:
            router.wait(timeout=420)
        finally:
            if router.poll() is None:
                router.kill()
                router.wait()
    finally:
        if peer.poll() is None:
            peer.terminate()
            peer.wait(timeout=10)
