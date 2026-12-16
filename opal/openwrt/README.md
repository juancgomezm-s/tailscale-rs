# Fase 7.4 · Opal GL-SFT1200 con GL.iNet 4.8.5

**Paquete piloto 0.7.4-1.** El cliente del Opal traduce el origen de las conexiones al entrar en el túnel. Desde Tailscale se ve la identidad del Opal. El NAS y la laptop personal conservan sus propios permisos y credenciales. Limita el acceso a la WiFi principal a equipos de confianza. No se ha probado el hardware físico ni se ha registrado el router en una cuenta personal.

## Modos de operación

| Comando | Destinos domésticos desde br-lan | Internet IPv4 de ambos puentes | Si se detiene el túnel |
|---|---|---|---|
| `opalctl home PEER` | Solo la IPv4 Tailscale de un equipo | WAN de viaje y DNS habitual | Se bloquean los destinos privados. Internet sigue por la WAN |
| `opalctl home ROUTER CIDR...` | Router de subred y redes autorizadas | WAN de viaje y DNS habitual | Los destinos privados quedan bloqueados. Internet sigue por la WAN |
| `opalctl full EXIT DNS ROUTER CIDR...` | Los mismos destinos | Exit Node y DNS indicado | Se bloquea el reenvío a Internet y a casa |
| `opalctl disable` | Sin rutas de este cliente | Política original de GL.iNet | Sin protección del paquete |

El perfil inicial es Desactivado. Para cambiar entre modos activos se exige desactivar primero. **Durante ese intervalo se restablece la WAN normal.** Desconecta antes los clientes si necesitas evitar que salgan directamente. Detener el servicio con `/etc/init.d/opal-rs stop` conserva las protecciones del perfil. El comando anterior `opalctl enable EXIT DNS` sigue disponible para VPN completa sin subredes.

Para llegar a un solo equipo que ya ejecuta Tailscale, basta con la dirección IPv4 de ese equipo en tu red de Tailscale y reglas de acceso que permitan el servicio. Este perfil limita el acceso a la IP seleccionada, no a un puerto específico. No necesita un NAS, un router de subred ni un Exit Node. El reenvío y la traducción de direcciones se aplican al tráfico de la red principal. Los invitados permanecen bloqueados para destinos privados.

Para llegar a las direcciones privadas de una LAN, autoriza un router de subred que anuncie los prefijos necesarios. El mismo dispositivo puede servir de Exit Node, o se pueden indicar dos IP de Tailscale diferentes. Para la red principal se admiten la IPv4 de Tailscale del router de subred y entre uno y cuatro prefijos RFC 1918 canónicos y disjuntos. Cada prefijo debe aparecer exactamente en la lista autorizada para ese router. Para limitar el acceso a dos equipos se pueden anunciar y aprobar dos rutas /32 en lugar de toda la LAN. La aprobación de rutas y los permisos de acceso son independientes. No se publica la LAN de viaje.

En ambos perfiles activos se bloquea el reenvío IPv6. Las direcciones privadas y 100.64.0.0/10 no seleccionadas quedan bloqueadas, incluso por la ruta de salida. Invitados en br-guest no pueden acceder a los destinos de casa. La protección cubre tráfico reenviado por el router, incluidos clientes WiFi asociados a esos puentes. No aísla equipos dentro del mismo puente ni cubre proxies locales, dispositivos en otras VLAN o tráfico originado por el propio Opal. Se usan IP explícitas. No hay MagicDNS ni descubrimiento de equipos por difusión.

## Compatibilidad

