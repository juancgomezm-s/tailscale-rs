//! Linux TUN backend for a dedicated, single-device gateway process.
use std::{net::Ipv4Addr, sync::OnceLock};

use ipnet::{IpNet, Ipv4Net};

/// Scope of routing for this process.
#[derive(Clone, Debug, PartialEq)]
pub enum Mode {
    /// Only use this peer for an approved IPv4 default route.
    Via(Ipv4Addr),
    /// Accept specific routes from a single subnet router, optionally with Internet egress.
    Private {
        /// Tailnet IP of the selected subnet router.
        router: Ipv4Addr,
        /// Exact prefixes which must also be approved by the control plane.
        networks: Vec<Ipv4Net>,
        /// Tailnet IP of the selected exit, if any.
        exit: Option<Ipv4Addr>,
    },
    /// Advertise exit service. Host firewall must restrict forwarding.
    Exit,
}

/// Set once before creating the device. stdin must be a nonblocking IFF_NO_PI TUN.
pub static MODE: OnceLock<Mode> = OnceLock::new();

/// Networks protected even when the selected peer disappears or loses route approval.
pub(crate) const PROTECTED: [Ipv4Net; 4] = [
    Ipv4Net::new_assert(Ipv4Addr::new(10, 0, 0, 0), 8),
    Ipv4Net::new_assert(Ipv4Addr::new(172, 16, 0, 0), 12),
    Ipv4Net::new_assert(Ipv4Addr::new(192, 168, 0, 0), 16),
    Ipv4Net::new_assert(Ipv4Addr::new(100, 64, 0, 0), 10),
];

/// Validate an address used to pin a route to an IPv4 peer.
pub fn peer_ip(value: &str) -> Result<Ipv4Addr, &'static str> {
    let ip = value.parse::<Ipv4Addr>().map_err(|_| "invalid exit IP")?;
    PROTECTED[3]
        .contains(&ip)
        .then_some(ip)
        .ok_or("invalid exit IP")
}

impl Mode {
    /// Build an explicit allowlist. Refuse widening, duplicate entries and overlapping prefixes.
    pub fn private(
        router: &str,
        prefixes: &[String],
        exit: Option<Ipv4Addr>,
    ) -> Result<Self, &'static str> {
        if !(1..=4).contains(&prefixes.len()) {
            return Err("expected one to four home routes");
        }
        let mut networks = Vec::with_capacity(prefixes.len());
        for prefix in prefixes {
            let net = prefix
                .parse::<Ipv4Net>()
                .map_err(|_| "invalid home route")?;
            if net != net.trunc()
                || !PROTECTED[..3].iter().any(|root| root.contains(&net))
                || networks
                    .iter()
                    .any(|other: &Ipv4Net| other.contains(&net) || net.contains(other))
            {
                return Err("invalid home route");
            }
            networks.push(net);
        }
        Ok(Self::Private {
            router: peer_ip(router)?,
            networks,
            exit,
        })
    }

    fn allows(&self, peer: Ipv4Addr, route: IpNet) -> bool {
        let IpNet::V4(net) = route else { return false };
        // In a single-device profile, filter both outbound routes and incoming sources.
        if let Self::Private {
            router,
            networks,
            exit: None,
        } = self
            && networks.is_empty()
        {
            return peer == *router && net == Ipv4Net::from(peer);
        }
        if net == Ipv4Net::from(peer) {
            return true;
        }
        let exit = match self {
            Self::Via(ip) => Some(*ip),
            Self::Private {
                router,
                networks,
                exit,
            } => {
                if peer == *router && networks.contains(&net) {
                    return true;
                }
                *exit
            }
            Self::Exit => None,
        };
        exit == Some(peer) && net == Ipv4Net::default()
    }
}

pub(crate) fn allow(peer: Ipv4Addr, route: IpNet) -> bool {
    MODE.get().is_none_or(|mode| mode.allows(peer, route))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn single_device_is_exact() {
        let chosen = peer_ip("100.64.0.1").unwrap();
        let other = peer_ip("100.64.0.2").unwrap();
        let mode = Mode::Private {
            router: chosen,
            networks: Vec::new(),
            exit: None,
        };
        let host = "100.64.0.1/32".parse().unwrap();
        assert!(mode.allows(chosen, host));
        assert!(!mode.allows(other, host));
        assert!(!mode.allows(other, "100.64.0.2/32".parse().unwrap()));
        for route in ["0.0.0.0/0", "192.168.0.0/16", "100.64.0.0/10", "::/0"] {
            assert!(!mode.allows(chosen, route.parse().unwrap()));
        }
    }

    #[test]
    fn explicit_routes_only() {
        let home = "100.64.0.1";
        let router = peer_ip(home).unwrap();
        let exit = peer_ip("100.64.0.9").unwrap();
        let net = "192.168.1.0/24";
        let route = net.parse().unwrap();
        let default = "0.0.0.0/0".parse().unwrap();
        for selected in [None, Some(exit)] {
            let mode = Mode::private(home, &[net.into()], selected).unwrap();
            assert!(mode.allows(router, route));
            assert!(!mode.allows(exit, route));
            assert!(!mode.allows(router, default));
            assert_eq!(mode.allows(exit, default), selected.is_some());
            for other in ["192.168.0.0/16", "192.168.1.4/32", "::/0", "100.64.0.9/32"] {
                assert!(!mode.allows(router, other.parse().unwrap()));
            }
        }
        for bad in [
            "0.0.0.0/0",
            "192.168.1.1/24",
            "100.64.0.0/10",
            "10.0.0.0/7",
            "8.8.8.8/32",
        ] {
            assert!(Mode::private(home, &[bad.into()], None).is_err());
        }
        assert!(Mode::private(home, &[net.into(), "192.168.1.4/32".into()], None).is_err());
    }
}
