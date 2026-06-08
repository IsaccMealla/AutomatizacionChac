import os
import json
import asyncio
import re
from datetime import datetime
from playwright.async_api import async_playwright
import google.generativeai as genai
from openai import OpenAI
import requests

# --- SYSTEM PROMPT ULTRA-CONCISO PARA MODELOS PEQUEÑOS ---
SYSTEM_PROMPT = """Eres un bot de QA que prueba sitios web. Recibes elementos de la página y decides qué hacer.

ACCIONES DISPONIBLES:
- "fill": Escribir texto en un campo. Requiere selector y texto_a_escribir.
- "click": Hacer click en un botón o enlace. Requiere selector.
- "wait": Esperar que cargue la página. No requiere selector.
- "finalizar": Terminar el test. Escribe si fue exitoso o fallido en el razonamiento.

REGLAS:
1. Llena TODOS los campos de texto ANTES de hacer click en botones de envío.
2. Usa SOLO selectores del formato [data-agent-id='N'] que aparecen en la lista.
3. NO repitas la misma acción en el mismo selector 2 veces seguidas.
4. Si la URL cambió después de un click, analiza la nueva página.
5. Si completaste la meta, usa "finalizar" con razonamiento de éxito.
6. Si hay un error visible o no puedes avanzar, usa "finalizar" explicando el fallo.

Responde SOLO con JSON válido (sin markdown):
{"accion":"click|fill|wait|finalizar","selector_sugerido":"[data-agent-id='N']","texto_a_escribir":"texto o vacío","razonamiento":"por qué haces esto"}"""

# --- SYSTEM PROMPT PARA COMPILACIÓN DE REPORTE CORPORATIVO DE QA ---
SYSTEM_COMPILER_PROMPT = """Eres un Ingeniero de QA Senior. Compila un reporte de pruebas formal en JSON a partir de la bitácora de pasos ejecutados.

Responde SOLO con JSON válido (sin markdown):
{
  "titulo_test": "Título formal del caso de prueba",
  "caso_de_uso": "Caso de uso del sistema",
  "modulo": "Módulo evaluado",
  "descripcion": "Resumen técnico de lo que se probó y el resultado",
  "prerrequisitos": "Requisitos previos para esta prueba",
  "postcondiciones": "Estado del sistema tras la prueba",
  "notas": "Observaciones técnicas",
  "pasos_tabla": [
    {
      "paso": 1,
      "entrada_accion": "Descripción de la acción realizada",
      "resultado_esperado": "Lo que debería pasar",
      "resultado_obtenido": "Lo que realmente pasó",
      "defectos": "Ninguno o descripción del defecto",
      "pasa_falla": "Pasa o Falla"
    }
  ]
}"""

def limpiar_json_respuesta(text):
    """Limpia el texto retornado por el LLM para asegurar que sea parseable como JSON"""
    # Remover bloques de código markdown
    limpio = re.sub(r"```json\s*", "", text)
    limpio = re.sub(r"```\s*$", "", limpio)
    limpio = limpio.strip()
    
    # Intentar extraer JSON si hay texto extra alrededor
    match = re.search(r'\{.*\}', limpio, re.DOTALL)
    if match:
        limpio = match.group(0)
    
    return limpio

