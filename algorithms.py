# algorithms.py
# Clases diagnósticas, rangos de referencia MS39 y algoritmos de manejo clínico
# Actualizar este archivo cuando salga el Consenso Global de Queratocono 2026

CLASS_CONFIG = {
    "Normal": {
        "icon": "✓",
        "color": "#3B6D11",
        "bg": "#EAF3DE",
        "border": "#C0DD97",
    },
    "Sospechoso": {
        "icon": "◉",
        "color": "#854F0B",
        "bg": "#FAEEDA",
        "border": "#FAC775",
    },
    "KC-Leve": {
        "icon": "▲",
        "color": "#BA7517",
        "bg": "#FEF9E7",
        "border": "#FAC775",
    },
    "KC-Moderado": {
        "icon": "▲",
        "color": "#993C1D",
        "bg": "#FAEEE7",
        "border": "#F4A67E",
    },
    "KC-Avanzado": {
        "icon": "⚠",
        "color": "#A32D2D",
        "bg": "#FCEBEB",
        "border": "#F7C1C1",
    },
}

# ── RANGOS DE REFERENCIA MS39 ─────────────────────────────────────────────────
# Basados en literatura publicada específicamente para el MS39 (Elkitkat et al. 2022
# y estudios posteriores). Se inyectan directamente en el prompt del sistema.

REFERENCE_RANGES_TEXT = """- Kmax anterior (D): Normal <47.2 · Sospechoso 47.2-50 · Queratocono >50
- K1 anterior (D): Normal <46.0 · Sospechoso 46-48 · Queratocono >48
- Kmax posterior (D): Normal <55.5 · Sospechoso 55.5-58 · Queratocono >58
- TP mínimo (um): Normal >510 · Sospechoso 470-510 · Queratocono <470
- TP central (um): Normal >520 · Sospechoso 490-520 · Queratocono <490
- PTI (%): Normal <1.3 · Sospechoso 1.3-2.0 · Queratocono >2.0
- Elevación posterior máx (um sobre BFS): Normal <15 · Sospechoso 15-25 · Queratocono >25
- Elevación anterior máx (um sobre BFS): Normal <12 · Sospechoso 12-18 · Queratocono >18
- ET mínimo / epitelio (um): Normal >50 · Sospechoso 44-50 · Queratocono <44
- ET central / epitelio (um): Normal >52 · Sospechoso 47-52 · Queratocono <47
- ET asimetría inf-sup (um): Normal <4 · Sospechoso 4-8 · Queratocono >8
- RMS front 6mm (um): Normal <1.2 · Sospechoso 1.2-2.0 · Queratocono >2.0
- HOA front 6mm (um): Normal <0.9 · Sospechoso 0.9-1.5 · Queratocono >1.5
- KSI score: Normal <0.5 · Sospechoso 0.5-1.0 · Queratocono >1.0"""


# ── ALGORITMOS DIAGNÓSTICOS POR CLASE ─────────────────────────────────────────
# Actualizar cuando salga el Consenso Global de Queratocono 2026

