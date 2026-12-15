//! Temporary MIPS test only. Never log URLs, keys, headers or response bodies.
use std::{process::ExitCode, time::Duration};

#[tokio::main(flavor = "current_thread")]
async fn main() -> ExitCode {
    let result = tokio::time::timeout(Duration::from_secs(90), probe()).await;
    if let Ok(status) = std::fs::read_to_string("/proc/self/status") {
        for line in status.lines().filter(|v| {
            v.starts_with("VmRSS:") || v.starts_with("VmHWM:") || v.starts_with("VmSwap:")
        }) {
            println!("{line}");
        }
    }
    match result {
        Ok(Ok(())) => ExitCode::SUCCESS,
        Ok(Err(label)) => {
            println!("{label}");
            ExitCode::FAILURE
        }
        Err(_) => {
            println!("TIMEOUT");
            ExitCode::FAILURE
        }
    }
}
async fn probe() -> Result<(), &'static str> {
    let cfg = ts_control::Config {
        hostname: Some("opal-vm-ephemeral".to_string()),
        ephemeral: true,
        ..Default::default()
    };
    let url = &cfg.server_url;
    let endpoint = std::env::var("OPAL_LAB_PROXY").map_err(|_| "MISSING_PROXY")?;
    let (host, port) = endpoint.rsplit_once(':').ok_or("INVALID_ENDPOINT")?;
    if ts_control::opal_dns::lookup(host, port.parse().map_err(|_| "INVALID_PORT")?)
        .await
        .map_err(|_| "LAB_DNS_FAILED")?
        .is_empty()
    {
        return Err("LAB_DNS_FAILED");
    }
    println!("LAB_ENDPOINT_OK");
    let state = ts_keys::NodeState::generate();
    ts_control::client::fetch_control_key(url)
        .await
        .map_err(|_| "CONTROL_KEY_FAILED")?;
    println!("CONTROL_KEY_OK");
    let conn = ts_control::ControlDialer::default()
        .full_connect_next(url, &state.machine_keys)
        .await
        .map_err(|_| "CONTROL_FAILED")?;
    println!("NOISE_OK");
    match ts_control::register(&cfg, url, None, None, &state, &conn).await {
        Ok(()) => {
            println!("REGISTERED");
            Ok(())
        }
        Err(ts_control::RegistrationError::MachineNotAuthorized(Some(url)))
            if url.scheme() == "https" && url.host_str() == Some("login.tailscale.com") =>
        {
            Err("AUTH_PENDING")
        }
        _ => Err("REGISTRATION_FAILED"),
    }
}
