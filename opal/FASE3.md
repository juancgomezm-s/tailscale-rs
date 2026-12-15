# GL-SFT1200 · Carga y reconexión en laboratorio

La prueba comparó dos perfiles del mismo cliente con la misma carga de aplicación y sin swap ni almacenamiento USB. Cada perfil completó siete rondas con dos nodos en total y hasta 20 sesiones simultáneas. Las sesiones comparten un único túnel entre ambos nodos. El procedimiento y los límites de la medición están en el [protocolo](load/README.md).

## RSS atribuido al cliente MIPS

Cada columna indica el tamaño configurado de un búfer TCP por sentido. Los valores del cuerpo son máximos muestreados en KiB. La tercera columna de memoria muestra las páginas del perfil pequeño que no están respaldadas por su ejecutable, en el momento del pico de cada etapa.

| Etapa | 64 KiB | 16 KiB | Otras páginas (16 KiB) |
|---|---:|---:|---:|
| Reposo después del primer eco | 6552 | 6552 | 508 |
| 1 sesión | 6600 | 6600 | 556 |
| 5 sesiones | 6812 | 6796 | 752 |
| 10 sesiones | 7112 | 7108 | 1064 |
| 20 sesiones · primera | 8408 | 7616 | 1572 |
| 20 sesiones · segunda | 8144 | 7812 | 1768 |
| 20 sesiones · tercera | 8160 | 8424 | 2380 |
| 1 sesión durante la recuperación | 7896 | 7164 | 1120 |
| Pausa final | 7388 | 7132 | 1088 |

El máximo global pasó de 8408 a 8424 KiB (16 KiB más, un 0.2 %). La prueba no demostró una reducción de memoria residente. Se eligió el perfil pequeño para acotar la reserva máxima cuando se llenen los búferes. La última muestra de la pausa final fue de 6392 KiB en el perfil pequeño. Para 20 conexiones el espacio teórico reservado para los búferes TCP de envío y recepción pasa de 2560 a 640 KiB. El ahorro de RSS depende de las páginas que se toquen realmente. Se hizo una ejecución MIPS por perfil. No se midió el efecto sobre el caudal de una conexión de alta latencia.

## Tráfico verificado

Por ejecución se verificaron 77 sesiones acumuladas y 616 intercambios de cada protocolo. Los datos útiles por sentido fueron 630 784 bytes TCP y 236 544 bytes UDP, con 1 734 656 bytes sumando ida y retorno. Se excluyen el calentamiento y las cabeceras. Ningún perfil necesitó reintentos UDP a nivel de aplicación. No se midieron retransmisiones TCP. Después de la tercera ronda de 20 se desactivaron las interfaces durante seis segundos. La última conexión se inició durante el corte y respondió después de restaurar el enlace, sin reiniciar el proceso. No se evaluó la continuidad de una sesión ya establecida.

## Cambios que hicieron posible la prueba

- Linux devolvía EBUSY al solicitar el inventario de enlaces, direcciones y rutas en paralelo por un mismo socket Netlink. La siguiente consulta ahora se crea cuando termina la anterior.
- La ausencia de un servidor DERP disponible impedía que el primer paquete activara el descubrimiento del camino directo. Las rutas autorizadas de WireGuard se conservan mientras se busca el transporte. Sin un transporte válido no se envían paquetes en claro.
- El perfil de viaje usa búferes TCP de 16 KiB por sentido. Los demás perfiles conservan el valor predeterminado.

## Alcance del binario

El archivo opal-probe de viaje tiene 6380852 bytes. Se validaron su arquitectura, el enlace estático, el arranque y los controles de entrada. Su SHA-256 es `3b4058280975cb45be602083484d60c1c693fb41cd0993fc1e5b1ea7c45d6e21`.

La carga se ejecutó con opal-load, que incluye las mismas piezas de red y un controlador de pruebas con Headscale local. El binario de viaje usa el servidor oficial y no lleva esa configuración local. Quedan por probar la cuenta de Tailscale, el router físico, el reenvío de la LAN, la salida por casa y el comportamiento sostenido durante 24 horas.
