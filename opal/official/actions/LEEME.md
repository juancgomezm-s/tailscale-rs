# Opal GL-SFT1200 · Fase 7.4

Paquete experimental para GL.iNet 4.8.5 con arquitectura mips_siflower. Dentro del ZIP, verificar primero el IPK con `sha256sum -c SHA256SUMS`. Consultar el commit de compilación, los hashes y los picos de memoria en Resultados.txt. La versión del paquete es 0.7.4-1. Usar el hash para distinguirlo de otras compilaciones.

El perfil Solo casa admite ahora una única IP de Tailscale, por ejemplo `opalctl home 100.64.0.1`. Sustituirla por la dirección del equipo personal. Solo la red principal podrá acceder al equipo elegido. Los invitados no tendrán esa ruta. Usar `opalctl disable` para volver a la política original.

El diagnóstico se ejecutó en una VM MIPS con 128 MiB y sin swap ni USB. Las marcas DNS_OK, HTTPS_KEY_OK y NOISE_OK indican que se completó la conexión de control con Tailscale. El ensayo termina antes de autorizar una cuenta, solicitar un mapa de red o iniciar el túnel. Falta validar el dispositivo físico. Mantener un acceso alternativo a la red.

Con el paquete instalado e inactivo, `opalctl diagnose` permite repetir el diagnóstico sin cambiar las rutas. No habilitar el túnel para probar la conexión. El modo completo bloquea la salida directa de los clientes, incluso mientras falte autorizar el dispositivo. Solo casa conserva Internet por la WAN y protege los destinos privados. La red de invitados queda sin acceso a casa en ambos modos.

[Instalación y reversión](https://github.com/juancgomezm-s/tailscale-rs/tree/main/opal/openwrt) · [Pruebas de conexión](https://github.com/juancgomezm-s/tailscale-rs/tree/main/opal/official/actions)
