import streamlit as st
import anthropic
import base64
import json
import re
from PIL import Image
import io
from datetime import datetime

from algorithms import ALGORITHMS, CLASS_CONFIG
from prompts import SYSTEM_PROMPT, build_user_message, IMAGE_SLOT_DESCRIPTIONS


def parse_json_response(raw_text: str):
    """
    Intenta extraer JSON válido de la respuesta del modelo con varios
    niveles de tolerancia, porque los LLM a veces:
    - envuelven el JSON en ```json ... ```
    - agregan texto antes/después del JSON
    - cortan la respuesta a mitad de camino (max_tokens)
    Devuelve (dict_o_None, mensaje_de_error_o_None)
    """
    text = raw_text.strip()

    # Nivel 1: quitar fences de markdown si existen
    text = text.replace("```json", "").replace("```", "").strip()

    # Nivel 2: intento directo
    try:
        return json.loads(text), None
    except json.JSONDecodeError as e1:
        pass

    # Nivel 3: extraer desde el primer '{' hasta el último '}'
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        candidate = text[start:end + 1]
        try:
            return json.loads(candidate), None
        except json.JSONDecodeError:
            pass

    # Nivel 4: la respuesta probablemente se cortó antes de llegar al último
    # '}' real (max_tokens). Trabajamos desde el primer '{' hasta el final
    # del texto tal cual llegó, y reparamos de afuera hacia adentro:
    # 1) cerrar un string que quedó abierto, 2) quitar coma colgante,
    # 3) cerrar corchetes/llaves abiertos en el orden correcto.
    if start != -1:
        candidate = text[start:]

        # ¿Hay un número impar de comillas dobles no escapadas? -> string abierto
        # Contamos comillas que no estén precedidas por backslash
        unescaped_quotes = len(re.findall(r'(?<!\\)"', candidate))
        if unescaped_quotes % 2 == 1:
            candidate += '"'

        candidate = candidate.rstrip()
        if candidate.endswith(","):
            candidate = candidate[:-1]

        # Cerrar estructuras abiertas en el orden correcto (último abierto,
        # primero cerrado) recorriendo el texto y llevando una pila
        stack = []
        in_string = False
        escape = False
        for ch in candidate:
            if in_string:
                if escape:
                    escape = False
                elif ch == "\\":
                    escape = True
                elif ch == '"':
                    in_string = False
                continue
            if ch == '"':
                in_string = True
            elif ch in "{[":
                stack.append(ch)
            elif ch in "}]":
                if stack:
                    stack.pop()

        closers = {"{": "}", "[": "]"}
        repaired = candidate + "".join(closers[c] for c in reversed(stack))

        try:
            return json.loads(repaired), None
        except json.JSONDecodeError as e_final:
            return None, f"JSONDecodeError tras reparación: {str(e_final)}"

    return None, "No se encontró estructura JSON ({...}) en la respuesta."


# ── PAGE CONFIG ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="CórneaIA MS39 — Solo Imagen",
    page_icon="👁",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── STYLES ───────────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* Forzar fondo claro y texto oscuro en TODA la app, sin importar el modo
   oscuro del navegador/sistema del usuario. Esto es la causa raíz del
   problema de texto invisible: bloques con fondo claro fijo pero sin
   color de texto fijo heredan blanco del tema oscuro de Streamlit. */
