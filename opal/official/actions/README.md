# Fases 7.1 y 7.2 · Canal de control oficial

[Ejecutar en GitHub Actions](https://github.com/juancgomezm-s/tailscale-rs/actions/workflows/opal-control.yml) sobre `main`. El flujo requiere Actions habilitado en el fork y acceso de lectura al contenido. No requiere secretos, claves de la red ni acceso al router. Los resultados se muestran en el registro del trabajo.

El runner Ubuntu reconstruye el IPK desde el código del commit con Cargo.lock, Rust nightly del 15 de diciembre de 2026 y Zig 0.13.0. Imprime los hashes SHA-256 del IPK y del ejecutable. El empacado y la compilación ocurren fuera de la VM MIPS. Para repetir con el paquete original de la fase 6, ejecutar en Linux x86-64 con Bash, Python 3, pip, curl, binutils, dpkg, cpio, gzip y qemu-system-mips.

```sh
opal/official/actions/run /ruta/opal-rs_0.6.0-1_mips_siflower.ipk
```

La prueba extrae el ejecutable de distribución y ejecuta `--diagnose` en QEMU Malta 24Kf de 128 MiB, Linux 6.1 y BusyBox de Debian MIPS. Usa initramfs, una NIC e1000 y DNS de la red de QEMU. No conecta almacenamiento USB, discos, proxy, CA adicional ni swap. Rechaza las variantes del laboratorio anterior. No se registra ningún nodo.

| Evidencia exigida | Significado |
|---|---|
| DNS_OK | El invitado resolvió el servidor oficial |
| HTTPS_KEY_OK | La clave pública se recibió por HTTPS con verificación TLS |
| NOISE_OK | El cliente completó TS2021 y Noise |
| WAIT4_KiB | Pico del proceso MIPS informado por el kernel al terminar |
| SAMPLED_HWM_KiB | Máximo de VmHWM muestreado cada 50 ms en el invitado |
| PROCESS_SWAP_KiB y SWAP_KiB | Ambos deben ser cero |
| DIAGNOSTIC_RC y GUEST_RC | Ambos deben ser cero |

El flujo inicia dos VM sucesivas con el mismo ejecutable. El verificador exige las tres marcas de conexión en ese orden y un pico de hasta 8192 KiB para el diagnóstico. Un reinicio del invitado, una consola incompleta o una respuesta HTTP sin Noise no cuentan como éxito. El valor de `wait4` ya está expresado en KiB. El BusyBox 1.35 de esta imagen multiplicó ese valor por cuatro al usar `time -v`, por lo que se mide directamente.

Solo si los dos arranques pasan, el flujo conserva el IPK probado, su suma SHA-256 y las mediciones como artefacto durante 14 días. Dos compilaciones con la misma versión pueden producir hashes distintos.

El ensayo abarca el establecimiento de la conexión. Validar el acceso a una cuenta requiere una autorización posterior fuera de los registros públicos. El consumo bajo carga y el pico del gateway completo se midieron en el [laboratorio de enrutamiento](../../openwrt/README.md) con Headscale. El consumo del emulador en el host no representa el del gateway.
