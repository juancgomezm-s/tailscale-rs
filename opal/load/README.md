# Fase 3 · Ensayo de tráfico para Opal

El ensayo ejecuta un cliente MIPS32r2 24Kc con QEMU user y un servidor de eco x86-64 en la misma VM Linux aislada. Son dos identidades de Headscale con claves distintas. El cliente usa la pila de red de tailscale-rs, con conexiones directas WireGuard. La VM no tiene adaptador externo. La interfaz dummy0 proporciona una dirección privada para descubrir los puertos de ambos nodos. El registro local por HTTP se habilita exclusivamente al compilar los binarios de laboratorio. El binario de viaje se genera por separado mediante `opal/build`.

## Reproducción

Partir de una copia Git con los cambios confirmados en HEAD. Usar los requisitos del [laboratorio de registro](../README.md), Python 3, un compilador C nativo y un kernel Linux con soporte de módulos. Exportar KERNEL, HEADSCALE y EXAMPLE como en la fase anterior. Exportar también DUMMY_KO con la ruta absoluta al módulo dummy.ko descomprimido del mismo kernel. Ejecutar desde la raíz con el nightly indicado en el README.

```bash
set -o pipefail
export RUSTUP_TOOLCHAIN=nightly-2026-12-15
./opal/lab/run load-base | tee base.log
./opal/lab/run load | tee opal.log
python3 opal/load/check.py base.log
python3 opal/load/check.py opal.log
```

El modo load-base conserva los búferes de TCP de 64 KiB por sentido. El modo load activa 16 KiB por sentido solo en el cliente. El servidor conserva su configuración en las dos ejecuciones. Ambos modos incluyen el arreglo de las consultas Netlink y el descubrimiento de una ruta directa cuando falta DERP. Cada ejecución crea un sistema de archivos temporal y lo retira al salir.

## Carga y controles

- El primer intercambio TCP comprueba que el túnel puede devolver cuatro bytes conocidos.
- Cada ronda abre simultáneamente 1, 5, 10 o 20 sesiones lógicas en el mismo cliente. Una barrera impide transferir antes de tener todas las conexiones abiertas. Cada sesión mantiene un flujo TCP y un socket UDP.
- Cada sesión envía ocho bloques TCP de 1024 bytes y ocho datagramas de 384 bytes, con respuesta de eco. El cliente verifica el contenido y también valida el origen de UDP. Admite hasta dos reintentos por datagrama y los contabiliza. El protocolo alterna mensajes y respuestas, por lo que no mide caudal de saturación.
- Tras tres rondas consecutivas de 20 sesiones, la VM desactiva dummy0 y lo durante seis segundos y vuelve a activarlas. El mismo proceso intenta una sesión nueva. Esto prueba recuperación al abrir otra conexión, no la continuidad de un flujo TCP existente ni el paso de una WiFi real a otra.
- El verificador exige cero swap, siete rondas completas, las siete barreras, comprobación de registro y confirmación del corte. La salida incluye marcas de tiempo en segundos de actividad de la VM y memoria en KiB.

## Lectura de la memoria

Se lee /proc/PID/smaps aproximadamente cada 250 ms más el costo del muestreo. QEMU coloca las páginas del invitado MIPS en la ventana de 4 GiB que comienza en 0x100000000. Se suma el RSS de esa ventana y se distingue la parte respaldada por el ejecutable. El resto del RSS del proceso incluye el traductor dinámico de QEMU. La VM dispone de 768 MiB para alojar también Headscale, el servidor y el emulador. La prueba mide el presupuesto del cliente por separado. No mide la RAM libre del router, los búferes del kernel ni el gasto de reenviar paquetes de la LAN.

El máximo muestreado puede omitir picos breves. El reposo inicial se registra después del primer eco. Las pausas posteriores incluyen los recursos de conexiones recién cerradas. La tendencia tras varias rondas sirve para detectar problemas iniciales. Para descartar fugas se requiere una prueba prolongada.