Se verificó la [imagen oficial del Opal](https://dl.gl-inet.com/router/sft1200) del 25 de noviembre de 2026, SHA-256 del archivo de actualización común `63c0094bef87fdaec4d339d50973ade384286493a5e7244865f18b6f8526907b`. La imagen contiene OpenWrt 18.06 con Linux 4.14.90, paquetes mips_siflower, opkg, procd, fw3, iptables legacy 1.8.2, ip-full y kmod-tun. El paquete exige esa revisión por ser la única analizada. La imagen habilita aceleración por defecto.

- La instalación comprueba el modelo, la revisión, 10 MiB libres en /usr y las sumas de los archivos extraídos. El paquete queda inactivo.
- La activación exige al menos 32 MiB disponibles, cero swap, br-lan, TUN, reenvío IPv4 y aceleración desactivada. Reserva las tablas 5214 y 5215, prioridades 2 y 3 y cadenas OPAL_. Rechaza conflictos y cambios de firewall pendientes. No habilita swap ni necesita USB.
- En VPN completa se redirige DNS convencional TCP y UDP 53 al resolvedor IPv4 público indicado. No utilizar un DNS de la LAN, de la red de viaje o de Tailscale. Solo casa deja el DNS existente sin cambios. Si se consulta un nombre privado, la consulta podría llegar al resolvedor de viaje. Usar direcciones IP.
- La política de los puentes da prioridad al túnel sobre otras reglas de reenvío. No combinar con otro cliente VPN, multi-WAN, aceleración, controles parentales o reglas personalizadas sin revisar su orden y probar el aislamiento. El acceso local de administración no depende del túnel.

## Piloto asistido

Mantener acceso Ethernet y respaldo de configuración. Verificar primero la versión y arquitectura en el equipo. No forzar dependencias ni arquitectura. Usar un equipo de prueba sin clientes de producción y comprobar el hash antes de instalar.

```sh
cat /etc/glversion
opkg print-architecture
df -k /usr
grep -E 'MemAvailable|SwapTotal' /proc/meminfo
cd /tmp
sha256sum -c SHA256SUMS
opkg install ./opal-rs_0.7.4-1_mips_siflower.ipk
opalctl status
opalctl diagnose
```

El diagnóstico no requiere un Exit Node. Si falla, mantener desactivado el paquete. Verificar el reloj, la conexión WAN y la resolución del propio router antes de probar la activación. La dirección DNS indicada en `enable` se aplica a los clientes de los puentes. El propio router necesita resolver el servidor de control antes de tener túnel y usa su configuración normal de DNS. La opción `opal-dns` reintenta con IPv4 si falla la consulta combinada. No cambia el servidor elegido, el nombre TLS ni las autoridades de confianza.

Desactivar manualmente la aceleración de red en GL.iNet y verificar que quedó desactivada. El ajuste se conserva al retirar el paquete. Sustituir todas las direcciones ilustrativas por las propias. Elegir una LAN doméstica que no coincida con las redes del Opal ni con la WAN de viaje. La activación rechaza conflictos detectables en la tabla principal.

Ejemplo de Solo casa con un solo equipo que ya tiene Tailscale. Sustituir la IP de ejemplo por la dirección de ese equipo. No añadir `/32` al comando. Comprobar los permisos del servicio de destino y que la política del equipo de trabajo permita este uso.

```sh
opalctl check
opalctl home 100.64.0.9
opalctl status
```

Ejemplo independiente de Solo casa con dos destinos publicados por el NAS.

```sh
opalctl check
opalctl home 100.64.0.1 192.168.51.10/32 192.168.51.20/32
opalctl status
```

Ejemplo independiente de VPN completa desde el estado desactivado, con el mismo equipo de casa como Exit Node y router de una subred aprobada.

```sh
opalctl full 100.64.0.1 1.1.1.1 100.64.0.1 192.168.51.0/24
opalctl status
```

Si aparece `DNS_WAIT` al arrancar, el gateway espera al DNS en el mismo proceso con pausas de 1, 2, 4, 8, 16 y luego 30 segundos entre intentos. El bloqueo sigue activo. `WAITING` indica que aún falta completar otra etapa. Cuando aparezca AUTH_REQUIRED, ejecutar `opalctl login` en una terminal privada y abrir el enlace en el navegador de un equipo que tenga Internet, por ejemplo el teléfono con datos móviles. No compartir el enlace. La identidad queda en /etc/opal-rs con directorio privado. El enlace temporal se borra después de autorizar. No incluir claves ni /var/run/opal-rs en reportes. El estado TUN confirma la configuración local. Verificar por separado la IP de salida de cada puente, el acceso a casa y el bloqueo esperado al detener el servicio.

## Reversión

Para detener el cliente conservando el bloqueo, usar `/etc/init.d/opal-rs stop`. Para reanudarlo usar `/etc/init.d/opal-rs start`. El arranque automático permanece habilitado. El servicio limita las reapariciones rápidas con procd. Un fallo de activación después de crear la marca active puede dejar la salida bloqueada deliberadamente.

Para volver a la WAN normal y retirar el paquete, seguir esta secuencia.

```sh
opalctl disable
opalctl status
opkg remove opal-rs
```

Así se quitan el arranque, la inclusión propia de fw3, las cadenas, las rutas y los selectores. La desactivación se puede repetir. El archivo de identidad se conserva para no perder el registro. Si se retira el dispositivo definitivamente, revocar su identidad en la administración de la red y eliminar la clave local de forma consciente.

## Registro de la fase 7.3

La [prueba de autorización temporal](https://github.com/juancgomezm-s/tailscale-rs/actions/runs/49809500190) completó el registro interactivo oficial y verificó la IP del nodo en una VM MIPS de 128 MiB. El máximo de las 40 muestras en reposo fue de 7568 KiB y el pico de 8276 KiB, con cero swap. Se usó una variante temporal del gateway sin reenvío. El resultado corresponde al registro. Las mediciones de tráfico anteriores usaron un laboratorio separado.

## Resultados de la fase 7.2 en VM

El 16 de diciembre de 2026 se probaron los tres modos con un router MIPS de 128 MiB, Linux Malta 6.1 y utilidades del firmware GL.iNet 4.8.5. No se conectó almacenamiento USB y el kernel reportó cero swap. En el extremo de casa, un solo equipo anunció la salida y las dos subredes. El tráfico pasó entre dos VM por un enlace privado. Los tres clientes simulados usaron interfaces virtuales.

| Modo | Prueba | Resultado observado |
|---|---|---|
| Solo casa | Dos clientes principales, un invitado y dos redes domésticas | Los clientes principales llegaron a los tres destinos privados. El invitado quedó bloqueado. Los tres salieron por la WAN de viaje. Al detener el túnel, la casa quedó bloqueada y la WAN siguió disponible |
| VPN completa | Los dos puentes usaron el Exit Node. Se retiró y restituyó una ruta | Los clientes principales perdieron acceso a la red retirada. La segunda red y la salida siguieron operativas. Al volver a autorizar se recuperó el acceso con el mismo proceso |
| Desactivado | Doble desactivación, recuperación de la WAN y desinstalación | El firewall volvió a la configuración UCI inicial. Se eliminaron las reglas del paquete y se conservó la identidad |

Los destinos privados fueron `192.168.51.10`, `192.168.51.20` y `172.21.4.20`. También se probó la IP Tailscale del router doméstico. Hubo tres tandas de 20 sesiones, cada una con 10 TCP y 10 UDP. Cada sesión verificó 32 intercambios de 1024 bytes y la dirección de origen tras NAT. Las 60 sesiones terminaron sin reintentos de aplicación. El observador de la WAN no recibió paquetes directos destinados a las subredes privadas, al rango de Tailscale ni al destino de salida del perfil completo.

En VPN completa se verificaron 22 respuestas DNS por UDP y TCP, incluidas respuestas negativas. No hubo tráfico directo al puerto 53 en la WAN observada. Con el servicio detenido se bloquearon cuatro consultas. También se probó la recarga de fw3, el cierre forzado del cliente, el bloqueo de ambos puentes y el reinicio por procd.

| Memoria del proceso MIPS | Solo casa | VPN completa | Presupuesto |
|---|---:|---:|---:|
| RSS máximo muestreado en reposo | 6664 KiB | 6696 KiB | 8192 KiB |
| RSS máximo muestreado bajo carga | 6664 KiB | 6696 KiB | 20480 KiB |
| Pico registrado por el kernel (VmHWM) | 6684 KiB | 6712 KiB | 25600 KiB |

Las cifras corresponden al proceso del túnel. El kernel, los búferes y otros servicios consumen memoria adicional. La prueba de tráfico usó el cliente oficial de Linux 1.106.6 en casa, Headscale 0.29.8 para el registro y una variante MIPS configurada únicamente para ese control de laboratorio. El servidor DERP de la prueba permaneció inaccesible. La revisión 0.7.2-2 corrigió un cierre al intentar contactarlo. Falta comprobar el funcionamiento en una red que solo admita retransmisión.

El [IPK 0.7.2-2 de GitHub Actions](https://github.com/juancgomezm-s/tailscale-rs/actions/runs/49735685251) pesa 2,372,638 bytes. Su SHA-256 es `24b824cbf9fe4a8ceca93ec6a57173354fccc9c54ca34e9a3151a49f072a2935`. En dos arranques MIPS completó DNS, HTTPS y el intercambio Noise con el control oficial, con picos de 4588 y 4608 KiB. El mismo IPK pasó instalación y arranque local sin conexión, bloqueo y reversión. No incluye el control de laboratorio. No se registró ningún nodo en la cuenta personal. Quedan por probar el Opal físico, la radio WiFi y los servicios reales del NAS y de la laptop.

## Resultados de la fase 6 en VM

El ensayo del 15 de diciembre usó la topología de dos máquinas descrita abajo y una tercera ejecución de arranque en frío. En el extremo del Exit Node se usó dnsmasq 2.91 con registros de una zona de prueba. Los clientes de br-lan y br-guest son espacios de nombres conectados por veth. El ensayo no incluye radio WiFi, memoria de flash física ni servicios adicionales del fabricante.

| Caso | Resultado |
|---|---|
| IPK de distribución | 2,368,937 bytes. Ocho archivos con 6,541,278 bytes de contenido. Gateway estático de 6,497,568 bytes |
| Diagnóstico sin DNS | DNS_FAILED. La identidad y la interfaz TUN quedaron sin crear |
| Control local y arranque | DNS_WAIT durante la falla. Recuperación con el mismo PID al aparecer el registro A, con AAAA rechazado. Un registro Headscale y dos reconexiones con la misma IP |
| DNS de clientes | 22 consultas correctas. 16 iniciales, una tras recargar fw3, cuatro tras el reinicio del proceso por procd y una al volver a iniciar el servicio. Incluyen respuestas A y NXDOMAIN, TCP y UDP, tanto al router como a un DNS externo simulado |
| Salida y bloqueo | Las 22 consultas llegaron desde el Exit Node. El observador WAN registró cero paquetes entrantes directos a TCP/UDP 53. Las cuatro consultas con el túnel detenido quedaron bloqueadas |
| Carga | 10 sesiones TCP y 10 UDP con 32 intercambios de 1024 bytes por sesión, sin reintentos de aplicación |
| RSS del gateway | 6628 KiB en reposo, 6636 KiB bajo carga y 6664 KiB de pico entre procesos observados. Límites de 8192, 20480 y 25600 KiB. SwapTotal y VmSwap en cero, sin almacenamiento USB |
| Apagado y reversión | Bloqueo con proceso caído, recuperación, desactivación, restauración del firewall y retirada verificadas |

El primer ensayo de reconexión expuso un bloqueo de dnsmasq en modo de depuración, en el extremo del Exit Node. Con el modo normal de atención TCP por procesos se repitió la secuencia completa y se verificó el retorno de UDP y TCP en ambos puentes. El registro y la carga usan el paquete aislado de Headscale. El IPK normal se probó por separado para instalación, diagnóstico y arranque sin salida. El presupuesto corresponde al proceso MIPS. Falta medir la carga con un mapa real de Tailscale y el hardware del Opal.

SHA-256 del IPK de distribución `73e56223d1f9cad524803a343d3d0e87fcb5f76a4d808dd99bc25c67301e2b7e`.

## Resultados de laboratorio de la fase 5

Se usaron dos VM conectadas exclusivamente por un par de sockets. El router fue una máquina MIPS Malta 24Kf de 128 MiB con Linux 6.1.0-50 y una selección de archivos de usuario de la imagen del Opal, incluidos el gestor de paquetes, procd, UCI, fw3 e iptables. Se simuló el modelo en UCI, dos puentes con veth y el almacenamiento escribible en RAM. El resto de los servicios de GL.iNet y los controladores del SoC y de radio no participaron. La segunda VM x86-64 alojó Headscale 0.29.8, el Exit Node y los servidores de prueba.

| Prueba | Resultado observado |
|---|---|
| Paquete normal | Instalación, verificación de ocho archivos, estado desactivado, comprobaciones previas y retirada |
| Arranque en frío sin uplink | procd inició el binario normal con el perfil ya habilitado, la ruta directa quedó bloqueada y se recuperó al desactivar |
| Variante de laboratorio con control HTTP aislado | Un registro y dos reconexiones con la misma identidad |
| Carga por ambos puentes | 10 TCP y 10 UDP, 32 intercambios de 1024 bytes por sesión, cero reintentos de aplicación |
| Redirección de puerto 53 | Dos intercambios UDP de eco con origen del Exit Node. Falta validar resolución DNS real |
| Recarga de fw3 y caída del proceso | TCP operativo tras recarga, bloqueo en ambos puentes, reinicio por procd y recuperación UDP |
| Observación de WAN | Cero paquetes directos hacia el destino de prueba durante el intervalo protegido |
| Desactivación y retirada | Configuración UCI de firewall idéntica a la inicial, sin reglas propias y acceso directo recuperado |
| RSS del proceso MIPS | 6596 KiB en reposo y 6608 KiB de máximo registrado por Linux. VmSwap y SwapTotal en cero |

El RSS no incluye servicios auxiliares, kernel ni buffers de red. No se midió velocidad física. En la fase 5, la prueba de HTTP/2 del cliente Rust hacia controlplane.tailscale.com falló en la resolución DNS del entorno de compilación. La consulta HTTPS independiente de la clave pública respondió, sin autenticar un dispositivo. El IPK normal conserva HTTPS y la verificación de certificados. La variante local de pruebas no debe instalarse en el router.

## Reproducción

Con las herramientas de [compilación MIPS](../README.md) ejecutar desde la raíz del fork.

```sh
opal/gateway/build
opal/gateway/test
python3 opal/openwrt/package.py
```

La salida se genera en target/mipsel-unknown-linux-musl/opal. Para repetir el laboratorio, usar un checkout limpio, GNU tar, cpio, kmod, xz, gcc estático, BusyBox estático, iproute2, nftables, dnsmasq (2.91 en la VM del Exit Node), qemu-system-mipsel y qemu-system-x86_64. Se necesita también TS_DIR con los ejecutables estáticos tailscale y tailscaled de la versión 1.106.6 para Linux amd64. Exportar rutas absolutas para GL_ROOT (SquashFS de 4.8.5 extraído sin dispositivos), HEADSCALE, EXAMPLE (config-example.yaml de la misma versión), M_KERNEL y X_KERNEL (imágenes de Linux), M_MODROOT y X_MODROOT (raíces con lib/modules e índices de depmod). Las versiones de referencia son 6.1.0-50-4kc-malta y 6.12.117+deb13-amd64. Se pueden indicar M_VERSION y X_VERSION. Ejecutar `opal/openwrt/lab/run`. El script integra los pasos del laboratorio y guarda las consolas en target/opal-vm. El ensayo original ejecutó los pasos por separado. La variante HTTP se construye en una copia temporal de HEAD. El verificador de consolas se puede ejecutar independientemente con `python3 opal/openwrt/lab/check.py PREFIJO` para los archivos .m, .x y .cold.
