# Fase 6 · Opal GL-SFT1200 con GL.iNet 4.8.5

**Paquete piloto para pruebas con acceso local al router.** No se ha conectado una cuenta real de Tailscale ni se ha probado el hardware físico. El paquete instala un cliente IPv4 que selecciona un Exit Node ya autorizado. El otro extremo debe estar disponible en la misma red privada. La identidad nueva requiere aprobación.

La versión 0.6.0-1 incorpora recuperación de DNS al arrancar y `opalctl diagnose`. [Resultados contra Tailscale y prueba sin instalar](../official/README.md). El acceso oficial sigue pendiente de validación. Conservar un acceso de administración independiente del túnel.

## Compatibilidad

Se verificó la [imagen oficial del Opal](https://dl.gl-inet.com/router/sft1200) del 25 de noviembre de 2026, SHA-256 del archivo de actualización común `63c0094bef87fdaec4d339d50973ade384286493a5e7244865f18b6f8526907b`. La imagen contiene OpenWrt 18.06 con Linux 4.14.90, paquetes mips_siflower, opkg, procd, fw3, iptables legacy 1.8.2, ip-full y kmod-tun. El paquete exige esa revisión por ser la única analizada. La imagen habilita aceleración por defecto.

- La instalación comprueba el modelo, la revisión, 10 MiB libres en /usr y las sumas de los archivos extraídos. El paquete queda inactivo.
- La activación exige al menos 32 MiB disponibles, cero swap, br-lan, TUN, reenvío IPv4 y aceleración desactivada. Reserva la tabla 5214, prioridades 2 y 3 y cadenas OPAL_. Rechaza conflictos y cambios de firewall pendientes. No habilita swap ni necesita USB.
- El alcance son los clientes detrás de br-lan y br-guest. Incluye WiFi si está en esos puentes. El tráfico del propio router, otras VLAN y los proxies locales quedan fuera. Se bloquea el reenvío IPv6 y el acceso directo de clientes a 100.64.0.0/10. Se redirige DNS convencional TCP y UDP 53 al resolvedor IPv4 indicado. Elegir uno alcanzable por el Exit Node y fuera de las redes locales. Puede dejar de funcionar la resolución de nombres locales.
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
opkg install ./opal-rs_0.6.0-1_mips_siflower.ipk
opalctl status
opalctl diagnose
```

El diagnóstico no requiere un Exit Node. Si falla, mantener desactivado el paquete. Verificar el reloj, la conexión WAN y la resolución del propio router antes de probar la activación. La dirección DNS indicada en `enable` se aplica a los clientes de los puentes. El propio router necesita resolver el servidor de control antes de tener túnel y usa su configuración normal de DNS. La opción `opal-dns` reintenta con IPv4 si falla la consulta combinada. No cambia el servidor elegido, el nombre TLS ni las autoridades de confianza.

Desactivar la aceleración de red en GL.iNet y comprobar que ya no esté activa. Este ajuste es manual y se conserva al quitar el paquete. Antes de activar debe existir un Exit Node aprobado. El ejemplo usa direcciones ilustrativas. Reemplazar ambas. La activación bloquea la salida directa de los clientes incluso mientras se espera autorización.

```sh
opalctl check
opalctl enable 100.64.0.1 1.1.1.1
opalctl status
```

Si aparece `DNS_WAIT` al arrancar, el gateway espera al DNS en el mismo proceso con pausas de 1, 2, 4, 8, 16 y luego 30 segundos entre intentos. El bloqueo sigue activo. `WAITING` indica que aún falta completar otra etapa. Cuando aparezca AUTH_REQUIRED, ejecutar `opalctl login` en una terminal privada y abrir el enlace en el navegador de un equipo que tenga Internet, por ejemplo el teléfono con datos móviles. No compartir el enlace. La identidad queda en /etc/opal-rs con directorio privado. El enlace temporal se borra después de autorizar. No incluir claves ni /var/run/opal-rs en reportes. El estado TUN confirma la configuración local. Verificar aparte la IP pública desde cada puente y la ausencia de salida con la VPN caída.

## Reversión

Para detener el cliente conservando el bloqueo, usar `/etc/init.d/opal-rs stop`. Para reanudarlo usar `/etc/init.d/opal-rs start`. El arranque automático permanece habilitado. El servicio limita las reapariciones rápidas con procd. Un fallo de activación después de crear la marca active puede dejar la salida bloqueada deliberadamente.

Para volver a la WAN normal y retirar el paquete, seguir esta secuencia.

```sh
opalctl disable
opalctl status
opkg remove opal-rs
```

Así se quitan el arranque, la inclusión propia de fw3, las cadenas, las rutas y los selectores. La desactivación se puede repetir. El archivo de identidad se conserva para no perder el registro. Si se retira el dispositivo definitivamente, revocar su identidad en la administración de la red y eliminar la clave local de forma consciente.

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

La salida se genera en target/mipsel-unknown-linux-musl/opal. Para repetir el laboratorio, usar un checkout limpio, GNU tar, cpio, kmod, xz, gcc estático, BusyBox estático, iproute2, nftables, dnsmasq (2.91 en la VM del Exit Node), qemu-system-mipsel y qemu-system-x86_64. Exportar rutas absolutas para GL_ROOT (SquashFS de 4.8.5 extraído sin dispositivos), HEADSCALE, EXAMPLE (config-example.yaml de la misma versión), M_KERNEL y X_KERNEL (imágenes de Linux), M_MODROOT y X_MODROOT (raíces con lib/modules e índices de depmod). Las versiones de referencia son 6.1.0-50-4kc-malta y 6.12.117+deb13-amd64. Se pueden indicar M_VERSION y X_VERSION. Ejecutar `opal/openwrt/lab/run`. El script integra los pasos del laboratorio y guarda las consolas en target/opal-vm. El ensayo original ejecutó los pasos por separado. La variante HTTP se construye en una copia temporal de HEAD. El verificador de consolas se puede ejecutar independientemente con `python3 opal/openwrt/lab/check.py PREFIJO` para los archivos .m, .x y .cold.
