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

# A target is optional. Its absence keeps this a registration-only test.
import os

if os.environ.get("OPAL_TARGET"):
    base = Path("crates/ts_runtime/src")
    (base / "pilot.salt").write_bytes(bytes.fromhex(os.environ["OPAL_SALT"]))
    (base / "pilot.target").write_bytes(bytes.fromhex(os.environ["OPAL_TARGET"]))

    def change(file, a, b):
        text = file.read_text()
        if text.count(a) != 1:
            raise ValueError("unexpected source: " + str(file))
        file.write_text(text.replace(a, b))

    # Reuse the exact dependency already pinned in the workspace for WireGuard.
    change(base.parent / "Cargo.toml", "[dependencies]\n", "[dependencies]\nblake2.workspace = true\n")
    lock = Path("Cargo.lock")
    marker = 'name = "ts_runtime"\nversion = "0.8.0"\ndependencies = [\n'
    change(lock, marker, marker + ' "blake2",\n')
    change(path, '"opal-vm-73"', '"opal-vm-74b"')
    peer = Path(__file__).with_name("peer.rs").read_text()
    with (base / "gateway.rs").open("a") as f:
        f.write("\n" + peer)
    change(routes, "let mut has_private = false;", """let mut candidate = None;
        let mut duplicate = false;
        let mut has_private = false;""")
    change(routes, "for (id, peer) in peers {", """for (id, peer) in peers {
            if crate::gateway::selected(&peer) {
                duplicate |= candidate.replace(peer.tailnet_address.ipv4.addr()).is_some();
            }""")
    change(routes, "let flags = format!", """let status = if duplicate {
            "ambiguous".to_string()
        } else {
            candidate.map(|addr| addr.to_string()).unwrap_or_else(|| "missing".to_string())
        };
        if std::fs::write("/tmp/selected.new", status).is_ok() {
            let _ = std::fs::rename("/tmp/selected.new", "/tmp/selected");
        }
        let flags = format!""")
    for file, name in [(routes, "peer"), (base / "src_filter.rs", "node")]:
        change(file, f"gateway::allow({name}.tailnet_address.ipv4.addr(), *route)",
               f"gateway::selected_route(&{name}, *route)")
