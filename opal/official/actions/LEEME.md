# Opal GL-SFT1200 · Fase 7.1

Paquete experimental para GL.iNet 4.8.5 con arquitectura mips_siflower. Dentro del ZIP, verificar primero el IPK con `sha256sum -c SHA256SUMS`. Consultar el commit de compilación, los hashes y los picos de memoria en Resultados.txt. El número de versión del paquete sigue siendo 0.6.0-1. Usar el hash para distinguirlo de otras compilaciones.

El diagnóstico se ejecutó en una VM MIPS con 128 MiB y sin swap ni USB. Las marcas DNS_OK, HTTPS_KEY_OK y NOISE_OK indican que se completó la conexión de control con Tailscale. El ensayo termina antes de autorizar una cuenta, solicitar un mapa de red o iniciar el túnel. Falta validar el dispositivo físico. Mantener un acceso alternativo a la red.

Con el paquete instalado e inactivo, `opalctl diagnose` permite repetir el diagnóstico sin cambiar las rutas. No habilitar el túnel para probar la conexión. La activación bloquea la salida directa de los clientes, incluso mientras falte autorizar el dispositivo.

[Instalación y reversión](https://github.com/juancgomezm-s/tailscale-rs/tree/main/opal/openwrt) · [Pruebas de conexión](https://github.com/juancgomezm-s/tailscale-rs/tree/main/opal/official/actions)
