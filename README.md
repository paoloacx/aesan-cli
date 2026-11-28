# AESAN CLI

Consulta las alertas alimentarias publicadas por la [Agencia Española de Seguridad Alimentaria y Nutrición](https://www.aesan.gob.es/alertas/buscador-alertas) desde el terminal. Permite buscar por producto, marca, alérgeno o lote, obtener JSON y recordar las alertas que ya has visto.

No es una herramienta oficial de la AESAN. Lee su web pública: no usa una API, no necesita cuenta y no pide claves.

## Instalación

Necesitas Python 3.9 o posterior. No hay paquetes adicionales que instalar.

Descarga `aesan.py` desde este repositorio y abre un terminal en la carpeta donde lo hayas guardado. Comprueba Python y muestra la ayuda:

```sh
python3 --version
python3 aesan.py --help
```

En Windows, si tu instalación usa el lanzador `py`, sustituye `python3` por `py -3` en los ejemplos.

## Consultas

Sin filtros, muestra las 20 alertas más recientes, con su texto y enlace oficial:

```sh
python3 aesan.py
```

Buscar un producto y recibir JSON:

```sh
python3 aesan.py --producto noodles --json
```

Combinar marca y alérgeno:

```sh
python3 aesan.py --marca Hakubaku --alergeno mostaza --json
```

Buscar un lote:

```sh
python3 aesan.py --lote 1127474 --json
```

Los filtros buscan texto en el título y el contenido completo de cada alerta. No distinguen mayúsculas ni acentos. Si usas varios, deben aparecer todos, aunque pueden estar en partes distintas del texto. No se extraen campos estructurados: `--marca` y `--lote` también buscan en el texto completo. Los lotes no siempre aparecen y pueden estar descritos como intervalos o grupos.

## Ver solo lo nuevo

```sh
python3 aesan.py --nuevas --json
```

La primera ejecución muestra las coincidencias y guarda sus huellas en `~/.aesan-cli/vistas.json`. Las siguientes ocultan las que no han cambiado. Si cambia el contenido de una alerta, vuelve a mostrarla. Solo se guardan las coincidencias que se han emitido; una consulta sin `--nuevas` no cambia el historial.

Puedes mantener historiales separados para distintas consultas:

```sh
python3 aesan.py --alergeno mostaza --nuevas --estado ./mostaza-vistas.json --json
```

Para empezar de cero, borra el archivo de estado correspondiente. El programa no se queda ejecutándose ni consulta la web en segundo plano: hace una consulta cuando lo lanzas.

## Ampliar la búsqueda

Por defecto se lee la primera página del buscador, con 20 alertas. No se consulta todo el archivo histórico.

```sh
python3 aesan.py --paginas 2 --json
```

Eso permite leer hasta 40 alertas. Para limitar el número de fichas descargadas:

```sh
python3 aesan.py --paginas 2 --limite 21 --json
```

`--limite` cuenta alertas revisadas, no resultados encontrados. `--producto noodles --limite 1` solo comprueba la primera alerta, aunque no coincida. Más páginas y más alertas tardan más porque se descarga cada ficha, con una breve pausa entre peticiones.

## Parámetros

| Parámetro | Uso | Valor por defecto |
| --- | --- | --- |
| `--producto TEXTO` | Busca el texto indicado en la alerta | Sin filtro |
| `--marca TEXTO` | Busca el texto indicado en la alerta | Sin filtro |
| `--alergeno TEXTO` | Busca el texto indicado en la alerta | Sin filtro |
| `--lote TEXTO` | Busca el texto indicado en la alerta | Sin filtro |
| `--paginas N` | Páginas recientes del buscador que se pueden leer | `1` |
| `--limite N` | Máximo de fichas que se descargan | `20 × paginas` |
| `--json` | Devuelve un objeto JSON en vez de texto | Desactivado |
| `--nuevas` | Oculta coincidencias ya vistas sin cambios y guarda estado | Desactivado |
| `--estado RUTA` | Archivo de estado usado con `--nuevas` | `~/.aesan-cli/vistas.json` |
| `-h`, `--help` | Muestra la ayuda | |

## Salida JSON

La respuesta contiene:

- `fuente`: dirección del buscador oficial.
- `revisadas`: número de fichas leídas en esta consulta.
- `aviso`: recordatorio de los límites de la búsqueda.
- `alertas`: lista de coincidencias; cada una incluye `titulo`, `fecha`, `url` y `texto`.

Si no hay coincidencias, `alertas` es una lista vacía. Un error de conexión, de lectura de la web o del estado local se escribe en la salida de errores y devuelve código `1`. Una consulta completada devuelve `0`, también si no encuentra resultados.

Puedes guardar la respuesta:

```sh
python3 aesan.py --json > alertas.json
```

## Límites

- **No encontrar una alerta no garantiza que un alimento sea seguro.** La búsqueda tiene una ventana limitada y los filtros son de texto. Lee siempre el aviso original antes de tomar una decisión.
- Una ficha puede ser una ampliación o una retirada de un aviso anterior. El programa conserva el texto oficial, pero no interpreta su estado ni decide si sigue vigente.
- La información procede de la web de la AESAN. Si la web no responde o cambia su estructura, el programa puede fallar y necesitar cambios. Si deja de reconocer el buscador o una ficha, termina con error.
- No da consejos médicos, no interpreta intervalos de lotes y no comprueba productos por código de barras.
- No envía notificaciones, no programa consultas y no accede a cuentas.
- El estado se guarda en tu ordenador. No se envía a ningún servidor.

## Comprobaciones

Probado el 28 de noviembre de 2026 contra la web real de la AESAN:

- Búsqueda conjunta de `noodles`, `Hakubaku` y `mostaza`: una coincidencia correcta.
- Lote `1127474` dentro de las tres fichas más recientes: una coincidencia correcta.
- Texto de lote sin coincidencias: lista vacía.
- Dos ejecuciones iguales con `--nuevas`: una coincidencia en la primera y ninguna en la segunda.
- Dos páginas con límite de 21: 21 fichas leídas.
- Salida de texto y JSON.

Estas pruebas comprueban esas consultas y la estructura actual de la web. No garantizan que todas las alertas pasadas o futuras tengan el mismo formato.

## Comprobación ampliada (28 de noviembre de 2026)

Probadas en Linux las 10 páginas del buscador y sus 190 alertas. El texto completo extraído coincide, sin contar espacios de presentación, con una segunda extracción HTML independiente. Comprobados filtros combinados, JSON, salida sin coincidencias, estado local y fallos de red simulados. El archivo local de estado usa UTF-8 explícitamente. No se han ejecutado pruebas en macOS ni Windows. No es una garantía de que la web no cambie ni de ausencia de errores.

## Licencia

MIT. Puedes usar, copiar, modificar y redistribuir el código; solo tienes que conservar el aviso de copyright que va en [LICENSE](LICENSE).
