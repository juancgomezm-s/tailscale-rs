//! Disposable two-node load test. Only run inside the isolated lab VM.
use std::{env, error::Error, net::Ipv4Addr, sync::Arc, time::Duration};

use tailscale::{AuthState, Config, Device};
use tokio::{
    io::{AsyncReadExt, AsyncWriteExt},
    sync::Barrier,
    task::JoinSet,
    time::{sleep, timeout},
};
type Result<T> = std::result::Result<T, Box<dyn Error + Send + Sync>>;
const TCP: u16 = 9321;
const UDP: u16 = 11300;
const PEER: Ipv4Addr = Ipv4Addr::new(100, 64, 0, 1);

#[tokio::main(flavor = "current_thread")]
async fn main() -> Result<()> {
    let role = env::args().nth(1).ok_or("role")?;
    if !std::path::Path::new("/opal-lab-only").exists()
        || !matches!(role.as_str(), "peer" | "client")
    {
        return Err("isolated VM only".into());
    }
    let mut cfg = Config::default_with_key_file(format!("/{role}-state/keys.json")).await?;
    cfg.control_server_url = "http://127.0.0.1:18080".parse()?;
    cfg.requested_hostname = Some(role.clone());
    let dev = Arc::new(Device::new(&cfg, None).await?);
    let mut announced = false;
    while let AuthState::NotAuthorized(url) = dev.is_authorized().await? {
        if !announced {
            std::fs::write(
                format!("/{role}.auth"),
                url.path().rsplit('/').next().ok_or("id")?,
            )?;
            announced = true;
        }
        sleep(Duration::from_secs(1)).await;
    }
    let local = dev.ipv4_addr().await?;
    println!("ONLINE {role} {local}");
    if role == "peer" {
        assert_eq!(local, PEER);
        for i in 0..20 {
            let sock = dev.udp_bind((local, UDP + i).into()).await?;
            tokio::spawn(async move {
                loop {
                    let (from, data) = sock.recv_from_bytes().await.unwrap();
                    sock.send_to(from, &data).await.unwrap();
                }
            });
        }
        let listener = dev.tcp_listen((local, TCP).into()).await?;
        println!("READY");
        loop {
            let mut stream = listener.accept().await?;
            tokio::spawn(async move {
                let mut data = [0; 1024];
                while let Ok(n) = stream.read(&mut data).await {
                    if n == 0 || stream.write_all(&data[..n]).await.is_err() {
                        break;
                    }
                }
            });
        }
    }
    assert_ne!(local, PEER);
    sleep(Duration::from_secs(5)).await;
    for attempt in 1..=6 {
        if dev.peer_by_tailnet_ip(PEER.into()).await?.is_some() {
            println!("PEER_VISIBLE {attempt}");
            if let Ok(Ok(mut s)) =
                timeout(Duration::from_secs(12), dev.tcp_connect((PEER, TCP).into())).await
            {
                s.write_all(b"ping").await?;
                let mut bytes = [0; 4];
                timeout(Duration::from_secs(12), s.read_exact(&mut bytes)).await??;
                assert_eq!(&bytes, b"ping");
                println!("WARM");
                break;
            }
        }
        if attempt == 6 {
            return Err("no direct path".into());
        }
        sleep(Duration::from_secs(2)).await;
    }
    println!("PHASE idle");
    sleep(Duration::from_secs(3)).await;
    for (round, n) in [1, 5, 10, 20, 20, 20, 1].into_iter().enumerate() {
        println!("PHASE r{round}_{n}");
        timeout(Duration::from_secs(180), wave(&dev, local, round as u8, n)).await??;
        println!("PHASE rest{round}");
        sleep(Duration::from_secs(2)).await;
    }
    sleep(Duration::from_secs(5)).await;
    println!("DONE");
    Ok(())
}

async fn wave(dev: &Arc<Device>, local: Ipv4Addr, round: u8, n: usize) -> Result<()> {
    let gate = Arc::new(Barrier::new(n));
    let mut tasks = JoinSet::new();
    for i in 0..n {
        let dev = dev.clone();
        let gate = gate.clone();
        tasks.spawn(async move {
            let mut tcp = dev.tcp_connect((PEER, TCP).into()).await?;
            let socket = dev
                .udp_bind((local, 16000 + round as u16 * 32 + i as u16).into())
                .await?;
            let dest = (PEER, UDP + i as u16).into();
            if gate.wait().await.is_leader() {
                println!("OPEN {n}");
            }
            let mut data = [i as u8; 1024];
            data[0] = round;
            let mut back = [0; 1024];
            let mut retries = 0;
            for seq in 0..8 {
                data[1] = seq;
                tcp.write_all(&data).await?;
                tcp.read_exact(&mut back).await?;
                if back != data {
                    return Err("tcp corruption".into());
                }
                for retry in 0..3 {
                    socket.send_to(dest, &data[..384]).await?;
                    let result = timeout(Duration::from_secs(8), async {
                        loop {
                            let (src, bytes) = socket.recv_from_bytes().await?;
                            if src != dest || bytes.len() != 384 {
                                return Err("udp source/length".into());
                            }
                            if bytes[1] < seq {
                                continue;
                            }
                            if bytes[..] != data[..384] {
                                return Err("udp corruption".into());
                            }
                            return Ok::<_, Box<dyn Error + Send + Sync>>(());
                        }
                    })
                    .await;
                    if let Ok(ok) = result {
                        ok?;
                        break;
                    }
                    if retry == 2 {
                        return Err("udp timeout".into());
                    }
                    retries += 1;
                }
            }
            Ok::<_, Box<dyn Error + Send + Sync>>(retries)
        });
    }
    let mut retries = 0;
    while let Some(res) = tasks.join_next().await {
        retries += res??;
    }
    println!(
        "PASS {round} {n} tcp={} udp={} retries={retries}",
        n * 8192,
        n * 3072
    );
    Ok(())
}
