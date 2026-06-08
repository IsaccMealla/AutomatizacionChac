import os
import smtplib
import base64
import random
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from datetime import datetime

def file_to_base64(filepath):
    """Convierte una imagen local en una cadena Base64 para incrustarla en HTML"""
    if not filepath or not os.path.exists(filepath):
        return ""
    try:
        with open(filepath, "rb") as image_file:
            encoded_bytes = base64.b64encode(image_file.read())
            return f"data:image/png;base64,{encoded_bytes.decode('utf-8')}"
    except Exception as e:
        print(f"Error al codificar imagen a base64: {e}")
        return ""

def generar_html_reporte_corporativo(reporte_corp, autor, datos_requeridos, pasos_tecnicos, codigo_id=None):
    """
    Genera un reporte HTML corporativo siguiendo estrictamente la plantilla requerida.
    """
    # Formatear metadatos generales
    fecha_str = datetime.now().strftime("%d/%m/%Y")
    tqa_id = f"TQA-{codigo_id if codigo_id else random.randint(100, 999)}"
    
    titulo = reporte_corp.get("titulo_test", "Reporte de QA Funcional")
    caso_uso = reporte_corp.get("caso_de_uso", "Gestión de Módulo")
    modulo = reporte_corp.get("modulo", "General")
    descripcion = reporte_corp.get("descripcion", "N/A")
    prerrequisitos = reporte_corp.get("prerrequisitos", "N/A")
    postcondiciones = reporte_corp.get("postcondiciones", "N/A")
    notas = reporte_corp.get("notas", "Ninguna")

    # Formatear datos requeridos en formato visible y limpio
    datos_formateados = ""
    if datos_requeridos:
        datos_lineas = datos_requeridos.strip().split("\n")
        for linea in datos_lineas:
            datos_formateados += f"<div>• {linea.strip()}</div>"
    else:
        datos_formateados = "Sin datos requeridos específicos"

    # --- TABLA 1: FLUJO DE PASOS EJECUTADOS ---
    # | PASO | ENTRADA O ACCIÓN | RESULTADO ESPERADO | RESULTADO OBTENIDO | DEFECTOS | PASA / FALLA |
    filas_tabla1 = ""
    for p in reporte_corp.get("pasos_tabla", []):
        pasa_falla = p.get("pasa_falla", "Pasa").upper()
        color_pasa = "#10B981" if pasa_falla == "PASA" else "#EF4444"
        bg_pasa = "rgba(16, 185, 129, 0.1)" if pasa_falla == "PASA" else "rgba(239, 68, 68, 0.1)"
        
        filas_tabla1 += f"""
        <tr>
            <td style="padding: 10px; border: 1px solid #CBD5E1; text-align: center; font-weight: bold; color: #334155;">{p.get('paso')}</td>
            <td style="padding: 10px; border: 1px solid #CBD5E1; color: #1E293B;">{p.get('entrada_accion')}</td>
            <td style="padding: 10px; border: 1px solid #CBD5E1; color: #475569;">{p.get('resultado_esperado')}</td>
            <td style="padding: 10px; border: 1px solid #CBD5E1; color: #1E293B;">{p.get('resultado_obtenido')}</td>
            <td style="padding: 10px; border: 1px solid #CBD5E1; color: #94A3B8; font-style: italic;">{p.get('defectos', 'Ninguno')}</td>
            <td style="padding: 10px; border: 1px solid #CBD5E1; text-align: center;">
                <span style="color: {color_pasa}; background-color: {bg_pasa}; padding: 4px 8px; border-radius: 4px; font-weight: bold; font-size: 0.85em; border: 1px solid {color_pasa};">{pasa_falla}</span>
            </td>
        </tr>
        """

    # --- TABLA 2: REGISTRO DE EVIDENCIAS VISUALES ---
    # | PASO | ENTRADA O ACCIÓN | OBSERVACIONES | EVIDENCIA |
    filas_tabla2 = ""
    for p in reporte_corp.get("pasos_tabla", []):
        num_paso = p.get("paso")
        
        # Buscar la captura de pantalla correspondiente en pasos_tecnicos
        screenshot_html = '<span style="color: #94A3B8;">Sin evidencia</span>'
        img_b64 = ""
        
        # Mapear por el paso
        for pt in pasos_tecnicos:
            if pt.get("paso") == num_paso:
                img_path = pt.get("screenshot_path", "")
                if img_path and os.path.exists(img_path):
                    img_b64 = file_to_base64(img_path)
                    if img_b64:
                        screenshot_html = f"""
                        <a href="{img_b64}" target="_blank" style="text-decoration: none;">
                            <img src="{img_b64}" alt="Captura Paso {num_paso}" style="max-width: 250px; border-radius: 4px; border: 1px solid #CBD5E1; box-shadow: 0 2px 4px rgba(0,0,0,0.08); transition: transform 0.2s;" />
                        </a>
                        """
                break
                
        # Observaciones del paso es lo mismo que el resultado obtenido / razonamiento
        observaciones = p.get("resultado_obtenido", "")
        if p.get("defectos") and p.get("defectos").lower() != "ninguno":
            observaciones += f"<br/><strong style='color:#EF4444;'>Defecto: {p.get('defectos')}</strong>"

        filas_tabla2 += f"""
        <tr>
            <td style="padding: 10px; border: 1px solid #CBD5E1; text-align: center; font-weight: bold; color: #334155;">{num_paso}</td>
            <td style="padding: 10px; border: 1px solid #CBD5E1; color: #1E293B;">{p.get('entrada_accion')}</td>
            <td style="padding: 10px; border: 1px solid #CBD5E1; color: #475569; font-size: 0.9em;">{observaciones}</td>
            <td style="padding: 10px; border: 1px solid #CBD5E1; text-align: center; background-color: #F8FAFC;">{screenshot_html}</td>
        </tr>
        """

    # Determinar estado de la prueba general
    algun_fallo = any(p.get("pasa_falla", "").lower() == "falla" for p in reporte_corp.get("pasos_tabla", []))
    estado_test = "FALLA" if algun_fallo else "PASA"
    color_estado = "#EF4444" if estado_test == "FALLA" else "#10B981"
    bg_estado_badge = "rgba(239, 68, 68, 0.1)" if estado_test == "FALLA" else "rgba(16, 185, 129, 0.1)"

    html_template = f"""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Reporte de QA - {tqa_id}</title>
    <style>
        body {{
            font-family: Arial, sans-serif;
            background-color: #F8FAFC;
            color: #1E293B;
            margin: 0;
            padding: 20px;
            font-size: 14px;
        }}
        .report-box {{
            max-width: 1000px;
            margin: 0 auto;
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            padding: 30px;
            border-radius: 6px;
            box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);
        }}
        .header {{
            border-bottom: 3px solid #1E3A8A;
            padding-bottom: 15px;
            margin-bottom: 20px;
        }}
        .header-title {{
            font-size: 20px;
            font-weight: bold;
            color: #1E3A8A;
            margin: 0 0 10px 0;
            text-transform: uppercase;
        }}
        .meta-table {{
            width: 100%;
            border-collapse: collapse;
            margin-bottom: 20px;
        }}
        .meta-table td {{
            padding: 6px 12px;
            border: 1px solid #E2E8F0;
            vertical-align: top;
        }}
        .meta-label {{
            font-weight: bold;
            color: #475569;
            background-color: #F1F5F9;
            width: 20%;
        }}
        .meta-value {{
            color: #0F172A;
        }}
        .section-header {{
            font-size: 15px;
            font-weight: bold;
            color: #1E3A8A;
            border-left: 4px solid #1E3A8A;
            padding-left: 8px;
            margin: 25px 0 12px 0;
            text-transform: uppercase;
        }}
        .table-data {{
            width: 100%;
            border-collapse: collapse;
            margin-bottom: 25px;
        }}
        .table-data th {{
            background-color: #1E3A8A;
            color: #FFFFFF;
            padding: 10px;
            font-weight: bold;
            border: 1px solid #CBD5E1;
            font-size: 12px;
            text-align: center;
        }}
        .table-data td {{
            font-size: 13px;
        }}
        .badge-final {{
            font-size: 18px;
            font-weight: bold;
            color: {color_estado};
            background-color: {bg_estado_badge};
            padding: 6px 20px;
            border-radius: 4px;
            border: 2px solid {color_estado};
            display: inline-block;
        }}
        .footer {{
            margin-top: 40px;
            text-align: center;
            font-size: 11px;
            color: #94A3B8;
            border-top: 1px solid #E2E8F0;
            padding-top: 15px;
        }}
    </style>
</head>
<body>
    <div class="report-box">
        <div class="header">
            <table style="width: 100%; border: none;">
                <tr>
                    <td style="border: none; padding: 0;">
                        <h1 class="header-title">{titulo}</h1>
                    </td>
                    <td style="border: none; padding: 0; text-align: right; vertical-align: top;">
                        <span class="badge-final">{estado_test}</span>
                    </td>
                </tr>
            </table>
        </div>

        <table class="meta-table">
            <tr>
                <td class="meta-label">ID de Prueba:</td>
                <td class="meta-value" style="font-weight: bold; color: #1E3A8A;">{tqa_id}</td>
                <td class="meta-label">Autor:</td>
                <td class="meta-value">{autor}</td>
            </tr>
            <tr>
                <td class="meta-label">Caso de Uso:</td>
                <td class="meta-value">{caso_uso}</td>
                <td class="meta-label">Módulo del Sistema:</td>
                <td class="meta-value">{modulo}</td>
            </tr>
            <tr>
                <td class="meta-label">Fecha del Test:</td>
                <td class="meta-value">{fecha_str}</td>
                <td class="meta-label">Versión de Sistema:</td>
                <td class="meta-value">1.0.0</td>
            </tr>
        </table>

        <div class="section-header">Descripción del Caso de Prueba</div>
        <p style="margin: 0 0 20px 0; line-height: 1.5; color: #334155;">{descripcion}</p>

        <div class="section-header">Datos Requeridos de Prueba</div>
        <div style="background-color: #F8FAFC; border: 1px solid #E2E8F0; padding: 12px; border-radius: 4px; line-height: 1.6; color: #334155; margin-bottom: 20px;">
            {datos_formateados}
        </div>

        <table class="meta-table">
            <tr>
                <td class="meta-label" style="width: 25%;">Prerrequisitos:</td>
                <td class="meta-value">{prerrequisitos}</td>
            </tr>
            <tr>
                <td class="meta-label">Postcondiciones:</td>
                <td class="meta-value">{postcondiciones}</td>
            </tr>
            <tr>
                <td class="meta-label">Notas / Observaciones:</td>
                <td class="meta-value" style="font-style: italic; color: #475569;">{notas}</td>
            </tr>
        </table>

        <div class="section-header">TABLA 1: Flujo de Pasos Ejecutados</div>
        <table class="table-data">
            <thead>
                <tr>
                    <th style="width: 50px;">PASO</th>
                    <th style="width: 200px;">ENTRADA O ACCIÓN</th>
                    <th style="width: 200px;">RESULTADO ESPERADO</th>
                    <th style="width: 200px;">RESULTADO OBTENIDO</th>
                    <th style="width: 150px;">DEFECTOS</th>
                    <th style="width: 100px;">PASA / FALLA</th>
                </tr>
            </thead>
            <tbody>
                {filas_tabla1}
            </tbody>
        </table>

        <div class="section-header">TABLA 2: Registro de Evidencias Visuales</div>
        <table class="table-data">
            <thead>
                <tr>
                    <th style="width: 50px;">PASO</th>
                    <th style="width: 200px;">ENTRADA O ACCIÓN</th>
                    <th>OBSERVACIONES</th>
                    <th style="width: 270px;">EVIDENCIA</th>
                </tr>
            </thead>
            <tbody>
                {filas_tabla2}
            </tbody>
        </table>

        <div class="footer">
            Reporte de Pruebas Corporativo • Generado Autónomamente por Agente QA Pro • &copy; {datetime.now().year}
        </div>
    </div>
</body>
</html>
"""
    return html_template

