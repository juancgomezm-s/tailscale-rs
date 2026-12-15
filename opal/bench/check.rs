//! Isolated IPv4 destination check. Inputs use host byte order.
#![no_std]

#[unsafe(no_mangle)]
pub extern "C" fn accept_peer(ip: u32, port: u16) -> bool {
    port != 0 && (0x6440_0000..=0x647f_ffff).contains(&ip)
}

/// Extract IFLA_MTU from aligned little-endian link attributes. Zero means absent or invalid.
///
/// # Safety
/// The caller supplies a valid buffer of len bytes.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn read_mtu(ptr: *const u8, len: usize) -> u32 {
    let mut data = unsafe { core::slice::from_raw_parts(ptr, len) };
    while data.len() >= 4 {
        let n = u16::from_le_bytes([data[0], data[1]]) as usize;
        let step = (n + 3) & !3;
        if n < 4 || step > data.len() {
            return 0;
        }
        if u16::from_le_bytes([data[2], data[3]]) & 0x3fff == 4 {
            if n != 8 || data.len() < 8 {
                return 0;
            }
            return u32::from_le_bytes([data[4], data[5], data[6], data[7]]);
        }
        data = &data[step..];
    }
    0
}
