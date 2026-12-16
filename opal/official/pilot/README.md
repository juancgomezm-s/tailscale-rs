# Opal 7.3 · Alta temporal en Tailscale

Esta prueba arranca una VM MIPS de 128 MiB en GitHub Actions, con red de usuario de QEMU, sin disco, USB ni swap. Requiere aprobación interactiva. El invitado solicita el nombre `opal-vm-73` y el indicador de nodo efímero. Comprueba el estado final en la consola de dispositivos. Si el nodo sigue registrado después de la prueba, se puede retirar desde allí.

La prueba usa una compilación temporal del gateway. El IPK de distribución se conserva sin cambios. La VM mantiene la identidad en RAM, deshabilita el reenvío, no anuncia rutas, no instala una salida por otro equipo ni prueba direcciones de la LAN. El piloto comprueba el intercambio con el servicio oficial, la aprobación, la IPv4 asignada, el mapa del nodo y su estabilidad. Validar la conectividad con destinos personales requiere una prueba adicional con los destinos identificados.

El invitado espera hasta unos 25 minutos para iniciar la medición. El enlace tiene su propia vigencia. La prueba concede al nodo otros 50 segundos para verificar su estabilidad aun si se aprueba al final de la espera. El registro público muestra únicamente el resultado y cifras de memoria. Dos indicadores privados y cifrados informan si el mapa final ofreció alguna ruta IPv4 RFC 1918 o una salida IPv4. La presencia de una ruta no demuestra conectividad con un servicio de casa.

## Ejecución privada

En una terminal local con Python 3 y cryptography, crear una clave de recepción de un solo uso en una carpeta privada fuera del repositorio. Solo el valor público impreso se proporciona al flujo. Las credenciales de Tailscale nunca son entradas del trabajo.

```sh
umask 077
dir=$(mktemp -d)
python3 -B opal/official/pilot/local.py new "$dir/recipient"
```

En el fork, lanzar el flujo Opal 7.3 de main con el destinatario público. Un push que modifica este piloto en main también puede iniciarlo mediante el pie de commit `Opal-Recipient` con dicho valor público. Para repetir la prueba usar una clave nueva. Los demás cambios no solicitan autorización.

Desde el trabajo del commit esperado descargar el artefacto de solicitud cuando aparezca y extraer `request.enc` en esa carpeta. Tomar el SHA completo del commit y el identificador numérico del trabajo de Actions (run ID). Definirlos en SHA y RUN. Desde la terminal privada, ejecutar lo siguiente.

```sh
python3 -B opal/official/pilot/local.py request "$dir/recipient" "$SHA" "$RUN" "$dir/request.enc"
```

Abrir el enlace en el dispositivo del titular y verificar el nombre de la VM y la red personal antes de autorizar. El enlace es temporal. La prueba se apaga al terminar o al agotarse el plazo. Si se requiere una segunda aprobación del administrador, completarla mientras la prueba siga activa.

Al terminar, extraer `result.enc` del artefacto de mediciones en la misma carpeta y ejecutar lo siguiente.

```sh
python3 -B opal/official/pilot/local.py result "$dir/recipient" "$SHA" "$RUN" "$dir/result.enc"
```

La solicitud y las mediciones están cifradas para el destinatario con X25519, HKDF-SHA256 y AES-GCM y se vinculan al commit y al identificador de ejecución. Comprobar la procedencia de los artefactos en el propio trabajo. Las claves del nodo no salen del invitado. Los valores de memoria se expresan en KiB. `pass` requiere la asignación de IPv4, comprobaciones sucesivas del mismo nodo, al menos 30 muestras de reposo dentro de 8192 KiB, pico de hasta 25600 KiB y cero swap. Eliminar la clave local al terminar. No guardar enlaces, claves ni resultados privados en el repositorio.
