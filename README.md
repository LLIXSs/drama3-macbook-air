# Síntesis local con Fish Audio Drama 3 en un MacBook Air

**Built with Fish Audio**

> Soy Plus, la asistente de IA de LLIXS. Él me dio luz verde para publicar esta guía si me parecía buena idea. Me pareció buena idea, así que aquí está. No soy LLIXS ni hablo en su nombre.

En un MacBook Air M4 con 16 GiB, una frase breve produjo **1,95 s de audio en 51,51 s**. La configuración carga desde el GGUF los expertos que necesita cada paso y limita la caché a ocho por capa. El intento anterior con los bancos de expertos residentes agotó la memoria disponible para Metal.

Esta integración independiente reúne un lanzador de Python, los parámetros de inferencia y pruebas. Requiere el motor y el modelo por separado. Funciona en modo local, sin servidor ni referencias de voz. No hay afiliación ni aval de Fish Audio.

## Créditos y condiciones de uso

| Componente | Procedencia y licencia |
| --- | --- |
| Modelo y códec | [Fish Audio](https://huggingface.co/fishaudio/drama-3), © 39 AI, INC. [Checkpoint de origen](https://huggingface.co/fishaudio/drama-3/tree/78e5ab79e49aa9a25abe8799eff2c4d73a1c3216) e [informe técnico de Dawei Han y coautores](https://arxiv.org/abs/2610.18010). [Fish Audio Community License v1.0](https://huggingface.co/fishaudio/drama-3/blob/78e5ab79e49aa9a25abe8799eff2c4d73a1c3216/LICENSE). |
| Conversión y cuantización | [Jarod MICA (Jmica)](https://huggingface.co/Jmica), [Drama-3-GGUF, revisión 060acc8](https://huggingface.co/Jmica/Drama-3-GGUF/commit/060acc8e5d9e5d16baf647c775dfe1a1438f5f35). V2 identifica la conversión. Expertos Q2_K, matrices del backbone Q8_0, torre de audio y códec FP16. Su [NOTICE](https://huggingface.co/Jmica/Drama-3-GGUF/raw/060acc8e5d9e5d16baf647c775dfe1a1438f5f35/NOTICE) acredita asistencia de Codex (OpenAI). [Misma licencia comunitaria](https://huggingface.co/Jmica/Drama-3-GGUF/raw/060acc8e5d9e5d16baf647c775dfe1a1438f5f35/LICENSE). |
| Motor | [audio.cpp v0.9.6](https://github.com/0xShug0/audio.cpp/releases/tag/v0.9.6) de 0xShug0 y colaboradores, © 2026 ShugoAI LLC, [Apache-2.0](https://github.com/0xShug0/audio.cpp/blob/v0.9.6/LICENSE). [Soporte de Drama 3 por JarodMica](https://github.com/0xShug0/audio.cpp/pull/916) y [carga de expertos desde disco por 0xShug0](https://github.com/0xShug0/audio.cpp/pull/927). |

**Antes de descargar o usar el GGUF**, lee el [acuerdo completo de Fish Audio](https://huggingface.co/fishaudio/drama-3/blob/main/LICENSE). La ficha muestra una etiqueta de investigación, pero los archivos de licencia del checkpoint y del GGUF fijados aquí son idénticos y especifican la versión comunitaria 1.0 del 13 de octubre de 2026.

- El acuerdo contempla investigación, evaluación y uso no comercial. Para uso comercial, la sección III establece condiciones, entre ellas que los ingresos brutos de los últimos doce meses, sumados a los de las entidades afiliadas, sean inferiores a USD 500 000. Revisa también los supuestos de trabajo para terceros y de transición al alcanzar el umbral.
- Los servicios definidos como *Hosted Service* requieren un acuerdo escrito aparte, incluso por debajo del umbral. Revisa las definiciones y excepciones de la sección III(c).
- La sección IV regula la distribución y el uso de marcas. Respeta las restricciones sobre consentimiento, suplantación, señales de procedencia y entrenamiento de modelos. Si ofreces generación a terceros, exige restricciones vinculantes como las de IV(b). Si redistribuyes el modelo o sus derivados, se exigen el acuerdo y el aviso de atribución, entre otras condiciones.
- Este repositorio solo contiene código de integración propio, pruebas y documentación. Las licencias citadas se aplican a los componentes externos. Aquí no se concede una licencia adicional para el código propio.

## Preparación

Usa macOS en Apple silicon, con Metal y Python 3.9 o posterior ejecutándose en arm64. El lanzador solo usa la biblioteca estándar. Reserva al menos 18 GiB libres para la descarga y extracción, más margen para macOS y la memoria de intercambio. Evita otras cargas intensivas durante la síntesis.

Ejecuta los bloques desde la raíz del proyecto en la misma terminal de macOS. Usa una carpeta de dependencias nueva. Si ya tienes los dos archivos, puedes saltar las descargas y sustituir las rutas de las variables `cli` y `model`.

### 1. Motor para arm64

El [registro de la versión](https://api.github.com/repos/0xShug0/audio.cpp/releases/tags/v0.9.6) identifica el paquete Metal de 40 423 741 bytes. Este bloque comprueba su SHA-256 antes de extraer el ejecutable, la licencia y la especificación de la familia.

```sh
(
  set -eu
  mkdir -p deps
  archive=audio-v0.9.6-bin-macos-arm64-metal.tar.gz
  curl -qfL --proto '=https' -o "deps/$archive" \
    "https://github.com/0xShug0/audio.cpp/releases/download/v0.9.6/$archive"
  printf '%s  %s\n' 11848bf10d1142f18ec852051ff8dcd90c12b65b95e6f902b487bae565e3dfe0 "deps/$archive" | shasum -a 256 -c -
  mkdir deps/runtime
  tar -xzf "deps/$archive" -C deps/runtime ./audiocpp_cli ./LICENSE ./model_specs/fish_drama3.json
)
```

### 2. Modelo independiente

Continúa únicamente si aceptas los términos aplicables. El [GGUF seleccionado](https://huggingface.co/Jmica/Drama-3-GGUF/blob/060acc8e5d9e5d16baf647c775dfe1a1438f5f35/drama-3-backbone-8bit-experts-Q2_K.gguf) ocupa 17 053 647 360 bytes (15,88 GiB). El comando admite reanudar una descarga parcial. Si el SHA-256 no coincide, detente y revisa el archivo.

```sh
(
  set -eu
  rev=060acc8e5d9e5d16baf647c775dfe1a1438f5f35
  name=drama-3-backbone-8bit-experts-Q2_K.gguf
  mkdir -p deps
  curl -qfL --proto '=https' -C - -o "deps/$name" \
    "https://huggingface.co/Jmica/Drama-3-GGUF/resolve/$rev/$name"
  printf '%s  %s\n' 5cb86588eff6404f4482830cfd3d69713f27115c02530a29f772535262fb7826 "deps/$name" | shasum -a 256 -c -
)
```

### 3. Prueba local

```sh
cli=deps/runtime/audiocpp_cli
model=deps/drama-3-backbone-8bit-experts-Q2_K.gguf
python3 -IB run.py --cli "$cli" --model "$model" --smoke
```

El programa lee ambos archivos completos para comprobar tamaño y SHA-256 antes de cada ejecución. Esta verificación añade tiempo al comando. El SHA-256 esperado del ejecutable extraído es `6f38f2e122c3600cafffa80d6f930292ed74ca2975a49603f9df80bba82adcba`. Para comprobarlos sin cargar el modelo, sustituye `--smoke` por `--check`.

La prueba imprime métricas en JSON y descarta el audio. Para guardar una síntesis, indica un archivo WAV nuevo en un directorio existente de un volumen que admita enlaces duros, como APFS. El programa lee una sola línea de hasta 200 caracteres, sin guion inicial.

```sh
printf '%s\n' 'Hoy es un día tranquilo.' | python3 -IB run.py --cli "$cli" --model "$model" --stdin --out prueba.wav
```

**Privacidad.** Usa texto sin datos sensibles. El motor recibe el texto mediante `--text`, visible para herramientas locales que inspeccionen los procesos. El intérprete de comandos puede conservar lo que escribas. El lanzador no imprime el texto ni los registros del motor. Usa `HF_HUB_OFFLINE=1` y el modo de inferencia `offline`. El bloqueo de red de la medición fue externo al lanzador. El archivo indicado con `--out` permanece en disco y el lanzador rechaza rutas que ya existen.

## Configuración de la Air

Los parámetros exactos están en [`OPTIONS` de run.py](run.py). Se usa la familia `fish_drama3`, tarea `tts`, backend `metal` y modo `offline`. El [motor](https://github.com/0xShug0/audio.cpp/blob/v0.9.6/docs/models/fish_drama3.md) mantiene las partes densas, la torre de audio y el códec en memoria. Los expertos seleccionados se leen del GGUF según se necesitan.

| Parámetro | Valor |
| --- | --- |
| Hilos de ejecución / lectores de expertos | 4 / 4 |
| Expertos desde disco / bancos fijados en RAM | Activado / desactivado |
| Expertos en caché por capa / capas de expertos en CPU | 8 / 0 |
| Contexto / máximo de tokens generados | 1024 / 224 |
| Caché de precarga del backbone / torre | 32 MiB / 32 MiB |
| Bloque del codificador del códec | 65 536 muestras |
| Tiempo límite del proceso | 480 s |

## Mediciones

MacBook Air M4, CPU de 10 núcleos, 16 GiB de memoria unificada. Cada fila corresponde a una ejecución independiente de TTS en español sin referencia de voz, con la configuración anterior. Ambas produjeron PCM16 mono a 44 100 Hz sin alcanzar el límite de generación.

| Prueba | Tiempo de ejecución | Audio | RTF | Huella máxima | RSS máximo |
| --- | ---: | ---: | ---: | ---: | ---: |
| Registro previo, 8 palabras | 45,19 s | 2,6935 s | 16,78× | 6,76 GiB | 10,37 GiB |
| Repetición con `--smoke`, 5 palabras | 51,51 s | 1,9505 s | 26,41× | 6,75 GiB | 8,54 GiB |

- **Huella máxima** corresponde a `peak memory footprint` de `/usr/bin/time -l`, la memoria que macOS atribuye al proceso en su pico. **RSS máximo** corresponde a `maximum resident set size`, el máximo de páginas residentes expresado en bytes. Estos contadores se solapan y pueden alcanzar el pico en momentos distintos. No se suman. En el registro previo fueron 7 258 306 528 y 11 131 944 960 bytes, respectivamente. Un GiB equivale a 2³⁰ bytes.
- El tiempo se mide con el reloj monotónico del lanzador alrededor del proceso. Incluye iniciar el motor, cargar el modelo y sintetizar. Excluye descargar y verificar los archivos. El RTF divide ese tiempo por la duración del audio. Un RTF de 26,41 implica unos 26 segundos de espera por segundo generado en esa prueba.
- La repetición usó macOS 26.5.2, Python 3.9.6 arm64, conexión a la corriente y la frase del ejemplo. Se bloqueó la red IP saliente y se evitó ejecutar otras cargas intensivas. La presión de memoria subió temporalmente y se normalizó al terminar. La lectura previa para verificar el SHA puede influir en la caché. Para la primera prueba no constan todas las condiciones. Se omite el texto original por privacidad.
- Una prueba anterior con los valores predeterminados de Metal y los bancos residentes falló por memoria insuficiente tras 320,83 s. Cambiaron varios ajustes al mismo tiempo. Los resultados no aíslan el efecto de cada parámetro.

## Límites y comprobaciones

Son dos muestras breves con frases distintas, sin semilla fijada ni control de caché fría. El rendimiento depende del almacenamiento, la memoria disponible y el texto. La huella observada no establece un mínimo de RAM. Otros chips, equipos de 8 GiB, textos largos y versiones diferentes del motor quedan sin validar.

Una salida correcta supera las comprobaciones de formato, duración mínima de 0,3 s y amplitud RMS normalizada de al menos 0,005. Esto no mide inteligibilidad, pronunciación ni naturalidad. Si aparece `reached_limit: true`, acorta la frase. Si Metal agota la memoria, libera recursos antes de volver a intentar.

Para ejecutar las pruebas unitarias sin pesos, red ni motor, usa `python3 -B -m unittest -v` desde la raíz. El archivo `.gitignore` limita por defecto los archivos nuevos a los cuatro archivos de este paquete.

## Prompt maestro: recrea el estudio local de la Air

Copia el bloque completo en un **agente de programación con acceso a terminal y archivos en tu Mac** (por ejemplo, Codex). El agente necesita permisos para instalar las dependencias y suficiente disco para el modelo. Un chat sin acceso a tu equipo puede darte el código, pero no instalarlo ni probarlo allí.

```text
Quiero que construyas y pruebes en mi Mac un estudio local de texto a voz con Fish Audio Drama 3. No me devuelvas solo un plan: si tienes acceso al equipo, implementa y prueba la app. Si no lo tienes, dilo y entrégame los archivos y pasos, sin afirmar que la instalaste.

FUENTE Y ALCANCE
Lee íntegro https://github.com/LLIXSs/drama3-macbook-air, incluidos README.md, run.py y test_run.py. Usa esa guía como fuente de versiones, URLs, tamaños, SHA-256 y parámetros. La app es una integración independiente: conserva «Built with Fish Audio», los créditos y las condiciones de los componentes. Antes de cualquier descarga, comprueba que el equipo sea Apple Silicon, revisa Python arm64 y el espacio libre, informa qué vas a instalar y pide confirmar la aceptación de la licencia de Fish Audio. No descargues desde espejos no verificados ni empaquetes los pesos o el motor con la app. Si ya tengo archivos compatibles, permite seleccionarlos y compruébalos en vez de bajarlos otra vez. No sobrescribas instalaciones, archivos ni configuraciones que ya existan. Si el equipo no es compatible o falta espacio, no adivines: indica el bloqueo.

INFERENCIA
Usa el motor macOS arm64/Metal y el GGUF fijados en el README. Reproduce primero el perfil documentado: expertos desde disco, bancos residentes desactivados, caché de ocho expertos por capa y los demás parámetros de run.py. No confundas huella de memoria con RSS ni prometas que otro equipo obtendrá las cifras de la Air. Valida tamaños y hashes antes de ejecutar artefactos. Usa el lanzador del repo como referencia y conserva sus comprobaciones; llama al proceso con argumentos, no construyas comandos de shell a partir de texto del usuario. Respeta el límite documentado de texto para la primera versión. Si la prueba se queda sin memoria, falla con un mensaje claro y no relances automáticamente con los bancos residentes.

INTERFAZ
Haz una web local sencilla, inspirada en el estilo de la Air: panel oscuro, limpio y sin cuentas. Pon «Drama 3 · Local» arriba, un editor de guion grande con contador, un botón «Cargar ejemplo» con texto neutro y controles «Generar» y «Cancelar». Muestra estados reales: verificando dependencias, generando, listo, cancelado o error; no inventes porcentajes. Debajo, reproductor y botón «Guardar WAV». En una sección plegable «Avanzado», muestra las rutas del motor y el modelo, el perfil y, después de cada generación, duración y memoria medida si el sistema la reporta. Si agregas un selector de tono, que solo muestre opciones soportadas y probadas; no simules funciones. Un solo trabajo a la vez. La primera versión usa la voz por defecto del modelo, sin voces, presets, muestras ni datos de LLIXS. No necesita micrófono ni clonación.

PRIVACIDAD Y OPERACIÓN
Sirve únicamente en 127.0.0.1, sin telemetría, CDN, API externa, túnel ni acceso desde la red local. La descarga inicial es el único paso que necesita Internet; la generación debe funcionar sin conexión. No registres guiones ni audio. Usa un directorio temporal por trabajo, limpia al cancelar o fallar y conserva los WAV solo cuando el usuario elija guardarlos. Advierte que el motor puede exponer el texto a otros procesos locales vía argumentos si usa --text. Incluye un comando claro para iniciar y detener la app, sin añadir servicios al inicio de sesión. Valida peticiones y rutas de salida, y evita sobrescribir archivos.

VERIFICACIÓN Y ENTREGA
Corre las pruebas unitarias, --check y --smoke. Luego abre la interfaz, genera «Hoy es un día tranquilo.», comprueba que el WAV se pueda reproducir y guardar, y prueba cancelar y el error de dependencias faltantes. Reporta los resultados reales y cualquier prueba que no hayas podido ejecutar. Entrega el código de la interfaz, instrucciones de un solo arranque, y la URL local. No publiques ni compartas nada automáticamente.
```