def llamar_llm(api_key, proveedor, modelo, prompt, system_instruction=None):
    """Llama al LLM seleccionado (Gemini, OpenAI u Ollama local) para razonar el siguiente paso o compilar el reporte"""
    sys_prompt = system_instruction if system_instruction is not None else SYSTEM_PROMPT
    
    if proveedor.lower() == "gemini":
        if not api_key:
            raise ValueError("Falta la API Key de Gemini. Configúrala en la interfaz o en el archivo .env")
        
        genai.configure(api_key=api_key)
        modelo_target = modelo if modelo else "gemini-1.5-flash"
        try:
            model_instance = genai.GenerativeModel(
                model_name=modelo_target,
                system_instruction=sys_prompt,
                generation_config={"response_mime_type": "application/json"}
            )
            response = model_instance.generate_content(prompt)
            return response.text
        except Exception as e:
            err_msg = str(e)
            if "not found" in err_msg.lower() or "404" in err_msg or "not supported" in err_msg.lower():
                try:
                    modelos_disponibles = []
                    for m in genai.list_models():
                        if 'generateContent' in m.supported_generation_methods:
                            modelos_disponibles.append(m.name.replace("models/", ""))
                    if modelos_disponibles:
                        lista_str = ", ".join(modelos_disponibles)
                        raise Exception(f"El modelo '{modelo_target}' no está disponible. Modelos válidos: {lista_str}. ({err_msg})")
                except Exception as list_err:
                    raise Exception(f"Error con modelo '{modelo_target}': {err_msg}. (No se pudo listar modelos: {str(list_err)})")
            raise e
        
    elif proveedor.lower() == "openai":
        if not api_key:
            raise ValueError("Falta la API Key de OpenAI. Configúrala en la interfaz o en el archivo .env")
        
        client = OpenAI(api_key=api_key)
        messages = [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": prompt}
        ]
        
        response = client.chat.completions.create(
            model=modelo if modelo else "gpt-4o-mini",
            messages=messages,
            response_format={"type": "json_object"}
        )
        return response.choices[0].message.content
        
    elif "ollama" in proveedor.lower():
        url_ollama = "http://localhost:11434/api/chat"
        modelo_target = modelo if modelo else "llama3"
        payload = {
            "model": modelo_target,
            "messages": [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": prompt}
            ],
            "stream": False,
            "format": "json",
            "options": {
                "temperature": 0.1,
                "num_predict": 300
            }
        }
        try:
            r = requests.post(url_ollama, json=payload, timeout=120)
            if r.status_code == 200:
                res_json = r.json()
                return res_json.get("message", {}).get("content", "")
            else:
                raise Exception(f"Ollama retornó código {r.status_code}: {r.text}")
        except requests.exceptions.ConnectionError:
            raise Exception(f"No se pudo conectar con Ollama en {url_ollama}. Verifica que Ollama esté corriendo (ejecuta 'ollama serve').")
        except Exception as e:
            raise Exception(f"Error con Ollama: {str(e)}")
            
    else:
        raise ValueError(f"Proveedor de LLM no soportado: {proveedor}")

