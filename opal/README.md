# GL-SFT1200 · Prueba de conexión saliente

Base oficial [850e4b73](https://github.com/tailscale/tailscale-rs/commit/850e4b73deeaff22d18c438ae6df59b71c592541). Objetivo experimental MIPS32r2 little-endian, ABI o32, soft-float, Linux musl. La selección de ring para TLS solo aplica a MIPS de 32 bits. La prueba usa un ejecutor Tokio de un hilo y conserva la verificación de certificados.

## Compilación en Linux x86-64

Se requiere Rust nightly con rust-src, Zig 0.13.0, Bash, binutils-mipsel-linux-gnu, binutils y qemu-user en PATH. Desde la raíz del repositorio se ejecuta lo siguiente.

```sh
rustup toolchain install nightly-2026-12-15 --profile minimal --component rust-src
RUSTUP_TOOLCHAIN=nightly-2026-12-15 ./opal/build
./opal/test
```

La fecha corresponde al manifiesto de distribución de Rust, rustc 995a63205. Se compila únicamente el ejecutable opal-probe y sus dependencias. La prueba en QEMU usa la CPU 24Kc, comprueba el ELF, inicia Tokio y comprueba cuatro destinos inválidos, directorios inseguros y archivos de identidad dañados. No reproduce el kernel, la RAM ni la radio del Opal.

## Prueba física posterior

Primero verificar en el equipo la arquitectura y la memoria disponible con `cat /proc/cpuinfo`, `opkg print-architecture`, `df -k /overlay /tmp` y `grep MemAvailable /proc/meminfo`. Verificar la suma SHA-256 antes de ejecutar. No requiere USB ni swap. /tmp consume RAM en OpenWrt.

El archivo final es `target/mipsel-unknown-linux-musl/opal/opal-probe.static`. Para las instrucciones siguientes se copia como `opal-probe`. La variable opcional OPAL_STATE_DIR admite una ruta absoluta a un directorio privado existente.

El modo `--self-test` no inicia sesión. Para la prueba real, usar una terminal privada, con reloj y DNS funcionales, y un servicio TCP propio admitido por la política de la red. Sustituir la dirección y puerto del ejemplo. La carpeta de claves debe ser privada y residir en almacenamiento interno.

```sh
umask 077
mkdir -p /etc/opal-probe
chmod 700 /etc/opal-probe
./opal-probe --connect 100.100.20.30:443
```

Abrir personalmente la URL de autorización si se muestra. No compartirla ni publicar keys.json. La prueba intenta una conexión TCP sin enviar datos de aplicación y termina. No registra un servicio de inicio, no abre puertos ni cambia el firewall. Si se retira la prueba, revocar el nodo en Tailscale y retirar sus claves.

## Lo que falta validar

Medir RAM libre y VmRSS del proceso durante autenticación, tráfico y reconexión. Comprobar compatibilidad con el kernel del Opal, estabilidad por 24 horas y comportamiento tras cambiar de WiFi. Esta prueba aún no enruta clientes LAN ni implementa salida a Internet a través de casa. No es un firmware ni un paquete instalable.

## Segunda fase

[Resultados y límites de las pruebas](RESULTADOS.md). El perfil opal usa LTO completo, biblioteca estándar optimizada para tamaño, pánico con terminación y menos información de diagnóstico. Se conservan símbolos de ejecución necesarios y se eliminan las secciones .pdr y .comment del archivo entregable. Depurar fallos en este perfil ofrece menos detalles.

### Laboratorio aislado

El script `opal/lab/run` usa el commit HEAD en una carpeta provisional. Requiere Linux x86-64, cpio, QEMU system, SeaBIOS, BusyBox estático y qemu-mipsel estático. Proporcionar rutas absolutas en KERNEL (vmlinuz Debian amd64 con initramfs), HEADSCALE (ejecutable estático amd64 de Headscale v0.29.8) y EXAMPLE (config-example.yaml de esa versión). Usar el mismo RUSTUP_TOOLCHAIN que para la compilación normal. El script crea una VM sin tarjeta de red. El archivo init solo se ejecuta como PID 1 de esa máquina desechable.

La variante temporal usa HTTP local para obtener la clave de control de Headscale, con la opción de pruebas de ts_control. Esa excepción solo es apta para el laboratorio aislado. El artefacto normal usa el servidor oficial y exige HTTPS para obtener su clave. Las claves de prueba se generan dentro de la VM y se descartan al apagarla.

### Comparación de lenguajes

Tras compilar, ejecutar `opal/bench/compare` con el mismo Rust nightly. Para invertir el orden usar `ORDER="cpp rust" opal/bench/compare`. El binario de viaje sigue en Rust. El código de ensayo se enlaza con un controlador C común exclusivamente para esta comparación.

## Tercera fase

[Protocolo de carga y reproducción](load/README.md) · [Mediciones de tráfico y memoria](FASE3.md).

La compilación para Opal reserva 16 KiB de recepción y 16 KiB de envío por socket TCP. El resto de las compilaciones conserva 64 KiB por sentido de forma predeterminada. Esta elección limita la ventana TCP y puede reducir el caudal en redes de alta latencia. El ejecutable opal-probe sigue siendo una prueba de conexión saliente. Los programas de carga solo se usan dentro de la VM.

La [fase 4](gateway/README.md) añade el gateway IPv4 y la prueba de cierre de tráfico en una VM aislada.

La [fase 5](openwrt/README.md) empaqueta el cliente IPv4 para GL.iNet 4.8.5 con procd, fw3 y rollback.

La [fase 6](official/README.md) añade `opalctl diagnose`, recuperación tras fallos de DNS y pruebas de resolución TCP y UDP. La autenticación oficial sigue pendiente.

La [fase 7.1](official/actions/README.md) comprueba el canal de control de Tailscale desde una VM MIPS en GitHub Actions antes del registro.

La [fase 7.2](openwrt/README.md) permite elegir Solo casa, VPN completa o Desactivado. Las rutas privadas se limitan al router de subred y a los prefijos aprobados. Las pruebas de carga usan un cliente oficial de Tailscale con un control Headscale aislado.
