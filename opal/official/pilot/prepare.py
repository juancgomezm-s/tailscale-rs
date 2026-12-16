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
    '''    cfg.requested_hostname = Some("opal-vm".into());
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