html, body, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
  background: #ffffff !important;
  color: #1a1a1a !important;
}
[data-testid="stAppViewContainer"] { background: #f5f6f8 !important; }
[data-testid="stSidebar"] { background: #1A3A5C !important; }
[data-testid="stSidebar"] * { color: #fff !important; }
[data-testid="stSidebar"] .stTextInput input,
[data-testid="stSidebar"] .stSelectbox select { color: #111 !important; background:#fff !important; }

/* Texto general del cuerpo principal siempre oscuro sobre fondo claro */
[data-testid="stMarkdownContainer"], [data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li, [data-testid="stMarkdownContainer"] span {
  color: #1a1a1a;
}
.block-container { padding-top: 1.5rem; padding-bottom: 2rem; background:#ffffff; }

.algo-step { display: flex; gap: 10px; margin-bottom: 10px; align-items: flex-start; color:#1a1a1a; }
.step-num { width: 22px; height: 22px; border-radius: 50%; display: flex;
            align-items: center; justify-content: center;
            font-size: 11px; font-weight: 700; flex-shrink: 0; margin-top: 2px; }
.tag { display: inline-block; font-size: 12px; padding: 3px 10px;
       border-radius: 20px; margin: 2px; font-weight: 500; }
.disclaimer { background: #FAEEDA !important; border: 1px solid #FAC775; border-radius: 8px;
              padding: 10px 14px; font-size: 12px; color: #784212 !important; margin-top: 14px; }
.extracted-chip { display: inline-block; background: #fff !important; border: 1px solid #B5D4F4;
                   border-radius: 6px; padding: 4px 10px; margin: 3px; font-size: 12px;
                   color: #1a1a1a !important; }
.corr-card { border: 1px solid #dee2e6; border-radius: 8px; padding: 10px 14px;
             margin-bottom: 8px; background: #fafbfc !important; color: #1a1a1a !important; }
.corr-card strong { color: #1A3A5C !important; }
h1, h2, h3, h4, h5 { color: #1A3A5C !important; }
.method-box { background: #E1F5EE !important; border: 1px solid #9FE1CB; border-radius: 10px;
              padding: 12px 16px; font-size: 13px; color: #0B5345 !important; margin-bottom: 14px; }
.warn-box { background: #FAEEDA !important; border: 1px solid #FAC775; border-radius: 10px;
            padding: 12px 16px; font-size: 12px; color: #854F0B !important; margin-bottom: 14px; }
</style>
""", unsafe_allow_html=True)

# ── SESSION STATE ─────────────────────────────────────────────────────────────
if "history" not in st.session_state:
    st.session_state.history = []

# ── SIDEBAR ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 👁 CórneaIA MS39")
    st.markdown("Análisis solo con imagen — sin digitar datos")
    st.markdown("---")

    st.markdown("### 🔑 API Key de Anthropic")
    api_key = st.text_input(
        "API Key (Claude)",
        type="password",
        placeholder="sk-ant-xxxxxxxxxxxxxxxx",
        help="Consíguela en console.anthropic.com → API Keys"
    )

    if api_key:
        st.success("✓ API Key cargada")
    else:
        st.warning("Ingresa tu API Key para activar el análisis")

    st.markdown("---")
    st.markdown("### 🩺 Clases diagnósticas")
    for cls, cfg in CLASS_CONFIG.items():
        st.markdown(
            f"<span style='color:{cfg['color']};font-size:13px'>{cfg['icon']} {cls}</span>",
            unsafe_allow_html=True
        )

    st.markdown("---")
    st.markdown("### 📋 Análisis de esta sesión")
    if st.session_state.history:
        for h in st.session_state.history[-6:]:
            cfg = CLASS_CONFIG.get(h["class"], {})
            color = cfg.get("color", "#888")
            st.markdown(
                f"<div style='font-size:12px;padding:4px 0;border-bottom:1px solid rgba(255,255,255,.1)'>"
                f"<span style='color:{color};font-weight:600'>{h['class']}</span> · "
                f"{h['pac_id']} {h['ojo']} · {h['time']}</div>",
                unsafe_allow_html=True
            )
        if st.button("Limpiar historial", use_container_width=True):
            st.session_state.history = []
            st.rerun()
    else:
        st.markdown("<p style='font-size:12px;opacity:.6'>Aún no hay análisis</p>", unsafe_allow_html=True)

# ── HEADER / METHOD EXPLANATION ────────────────────────────────────────────────
st.markdown("# 👁 CórneaIA MS39 — Análisis solo con imagen")

st.markdown(
    """<div class='method-box'>
    <strong>No necesitas digitar nada.</strong> Sube directamente la(s) captura(s) del reporte
    del MS39 — los mapas y los números impresos en la imagen. Claude lee los valores numéricos
    directamente de la imagen (igual que leería una factura escaneada) y simultáneamente
    interpreta los mapas de color, sin que tú transcribas ningún dato.
    </div>""",
    unsafe_allow_html=True,
)

st.markdown(
    """<div class='warn-box'>
    ⚠️ <strong>Importante para la precisión:</strong> usa la imagen exportada directamente del
    software MS39 (Archivo → Guardar imagen / Exportar reporte), no una foto tomada con celular
    a la pantalla. Buena resolución = lectura de números confiable. El resultado mostrará
    exactamente qué valores leyó, para que verifiques que coincidan con el reporte original.
    </div>""",
    unsafe_allow_html=True,
)

# ── MAIN LAYOUT ────────────────────────────────────────────────────────────────
col_left, col_right = st.columns([1, 1.5], gap="large")

with col_left:
    st.markdown("### 🗺️ Reporte del MS39")

    up1 = st.file_uploader(
        "Reporte 1 — curvatura + elevación + paquimétrico juntos",
        type=["png", "jpg", "jpeg"],
        key="up1",
    )
    up2 = st.file_uploader(
        "Reporte 2 — gaussiano + epitelial juntos (opcional, recomendado)",
        type=["png", "jpg", "jpeg"],
        key="up2",
    )
    up3 = st.file_uploader(
        "Reporte adicional — opcional (ej: KSI / aberraciones)",
        type=["png", "jpg", "jpeg"],
        key="up3",
    )

    uploads = [
        (up1, IMAGE_SLOT_DESCRIPTIONS["reporte_1"]),
        (up2, IMAGE_SLOT_DESCRIPTIONS["reporte_2"]),
        (up3, IMAGE_SLOT_DESCRIPTIONS["reporte_3"]),
    ]
    active_uploads = [(f, desc) for f, desc in uploads if f is not None]

    for f, _ in active_uploads:
        st.image(Image.open(f), caption=f.name, use_container_width=True)

    st.markdown("##### Metadatos opcionales")
    col_id, col_ojo = st.columns(2)
    with col_id:
        pac_id_manual = st.text_input("ID paciente (opcional)", placeholder="PAC001")
    with col_ojo:
        ojo_manual = st.selectbox("Ojo (opcional)", ["Detectar de la imagen", "OD", "OI"])
        ojo_manual = None if ojo_manual == "Detectar de la imagen" else ojo_manual

    analyze_btn = st.button(
        "🔍 Leer y analizar reporte completo",
        use_container_width=True,
        type="primary",
        disabled=not (active_uploads and api_key),
    )

    if not api_key:
        st.info("Ingresa tu API Key de Anthropic en el panel izquierdo para activar el análisis.")
    elif not active_uploads:
        st.info("Sube al menos el Reporte 1 con los mapas del MS39.")

# ── ANALYSIS LOGIC ────────────────────────────────────────────────────────────
with col_right:
    st.markdown("### 📊 Lectura y razonamiento clínico")

    if not active_uploads:
        st.markdown(
            "<div style='text-align:center;padding:60px 20px;color:#aaa'>"
            "<div style='font-size:48px'>👁</div>"
            "<p style='margin-top:12px;font-size:14px'>Sube al menos el Reporte 1 y presiona"
            "<br><strong>Leer y analizar reporte completo</strong>.<br>"
            "No necesitas escribir ningún número.</p></div>",
            unsafe_allow_html=True
        )

    elif analyze_btn:
        with st.spinner("Claude está leyendo los mapas y extrayendo los valores numéricos impresos..."):
            try:
                client = anthropic.Anthropic(api_key=api_key)

                # Build message content: text + interleaved images
                image_descs = [desc for _, desc in active_uploads]
                user_text = build_user_message(image_descs, pac_id_manual, ojo_manual)

                content = [{"type": "text", "text": user_text}]
                for f, desc in active_uploads:
                    img = Image.open(f).convert("RGB")
                    buf = io.BytesIO()
                    img.save(buf, format="JPEG", quality=92)
                    b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
                    content.append({
                        "type": "image",
                        "source": {"type": "base64", "media_type": "image/jpeg", "data": b64},
                    })
                    content.append({"type": "text", "text": f"(Imagen anterior: {desc})"})

                response = client.messages.create(
                    model="claude-sonnet-4-6",
                    max_tokens=6000,
                    system=SYSTEM_PROMPT,
                    messages=[
                        {"role": "user", "content": content},
                    ],
                )

                raw_text = "".join(
                    block.text for block in response.content if block.type == "text"
                )

                stop_reason = response.stop_reason
                result, parse_error = parse_json_response(raw_text)

                if result is None:
                    st.error("No se pudo procesar la respuesta del modelo como JSON.")
                    if stop_reason == "max_tokens":
                        st.warning(
                            "La respuesta se cortó por límite de longitud (max_tokens). "
                            "Intenta con menos imágenes a la vez, o simplifica el caso."
                        )
                    st.caption(f"Detalle técnico: {parse_error}")
                    with st.expander("Ver respuesta cruda del modelo"):
                        st.code(raw_text)
                    st.stop()

                # ── RENDER RESULT ──
                top_class = result.get("paso4_clasificacion", "Normal")
                cfg = CLASS_CONFIG.get(top_class, CLASS_CONFIG["Normal"])
                algo = ALGORITHMS.get(top_class, ALGORITHMS["Normal"])

                pac_display = pac_id_manual or result.get("paciente_detectado") or "No detectado"
                ojo_display = ojo_manual or result.get("ojo_detectado") or "No detectado"
                conf_global = result.get("confianza_global", 0)

                # HERO
                st.markdown(
                    f"""<div style='background:{cfg["bg"]};border:1px solid {cfg["border"]};
                    border-radius:12px;padding:18px 20px;display:flex;align-items:center;gap:14px;margin-bottom:16px'>
                    <div style='width:52px;height:52px;border-radius:50%;background:#fff;
                    display:flex;align-items:center;justify-content:center;
                    font-size:26px;flex-shrink:0'>{cfg["icon"]}</div>
                    <div>
                      <div style='font-size:22px;font-weight:700;color:{cfg["color"]}'>{top_class}</div>
                      <div style='font-size:12px;color:#666;margin-top:2px'>
                        Paciente {pac_display} · {ojo_display} · {len(active_uploads)} imagen(es) ·
                        Confianza global {conf_global}%
                      </div>
                    </div></div>""",
                    unsafe_allow_html=True
                )

                # EXTRACTED DATA — the key transparency feature
                st.markdown("#### 🔎 Valores leídos directamente de la imagen (OCR clínico)")
                extracted = result.get("datos_extraidos", [])
                if extracted:
                    cert_color = {"alta": "#3B6D11", "media": "#854F0B", "baja": "#A32D2D"}
                    chips_html = "".join(
                        f"<span class='extracted-chip'><strong>{d['indice']}:</strong> "
                        f"{d['valor_leido']} "
                        f"<span style='color:{cert_color.get(d.get('certeza_lectura'), '#888')};"
                        f"font-size:9px'>●{d.get('certeza_lectura', '')}</span></span>"
                        for d in extracted
                    )
                    st.markdown(chips_html, unsafe_allow_html=True)
                else:
                    st.caption("No se extrajeron valores numéricos.")

                no_legibles = result.get("indices_no_legibles", [])
                if no_legibles:
                    st.caption(f"⚠️ No legibles en la imagen: {', '.join(no_legibles)}")

                st.markdown("---")

                # CONFIDENCE BARS
                st.markdown("#### Distribución de probabilidades")
                conf_map = [
                    ("Normal", result.get("confianza_normal", 0), "#2ecc71"),
                    ("Sospechoso", result.get("confianza_sospechoso", 0), "#f39c12"),
                    ("Queratocono", result.get("confianza_kc", 0), "#e74c3c"),
                ]
                for label, pct, color in conf_map:
                    c1, c2, c3 = st.columns([2, 5, 1])
                    with c1:
                        st.markdown(f"<span style='font-size:12px;color:#555'>{label}</span>", unsafe_allow_html=True)
                    with c2:
                        st.progress(min(max(pct, 0), 100) / 100)
                    with c3:
                        st.markdown(f"<span style='font-size:12px;font-weight:600;color:{color}'>{pct}%</span>", unsafe_allow_html=True)

                # TAGS
                tags_html = "".join(
                    f"<span class='tag' style='background:{t['bg']};color:{t['color']}'>{t['text']}</span>"
                    for t in algo["tags"]
                )
                st.markdown(f"<div style='margin:10px 0'>{tags_html}</div>", unsafe_allow_html=True)

                st.markdown("---")

                # PASO 1
                st.markdown("#### Paso 1 · Hallazgos por mapa visual")
                for f in result.get("paso1_analisis_imagenes", []):
                    st.markdown(
                        f"<div class='corr-card'><strong>{f.get('mapa','')}</strong><br>"
                        f"<span style='font-size:12.5px;color:#555'>{f.get('hallazgo','')}</span></div>",
                        unsafe_allow_html=True
                    )

                # PASO 2
                st.markdown("#### Paso 2 · Evaluación de cada índice leído")
                cat_color = {"Normal": "#3B6D11", "Sospechoso": "#854F0B", "Queratocono": "#A32D2D"}
                cat_bg = {"Normal": "#EAF3DE", "Sospechoso": "#FAEEDA", "Queratocono": "#FCEBEB"}
                for idx in result.get("paso2_analisis_indices", []):
                    cat = idx.get("categoria", "Normal")
                    st.markdown(
                        f"<div class='corr-card' style='background:{cat_bg.get(cat,'#fafbfc')}'>"
                        f"<strong>{idx.get('indice','')}: {idx.get('valor','')}</strong> "
                        f"<span style='color:{cat_color.get(cat,'#888')};font-weight:600;font-size:11px'>"
                        f"[{cat}]</span><br>"
                        f"<span style='font-size:12px;color:#555'>Desviación: {idx.get('desviacion','')}</span>"
                        f"</div>",
                        unsafe_allow_html=True
                    )

                # PASO 3 — the core correlation feature
                st.markdown("#### 🔗 Paso 3 · Correlación imagen ↔ índice extraído")
                for c in result.get("paso3_correlaciones", []):
                    concordant = c.get("concordante", True)
                    icon = "✓" if concordant else "⚠"
                    bg = "#EAF3DE" if concordant else "#FCEBEB"
                    color = "#3B6D11" if concordant else "#A32D2D"
                    st.markdown(
                        f"<div class='corr-card' style='background:{bg}'>"
                        f"<span style='color:{color};font-weight:700'>{icon}</span> "
                        f"<strong>{c.get('hallazgo_imagen','')}</strong><br>"
                        f"<span style='font-size:11px;background:#EBF5FB;color:#2563A8;padding:2px 8px;"
                        f"border-radius:20px'>índice: {c.get('indice_relacionado','')}</span><br><br>"
                        f"<span style='font-size:12.5px;color:#555'>{c.get('interpretacion','')}</span>"
                        f"</div>",
                        unsafe_allow_html=True
                    )

                st.markdown("---")

                # PASO 4 — synthesis
                st.markdown("#### Paso 4 · Síntesis y razonamiento final")
                st.markdown(result.get("razonamiento_sintesis", ""))

                # ALARM FINDINGS
                alarms = result.get("hallazgos_alarma", [])
                if alarms:
                    st.markdown(
                        f"<div style='background:#FCEBEB;border:1px solid #F7C1C1;border-radius:8px;"
                        f"padding:10px 14px;margin:10px 0;font-size:12px;color:#A32D2D'>"
                        f"<strong>⚠ Hallazgos fuera de rango</strong><br>"
                        + "<br>".join(f"• {a}" for a in alarms) + "</div>",
                        unsafe_allow_html=True
                    )

                # ALGORITHM STEPS
                st.markdown(f"#### 📋 Algoritmo de manejo — {top_class}")
                st.markdown(
                    f"<div style='border-left:4px solid {algo['urgency_color']};"
                    f"background:{algo['urgency_color']}18;border-radius:0 8px 8px 0;"
                    f"padding:8px 14px;margin-bottom:12px;font-size:13px;font-weight:600;"
                    f"color:{algo['urgency_color']}'>{algo['urgency']}</div>",
                    unsafe_allow_html=True
                )
                for i, (color, bg, text) in enumerate(algo["steps"], 1):
                    st.markdown(
                        f"<div class='algo-step'>"
                        f"<div class='step-num' style='background:{bg};color:{color}'>{i}</div>"
                        f"<div style='font-size:13px;line-height:1.6'>{text}</div></div>",
                        unsafe_allow_html=True
                    )

                # RECOMMENDATIONS
                col_a, col_b = st.columns(2)
                with col_a:
                    st.markdown("##### Recomendaciones")
                    for rec in result.get("recomendaciones", []):
                        st.markdown(f"- {rec}")
                with col_b:
                    estudios = result.get("estudios_adicionales", [])
                    if estudios:
                        st.markdown("##### Estudios adicionales")
                        for e in estudios:
                            st.markdown(f"- {e}")

                # DISCLAIMER
                st.markdown(
                    "<div class='disclaimer'>⚠️ <strong>Herramienta de apoyo diagnóstico.</strong> "
                    "Verifica que los valores leídos por la IA coincidan con el reporte original "
                    "del MS39 antes de tomar decisiones clínicas. No reemplaza el criterio del "
                    "oftalmólogo especialista.</div>",
                    unsafe_allow_html=True
                )

                # SAVE HISTORY
                st.session_state.history.append({
                    "class": top_class,
                    "pac_id": pac_display,
                    "ojo": ojo_display,
                    "time": datetime.now().strftime("%H:%M"),
                })

            except anthropic.APIError as e:
                st.error(f"Error de la API de Anthropic: {str(e)}")
            except Exception as e:
                st.error(f"Error inesperado: {str(e)}")
                st.exception(e)