def compilar_reporte_corporativo(api_key, proveedor, modelo, meta, datos_requeridos, historial_pasos, estado_final):
    """
    Realiza una llamada final al LLM para compilar la bitácora técnica de ejecución
    en un formato de reporte corporativo de QA estructurado.
    """
    # Filtrar pasos vacíos o con datos None antes de compilar
    historial_limpio = [
        p for p in historial_pasos
        if p.get("accion") and str(p["accion"]).lower() not in ("none", "") and p.get("razonamiento")
    ]
    
    historial_simplificado = [
        {
            "paso": idx + 1,
            "accion": p["accion"],
            "selector": p["selector"],
            "texto": p["texto"],
            "razonamiento": p["razonamiento"],
            "resultado": p["resultado"]
        }
        for idx, p in enumerate(historial_limpio)
    ]
    
    prompt = f"""Meta del test: {meta}
Estado Final: {estado_final}

IMPORTANTE: Deriva la descripción, prerrequisitos y postcondiciones EXCLUSIVAMENTE
de la meta anterior y de la bitácora de pasos reales ejecutados.
NO inventes datos que no estén en la meta ni en la bitácora.
NO incluyas información de formularios o campos que no se hayan usado en la ejecución.

Bitácora de pasos:
{json.dumps(historial_simplificado, indent=2, ensure_ascii=False)}

Compila el reporte de QA en formato JSON según el esquema del system prompt."""

    reporte_json = None
    try:
        respuesta_cruda = llamar_llm(
            api_key=api_key,
            proveedor=proveedor,
            modelo=modelo,
            prompt=prompt,
            system_instruction=SYSTEM_COMPILER_PROMPT
        )
        respuesta_limpia = limpiar_json_respuesta(respuesta_cruda)
        reporte_json = json.loads(respuesta_limpia)
    except Exception as e:
        print(f"Error al compilar reporte corporativo con LLM: {e}. Usando fallback local...")
        pasos_fallback = []
        for idx, p in enumerate(historial_limpio):
            pasa_falla = "Pasa" if p["resultado"].lower() == "exitoso" else "Falla"
            pasos_fallback.append({
                "paso": idx + 1,
                "entrada_accion": f"Acción: {p['accion'].upper()} sobre `{p['selector']}`" + (f" con texto '{p['texto']}'" if p["texto"] else ""),
                "resultado_esperado": "Interacción correcta y respuesta oportuna de la aplicación.",
                "resultado_obtenido": f"Ejecución exitosa. Razón: {p['razonamiento']}" if p["resultado"].lower() == "exitoso" else f"Error: {p['razonamiento']}",
                "defectos": "Ninguno" if p["resultado"].lower() == "exitoso" else "Elemento inaccesible o fallo de carga.",
                "pasa_falla": pasa_falla
            })
            
        reporte_json = {
            "titulo_test": "Prueba de Aceptación Funcional Automática",
            "caso_de_uso": "Prueba de Flujo Libre",
            "modulo": "General / Navegación",
            "descripcion": f"Ejecución del test autónomo enfocado en la meta: '{meta}'.",
            "prerrequisitos": "El sistema debe estar online y accesible.",
            "postcondiciones": "La meta esperada debe haberse alcanzado sin excepciones fatales.",
            "notas": "Reporte compilado por módulo de respaldo local (el LLM no pudo compilar el reporte).",
            "pasos_tabla": pasos_fallback
        }

    # Agregar trazabilidad del LLM utilizado
    try:
        if "ollama" in proveedor.lower():
            observacion_modelo = f"Test ejecutado con LLM Local: '{modelo if modelo else 'llama3'}' vía Ollama."
        elif proveedor.lower() == "gemini":
            observacion_modelo = f"Test ejecutado con '{modelo if modelo else 'gemini-1.5-flash'}' vía Google Gemini."
        else:
            observacion_modelo = f"Test ejecutado con '{modelo if modelo else 'gpt-4o-mini'}' vía OpenAI."
            
        notas_actuales = reporte_json.get("notas", "")
        if notas_actuales and notas_actuales.lower() != "ninguna":
            reporte_json["notas"] = f"{notas_actuales.rstrip('.')}. {observacion_modelo}"
        else:
            reporte_json["notas"] = observacion_modelo
    except Exception:
        pass
        
    return reporte_json

