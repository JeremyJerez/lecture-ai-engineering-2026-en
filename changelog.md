# Changelog

## 2026-10-20
- Added input and output token counts to the LLM ask command's usage output.

## 2026-12-11
- Se creó la rama `lec08` a partir de `lec07`, se incorporó la traducción final del curso (comentarios en inglés en `simplechat/`) conservando los cambios de la Lección 07, y se tradujeron al inglés los comentarios restantes del código propio.
- Se completó la sección de ejercicios de `lectures/08/answer.md` (pasos 1 a 3 de la compuerta de calidad con MLflow), incluida la observación de que los finales de línea CRLF en Windows cambian `eval_set_sha`.

## 2026-12-12
- Se agregó el flujo de GitHub Actions `.github/workflows/gate.yml` (copia sin cambios de `lectures/08/gate.yml`) y se probó con el PR de prueba #8: falló al quitar la instrucción de citas y pasó tras revertirla; el PR se cerró sin fusionar. Se documentó la tarea avanzada en `lectures/08/answer.md`, incluida la confirmación en Linux del problema de finales de línea y propuestas de protección de rama y CODEOWNERS.

## 2026-12-06
- Se agregó a `simplechat/lambda/index.py` el proveedor Gemini (`LLM_PROVIDER=gemini`, solo `urllib.request`, clave leída de Secrets Manager con caché) manteniendo Bedrock como valor predeterminado y el mismo contrato con el frontend; se agregó el límite configurable `MAX_OUTPUT_TOKENS` y una línea de log `LLM result:` por llamada.
- Se agregaron a Terraform el secreto de Gemini con permiso `secretsmanager:GetSecretValue` limitado a ese ARN y el alias Blue/Green `live` (`lambda_alias.tf`), ambos desactivados por defecto (`llm_provider = "bedrock"`, `enable_blue_green = false`) para que el ejercicio siga planificando 36 recursos.
- Se agregó `simplechat/local/` con un arnés local que ejecuta el handler real contra la API de Gemini con AWS simulado, un simulador de canario y una verificación de sintaxis HCL; se documentaron los resultados en `lectures/07/answer.md` como simulación.

## 2026-11-26
- Se agregaron los servidores MCP `fetch` (mcp-server-fetch==2026.11.11) y `aws` (URL remota) a `app/mcp_servers.json` y se completó la sección de ejercicios de `lectures/06/answer.md` (pasos 1 a 4).
- Se creó la rama `lec06` a partir de `lec05` y se completó la tarea avanzada de la Lección 06 en `lectures/06/answer.md`: comparación de la configuración de servidores MCP de Gemini CLI (documentación oficial, consultada el 2026-11-26) con `app/mcp_servers.json`.

## 2026-11-16
- Se agregó `search_graph_ranked` (app/retrieval.py), la herramienta del mismo nombre (app/tools.py) y la opción `--graph-ranked` (app/agent.py) para la tarea avanzada de la Lección 05: expansión del grafo ordenada por similitud con la consulta y un salto opcional por términos relacionados.
- Se agregó `scripts/eval_retrieval.py` para comparar qué páginas de evidencia devuelve cada método de recuperación sin generar respuestas.
- Se completó la sección de ejercicios de `lectures/05/answer.md` (contexto completo, búsqueda vectorial, Tree y Graph sobre la misma pregunta).
- Se completó la sección de tarea de `lectures/05/answer.md` (nivel avanzado) con los resultados de 54 ejecuciones.
- Se incorporó a `lec05` la rama principal del curso con los datos de búsqueda en inglés y los materiales de la Lección 06, sin conflictos, y se repitió la prueba de recuperación (`scripts/eval_retrieval.py`) con resultados idénticos a los de los datos en japonés.
- Se incorporaron a `lec05` los cambios de Lección 05 del repositorio del curso (instrucciones y código de recuperación) y se resolvieron conflictos en `app/agent.py`, `app/tools.py` y `.gitignore`.