def enviar_correo_corporativo(destinatario, remitente, password, reporte_corp, autor, datos_requeridos, pasos_tecnicos, codigo_id=None, report_filepath=None):
    """
    Construye y envía el correo electrónico con el reporte corporativo y capturas adjuntas.
    """
    if not destinatario or not remitente or not password:
        raise ValueError("Se requieren destinatario, remitente y contraseña de aplicación SMTP.")

    html_report = generar_html_reporte_corporativo(
        reporte_corp=reporte_corp,
        autor=autor,
        datos_requeridos=datos_requeridos,
        pasos_tecnicos=pasos_tecnicos,
        codigo_id=codigo_id
    )

    tqa_id = f"TQA-{codigo_id if codigo_id else 'General'}"
    titulo = reporte_corp.get("titulo_test", "Reporte de QA")
    algun_fallo = any(p.get("pasa_falla", "").lower() == "falla" for p in reporte_corp.get("pasos_tabla", []))
    estado_test = "FALLA" if algun_fallo else "PASA"

    msg = MIMEMultipart("mixed")
    msg["Subject"] = f"📋 [Reporte QA] {tqa_id} - {titulo} - Resultado: {estado_test}"
    msg["From"] = remitente
    msg["To"] = destinatario

    # Cuerpo del email simple con resumen
    cuerpo_html = f"""
    <html>
      <body style="font-family: Arial, sans-serif; color: #333333; line-height: 1.5; padding: 20px;">
        <h2 style="color: #1E3A8A; border-bottom: 2px solid #1E3A8A; padding-bottom: 10px;">📋 Reporte de QA - {tqa_id}</h2>
        <p>Se adjunta el reporte corporativo formal de las pruebas funcionales autónomas ejecutadas en el sistema.</p>
        
        <table style="width: 100%; max-width: 600px; border-collapse: collapse; margin-top: 15px;">
          <tr>
            <td style="padding: 8px; font-weight: bold; border: 1px solid #E2E8F0; background-color: #F8FAFC; width: 150px;">Caso de Prueba:</td>
            <td style="padding: 8px; border: 1px solid #E2E8F0;">{titulo}</td>
          </tr>
          <tr>
            <td style="padding: 8px; font-weight: bold; border: 1px solid #E2E8F0; background-color: #F8FAFC;">Estado:</td>
            <td style="padding: 8px; border: 1px solid #E2E8F0; font-weight: bold; color: {'#10B981' if estado_test == 'PASA' else '#EF4444'};">{estado_test}</td>
          </tr>
          <tr>
            <td style="padding: 8px; font-weight: bold; border: 1px solid #E2E8F0; background-color: #F8FAFC;">Módulo:</td>
            <td style="padding: 8px; border: 1px solid #E2E8F0;">{reporte_corp.get('modulo', 'General')}</td>
          </tr>
          <tr>
            <td style="padding: 8px; font-weight: bold; border: 1px solid #E2E8F0; background-color: #F8FAFC;">Autor:</td>
            <td style="padding: 8px; border: 1px solid #E2E8F0;">{autor}</td>
          </tr>
        </table>
        
        <p style="margin-top: 20px;">Por favor abre el archivo HTML adjunto para revisar los detalles técnicos del flujo de pasos y el registro completo de evidencias visuales con capturas de pantalla.</p>
        <p style="color: #94A3B8; font-size: 11px; margin-top: 30px; border-top: 1px solid #E2E8F0; padding-top: 10px;">Enviado automáticamente por QA Agent Pro.</p>
      </body>
    </html>
    """
    msg.attach(MIMEText(cuerpo_html, "html"))

    # Adjuntar reporte HTML
    if report_filepath and os.path.exists(report_filepath):
        try:
            with open(report_filepath, "rb") as attachment:
                part = MIMEBase("application", "octet-stream")
                part.set_payload(attachment.read())
                encoders.encode_base64(part)
                part.add_header(
                    "Content-Disposition",
                    f"attachment; filename= reporte_qa_{tqa_id.lower()}.html",
                )
                msg.attach(part)
        except Exception as e:
            print(f"No se pudo adjuntar el archivo de reporte en disco: {e}")
    else:
        part = MIMEBase("application", "octet-stream")
        part.set_payload(html_report.encode("utf-8"))
        encoders.encode_base64(part)
        part.add_header(
            "Content-Disposition",
            f"attachment; filename= reporte_qa_{tqa_id.lower()}.html",
        )
        msg.attach(part)

    # Adjuntar individualmente cada captura
    for pt in pasos_tecnicos:
        img_path = pt.get("screenshot_path", "")
        if img_path and os.path.exists(img_path):
            try:
                with open(img_path, "rb") as img_file:
                    img_part = MIMEBase("image", "png")
                    img_part.set_payload(img_file.read())
                    encoders.encode_base64(img_part)
                    img_part.add_header(
                        "Content-Disposition",
                        f"attachment; filename= paso_{pt.get('paso')}_captura.png",
                    )
                    msg.attach(img_part)
            except Exception as e:
                print(f"No se pudo adjuntar la captura del paso {pt.get('paso')}: {e}")

    # Enviar SMTP
    server = smtplib.SMTP("smtp.gmail.com", 587)
    server.starttls()
    server.login(remitente, password)
    server.sendmail(remitente, destinatario, msg.as_string())
    server.quit()
    print("Correo corporativo enviado exitosamente.")