# --- CÓDIGO JS MEJORADO: EXTRAE ELEMENTOS CON LABELS/CONTEXTO ---
JS_EXTRAER_ELEMENTOS = """
() => {
    // Limpiar atributos previos
    document.querySelectorAll('[data-agent-id]').forEach(el => el.removeAttribute('data-agent-id'));

    const selectores = [
        'input:not([type="hidden"])', 'textarea', 'select',
        'button', '[type="submit"]', '[type="button"]',
        'a[href]',
        '[role="button"]', '[role="link"]', '[role="checkbox"]', '[role="radio"]',
        '[onclick]'
    ];

    let contadorId = 0;
    const datosElementos = [];
    const yaVistos = new Set();

    // Función para encontrar el label asociado a un elemento
    function encontrarLabel(el) {
        // 1. Label con for="id"
        if (el.id) {
            const label = document.querySelector('label[for="' + el.id + '"]');
            if (label) return label.textContent.trim();
        }
        // 2. Label padre
        const parentLabel = el.closest('label');
        if (parentLabel) {
            let t = parentLabel.textContent.trim().replace(el.value || '', '').trim();
            return t;
        }
        // 3. Texto previo hermano o aria-label
        if (el.getAttribute('aria-label')) return el.getAttribute('aria-label');
        // 4. Placeholder
        if (el.placeholder) return el.placeholder;
        // 5. Sibling anterior
        const prev = el.previousElementSibling;
        if (prev && prev.tagName === 'LABEL') return prev.textContent.trim();
        return '';
    }

    selectores.forEach(selector => {
        document.querySelectorAll(selector).forEach(el => {
            if (yaVistos.has(el)) return;
            const rect = el.getBoundingClientRect();
            const esVisible = rect.width > 0 && 
                              rect.height > 0 && 
                              window.getComputedStyle(el).display !== 'none' && 
                              window.getComputedStyle(el).visibility !== 'hidden';

            if (esVisible) {
                yaVistos.add(el);
                el.setAttribute('data-agent-id', contadorId.toString());
                
                let texto = (el.innerText || el.textContent || '').trim().replace(/\\s+/g, ' ').substring(0, 80);
                let label = encontrarLabel(el);
                let tag = el.tagName.toLowerCase();
                let tipo = el.getAttribute('type') || '';
                
                // Construir descripción legible
                let desc = '';
                if (tag === 'input' || tag === 'textarea') {
                    desc = 'Campo de texto' + (label ? ': ' + label : '') + (tipo ? ' (type=' + tipo + ')' : '');
                    if (el.value) desc += ' [valor actual: ' + el.value.substring(0, 40) + ']';
                } else if (tag === 'select') {
                    desc = 'Menú desplegable' + (label ? ': ' + label : '');
                } else if (tag === 'button' || tipo === 'submit' || tipo === 'button') {
                    desc = 'Botón: ' + (texto || label || 'sin texto');
                } else if (tag === 'a') {
                    desc = 'Enlace: ' + (texto || el.getAttribute('href') || 'sin texto');
                } else {
                    desc = tag + ': ' + (texto || label || 'elemento interactivo');
                }

                datosElementos.push({
                    id: contadorId,
                    selector: "[data-agent-id='" + contadorId + "']",
                    desc: desc
                });
                contadorId++;
            }
        });
    });
    return datosElementos;
}
"""

def detectar_bucle(historial_pasos, accion_actual, selector_actual):
    """Detecta si el agente está repitiendo la misma acción en el mismo selector"""
    if len(historial_pasos) < 2:
        return False
    
    ultimos = historial_pasos[-2:]
    repeticiones = sum(
        1 for p in ultimos 
        if p["accion"] == accion_actual and p["selector"] == selector_actual
    )
    return repeticiones >= 2

def formatear_historial_compacto(historial_pasos, max_mostrar=4):
    """Genera un historial compacto para no saturar el contexto del LLM"""
    if not historial_pasos:
        return "Ningún paso ejecutado todavía."
    
    # Mostrar solo los últimos N pasos para modelos pequeños
    pasos_a_mostrar = historial_pasos[-max_mostrar:]
    lineas = []
    for p in pasos_a_mostrar:
        linea = f"Paso {p['paso']}: {p['accion'].upper()} en {p['selector']}"
        if p["texto"]:
            linea += f" (escribió: '{p['texto']}')"
        linea += f" → {p['resultado']}"
        lineas.append(linea)
    
    return "\n".join(lineas)

