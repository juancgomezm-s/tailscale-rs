// Compiled in the temporary probe only. Match one bare MagicDNS name.
pub(crate) fn selected(peer: &ts_control::Node) -> bool {
    use blake2::{Blake2s256, Digest};
    let ip = peer.tailnet_address.ipv4.addr();
    if !PROTECTED[3].contains(&ip) || peer.hostname.is_empty() {
        return false;
    }
    let mut key = Blake2s256::new();
    key.update(include_bytes!("pilot.salt"));
    key.update(peer.hostname.to_ascii_lowercase().as_bytes());
    let digest: [u8; 32] = key.finalize().into();
    digest == *include_bytes!("pilot.target")
}

pub(crate) fn selected_route(peer: &ts_control::Node, route: IpNet) -> bool {
    let ip = peer.tailnet_address.ipv4.addr();
    selected(peer)
        && Mode::Private {
            router: ip,
            networks: Vec::new(),
            exit: None,
        }
        .allows(ip, route)
}
