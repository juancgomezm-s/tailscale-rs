//! Linux TUN backend for a dedicated, single-device gateway process.
use std::{net::Ipv4Addr, sync::OnceLock};

/// Scope of routing for this process.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Mode {
    /// Only use this peer for an approved IPv4 default route.
    Via(Ipv4Addr),
    /// Advertise exit service. Host firewall must restrict forwarding.
    Exit,
}

/// Set once before creating the device. stdin must be a nonblocking IFF_NO_PI TUN.
pub static MODE: OnceLock<Mode> = OnceLock::new();

pub(crate) fn allow(peer: Ipv4Addr, route: ipnet::IpNet) -> bool {
    match MODE.get() {
        None => true,
        Some(mode) => {
            route == ipnet::IpNet::from(std::net::IpAddr::V4(peer))
                || (mode == &Mode::Via(peer)
                    && route == ipnet::IpNet::V4(ipnet::Ipv4Net::default()))
        }
    }
}