ALGORITHMS = {
    "Normal": {
        "urgency": "Sin hallazgos patológicos — seguimiento rutinario",
        "urgency_color": "#3B6D11",
        "tags": [
            {"text": "Sin signos de ectasia", "bg": "#EAF3DE", "color": "#3B6D11"},
            {"text": "Control anual", "bg": "#EAF3DE", "color": "#3B6D11"},
            {"text": "Cirugía refractiva: evaluar completo", "bg": "#EBF5FB", "color": "#2563A8"},
        ],
        "steps": [
            ("#3B6D11", "#EAF3DE",
             "**Resultado:** Córnea con patrón topográfico normal. Sin hallazgos morfológicos "
             "sugestivos de ectasia corneal."),
            ("#3B6D11", "#EAF3DE",
             "**Conducta:** Control oftalmológico de rutina. Repetir topografía en 12–18 meses "
             "si hay factores de riesgo (atopia, frotamiento ocular crónico, apnea del sueño, "
             "historia familiar)."),
            ("#2563A8", "#EBF5FB",
             "**Si se planea cirugía refractiva (LASIK/PRK):** La topografía normal es necesaria "
             "pero no suficiente. Se requiere evaluación tomográfica completa antes de cualquier "
             "ablación corneal."),
            ("#2563A8", "#EBF5FB",
             "**Educación:** Indicar al paciente evitar el frotamiento ocular. Consultar si nota "
             "cambios en agudeza visual o astigmatismo no explicado."),
        ],
    },

    "Sospechoso": {
        "urgency": "Sospechoso — evaluación complementaria urgente",
        "urgency_color": "#854F0B",
        "tags": [
            {"text": "Forma fruste posible", "bg": "#FAEEDA", "color": "#854F0B"},
            {"text": "Contraindicación relativa LASIK", "bg": "#FCEBEB", "color": "#A32D2D"},
            {"text": "Control 3–6 meses", "bg": "#FAEEDA", "color": "#854F0B"},
            {"text": "Biomecánica corneal", "bg": "#EBF5FB", "color": "#2563A8"},
        ],
        "steps": [
            ("#854F0B", "#FAEEDA",
             "**Resultado:** Patrón sospechoso de queratocono subclínico o forma fruste. "
             "Requiere correlación clínica y confirmación con estudios complementarios."),
            ("#854F0B", "#FAEEDA",
             "**Estudios complementarios inmediatos:** Índices numéricos completos del MS39, "
             "biomecánica corneal (Corvis ST o ORA)."),
            ("#A32D2D", "#FCEBEB",
             "**Contraindicación relativa:** No realizar LASIK, LASEK ni PRK hasta completar "
             "evaluación y descartar progresión. Informar al paciente del hallazgo por escrito."),
            ("#854F0B", "#FAEEDA",
             "**Seguimiento:** Repetir topografía en 3–6 meses para documentar progresión. "
             "Si hay progresión confirmada y paciente ≤40 años, valorar crosslinking preventivo."),
            ("#0F6E56", "#E1F5EE",
             "**Factores de riesgo a investigar:** Frotamiento ocular crónico, atopia/alergia "
             "ocular, apnea del sueño, historia familiar de queratocono."),
        ],
    },

    "KC-Leve": {
        "urgency": "Queratocono estadio I–II — manejo activo",
        "urgency_color": "#BA7517",
        "tags": [
            {"text": "KC estadio I–II", "bg": "#FEF9E7", "color": "#BA7517"},
            {"text": "Cirugía refractiva: CONTRAINDICADA", "bg": "#FCEBEB", "color": "#A32D2D"},
            {"text": "Valorar crosslinking", "bg": "#FAEEDA", "color": "#854F0B"},
            {"text": "LC rígidos o esclerales", "bg": "#EBF5FB", "color": "#2563A8"},
        ],
        "steps": [
            ("#BA7517", "#FEF9E7",
             "**Resultado:** Patrón compatible con queratocono leve (estadio I–II de "
             "Amsler-Krumeich). Ectasia corneal con pérdida de regularidad anterior y probable "
             "adelgazamiento epitelial inferior."),
            ("#A32D2D", "#FCEBEB",
             "**Contraindicación ABSOLUTA:** LASIK, LASEK, PRK y toda cirugía refractiva "
             "ablativa. Contraindicación relativa para LIO fáquicos hasta evaluar progresión."),
            ("#BA7517", "#FEF9E7",
             "**Evaluar progresión para crosslinking:** Si hay progresión (Kmax ↑ >1D/año, "
             "TP ↓ >2% anual), está indicado el crosslinking (CXL) en pacientes ≤40 años con "
             "espesor corneal ≥400 µm."),
            ("#2563A8", "#EBF5FB",
             "**Corrección visual:** Lentes de contacto rígidos gas permeables (RGP) como "
             "primera línea. En intolerancia: lentes esclerales o híbridas."),
            ("#0F6E56", "#E1F5EE",
             "**Seguimiento:** Topografía cada 6 meses los primeros 2 años. Insistir en no "
             "frotarse los ojos. Tratar alergias oculares agresivamente."),
        ],
    },

    "KC-Moderado": {
        "urgency": "Queratocono moderado — derivar a especialista en córnea",
        "urgency_color": "#993C1D",
        "tags": [
            {"text": "KC estadio II–III", "bg": "#FAEEE7", "color": "#993C1D"},
            {"text": "Cirugía refractiva: CONTRAINDICADA", "bg": "#FCEBEB", "color": "#A32D2D"},
            {"text": "Crosslinking indicado", "bg": "#FAEEDA", "color": "#854F0B"},
            {"text": "LC esclerales", "bg": "#EBF5FB", "color": "#2563A8"},
            {"text": "Valorar anillos intraestromales", "bg": "#EBF5FB", "color": "#2563A8"},
        ],
        "steps": [
            ("#993C1D", "#FAEEE7",
             "**Resultado:** Patrón compatible con queratocono moderado (estadio II–III). "
             "Deformación corneal significativa con probable reducción de agudeza visual mejor "
             "corregida y astigmatismo irregular marcado."),
            ("#A32D2D", "#FCEBEB",
             "**Contraindicaciones absolutas:** Toda cirugía refractiva ablativa. "
             "Contraindicación relativa para LIO fáquicos."),
            ("#993C1D", "#FAEEE7",
             "**Crosslinking (CXL):** Indicado si espesor mínimo ≥400 µm y paciente ≤40 años. "
             "CXL detiene progresión en >90% de casos."),
            ("#2563A8", "#EBF5FB",
             "**Corrección visual:** Lentes esclerales como primera línea. En casos "
             "seleccionados: anillos intraestromales (Keraring/Intacs) para regularizar la "
             "córnea y mejorar tolerancia a lentes."),
            ("#0F6E56", "#E1F5EE",
             "**Trasplante:** No indicado salvo intolerancia total a lentes de contacto, "
             "opacidad corneal central, o progresión sin respuesta a crosslinking."),
        ],
    },

    "KC-Avanzado": {
        "urgency": "Queratocono avanzado — manejo quirúrgico complejo urgente",
        "urgency_color": "#A32D2D",
        "tags": [
            {"text": "KC estadio III–IV", "bg": "#FCEBEB", "color": "#A32D2D"},
            {"text": "Derivar a unidad de córnea", "bg": "#FCEBEB", "color": "#A32D2D"},
            {"text": "Trasplante a evaluar", "bg": "#FAEEDA", "color": "#854F0B"},
            {"text": "Urgencia relativa", "bg": "#FAEEDA", "color": "#854F0B"},
        ],
        "steps": [
            ("#A32D2D", "#FCEBEB",
             "**Resultado:** Patrón compatible con queratocono avanzado (estadio III–IV). "
             "Ectasia severa con marcada reducción de agudeza visual. Posible opacidad corneal "
             "o signo de Vogt visible."),
            ("#A32D2D", "#FCEBEB",
             "**Hydrops corneal agudo:** Si el paciente refiere dolor ocular súbito, visión "
             "borrosa aguda y edema corneal visible, derivar con urgencia al servicio de córnea."),
            ("#993C1D", "#FAEEE7",
             "**Crosslinking:** Si espesor ≥400 µm, evaluar con especialista. En espesor "
             "<400 µm: protocolos especiales o contraindicado."),
            ("#993C1D", "#FAEEE7",
             "**Manejo quirúrgico:** Anillos intraestromales + CXL en casos seleccionados. "
             "En opacidad corneal central: trasplante (DALK preferido sobre queratoplastia "
             "penetrante cuando el endotelio está sano)."),
            ("#2563A8", "#EBF5FB",
             "**Derivación:** Requiere manejo por subespecialista en córnea. Referir con carta "
             "de remisión incluyendo los mapas del MS39 y los índices numéricos."),
        ],
    },
}
