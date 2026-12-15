# Fase 4 · Gateway IPv4 de laboratorio

El proceso Linux usa la identidad del dispositivo y la ruta IPv4 por defecto que el control autorizó al nodo indicado con `--via`. Solo permite rutas de host de los demás peers. El modo `--exit` anuncia las dos rutas por defecto que se usan para identificar un Exit Node. El transporte implementado aquí solo pasa IPv4. Mantener este proveedor en la red aislada de prueba, ya que otros clientes podrían intentar usarlo para IPv6.

## Límites de uso

Prototipo experimental. Las reglas presuponen máquinas dedicadas, interfaces y direcciones fijas. La política de reenvío descarta por defecto. Aplicarla sin adaptar al firmware podría cortar el acceso. Antes de un piloto físico hay que comprobar ABI, TUN, iproute2, firewall, nombres de bridges, offload, espacio libre y RAM con WiFi activo. El firmware podría requerir una adaptación a iptables. Falta validar la interoperabilidad con el servicio oficial y un Exit Node doméstico, así como la ruta por DERP.

El bloqueo cubre tráfico reenviado de lan0 y wifi0. El propio router mantiene su salida para control y transporte. Se descarta DNS de los clientes al router en el puerto 53. DHCP debe entregar un resolvedor IPv4 externo que viaje por el túnel. Los servicios proxy locales y la administración del router necesitan una política propia. No se cifra el enlace cliente-router con este componente. No se modifica la configuración de radio.

## Compilar y comprobar

Con las herramientas de [compilación del Opal](../README.md), desde la raíz del fork se ejecutan ambos comandos.

```sh
./opal/gateway/build
./opal/gateway/test
```

Se generan opal-gateway.static y opal-tun en target/mipsel-unknown-linux-musl/opal. El lanzador C abre opal0 en modo TUN sin cabecera PI y ejecuta el programa pasando el descriptor por stdin. No instalarlo setuid. La aplicación exige OPAL_STATE_DIR absoluto y privado (0700) en almacenamiento interno. La autorización se muestra en stderr y debe tratarse como privada. El binario normal conserva el servidor HTTPS predeterminado. Los archivos de pruebas con descubrimiento HTTP jamás se distribuyen.

## Repetir la prueba

En Linux amd64 con BusyBox y qemu-mipsel estáticos, gcc con libc estática, iproute2, nftables, kmod, xz, cpio y QEMU system, preparar las variables de [la VM](../lab/run). KERNEL es la imagen de arranque, HEADSCALE el ejecutable 0.29.8 y EXAMPLE su config-example.yaml. KVER debe coincidir con el árbol lib/modules del kernel, con módulos .ko o .ko.xz. MODROOT es el directorio que contiene lib/modules, por defecto /. Se usa el último commit en un directorio temporal.

```sh
./opal/lab/run gateway
```

La VM arranca sin NIC física. La red 10.77.0.0/24 transporta Headscale y WireGuard. Dos namespaces de clientes conectados por veth simulan LAN (192.168.8.0/24) y WiFi (192.168.9.0/24). El cliente MIPS emulado sobre 24Kc usa 100.64.0.2 y el proveedor x86-64 usa 100.64.0.1. Ambos residen en el mismo kernel Linux de laboratorio.

1. El firewall se carga antes de habilitar forwarding. La tabla 104 se selecciona por interfaz de entrada. El router enmascara al entrar en opal0 y el Exit Node vuelve a traducir la dirección al salir por out0.
2. El servidor 198.18.0.10 devuelve el origen observado con cada bloque de 1024 bytes. Se verifica el contenido y se distingue la WAN directa 192.0.2.1 de la salida 203.0.113.2. Se lanzan cinco flujos por protocolo y red, con 32 intercambios por flujo.
3. Se interrumpe el enlace exterior del Exit Node y después se mata el proceso MIPS. En ambas pruebas los clientes deben quedar bloqueados mientras el router conserva la WAN. Se relanza el cliente con su identidad anterior y se vuelve a comprobar la salida. El laboratorio hace el relanzamiento explícitamente.
4. check.py evalúa los contadores de nft, la recepción en WAN, la integridad de las sesiones y la memoria. La lectura periódica de smaps suma las páginas residentes en el rango del invitado MIPS con base 0x100000000. Incluye código y datos. Excluye el emulador, kernel, buffers de red, conntrack y demás servicios. Puede omitir picos entre muestras. Los 768 MiB de la VM alojan el laboratorio completo. No representan la memoria disponible en el Opal.

La interfaz usa MTU 1280, MSS TCP máximo 1240 y cola de transmisión de 128 paquetes. Las colas Rust de entrada y salida de la interfaz admiten 32 lotes cada una. La lectura espera cuando se llena la cola y la escritura hacia el TUN descarta lotes ante saturación para no bloquear el plano de datos. Otros canales internos de la biblioteca siguen sin límite global. Las cifras de la prueba son mediciones de una carga definida, no una garantía ante saturación continua.

## Resultado del 15 de diciembre de 2026

La versión final del laboratorio completó 10 sesiones TCP y 10 UDP con 640 intercambios y cero reintentos de aplicación. En la primera prueba MIPS solo completaron 5 de 10 flujos UDP sin reintento. Se amplió la cola de transmisión del kernel de 32 a 128 paquetes, se limitaron las colas Rust y se midieron los reintentos. Dos pasadas posteriores completaron los 20 flujos sin reintentos. La prueba no aísla el efecto individual de cada cambio.

Se observaron dos bloqueos de DNS local, dos de IPv6 y seis de reenvío directo tras perder el TUN. Ningún paquete de las subredes de clientes llegó al observador directo. Hubo pérdida durante el descubrimiento inicial y la reconexión. Tras el relanzamiento volvió a pasar IPv4 por el Exit Node sin nueva aprobación.

| Etapa | Muestras | RSS MIPS máximo estimado en KiB |
|---|---:|---:|
| Arranque | 76 | 6400 |
| Reposo | 18 | 6412 |
| Descubrimiento | 44 | 6492 |
| Carga | 74 | 6528 |
| Después de carga | 27 | 6512 |

El binario normal pesa 6 448 968 bytes y el lanzador 31 528 bytes. Ambos son estáticos. Las pruebas de red utilizaron el lanzador nativo antes de qemu-mipsel y una compilación de laboratorio de 6 448 584 bytes con descubrimiento HTTP exclusivamente para Headscale local. Se comprobaron por separado el formato ELF de los dos ejecutables MIPS normales y seis casos negativos del programa principal.
