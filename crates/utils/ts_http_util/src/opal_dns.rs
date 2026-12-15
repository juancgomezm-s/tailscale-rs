//! Keep the system resolver, including its search path, hosts file and DNS policy.
//! Some IPv4-only networks refuse AAAA. On musl that can mask a valid A record.
use std::{io, net::SocketAddr};

use tokio::net::TcpStream;

/// Resolve normally first. Only retry IPv4 if the combined lookup fails on Linux.
pub async fn lookup(host: &str, port: u16) -> io::Result<Vec<SocketAddr>> {
    match tokio::net::lookup_host((host, port)).await {
        Ok(addrs) => Ok(addrs.collect()),
        #[cfg(target_os = "linux")]
        Err(first) if !host.contains(':') => {
            let name = std::ffi::CString::new(host).map_err(io::Error::other)?;
            tokio::task::spawn_blocking(move || ipv4(&name, port).ok_or(first)).await?
        }
        Err(err) => Err(err),
    }
}

/// Connect using the original hostname for the subsequent TLS handshake.
pub async fn connect(host: &str, port: u16) -> io::Result<TcpStream> {
    TcpStream::connect(lookup(host, port).await?.as_slice()).await
}

#[cfg(target_os = "linux")]
fn ipv4(name: &std::ffi::CStr, port: u16) -> Option<Vec<SocketAddr>> {
    use std::{
        net::{IpAddr, Ipv4Addr},
        ptr,
    };

    // SAFETY: zero is valid for all integers and raw pointers in Linux addrinfo.
    let mut hints: libc::addrinfo = unsafe { std::mem::zeroed() };
    hints.ai_family = libc::AF_INET;
    hints.ai_socktype = libc::SOCK_STREAM;
    let mut head = ptr::null_mut();
    // SAFETY: name is NUL-terminated, hints and the output pointer live through the call.
    if unsafe { libc::getaddrinfo(name.as_ptr(), ptr::null(), &hints, &mut head) } != 0
        || head.is_null()
    {
        return None;
    }
    let mut result = Vec::new();
    let mut current = head;
    // SAFETY: walk the linked list returned by getaddrinfo before freeing it once.
    // Copy the address bytes only for IPv4 entries of sufficient length.
    unsafe {
        while let Some(entry) = current.as_ref() {
            if entry.ai_family == libc::AF_INET
                && !entry.ai_addr.is_null()
                && entry.ai_addrlen as usize >= std::mem::size_of::<libc::sockaddr_in>()
            {
                let addr = &*entry.ai_addr.cast::<libc::sockaddr_in>();
                let ip = Ipv4Addr::from(addr.sin_addr.s_addr.to_ne_bytes());
                result.push(SocketAddr::new(IpAddr::V4(ip), port));
            }
            current = entry.ai_next;
        }
        libc::freeaddrinfo(head);
    }
    (!result.is_empty()).then_some(result)
}

#[cfg(all(test, target_os = "linux"))]
mod tests {
    use super::*;

    #[test]
    fn ipv4_order_and_port() {
        assert_eq!(
            ipv4(c"192.0.2.7", 443).unwrap(),
            ["192.0.2.7:443".parse::<SocketAddr>().unwrap()]
        );
        assert!(ipv4(c"::1", 443).is_none());
    }

    #[tokio::test]
    async fn dual_stack_keeps_ipv6() {
        assert_eq!(
            lookup("::1", 80).await.unwrap(),
            ["[::1]:80".parse::<SocketAddr>().unwrap()]
        );
        assert!(lookup("a\0b", 80).await.is_err());
    }
}
