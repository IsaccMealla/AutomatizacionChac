import sys
import importlib
import requests

# Forzar la recarga de módulos locales para evitar cacheos de Streamlit
if "agent" in sys.modules:
    importlib.reload(sys.modules["agent"])
if "qa_email_sender" in sys.modules:
    importlib.reload(sys.modules["qa_email_sender"])
if "config" in sys.modules:
    importlib.reload(sys.modules["config"])

import streamlit as st
import streamlit.components.v1 as components
import asyncio
import os
import config
from agent import ejecutar_agente_autonomo
from qa_email_sender import generar_html_reporte_corporativo, enviar_correo_corporativo

def obtener_modelos_ollama():
    """Realiza una petición a la API local de Ollama para listar los modelos instalados."""
    try:
        r = requests.get("http://localhost:11434/api/tags", timeout=2)
        if r.status_code == 200:
            data = r.json()
            return [m["name"] for m in data.get("models", [])]
    except Exception:
        pass
    return []

# --- CONFIGURACIÓN DE PÁGINA ---
st.set_page_config(
    page_title="QA Agent Pro | Pruebas Corporativas",
    page_icon="📋",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- INICIALIZAR ESTADO DEL TEMA ---
if "dark_mode" not in st.session_state:
    st.session_state.dark_mode = False

# --- ESTILOS CSS BASE (Aesthetic Premium + Lucide Icons CDN) ---
st.markdown("""
<link href="https://unpkg.com/lucide-static@latest/font/lucide.min.css" rel="stylesheet">
<style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Outfit', sans-serif;
    }
    
    .stButton>button {
        border-radius: 8px;
        font-weight: 600;
        transition: all 0.3s ease;
    }
    
    .main-header {
        background: linear-gradient(135deg, #0F172A 0%, #1E3A8A 100%);
        padding: 30px;
        border-radius: 12px;
        color: white;
        margin-bottom: 25px;
        box-shadow: 0 4px 15px rgba(15, 23, 42, 0.2);
        display: flex;
        align-items: center;
        gap: 18px;
    }
    
    .main-header .header-icon {
        width: 48px;
        height: 48px;
        background: rgba(255,255,255,0.15);
        border-radius: 10px;
        display: flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
    }
    
    .main-header .header-icon i {
        font-size: 26px;
        color: #93C5FD;
    }
    
    .main-header h1 {
        color: white !important;
        margin: 0;
        font-size: 2.2rem;
        font-weight: 700;
    }
    
    .main-header p {
        margin: 5px 0 0 0;
        font-size: 1.1rem;
        opacity: 0.9;
    }
    
    .metric-card {
        background-color: #f8fafc;
        border: 1px solid #e2e8f0;
        padding: 15px;
        border-radius: 8px;
        text-align: center;
        box-shadow: 0 1px 3px rgba(0,0,0,0.05);
    }
    
    .metric-value {
        font-size: 1.8rem;
        font-weight: 700;
        color: #1e3a8a;
    }
    
    .metric-label {
        font-size: 0.85rem;
        color: #64748b;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }

    .screenshot-container {
        border: 2px solid #e2e8f0;
        border-radius: 8px;
        padding: 5px;
        background-color: #f1f5f9;
        text-align: center;
        margin-bottom: 15px;
    }
    
    .sidebar-section-title {
        font-size: 0.95rem;
        font-weight: 600;
        color: #475569;
        display: flex;
        align-items: center;
        gap: 8px;
        margin-bottom: 8px;
        padding: 6px 0;
    }
    
    .sidebar-section-title i {
        font-size: 16px;
        color: #1E3A8A;
    }
    
    .status-badge {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 6px 14px;
        border-radius: 6px;
        font-weight: 600;
        font-size: 0.85rem;
        letter-spacing: 0.02em;
    }
    
    .status-badge.success {
        background-color: rgba(16, 185, 129, 0.1);
        color: #059669;
        border: 1px solid #059669;
    }
    
    .status-badge.error {
        background-color: rgba(239, 68, 68, 0.1);
        color: #DC2626;
        border: 1px solid #DC2626;
    }
    
    .status-badge i {
        font-size: 14px;
    }
    
    .section-title {
        display: flex;
        align-items: center;
        gap: 10px;
        font-size: 1.1rem;
        font-weight: 600;
        color: #1E293B;
    }
    
    .section-title i {
        font-size: 18px;
        color: #1E3A8A;
    }
</style>
""", unsafe_allow_html=True)

# --- CSS DINÁMICO PARA MODO OSCURO ---
if st.session_state.dark_mode:
    st.markdown("""
    <style>
        .stApp {
            background-color: #0F172A !important;
            color: #E2E8F0 !important;
        }
        
        .main-header {
            background: linear-gradient(135deg, #1E293B 0%, #312E81 100%) !important;
            box-shadow: 0 4px 15px rgba(0, 0, 0, 0.4) !important;
        }
        
        .metric-card {
            background-color: #1E293B !important;
            border-color: #334155 !important;
        }
        
        .metric-value {
            color: #93C5FD !important;
        }
        
        .metric-label {
            color: #94A3B8 !important;
        }
        
        .screenshot-container {
            border-color: #334155 !important;
            background-color: #1E293B !important;
        }
        
        /* Streamlit native overrides */
        .stTextInput > div > div > input,
        .stTextArea > div > div > textarea,
        .stSelectbox > div > div > div {
            background-color: #1E293B !important;
            color: #E2E8F0 !important;
            border-color: #334155 !important;
        }
        
        .stMarkdown, .stMarkdown p, .stMarkdown li, .stMarkdown span {
            color: #CBD5E1 !important;
        }
        
        h1, h2, h3, h4, h5, h6 {
            color: #F1F5F9 !important;
        }
        
        .stExpander {
            background-color: #1E293B !important;
            border-color: #334155 !important;
        }
        
        [data-testid="stSidebar"] {
            background-color: #1E293B !important;
        }
        
        [data-testid="stSidebar"] .stMarkdown,
        [data-testid="stSidebar"] .stMarkdown p,
        [data-testid="stSidebar"] label {
            color: #CBD5E1 !important;
        }
        
        .stButton>button {
            background-color: #334155 !important;
            color: #E2E8F0 !important;
            border-color: #475569 !important;
        }
        
        .stButton>button:hover {
            background-color: #475569 !important;
            border-color: #64748B !important;
        }
        
        .stDownloadButton>button {
            background-color: #1E3A8A !important;
            color: #FFFFFF !important;
        }
        
        hr {
            border-color: #334155 !important;
        }
        
        .section-title {
            color: #F1F5F9 !important;
        }
        
        .section-title i {
            color: #93C5FD !important;
        }
        
        .sidebar-section-title {
            color: #CBD5E1 !important;
        }
        
        .sidebar-section-title i {
            color: #93C5FD !important;
        }
    </style>
    """, unsafe_allow_html=True)

# --- TÍTULO PRINCIPAL ---
st.markdown("""
<div class="main-header">
    <div class="header-icon">
        <i class="lucide-clipboard-check"></i>
    </div>
    <div>
        <h1>QA Agent Pro — Multitask Edition</h1>
        <p>Agente de QA Autónomo Multitarea y Generador de Reportes Corporativos</p>
    </div>
</div>
""", unsafe_allow_html=True)

# --- SIDEBAR: TOGGLE DE TEMA ---
st.sidebar.markdown("---")
st.session_state.dark_mode = st.sidebar.toggle("Modo Oscuro", value=st.session_state.dark_mode)

# --- SIDEBAR: CONFIGURACIÓN LLM Y SMTP ---
st.sidebar.markdown('<div class="sidebar-section-title"><i class="lucide-cpu"></i> Configuración de IA</div>', unsafe_allow_html=True)

proveedor_llm = st.sidebar.selectbox(
    "Proveedor del LLM",
    ["Gemini", "OpenAI", "Ollama (Local)"],
    index=0
)

api_key = ""

if proveedor_llm == "Gemini":
    default_key = config.GEMINI_API_KEY
    api_key = st.sidebar.text_input("Gemini API Key", value=default_key, type="password")
    seleccion_modelo = st.sidebar.selectbox(
        "Modelo de Gemini",
        ["gemini-1.5-flash", "gemini-1.5-pro", "gemini-2.0-flash", "gemini-2.5-flash", "Otro (Especificar)"],
        index=0
    )
    if seleccion_modelo == "Otro (Especificar)":
        modelo_llm = st.sidebar.text_input("Especificar modelo de Gemini", value="gemini-1.5-flash")
    else:
        modelo_llm = seleccion_modelo
elif proveedor_llm == "OpenAI":
    default_key = config.OPENAI_API_KEY
    api_key = st.sidebar.text_input("OpenAI API Key", value=default_key, type="password")
    seleccion_modelo = st.sidebar.selectbox(
        "Modelo de OpenAI",
        ["gpt-4o-mini", "gpt-4o", "Otro (Especificar)"],
        index=0
    )
    if seleccion_modelo == "Otro (Especificar)":
        modelo_llm = st.sidebar.text_input("Especificar modelo de OpenAI", value="gpt-4o-mini")
    else:
        modelo_llm = seleccion_modelo
else: # Ollama (Local)
    modelos_locales = obtener_modelos_ollama()
    if modelos_locales:
        modelo_llm = st.sidebar.selectbox(
            "Selecciona tu LLM Local (Ollama)",
            modelos_locales,
            index=0
        )
    else:
        st.sidebar.warning("No se detectó Ollama en http://localhost:11434. Asegúrate de iniciar la aplicación local.")
        modelo_llm = st.sidebar.text_input("Ingresar modelo local manualmente", value="llama3")

st.sidebar.markdown("---")
st.sidebar.markdown('<div class="sidebar-section-title"><i class="lucide-mail"></i> Configuración de Correo (Remitente)</div>', unsafe_allow_html=True)
smtp_user = st.sidebar.text_input("Correo Gmail Remitente", value=config.EMAIL_SENDER, placeholder="ejemplo@gmail.com")
smtp_password = st.sidebar.text_input("Contraseña de Aplicación", value=config.EMAIL_PASSWORD, type="password")

with st.sidebar.expander("Ayuda de SMTP"):
    st.markdown("""
    Debes utilizar una **Contraseña de Aplicación de 16 dígitos** provista por tu panel de Cuenta de Google (Seguridad -> Verificación en 2 pasos -> Contraseñas de aplicaciones).
    """)

# --- PANEL CENTRAL: FORMULARIO MULTITAREA ---
col_form, col_adv = st.columns([2, 1])

with col_form:
    st.markdown('<div class="section-title"><i class="lucide-file-text"></i> Configuración de la Prueba</div>', unsafe_allow_html=True)
    st.markdown("")
    url_target = st.text_input("URL del sistema a probar", "https://the-internet.herokuapp.com/login")
    
    col_autor, col_id = st.columns(2)
    with col_autor:
        test_autor = st.text_input("Autor del Test", "Agente QA Autónomo")
    with col_id:
        codigo_id = st.text_input("Código correlativo (ID)", "101", help="Identificador numérico. Ej: '101' creará el reporte con ID 'TQA-101'")

    datos_requeridos = st.text_area(
        "Datos Requeridos de Prueba", 
        value="Paciente: Juan Pérez\nCédula: 123456\nMódulo: Registro / Pacientes",
        height=100,
        help="Introduce los datos que usará el agente para rellenar formularios, realizar búsquedas o validaciones."
    )
    
    test_goal = st.text_area(
        "Instrucción de Flujo Libre (Meta)", 
        value="Escribe el usuario 'tomsmith' en el campo username, la contraseña 'SuperSecretPassword!' en password, haz click en el botón de submit, verifica que cargue la página Secure Area y haz click en Logout.",
        height=100,
        help="Escribe detalladamente las instrucciones de la prueba en lenguaje natural."
    )

with col_adv:
    st.markdown('<div class="section-title"><i class="lucide-settings"></i> Parámetros de Ejecución</div>', unsafe_allow_html=True)
    st.markdown("")
    max_steps = st.slider("Límite de pasos del agente", min_value=3, max_value=20, value=12, step=1)
    headless_mode = st.checkbox("Modo Invisible (Headless)", value=True)
    
    st.markdown("---")
    st.markdown("""
    **Modo Multitarea**: 
    El agente no tiene flujos de navegación fijos. Utiliza Playwright para leer los campos en pantalla y decide qué acción tomar dinámicamente según tu instrucción.
    """)

st.markdown("---")

if "corp_results" not in st.session_state:
    st.session_state.corp_results = None

# --- ACCIÓN DE EJECUCIÓN ---
if st.button("Iniciar Agente Autónomo QA", use_container_width=True, type="primary"):
    if proveedor_llm != "Ollama (Local)" and not api_key:
        st.error("Por favor ingresa la API Key del LLM en el menú lateral.")
    else:
        st.session_state.corp_results = None
        
        st.markdown('<div class="section-title"><i class="lucide-play-circle"></i> Ejecución del Agente en Tiempo Real</div>', unsafe_allow_html=True)
        status_box = st.info("Abriendo navegador e inyectando indexadores dinámicos...")
        
        col_logs, col_img = st.columns([1, 1])
        with col_logs:
            st.markdown('<div class="section-title"><i class="lucide-scroll-text"></i> Registros de la IA</div>', unsafe_allow_html=True)
            logs_area = st.empty()
            logs_history = []
        with col_img:
            st.markdown('<div class="section-title"><i class="lucide-monitor"></i> Pantalla del Navegador</div>', unsafe_allow_html=True)
            img_placeholder = st.empty()
            
        async def correr_flujo_multitarea():
            generator = ejecutar_agente_autonomo(
                url=url_target,
                datos_requeridos=datos_requeridos,
                meta=test_goal,
                api_key=api_key,
                proveedor=proveedor_llm,
                modelo=modelo_llm,
                headless=headless_mode,
                max_pasos=max_steps
            )
            
            async for update in generator:
                if update["tipo"] == "log":
                    logs_history.append(update["mensaje"])
                    logs_area.text_area("Registros de Actividad", value="\n".join(logs_history), height=300, key=f"log_multitask_{len(logs_history)}")
                    # Limpiar prefijos de tags para el status_box
                    msg_limpio = update["mensaje"]
                    for tag in ["[INIT]", "[ANÁLISIS]", "[ACCIÓN]", "[ALERTA]", "[BUCLE]", "[ERROR]", "[REPORTE]"]:
                        msg_limpio = msg_limpio.replace(tag, "").strip()
                    status_box.info(msg_limpio.split(". Razón:")[0])
                    if update["captura"] and os.path.exists(update["captura"]):
                        img_placeholder.image(update["captura"], use_container_width=True)
                elif update["tipo"] == "finalizado":
                    return update
            return None

        with st.spinner("El agente está ejecutando tu meta y compilando el reporte..."):
            try:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                resultados = loop.run_until_complete(correr_flujo_multitarea())
                loop.close()
                
                if resultados:
                    st.session_state.corp_results = resultados
                    st.markdown(
                        '<span class="status-badge success"><i class="lucide-check-circle-2"></i> Prueba Completada — El reporte corporativo de QA ha sido generado.</span>',
                        unsafe_allow_html=True
                    )
                    status_box.success("Prueba Completada. El reporte corporativo de QA ha sido generado.")
                else:
                    st.error("No se pudieron recopilar los resultados.")
            except Exception as e:
                st.markdown(
                    f'<span class="status-badge error"><i class="lucide-x-circle"></i> Error durante la ejecución del agente: {str(e)}</span>',
                    unsafe_allow_html=True
                )

# --- VISUALIZACIÓN Y ACCIONES DEL REPORTE CORPORATIVO ---
if st.session_state.corp_results:
    res = st.session_state.corp_results
    reporte_corp = res["reporte_corporativo"]
    
    st.markdown("---")
    st.markdown('<div class="section-title" style="font-size:1.4rem;"><i class="lucide-file-badge"></i> Reporte Corporativo de Pruebas de QA</div>', unsafe_allow_html=True)
    
    # Generar el HTML del reporte corporativo completo
    html_content = generar_html_reporte_corporativo(
        reporte_corp=reporte_corp,
        autor=test_autor,
        datos_requeridos=datos_requeridos,
        pasos_tecnicos=res["pasos"],
        codigo_id=codigo_id
    )
    
    # Grid de acciones (Descargar / Enviar por Correo)
    c_down, c_email = st.columns(2)
    
    with c_down:
        st.download_button(
            label="Descargar Reporte HTML Corporativo",
            data=html_content,
            file_name=f"reporte_tqa_{codigo_id}_{reporte_corp.get('modulo','general').lower()}.html",
            mime="text/html",
            use_container_width=True
        )
        st.caption("El archivo descargado contiene la estructura de QA y todas las imágenes integradas para visualización sin conexión.")
        
    with c_email:
        correo_destino = st.text_input("Enviar reporte a:", "destinatario@gmail.com", key="dest_email_input")
        if st.button("Enviar Reporte Corporativo por Correo", use_container_width=True):
            if not smtp_user or not smtp_password or not correo_destino:
                st.error("Por favor completa el correo remitente, contraseña de aplicación SMTP (sidebar) y el correo destino.")
            else:
                with st.spinner("Enviando correo con smtplib..."):
                    try:
                        temp_report_path = "reporte_corporativo_temp.html"
                        with open(temp_report_path, "w", encoding="utf-8") as f:
                            f.write(html_content)
                        
                        enviar_correo_corporativo(
                            destinatario=correo_destino,
                            remitente=smtp_user,
                            password=smtp_password,
                            reporte_corp=reporte_corp,
                            autor=test_autor,
                            datos_requeridos=datos_requeridos,
                            pasos_tecnicos=res["pasos"],
                            codigo_id=codigo_id,
                            report_filepath=temp_report_path
                        )
                        st.markdown(
                            f'<span class="status-badge success"><i class="lucide-send"></i> Reporte enviado con éxito a <strong>{correo_destino}</strong>.</span>',
                            unsafe_allow_html=True
                        )
                        
                        if os.path.exists(temp_report_path):
                            os.remove(temp_report_path)
                    except Exception as em:
                        st.markdown(
                            f'<span class="status-badge error"><i class="lucide-x-circle"></i> Error al enviar el correo: {str(em)}</span>',
                            unsafe_allow_html=True
                        )
                        
    st.markdown("---")
    
    # Vista previa en Iframe del reporte exacto
    st.markdown('<div class="section-title" style="font-size:1.1rem;"><i class="lucide-eye"></i> Vista Previa del Reporte de Pruebas Oficial</div>', unsafe_allow_html=True)
    components.html(html_content, height=800, scrolling=True)