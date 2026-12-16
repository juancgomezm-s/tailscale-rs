//! IPv4 exit client or provider. Host policy must be installed separately.
use std::{env, error::Error, os::unix::fs::PermissionsExt, time::Duration};

use tailscale::{AuthState, Config, Device};
use ts_runtime::gateway::{MODE, Mode, peer_ip};

async fn resolves(url: &url::Url) -> bool {
    let Some(host) = url.host_str() else {
        return false;
    };
    let Some(port) = url.port_or_known_default() else {
        return false;
    };
    ts_control::opal_dns::lookup(host, port)
        .await
        .is_ok_and(|addrs| !addrs.is_empty())
}

// Only transient keys. Do not register, write state or touch the TUN.
async fn diagnose() -> Result<(), Box<dyn Error>> {
    let url = &ts_control::DEFAULT_CONTROL_SERVER;
    if !resolves(url).await {
        return Err("DNS_FAILED".into());
    }
    println!("DNS_OK");
    ts_control::client::fetch_control_key(url)
        .await
        .map_err(|_| "CONTROL_KEY_FAILED")?;
    println!("HTTPS_KEY_OK");
    let state = ts_keys::NodeState::generate();
    let _connection = ts_control::ControlDialer::default()
        .full_connect_next(url, &state.machine_keys)
        .await
        .map_err(|_| "CONTROL_HANDSHAKE_FAILED")?;
    println!("NOISE_OK");
    Ok(())
}

async fn wait_for_dns(url: &url::Url) -> Result<(), Box<dyn Error>> {
    let marker = "/var/run/opal-rs/dns-wait";
    std::fs::write(marker, b"1")?;
    let mut delay = 1;
    // Keep one lookup in flight. Do not exhaust procd respawns during WAN startup.
    while !resolves(url).await {
        tokio::time::sleep(Duration::from_secs(delay)).await;
        delay = (delay * 2).min(30);
    }
    std::fs::remove_file(marker)?;
    Ok(())
}

#[tokio::main(flavor = "current_thread")]
async fn main() -> Result<(), Box<dyn Error>> {
    let args = env::args().skip(1).collect::<Vec<_>>();
    let mode = match args.as_slice() {
        [s] if s == "--diagnose" => {
            return tokio::time::timeout(Duration::from_secs(60), diagnose())
                .await
                .map_err(|_| "CONTROL_TIMEOUT")?;
        }
        [s] if s == "--exit" => Mode::Exit,
        [s, addr] if s == "--via" => Mode::Via(peer_ip(addr)?),
        [s, peer] if s == "--peer" => Mode::Private {
            router: peer_ip(peer)?,
            networks: Vec::new(),
            exit: None,
        },
        [s, peer, routes @ ..] if s == "--home" => Mode::private(peer, routes, None)?,
        [s, exit, peer, routes @ ..] if s == "--full" => {
            Mode::private(peer, routes, Some(peer_ip(exit)?))?
        }
        _ => return Err(
            "use --via EXIT | --peer PEER | --home PEER CIDR... | --full EXIT PEER CIDR... | --exit | --diagnose"
                .into(),
        ),
    };
    let provider = mode == Mode::Exit;
    MODE.set(mode).unwrap();
    let dir =
        std::path::PathBuf::from(env::var_os("OPAL_STATE_DIR").ok_or("missing OPAL_STATE_DIR")?);
    let meta = std::fs::symlink_metadata(&dir)?;
    if !dir.is_absolute() || !meta.is_dir() || meta.permissions().mode() & 0o077 != 0 {
        return Err("private state directory required".into());
    }
    let mut cfg = Config::default_with_key_file(dir.join("keys.json")).await?;
    cfg.requested_hostname = Some(if provider { "opal-exit" } else { "opal-router" }.into());
    let managed = env::var_os("OPAL_MANAGED").is_some() && !provider;
    if managed {
        wait_for_dns(&cfg.control_server_url).await?;
    }
    let dev = Device::new(&cfg, None).await?;
    let auth = std::path::Path::new("/var/run/opal-rs/auth-url");
    let mut last = None;
    let mut online = None;
    loop {
        if let AuthState::NotAuthorized(url) = dev.is_authorized().await? {
            if last.as_ref() != Some(&url) {
                if managed {
                    if online.is_some() {
                        // Close the TUN and let procd start a new authorization cycle.
                        return Err("authorization lost".into());
                    }
                    std::fs::write(auth, url.as_str())?;
                } else {
                    eprintln!("Authorize privately {url}");
                }
                last = Some(url);
            }
        } else {
            let local = dev.ipv4_addr().await?;
            if !managed {
                println!("ONLINE {local}");
                break;
            }
            if let Some(previous) = online {
                if previous != local {
                    return Err("address changed".into());
                }
            } else {
                if last.is_some() {
                    std::fs::remove_file(auth)?;
                }
                let status = std::process::Command::new("/usr/libexec/opal-rs/policy")
                    .arg("online")
                    .arg(local.to_string())
                    .status()?;
                if !status.success() {
                    return Err("could not activate routing".into());
                }
                online = Some(local);
            }
        }
        tokio::time::sleep(Duration::from_secs(if online.is_some() { 15 } else { 1 })).await;
    }
    std::future::pending().await
}
