# Opal · Resultados de la fase 2

## Ejecutable de viaje

| Medida | Bytes |
|---|---:|
| Original, commit 35b3ac2 | 10 178 948 |
| Perfil optimizado antes de retirar metadatos | 6 882 212 |
| Ejecutable estático final | 6 381 236 |

La reducción total es del 37.31 %. Se verificaron ELF MIPS32r2 little-endian, ABI de punto flotante por software, ausencia de intérprete y bibliotecas dinámicas, inicio bajo QEMU 24Kc y rechazo de destinos incorrectos. También se comprobó que rechaza directorios accesibles a otros usuarios y que conserva intacta una identidad corrupta.

SHA-256 del ejecutable final de esta compilación

`28eec2d4a629447b074a49a5daf23a90de048b98b5f1597ea823747fd6f66fd0`

## Registro y memoria

El laboratorio empleó Linux Debian 6.12.117 en una VM x86-64 sin interfaz externa con Headscale 0.29.8 y QEMU 10.0.13 en modo usuario MIPS 24Kc. La VM de 768 MiB alojó servidor, sistema operativo y emulador. La variante de laboratorio usó el servidor local de prueba, sin claves del usuario. El servidor aprobó un nodo, lo vio conectado y le asignó 100.64.0.1. Tras terminar el proceso y lanzarlo de nuevo en la misma VM obtuvo la misma IP sin otra aprobación. El archivo de identidad tenía modo 0600.

La RAM es el máximo observado al muestrear smaps aproximadamente cada 250 ms, más el costo de la lectura. Se sumó el RSS de los mapeos de la ventana MIPS de 4 GiB en la base 0x100000000 de QEMU. Se incluyen páginas de código. El RSS total del proceso también incluye la traducción de instrucciones y las estructuras internas del emulador. El muestreo puede perder picos breves. Se compararon perfiles de compilación usando el mismo código de prueba y una identidad nueva por VM.

| Perfil | Etapa | Muestras | MIPS (KiB) | Archivo (KiB) | Otras páginas MIPS (KiB) | Total con QEMU en la muestra (KiB) |
|---|---|---:|---:|---:|---:|---:|
| Anterior | Registro | 74 | 8008 | 7556 | 452 | 46848 |
| Anterior | Reinicio | 107 | 8012 | 7556 | 456 | 46800 |
| Optimizado | Registro | 77 | 6380 | 5924 | 456 | 41876 |
| Optimizado | Reinicio | 96 | 6376 | 5924 | 452 | 39816 |
| Repetición optimizada | Registro | 73 | 6380 | 5924 | 456 | 41960 |
| Repetición optimizada | Reinicio | 92 | 6376 | 5924 | 452 | 41912 |

El pico del registro bajó un 20.3 %. La reducción proviene de páginas respaldadas por el ejecutable. Las demás páginas se mantuvieron cerca de 450 KiB. No se demostró una reducción del heap.

Los datos llegan hasta un segundo después de obtener la IP. El destino TCP de laboratorio no tenía servidor. No se midieron transferencia, NAT, DERP, rendimiento sostenido, salida por casa ni consumo del firmware. Quedan pendientes la cuenta oficial, el equipo físico y la prueba de 24 horas sin USB ni swap.

## Rust y C++

Se compilaron dos funciones aisladas bajo la ABI C con rustc nightly 995a63205 y Zig 0.13.0 como compilador de C++, optimizando el tamaño. Cada implementación pasó 262 144 verificaciones de dirección y puerto y 65 553 de lectura de MTU en atributos Netlink. El lector es un prototipo reducido, no cubre todos los mensajes de Netlink.

| Función | Rust | C++ |
|---|---:|---:|
| Validar destino | 28 B | 32 B |
| Leer MTU | 160 B | 160 B |
| Tiempo mediano de CPU de dos millones de lecturas | 58.673 ms | 51.951 ms |

El tiempo corresponde al proceso emulado. Se alternó el orden en cuatro ejecuciones de cinco series por lenguaje. Los intervalos se solaparon (Rust de 52.007 a 92.769 ms, C++ de 48.672 a 69.714 ms). El resultado combina diferencias de compilador y lenguaje. No se puede extrapolar al túnel. Mantener Rust simplifica la compilación. Antes de introducir C++ conviene perfilar el manejo de mensajes Netlink en el router y revisar cuánto código genérico se podría omitir sin perder detección de cambios de red.
