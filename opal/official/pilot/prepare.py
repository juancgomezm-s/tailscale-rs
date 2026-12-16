"""Only run in a private build copy. The distribution IPK is unchanged."""
from pathlib import Path

path = Path("opal/gateway/main.rs")
src = path.read_text()
changes = {
    '    let mode = match args.as_slice() {': '''    let mode = match args.as_slice() {
        [s] if s == "--pilot" => Mode::Private {
            router: std::net::Ipv4Addr::UNSPECIFIED,
            networks: Vec::new(),
            exit: None,
        },''',
    '    cfg.requested_hostname = Some(if provider { "opal-exit" } else { "opal-router" }.into());':
    '''    cfg.requested_hostname = Some("opal-vm-73".into());
    cfg.ephemeral = true;''',
    '            let local = dev.ipv4_addr().await?;': '''            let local = dev.ipv4_addr().await?;
            let node = dev.self_node().await?;
            if node.tailnet_address.ipv4.addr() != local || peer_ip(&local.to_string()).is_err() {
                return Err("inconsistent self address".into());
            }
            if online.is_some() {
                println!("SELF_OK");
            }''',
}
for old, new in changes.items():
    if src.count(old) != 1:
        raise ValueError("unexpected gateway version")
    src = src.replace(old, new)
path.write_text(src)

# Only report what control already supplied. No peer addresses, names or packets.
routes = Path("crates/ts_runtime/src/route_updater.rs")
src = routes.read_text()
changes = {
    "        for (id, peer) in peers {": """        let mut has_private = false;
        let mut has_exit = false;
        for (id, peer) in peers {""",
    "            for route in &peer.accepted_routes {": """            for route in &peer.accepted_routes {
                if let ipnet::IpNet::V4(net) = route {
                    has_exit |= net.prefix_len() == 0;
                    has_private |= crate::gateway::PROTECTED[..3].iter().any(|root| root.contains(net));
                }""",
    "        routes\n    }\n\n    async fn publish_peer_routes": """        let flags = format!("{} {}", u8::from(has_private), u8::from(has_exit));
        if std::fs::write("/tmp/pilot-flags.new", flags).is_ok() {
            let _ = std::fs::rename("/tmp/pilot-flags.new", "/tmp/pilot-flags");
        }
        routes
    }

    async fn publish_peer_routes""",
}
for old, new in changes.items():
    if src.count(old) != 1:
        raise ValueError("unexpected route updater version")
    src = src.replace(old, new)
routes.write_text(src)
