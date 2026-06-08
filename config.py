import os
from dotenv import load_dotenv

# Cargar variables de entorno desde el archivo .env en el directorio actual
load_dotenv()

# --- CONFIGURACIÓN DE LLM ---
# API Keys para los motores de inteligencia artificial
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# --- CONFIGURACIÓN DE CORREO (SMTP) ---
# Gmail remitente y contraseña de aplicación para el envío de notificaciones automáticas
EMAIL_SENDER = os.getenv("EMAIL_SENDER", "")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD", "")
