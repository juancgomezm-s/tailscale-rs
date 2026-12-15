//! Minimal outbound tailnet probe for the GL-SFT1200. No routing changes.

use std::{env, error::Error, net::SocketAddrV4, time::Duration};

use tailscale::{AuthState, Config, Device};
use tokio::time::{sleep, timeout};

#[tokio::main(flavor = "current_thread")]
async fn main() -> Result<(), Box<dyn Error>> {
    let mut args = env::args().skip(1);
    let mode = args.next();
    if mode.as_deref() == Some("--self-test") && args.next().is_none() {
        let config = Config::default();
        sleep(Duration::from_millis(5)).await;
        println!(
            "OK {} {} bits, control {}",
            env::consts::ARCH,
            usize::BITS,
            config.control_server_url
        );
        return Ok(());
    }
    if mode.as_deref() != Some("--connect") {
        return Err("usage: opal-probe --self-test | --connect 100.x.y.z:port".into());
    }
    let peer: SocketAddrV4 = args.next().ok_or("missing peer")?.parse()?;
    // Only allow peers in the Tailscale IPv4 range (100.64.0.0/10).
    if args.next().is_some()
        || peer.port() == 0
        || !(0x6440_0000..=0x647f_ffff).contains(&u32::from(*peer.ip()))
    {
        return Err("expected a tailnet address in 100.64.0.0/10 and a nonzero port".into());
    }
    let dir = env::var_os("OPAL_STATE_DIR")
        .map(std::path::PathBuf::from)
        .unwrap_or_else(|| "/etc/opal-probe".into());
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let meta = std::fs::symlink_metadata(&dir)?;
        if !dir.is_absolute() || !meta.is_dir() || meta.permissions().mode() & 0o077 != 0 {
            return Err("use an absolute private state directory (0700)".into());
        }
    }
    let mut config = Config::default_with_key_file(dir.join("keys.json")).await?;
    config.requested_hostname = Some("opal-probe".into());
    let dev = timeout(Duration::from_secs(45), Device::new(&config, None)).await??;
    let result = timeout(Duration::from_secs(180), probe(&dev, peer)).await;
    if !dev.shutdown(Some(Duration::from_secs(5))).await {
        eprintln!("shutdown timed out");
    }
    result?
}

async fn probe(dev: &Device, peer: SocketAddrV4) -> Result<(), Box<dyn Error>> {
    let mut last = None;
    while let AuthState::NotAuthorized(url) = dev.is_authorized().await? {
        if last.as_ref() != Some(&url) {
            eprintln!("Open privately to authorize this device: {url}");
            last = Some(url);
        }
        sleep(Duration::from_secs(2)).await;
    }
    println!("Tailnet IPv4: {}", dev.ipv4_addr().await?);
    let stream = timeout(Duration::from_secs(20), dev.tcp_connect(peer.into())).await??;
    println!("TCP OK: {}", stream.remote_addr());
    Ok(())
}