async def ejecutar_agente_autonomo(url, datos_requeridos, meta, api_key, proveedor, modelo, headless=True, max_pasos=10):
    """
    Función generadora asíncrona que ejecuta el agente autónomo multitarea paso a paso.
    Yields diccionarios de progreso en tiempo real y finaliza con el reporte corporativo de QA.
    """
    directorio_evidencia = "screenshots"
    if not os.path.exists(directorio_evidencia):
        os.makedirs(directorio_evidencia)
    else:
        for archivo in os.listdir(directorio_evidencia):
            if archivo.endswith(".png"):
                try:
                    os.remove(os.path.join(directorio_evidencia, archivo))
                except Exception:
                    pass

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        context = await browser.new_context(viewport={"width": 1280, "height": 800})
        page = await context.new_page()
        
        historial_pasos = []
        estado_final = "Fallido"
        duracion_inicio = datetime.now()
        url_anterior = ""
        conteo_waits_consecutivos = 0
        
        yield {
            "tipo": "log",
            "mensaje": f"[INIT] Iniciando navegador. Conectando a {url}...",
            "captura": None,
            "pasos": historial_pasos
        }
        
        try:
            await page.goto(url, timeout=30000, wait_until="load")
            await page.wait_for_timeout(2000)
            
            for paso_actual in range(1, max_pasos + 1):
                url_actual = page.url
                
                # 1. Tomar captura de pantalla
                ruta_screenshot = os.path.join(directorio_evidencia, f"paso_{paso_actual}.png")
                await page.screenshot(path=ruta_screenshot)
                
                # 2. Extraer elementos interactivos con descripciones legibles
                elementos = await page.evaluate(JS_EXTRAER_ELEMENTOS)
                
                # Formatear elementos de forma ultra-compacta para modelos pequeños
                lista_elementos = ""
                for el in elementos:
                    lista_elementos += f"- {el['selector']}: {el['desc']}\n"
                
                if not lista_elementos:
                    lista_elementos = "(No se encontraron elementos interactivos en la página)"
                
                # 3. Detectar cambio de URL
                cambio_url = ""
                if url_anterior and url_actual != url_anterior:
                    cambio_url = f"\n¡NOTA! La URL cambió de {url_anterior} a {url_actual}. Analiza la nueva página."
                url_anterior = url_actual
                
                # 4. Historial compacto
                historial_compacto = formatear_historial_compacto(historial_pasos)
                
                # 5. Advertencia anti-bucle
                aviso_bucle = ""
                if conteo_waits_consecutivos >= 2:
                    aviso_bucle = "\nALERTA: LLEVAS DEMASIADOS WAITs SEGUIDOS. Debes hacer click, fill o finalizar. NO hagas wait otra vez."
                
                # 6. Construir prompt compacto
                prompt_usuario = f"""URL: {url_actual}
Paso: {paso_actual}/{max_pasos}
Meta: {meta}
Datos: {datos_requeridos}{cambio_url}{aviso_bucle}

Elementos en pantalla:
{lista_elementos}
Historial:
{historial_compacto}

¿Qué acción tomar? Responde con JSON."""
                
                yield {
                    "tipo": "log",
                    "mensaje": f"[ANÁLISIS] Analizando pantalla en Paso {paso_actual}... Consultando al LLM.",
                    "captura": ruta_screenshot,
                    "pasos": historial_pasos
                }
                
                # 7. Llamar al LLM
                decision = None
                try:
                    respuesta_cruda = llamar_llm(api_key, proveedor, modelo, prompt_usuario)
                    respuesta_limpia = limpiar_json_respuesta(respuesta_cruda)
                    decision = json.loads(respuesta_limpia)
                except Exception as e:
                    yield {
                        "tipo": "log",
                        "mensaje": f"[ALERTA] Error consultando al LLM: {str(e)[:150]}. Reintentando...",
                        "captura": ruta_screenshot,
                        "pasos": historial_pasos
                    }
                    await page.wait_for_timeout(2000)
                    # Segundo intento con prompt aún más simple
                    try:
                        prompt_simple = f"Meta: {meta}\nDatos: {datos_requeridos}\nElementos:\n{lista_elementos}\n¿Qué acción tomar? Responde JSON: {{\"accion\":\"...\",\"selector_sugerido\":\"...\",\"texto_a_escribir\":\"...\",\"razonamiento\":\"...\"}}"
                        respuesta_cruda = llamar_llm(api_key, proveedor, modelo, prompt_simple)
                        respuesta_limpia = limpiar_json_respuesta(respuesta_cruda)
                        decision = json.loads(respuesta_limpia)
                    except Exception as e2:
                        decision = {
                            "accion": "wait",
                            "selector_sugerido": "",
                            "texto_a_escribir": "",
                            "razonamiento": f"Fallo del LLM (reintento): {str(e2)[:80]}."
                        }
                
                # Filtro de decisiones vacías/None — Early Stopping
                if not decision or not decision.get("accion") or str(decision.get("accion")).lower().strip() in ("none", ""):
                    accion = "finalizar"
                    razonamiento = "El LLM no devolvió una acción válida. Finalizando ejecución."
                    selector = ""
                    texto = ""
                else:
                    accion = decision.get("accion", "wait").lower().strip()
                    selector = decision.get("selector_sugerido", "").strip()
                    texto = decision.get("texto_a_escribir", "").strip()
                    razonamiento = decision.get("razonamiento", "").strip()
                
                # 8. Anti-bucle: si repite la misma acción+selector, forzar cambio
                if accion in ("click", "fill") and detectar_bucle(historial_pasos, accion, selector):
                    yield {
                        "tipo": "log",
                        "mensaje": f"[BUCLE] Bucle detectado: {accion.upper()} en {selector} se repitió. Forzando finalización.",
                        "captura": ruta_screenshot,
                        "pasos": historial_pasos
                    }
                    accion = "finalizar"
                    razonamiento = "El agente detectó un bucle repetitivo y decidió finalizar. Revisar si la meta se cumplió parcialmente."
                
                # 9. Anti-bucle de waits consecutivos
                if accion == "wait":
                    conteo_waits_consecutivos += 1
                    if conteo_waits_consecutivos >= 3:
                        accion = "finalizar"
                        razonamiento = "Demasiados WAITs consecutivos sin progreso. El agente no puede avanzar más."
                        conteo_waits_consecutivos = 0
                else:
                    conteo_waits_consecutivos = 0
                
                yield {
                    "tipo": "log",
                    "mensaje": f"[ACCIÓN] IA decidió: **{accion.upper()}** en selector: `{selector}`. Razón: {razonamiento}",
                    "captura": ruta_screenshot,
                    "pasos": historial_pasos
                }
                
                # Registrar el paso
                paso_registro = {
                    "paso": paso_actual,
                    "accion": accion,
                    "selector": selector if selector else "N/A",
                    "texto": texto,
                    "razonamiento": razonamiento,
                    "resultado": "Exitoso",
                    "screenshot_path": ruta_screenshot
                }
                
                # 10. Ejecutar acción
                if accion == "finalizar":
                    keywords_fallo = ["fallo", "error", "falló", "no pudo", "bucle", "imposible", "fallido", "falla"]
                    keywords_exito = ["éxito", "exitoso", "exitosa", "completad", "pasa", "meta cumplida", 
                                      "correctamente", "satisfactoriamente", "logrado", "verificado", "correcto"]
                    
                    razon_lower = razonamiento.lower()
                    if any(kw in razon_lower for kw in keywords_fallo):
                        estado_final = "Fallido"
                        paso_registro["resultado"] = "Fallido"
                    elif any(kw in razon_lower for kw in keywords_exito):
                        estado_final = "Exitoso"
                    else:
                        estado_final = "Exitoso"  # Si finaliza sin error explícito, es exitoso
                    
                    historial_pasos.append(paso_registro)
                    break  # EARLY STOP inmediato
                    
                elif accion == "click":
                    if not selector:
                        paso_registro["resultado"] = "Fallido"
                        paso_registro["razonamiento"] += " (Error: Falta selector)"
                        historial_pasos.append(paso_registro)
                    else:
                        try:
                            await page.wait_for_selector(selector, timeout=5000)
                            elemento_handle = await page.query_selector(selector)
                            if elemento_handle:
                                await elemento_handle.scroll_into_view_if_needed()
                            await page.click(selector, timeout=5000)
                            historial_pasos.append(paso_registro)
                        except Exception as err:
                            paso_registro["resultado"] = "Fallido"
                            paso_registro["razonamiento"] += f" (Error click: {str(err)[:80]})"
                            historial_pasos.append(paso_registro)
                            yield {
                                "tipo": "log",
                                "mensaje": f"[ALERTA] Error en click: {str(err)[:100]}",
                                "captura": ruta_screenshot,
                                "pasos": historial_pasos
                            }
                            
                elif accion == "fill":
                    if not selector:
                        paso_registro["resultado"] = "Fallido"
                        paso_registro["razonamiento"] += " (Error: Falta selector)"
                        historial_pasos.append(paso_registro)
                    else:
                        try:
                            await page.wait_for_selector(selector, timeout=5000)
                            await page.focus(selector)
                            # Limpiar campo antes de escribir
                            await page.fill(selector, "")
                            await page.type(selector, texto, delay=30)
                            historial_pasos.append(paso_registro)
                        except Exception as err:
                            paso_registro["resultado"] = "Fallido"
                            paso_registro["razonamiento"] += f" (Error fill: {str(err)[:80]})"
                            historial_pasos.append(paso_registro)
                            yield {
                                "tipo": "log",
                                "mensaje": f"[ALERTA] Error en fill: {str(err)[:100]}",
                                "captura": ruta_screenshot,
                                "pasos": historial_pasos
                            }
                            
                elif accion == "wait":
                    await page.wait_for_timeout(2000)
                    historial_pasos.append(paso_registro)
                
                # Esperar carga de la página tras la acción
                try:
                    await page.wait_for_load_state("networkidle", timeout=3000)
                except Exception:
                    pass
                await page.wait_for_timeout(1000)
                
            else:
                yield {
                    "tipo": "log",
                    "mensaje": f"[ALERTA] Se alcanzó el límite máximo de {max_pasos} pasos.",
                    "captura": None,
                    "pasos": historial_pasos
                }
                estado_final = "Fallido"
                
        except Exception as e:
            estado_final = "Fallido"
            ruta_error_screenshot = os.path.join(directorio_evidencia, "error_fatal.png")
            try:
                await page.screenshot(path=ruta_error_screenshot)
            except Exception:
                ruta_error_screenshot = None
                
            historial_pasos.append({
                "paso": len(historial_pasos) + 1,
                "accion": "error_fatal",
                "selector": "N/A",
                "texto": "",
                "razonamiento": f"Excepción fatal: {str(e)[:200]}",
                "resultado": "Fallido",
                "screenshot_path": ruta_error_screenshot
            })
            
            yield {
                "tipo": "log",
                "mensaje": f"[ERROR] Error fatal: {str(e)[:200]}",
                "captura": ruta_error_screenshot,
                "pasos": historial_pasos
            }
        finally:
            duracion_total = (datetime.now() - duracion_inicio).total_seconds()
            await browser.close()
            
        # Filtrar pasos vacíos o con datos None del historial final
        historial_pasos = [
            p for p in historial_pasos
            if p.get("accion") and str(p["accion"]).lower() not in ("none", "") and p.get("razonamiento")
        ]
        
        # Renumerar pasos tras la limpieza
        for idx, p in enumerate(historial_pasos):
            p["paso"] = idx + 1
        
        # Llama al compilador LLM para generar el reporte corporativo
        yield {
            "tipo": "log",
            "mensaje": "[REPORTE] Compilando el Reporte Corporativo de QA...",
            "captura": None,
            "pasos": historial_pasos
        }
        
        reporte_corporativo = compilar_reporte_corporativo(
            api_key=api_key,
            proveedor=proveedor,
            modelo=modelo,
            meta=meta,
            datos_requeridos=datos_requeridos,
            historial_pasos=historial_pasos,
            estado_final=estado_final
        )
        
        # Reportar resultado final
        yield {
            "tipo": "finalizado",
            "estado": estado_final,
            "duracion": duracion_total,
            "pasos": historial_pasos,
            "reporte_corporativo": reporte_corporativo
        }
