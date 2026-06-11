# =============================================================
#  warren.py  —  Motor de cálculo: Armadura Tipo Warren
#  Método de secciones | Factor de seguridad FS = 1.67
# =============================================================

import math
import json
import os
from datetime import datetime
from typing import Any

ARCHIVO_HISTORIAL = os.path.join(os.path.dirname(__file__), "historial.json")

MATERIALES: dict[str, dict[str, float]] = {
    "Acero A36":     {"Fy_MPa": 250.0},
    "Acero A572":    {"Fy_MPa": 345.0},
    "Aluminio 6061": {"Fy_MPa": 276.0},
}


# =============================================================
#  CLASE PRINCIPAL: ArmaduraWarren
# =============================================================
class ArmaduraWarren:
    """
    Analiza una armadura Warren simétrica por el método de secciones.

    Parámetros
    ----------
    L        : Longitud total del puente (m)
    H        : Altura de la armadura (m)
    paneles  : Número de paneles (2 a 20)
    P_total  : Carga total aplicada en nodos superiores interiores (kN)
    """

    def __init__(self, L: float, H: float, paneles: int, P_total: float) -> None:
        self.L       = L
        self.H       = H
        self.paneles = paneles
        self.P_total = P_total
        self.resultados: dict[str, Any] = {}
        self._analizar()

    # ----------------------------------------------------------
    def _analizar(self) -> None:
        L, H, n, Pt = self.L, self.H, self.paneles, self.P_total

        # Geometría básica
        d          = L / n
        long_diag  = math.hypot(d, H)
        sin_alpha  = H / long_diag
        angulo_deg = math.degrees(math.atan2(H, d))

        # Carga nodal distribuida en nodos superiores interiores
        nodos_carga = n - 1
        P_nodo      = Pt / nodos_carga

        # Reacciones en apoyos (simetría → Ra = Rb)
        Ra = Rb = Pt / 2

        # ── Diagrama de cortante ──────────────────────────────
        V: list[float] = []
        cortante = Ra
        for i in range(n):
            V.append(cortante)
            if i < nodos_carga:
                cortante -= P_nodo

        # ── Fuerzas en cordón inferior (tensión positiva) ─────
        fuerzas_inf: list[float] = []
        for i in range(n):
            x_der = (i + 1) * d
            M = Ra * x_der
            if i > 0:
                for j in range(1, i + 1):
                    M -= P_nodo * (j * d)
            fuerzas_inf.append(M / H)

        # ── Fuerzas en cordón superior (compresión negativa) ──
        fuerzas_sup: list[float] = []
        for i in range(n):
            x_med = (i + 0.5) * d
            M = Ra * x_med - sum(
                P_nodo * (j * d)
                for j in range(1, i + 1)
                if j * d < x_med
            )
            fuerzas_sup.append(-M / H)

        # ── Fuerzas en diagonales ─────────────────────────────
        fuerzas_diag: list[float] = [V[i] / sin_alpha for i in range(n)]

        # ── Ensamble de miembros ──────────────────────────────
        miembros: list[dict[str, Any]] = []

        for i, f in enumerate(fuerzas_sup):
            miembros.append({
                "id":           f"CS{i + 1}",
                "nombre":       f"Cordón Superior {i + 1}",
                "tipo":         "cordon_superior",
                "fuerza":       round(f, 3),
                "longitud":     round(d, 3),
                "tipo_esfuerzo": "Compresión" if f < 0 else "Tensión",
            })

        for i, f in enumerate(fuerzas_inf):
            miembros.append({
                "id":           f"CI{i + 1}",
                "nombre":       f"Cordón Inferior {i + 1}",
                "tipo":         "cordon_inferior",
                "fuerza":       round(f, 3),
                "longitud":     round(d, 3),
                "tipo_esfuerzo": "Tensión" if f > 0 else "Compresión",
            })

        for i, f in enumerate(fuerzas_diag):
            miembros.append({
                "id":           f"D{i + 1}",
                "nombre":       f"Diagonal {i + 1}",
                "tipo":         "diagonal",
                "fuerza":       round(f, 3),
                "longitud":     round(long_diag, 3),
                "tipo_esfuerzo": "Tensión" if f > 0 else "Compresión",
            })

        self.resultados = {
            "L":           L,
            "H":           H,
            "paneles":     n,
            "P_total":     Pt,
            "P_nodo":      round(P_nodo, 3),
            "Ra":          round(Ra, 3),
            "Rb":          round(Rb, 3),
            "d":           round(d, 3),
            "long_diag":   round(long_diag, 3),
            "angulo_deg":  round(angulo_deg, 2),
            "miembros":    miembros,
            "fuerza_max":  round(max(abs(m["fuerza"]) for m in miembros), 3),
            "n_miembros":  len(miembros),
            "timestamp":   datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    # ----------------------------------------------------------
    def evaluar_seguridad(
        self,
        material: str = "Acero A36",
        area_seccion_cm2: float = 50.0,
    ) -> dict[str, Any]:
        """
        Evalúa la seguridad de cada miembro frente al esfuerzo admisible.

        Retorna un diccionario con:
        - veredicto / nivel
        - evaluacion_miembros  (lista enriquecida con sigma, ratio, estado)
        - sugerencias          (lista de recomendaciones de diseño)
        """
        Fy_MPa        = MATERIALES.get(material, MATERIALES["Acero A36"])["Fy_MPa"]
        sigma_adm_MPa = Fy_MPa / 1.67            # FS = 1.67  (AISC)
        A_mm2         = area_seccion_cm2 * 100.0  # cm² → mm²

        evaluacion_miembros: list[dict[str, Any]] = []
        criticos: list[str]   = []
        advertencias: list[str] = []

        for m in self.resultados["miembros"]:
            F_N      = abs(m["fuerza"]) * 1_000.0   # kN → N
            sigma    = F_N / A_mm2                   # MPa
            ratio    = sigma / sigma_adm_MPa

            if ratio > 1.0:
                estado, color = "FALLA",   "peligro"
                criticos.append(m["id"])
            elif ratio > 0.85:
                estado, color = "LÍMITE",  "advertencia"
                advertencias.append(m["id"])
            else:
                estado, color = "SEGURO",  "seguro"

            evaluacion_miembros.append({
                **m,
                "sigma_MPa":     round(sigma, 2),
                "sigma_adm_MPa": round(sigma_adm_MPa, 2),
                "ratio":         round(ratio, 3),
                "estado":        estado,
                "color":         color,
            })

        # Veredicto global
        if criticos:
            veredicto, nivel = "PELIGROSO",  "peligro"
        elif advertencias:
            veredicto, nivel = "PRECAUCIÓN", "advertencia"
        else:
            veredicto, nivel = "SEGURO",     "seguro"

        sugerencias = self._sugerencias(
            criticos, advertencias, evaluacion_miembros,
            area_seccion_cm2, sigma_adm_MPa, material,
        )

        return {
            "veredicto":            veredicto,
            "nivel":                nivel,
            "material":             material,
            "area_seccion_cm2":     round(area_seccion_cm2, 1),
            "Fy_MPa":               round(Fy_MPa, 0),
            "sigma_adm_MPa":        round(sigma_adm_MPa, 1),
            "miembros_criticos":    criticos,
            "miembros_advertencia": advertencias,
            "evaluacion_miembros":  evaluacion_miembros,
            "sugerencias":          sugerencias,
        }

    # ----------------------------------------------------------
    def _sugerencias(
        self,
        criticos: list[str],
        advertencias: list[str],
        evaluacion: list[dict[str, Any]],
        area_cm2: float,
        sigma_adm_MPa: float,
        material: str,
    ) -> list[str]:
        """Genera sugerencias de diseño según el nivel de seguridad."""
        sugg: list[str] = []
        relacion_HL = self.resultados["H"] / self.resultados["L"]

        if criticos:
            F_max_N   = max(abs(e["fuerza"]) for e in evaluacion) * 1_000.0
            A_min_cm2 = (F_max_N / sigma_adm_MPa / 100.0) * 1.15
            sugg.append(
                f"Aumentar sección transversal a mínimo {A_min_cm2:.1f} cm² "
                f"(actualmente {area_cm2:.1f} cm²)"
            )
            sugg.append("Considerar un material de mayor resistencia (mayor Fy)")
            if self.resultados["paneles"] < 8:
                sugg.append(
                    "Aumentar el número de paneles para reducir fuerzas por miembro"
                )
            if relacion_HL < 0.10:
                sugg.append(
                    "Aumentar la altura del puente (relación H/L ≥ 0.10 recomendada)"
                )
            if material != "Acero A572":
                sugg.append("Cambiar a Acero A572 (mayor resistencia que A36)")
        elif advertencias:
            sugg.append(
                "Miembros cercanos al límite — revisar las cargas de servicio"
            )
            sugg.append(
                "Aumentar la sección en un 15–20% para mayor margen de seguridad"
            )
        else:
            sugg.append("Diseño dentro de los parámetros admisibles ✓")
            ratio_max = max(e["ratio"] for e in evaluacion) if evaluacion else 0
            area_opt  = area_cm2 * ratio_max * 1.10
            if area_opt < area_cm2 * 0.80:
                sugg.append(
                    f"Podría optimizar la sección a ~{area_opt:.1f} cm² "
                    f"(ahorro de material sin comprometer la seguridad)"
                )

        if relacion_HL < 0.08:
            sugg.append(
                f"Relación H/L = {relacion_HL:.3f} muy baja — "
                f"riesgo de pandeo lateral"
            )
        elif relacion_HL > 0.20:
            sugg.append(
                f"Relación H/L = {relacion_HL:.3f} elevada — "
                f"revisar cargas de viento"
            )

        return sugg


# =============================================================
#  GESTOR DE HISTORIAL
# =============================================================
class GestorHistorial:
    """Persiste los cálculos realizados en un archivo JSON local."""

    def __init__(self, ruta: str = ARCHIVO_HISTORIAL) -> None:
        self.ruta     = ruta
        self.registros: list[dict[str, Any]] = self._cargar()

    def _cargar(self) -> list[dict[str, Any]]:
        if os.path.exists(self.ruta):
            try:
                with open(self.ruta, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return []
        return []

    def guardar(self, entrada: dict[str, Any]) -> None:
        self.registros.append(entrada)
        with open(self.ruta, "w", encoding="utf-8") as f:
            json.dump(self.registros, f, indent=2, ensure_ascii=False)

    def limpiar(self) -> None:
        self.registros = []
        if os.path.exists(self.ruta):
            os.remove(self.ruta)

    def obtener_todos(self) -> list[dict[str, Any]]:
        return list(reversed(self.registros))
