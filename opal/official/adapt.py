"""Patch only a throwaway archive. Do not change the router's trust store."""
from pathlib import Path
import shutil

if Path(".git").exists() or not Path(".opal-disposable").is_file():
    raise SystemExit("Requires a marked disposable git archive")


def edit(path, old, new):
    p = Path(path)
    s = p.read_text()
    if s.count(old) != 1:
        raise ValueError(old)
    p.write_text(s.replace(old, new))


http = "crates/utils/ts_http_util/src/"
shutil.copyfile(Path(__file__).with_name("proxy.rs"), http+"opal_proxy.rs")
edit(http+"lib.rs", "mod client;", "mod client;\npub mod opal_proxy;")
edit(http+"lib.rs", "    let address = (", """
    if url.host_str() != Some("controlplane.tailscale.com") || url.scheme() != "https" || url.port_or_known_default()!=Some(443) {
        return Err(Error::InvalidInput);
    }
    if std::env::var_os("OPAL_LAB_PROXY").is_some() {
        return opal_proxy::connect().await.map_err(|_| Error::Io);
    }
    let address = (""")
edit("crates/control_plane/ts_control/src/control_dialer.rs",
     "ControlTcpDialer::UseDns => ts_http_util::opal_dns::connect(host, port).await,",
     """ControlTcpDialer::UseDns if host=="controlplane.tailscale.com" && port==443
           && std::env::var_os("OPAL_LAB_PROXY").is_some()=> ts_http_util::opal_proxy::connect().await,
           #[cfg(feature="opal-dns")]
           ControlTcpDialer::UseDns => ts_http_util::opal_dns::connect(host, port).await,""")
edit("opal/build", "--features opal ", "--features opal,ts_control/opal-dns ")
edit("crates/utils/ts_tls_util/src/lib.rs", "    let mut rustls_config = ClientConfig::builder()\n        .with_root_certificates(ROOT_CERT_STORE.clone())",
    """    use tokio_rustls::rustls::pki_types::{CertificateDer,pem::PemObject};
    let mut roots = ROOT_CERT_STORE.clone();
    if server_name.to_str()=="controlplane.tailscale.com" && std::env::var_os("OPAL_LAB_PROXY").is_some() {
        if let Some(path) = std::env::var_os("OPAL_LAB_CA") {
            let pem=std::fs::read(path)?;
            for item in CertificateDer::pem_slice_iter(&pem) {
                Arc::make_mut(&mut roots).add(item.map_err(std::io::Error::other)?).map_err(std::io::Error::other)?;
            }
        }
    }
    let mut rustls_config = ClientConfig::builder()
        .with_root_certificates(roots)""")
edit("crates/control_plane/ts_control/src/client/connect.rs", "    let upgraded = ts_http_util::do_upgrade(resp)", """
    eprintln!("TS2021_STATUS {}",resp.status().as_u16());
    let upgraded = ts_http_util::do_upgrade(resp)""")
shutil.copyfile(Path(__file__).with_name("probe.rs"), "opal/main.rs")
