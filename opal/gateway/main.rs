//! IPv4 exit client or provider. Host policy must be installed separately.
use std::{env, error::Error, os::unix::fs::PermissionsExt, time::Duration};

use tailscale::{AuthState, Config, Device};
use ts_runtime::gateway::{MODE, Mode};

#[tokio::main(flavor = "current_thread")]
async fn main() -> Result<(), Box<dyn Error>> {
    let args = env::args().skip(1).collect::<Vec<_>>();
    let mode = match args.as_slice() {
        [s] if s == "--exit" => Mode::Exit,
        [s, addr] if s == "--via" => {
            let ip: std::net::Ipv4Addr = addr.parse()?;
            if !(0x64400000..=0x647fffff).contains(&u32::from(ip)) {
                return Err("invalid exit IP".into());
            }
            Mode::Via(ip)
        }
        _ => return Err("use --via 100.x.y.z or --exit".into()),
    };
    MODE.set(mode).unwrap();
    let dir =
        std::path::PathBuf::from(env::var_os("OPAL_STATE_DIR").ok_or("missing OPAL_STATE_DIR")?);
    let meta = std::fs::symlink_metadata(&dir)?;
    if !dir.is_absolute() || !meta.is_dir() || meta.permissions().mode() & 0o077 != 0 {
        return Err("private state directory required".into());
    }
    let mut cfg = Config::default_with_key_file(dir.join("keys.json")).await?;
    cfg.requested_hostname = Some(
        if mode == Mode::Exit {
            "opal-exit"
        } else {
            "opal-router"
        }
        .into(),
    );
    let dev = Device::new(&cfg, None).await?;
    let mut last = None;
    loop {
        if let AuthState::NotAuthorized(url) = dev.is_authorized().await? {
            if last.as_ref() != Some(&url) {
                eprintln!("Authorize privately {url}");
                last = Some(url);
            }
        } else {
            println!("ONLINE {}", dev.ipv4_addr().await?);
            break;
        }
        tokio::time::sleep(Duration::from_secs(1)).await;
    }
    std::future::pending().await
}
