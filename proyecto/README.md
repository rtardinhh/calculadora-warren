# 🌉 Calculadora de Puente Armadura Tipo Warren

Aplicación web desarrollada con **Streamlit** para el análisis estructural de puentes de armadura tipo Warren simétrica.

---

## ¿Qué hace esta aplicación?

Calcula las fuerzas internas de todos los miembros de una armadura Warren mediante el **método de secciones**, verifica los esfuerzos contra los valores admisibles según el material seleccionado (AISC, FS = 1.67), y genera sugerencias de diseño automáticas.

---

## Funcionalidades

| Módulo | Descripción |
|---|---|
| **Análisis estructural** | Fuerzas en cordón superior, cordón inferior y diagonales |
| **Reacciones** | Cálculo de Ra y Rb (apoyos simétricos) |
| **Verificación** | Comparación contra esfuerzo admisible σ_adm = Fy / 1.67 |
| **Semáforo** | Estado SEGURO / LÍMITE / FALLA por miembro |
| **Sugerencias** | Recomendaciones automáticas de diseño |
| **Diagrama** | Visualización interactiva con Plotly (coloreado por tipo de esfuerzo) |
| **Historial** | Registro persistente de cálculos en JSON, descarga en CSV |

---

## Parámetros de entrada

| Parámetro | Descripción | Rango típico |
|---|---|---|
| L | Longitud total del puente (m) | 5 – 100 m |
| H | Altura de la armadura (m) | 1 – 20 m |
| Paneles | Número de divisiones | 2 – 20 |
| P total | Carga total aplicada (kN) | > 0 |
| Área | Sección transversal de miembros (cm²) | > 0 |
| Material | Tipo de acero o aluminio | A36 / A572 / Al 6061 |

---

## Materiales disponibles

| Material | Fy (MPa) | σ_adm (MPa) |
|---|---|---|
| Acero A36 | 250 | 149.7 |
| Acero A572 | 345 | 206.6 |
| Aluminio 6061 | 276 | 165.3 |

---

## Estructura del proyecto

```
calculadora-warren/
│
├── app.py            ← Interfaz Streamlit (presentación)
├── warren.py         ← Motor de cálculo (lógica estructural)
├── requirements.txt  ← Dependencias Python
├── README.md         ← Este archivo
└── historial.json    ← Se genera automáticamente al calcular
```

---

## Ejecución local

### 1. Clonar el repositorio

```bash
git clone https://github.com/TU_USUARIO/calculadora-warren.git
cd calculadora-warren
```

### 2. Crear entorno virtual (recomendado)

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### 3. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 4. Ejecutar la aplicación

```bash
streamlit run app.py
```

La aplicación se abrirá automáticamente en `http://localhost:8501`

---

## Despliegue en Streamlit Cloud

1. Sube el proyecto a un repositorio público en GitHub.
2. Ve a [share.streamlit.io](https://share.streamlit.io) e inicia sesión con tu cuenta de GitHub.
3. Haz clic en **"New app"**.
4. Selecciona tu repositorio, la rama (`main`) y el archivo principal (`app.py`).
5. Haz clic en **"Deploy"**.

La aplicación estará disponible en una URL pública del tipo:
`https://TU_USUARIO-calculadora-warren-app-XXXX.streamlit.app`

---

## Notas de diseño

- **Relación H/L recomendada:** 0.08 a 0.15
- **Paneles recomendados:** 4 a 12
- **Factor de seguridad:** FS = 1.67 (norma AISC)
- La carga total se distribuye uniformemente en los nodos superiores interiores.

---

## Tecnologías utilizadas

- [Python 3.11+](https://www.python.org/)
- [Streamlit](https://streamlit.io/)
- [Plotly](https://plotly.com/python/)
- [Pandas](https://pandas.pydata.org/)

---

> Desarrollado para el análisis estructural académico y profesional de puentes de armadura tipo Warren simétrica.
