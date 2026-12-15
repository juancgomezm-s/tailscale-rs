# Prueba del control oficial desde una VM

## Diagnóstico directo

Con el servicio inactivo, `opalctl diagnose` ejecuta el mismo cliente instalado sin crear una interfaz, modificar rutas, leer la identidad guardada ni registrar un nodo. Genera claves desechables en RAM. No usa la configuración de proxy del laboratorio. También se puede probar el binario del IPK verificado sin instalarlo ni conectar el router, desde Linux con GNU tar, timeout y qemu-user.

```sh
opal/official/direct opal-rs_0.6.0-1_mips_siflower.ipk
```

| Última marca | Interpretación |
|---|---|
| `DNS_FAILED` | No se pudo resolver el nombre del control con el resolvedor del sistema |
| `DNS_OK` | Hay dirección. Si sigue `CONTROL_KEY_FAILED`, revisar conectividad HTTPS, hora, certificado y respuesta de clave |
| `HTTPS_KEY_OK` | Se interpretó la clave pública de control. El cliente todavía necesita abrir TS2021 y negociar Noise |
| `CONTROL_HANDSHAKE_FAILED` | Falló el establecimiento de la conexión de control. Esa etapa vuelve a consultar la clave |
| `CONTROL_TIMEOUT` | Se agotó el tiempo del diagnóstico |
| `NOISE_OK` | El cliente completó la conexión de control. El diagnóstico termina antes del registro |

Para validar una cuenta hacen falta el registro interactivo, la aprobación del propietario de la red y la asignación de dirección. En el paquete, el enlace privado solo se muestra con `opalctl login` cuando el servicio ya está en `AUTH_REQUIRED`. No guardarlo en un reporte. No habilitar el servicio en una red en uso solo para probar la conexión.

## Laboratorio con proxy obligatorio

La VM de trabajo no tiene resolución pública directa para el binario. El arnés usa una copia temporal del código, el proxy HTTP configurado por el entorno y su CA. Solo permite CONNECT hacia controlplane.tailscale.com por el puerto 443. Verifica TLS con el nombre original. El IPK de distribución no incluye estas modificaciones, certificados ni variables de laboratorio.

Se usó QEMU Malta con 128 MiB y el dnsmasq 2.80 de GL.iNet. El nombre de prueba del proxy tiene un registro A válido y recibe REFUSED para AAAA. Antes de la corrección, musl descartaba el resultado combinado. El cliente nuevo reintenta la consulta con AF_INET y el mismo resolvedor. El proxy resuelve el nombre público. No se fijan direcciones de Tailscale.

Requiere los insumos MIPS y las herramientas descritas en [la guía del paquete](../openwrt/README.md), QEMU con SLIRP, `HTTPS_PROXY` en forma de URL HTTP sin usuario ni contraseña y `CODEX_PROXY_CERT` con la ruta del PEM de confianza de ese entorno. Desde un checkout limpio, ejecutar `opal/official/run`. Se emplea el código de HEAD. La prueba devuelve un código distinto de cero si falta completar el registro, incluso si ya hay una autorización pendiente. No acepta claves de usuario, no muestra enlaces de acceso y no guarda la identidad.

Para repetir la comparación independiente se necesita el mismo proxy, BusyBox estático y los insumos X_KERNEL, X_MODROOT, QEMU_ROM y X_BIOS de la VM amd64. Usar el [archivo oficial de Linux amd64](https://pkgs.tailscale.com/stable/tailscale_1.106.6_amd64.tgz). El script verifica su hash. Una salida favorable de esta comparación solo indica que el cliente oficial alcanzó la solicitud de autorización.

```sh
opal/official/compare-go tailscale_1.106.6_amd64.tgz
```

## Evidencia del 15 de diciembre de 2026

| Prueba | Resultado |
|---|---|
| IPK directo desde qemu-user en la máquina de trabajo | DNS_FAILED |
| Rust x86-64 con proxy configurado en el arnés | HTTP/2 200. La prueba independiente de control recibió 403 al solicitar el cambio de protocolo |
| Sonda MIPS con DNS local, AAAA rechazado y proxy | LAB_ENDPOINT_OK, CONTROL_KEY_OK, TS2021_STATUS 403, CONTROL_FAILED. Picos de 2096 y 2108 KiB en dos corridas, VmSwap de 0 KiB |
| Tailscale oficial 1.106.6 Linux amd64 en otra VM con la misma salida | CONNECT 200. El registro devolvió 403 en las variantes HTTPS y PQ-HTTPS. Sin enlace de autorización |

Se verificó el archivo oficial `tailscale_1.106.6_amd64.tgz` contra su [SHA-256](https://pkgs.tailscale.com/stable/tailscale_1.106.6_amd64.tgz.sha256) antes de la comparación. Se ejecutó tailscaled en modo de usuario, con estado efímero en memoria y envío de logs desactivado. La VM de comparación x86-64 tuvo 512 MiB y no forma parte del presupuesto del router.

La respuesta 403 no identifica por sí sola qué sistema la generó. La coincidencia entre ambos clientes señala la ruta compartida como posible causa. Falta repetir la prueba en una red que permita TS2021. El registro con Headscale se limita al laboratorio aislado.
