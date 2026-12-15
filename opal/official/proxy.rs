//! Only injected into the temporary official-control lab build.
use tokio::{
    io::{AsyncReadExt, AsyncWriteExt},
    net::TcpStream,
};

/// Request one verified HTTPS tunnel to the official control host.
pub async fn connect() -> std::io::Result<TcpStream> {
    let endpoint = std::env::var("OPAL_LAB_PROXY").map_err(std::io::Error::other)?;
    let (name, port) = endpoint
        .rsplit_once(':')
        .ok_or(std::io::ErrorKind::InvalidInput)?;
    let mut socket =
        crate::opal_dns::connect(name, port.parse().map_err(std::io::Error::other)?).await?;
    socket.write_all(b"CONNECT controlplane.tailscale.com:443 HTTP/1.1\r\nHost: controlplane.tailscale.com:443\r\n\r\n").await?;
    let mut header = [0; 4096];
    for n in 1..=header.len() {
        header[n - 1] = socket.read_u8().await?;
        if header[..n].ends_with(b"\r\n\r\n") {
            if header.starts_with(b"HTTP/1.1 200 ") || header.starts_with(b"HTTP/1.0 200 ") {
                return Ok(socket);
            }
            break;
        }
    }
    Err(std::io::Error::other("HTTPS proxy CONNECT refused"))
}
