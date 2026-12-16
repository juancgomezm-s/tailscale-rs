"""Build an OpenWrt 18.06 ipk without depending on a host opkg installation."""
import hashlib
from pathlib import Path
import gzip
import io
import sys
import tarfile

here = Path(__file__).resolve().parent
root = here.parents[1]
out = root / 'target/mipsel-unknown-linux-musl/opal'
gateway = out / 'opal-gateway.static'
version = '0.7.4-1'
lab_markers = (b'--pilot', b'opal-vm-74', b'control.opal.test:18080', b'10.77.0.1:18080', b'OPAL_LAB_', b'proxy.opal.test')
if len(sys.argv) == 3 and sys.argv[1] == '--lab':
    gateway = Path(sys.argv[2])
    version = '0.7.4-lab1'
    if b'control.opal.test:18080' not in gateway.read_bytes():
        sys.exit('Expected the isolated Headscale client')
elif len(sys.argv) != 1 or any(m in gateway.read_bytes() for m in lab_markers):
    sys.exit('Refusing to package a test gateway for distribution')


def archive(files):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w', format=tarfile.GNU_FORMAT) as tar:
        for directory in sorted({d for key in files for d in Path(key).parents if str(d) != "."}):
            entry = tarfile.TarInfo("./" + directory.as_posix() + "/")
            entry.type, entry.mode = tarfile.DIRTYPE, 0o755
            tar.addfile(entry)
        for name, (data, mode) in sorted(files.items()):
            entry = tarfile.TarInfo('./' + name)
            entry.mtime=1795511859
            entry.mode, entry.size = mode, len(data)
            tar.addfile(entry, io.BytesIO(data))
    return gzip.compress(buf.getvalue(), compresslevel=9, mtime=0)


data = {
    'usr/libexec/opal-rs/gateway': (gateway.read_bytes(), 0o755),
    'usr/libexec/opal-rs/tun': ((out / 'opal-tun').read_bytes(), 0o755),
    'usr/share/opal-rs/LICENSE': ((root / 'LICENSE').read_bytes(), 0o644),
}
for filename in ("init", "firewall", "policy", "run", "opalctl"):
    src = here / "files" / filename
    path = {'init': 'etc/init.d/opal-rs', 'opalctl': 'usr/sbin/opalctl'}.get(src.name, 'usr/libexec/opal-rs/' + src.name)
    data[path] = (src.read_bytes(), 0o755)
size = sum(len(d) for d, _ in data.values())
meta = f"""Package: opal-rs
Version: {version}
Architecture: mips_siflower
Section: net
Priority: optional
Maintainer: juancgomezm-s
License: BSD-3-Clause
Depends: busybox, procd, uci, ip-full, firewall, iptables, ip6tables, kmod-tun, kmod-ipt-nat, kmod-ipt-conntrack
Installed-Size: {size}
Description: Experimental IPv4 tailnet gateway for GL-SFT1200. Disabled on install.
"""
ctrl = {f.name: (f.read_bytes(), 0o755) for f in (here / 'control').iterdir()}
ctrl['control'] = (meta.encode(), 0o644)
checks = "".join(f"{hashlib.sha256(value).hexdigest()}  /{name}\n" for name,(value,_) in data.items())
ctrl["postinst"] = (("#!/bin/sh\n[ -z \"$IPKG_INSTROOT\" ] || exit 0\nsha256sum -c - <<'CHECKS'\n" + checks + "CHECKS\n").encode(), 0o755)
ipk = archive({'debian-binary': (b'2.0\n', 0o644), 'control.tar.gz': (archive(ctrl), 0o644),
               'data.tar.gz': (archive(data), 0o644)})
path = out / f'opal-rs_{version}_mips_siflower.ipk'
path.write_bytes(ipk)
print(path, len(ipk), size)
