Toma el siguiente requerimiento y **genera un proyecto Python completo, ejecutable y bien estructurado**, con código, pruebas unitarias y guía de uso. Entregables en un solo mensaje con **todos los archivos** (usa bloques de código por archivo, indicando la ruta). Evita pseudocódigo: escribe implementación real.

### Objetivo del proyecto

Crear un **bot de trading intradía** para **Forex y Cripto** que:

1. **Se conecte a MetaTrader 5 (MT5)** con la librería `MetaTrader5` para **ejecución en real/demo** y también funcione **sin MT5** en modo backtest (simulando fills y comisiones).
2. Implemente una **estrategia de seguimiento de tendencia** con **RR 3:1** (riesgo:beneficio).
3. **TP dinámico**: cuando la operación alcance **≥75%** del objetivo de ganancia inicial, activar **TP movible/step-trailing** que **avance en pasos del 10%** hacia el objetivo a medida que el precio continúa a favor. Todo **parametrizable** (umbral 75% y paso 10% como valores por defecto).
4. **Ventana horaria de trading** parametrizable (ej.: 08:00–16:00 del *timezone* del broker o configurable).
5. **Indicadores parametrizables** (ej.: EMA rápida/lenta, RSI, ATR para stops, etc.).
6. **Backtesting exhaustivo (grid search)**: recorrer **todas** las combinaciones de parámetros configuradas, evaluar KPIs y producir un **reporte con el top-10** setups por eficiencia.
7. **Integración opcional con noticias** (toggle on/off): consumir una **API gratuita** (por ejemplo Alpha Vantage `NEWS_SENTIMENT` o FMP/NewsAPI) mediante un **adaptador** genérico. Calcular un **score de impacto** y, según umbrales, **continuar** la operación, **pausarla/no abrir nuevas** o **ajustar parámetros** (por ejemplo aumentar filtro de tendencia o reducir tamaño/TP/SL temporalmente).
8. Incluir **pruebas unitarias** (pytest) que cubran: señales, lógica de TP dinámico, manejo horario, *position sizing*, agregación de noticias y el backtester.
9. Incluir **README** con guía de instalación, configuración, ejecución en **modo live (MT5)** y **backtest**, más ejemplos.

---

### Requisitos no funcionales

* **Python 3.10+**.
* Estándar de proyecto: **paquete instalable** (`pyproject.toml`) con `ruff`/`black` opcional.
* **Sin dependencias excesivas**: `pandas`, `numpy`, `pydantic`, `requests`, `pyyaml`, `MetaTrader5`, `pytest`, `tabulate` (o `rich`) y, opcionalmente, `ta` para indicadores o implementarlos tú.
* **Diseño limpio**: separación en **capas** (adapters, core, strategy, backtesting, infra/config).
* **Tolerante a fallos**: *retry/backoff* en API de noticias; *graceful degrade* si falla MT5 o noticias.
* **Logs estructurados** (JSON opcional) y *env-based config*.

---

### Estructura esperada

```
project-root/
  pyproject.toml
  README.md
  config/
    settings.yaml                 # parámetros por defecto
    params_grid.yaml              # grilla de backtest
  src/
    trading_bot/
      __init__.py
      main.py                     # CLI (run-live, run-backtest, optimize, paper)
      config.py                   # Pydantic settings
      mt5_adapter.py              # Conexión y órdenes MT5
      broker_sim.py               # Simulador para backtest/sin MT5
      data_feed.py                # OHLCV desde MT5 o CSV/Mock
      indicators.py               # EMA/RSI/ATR y utilidades
      strategy.py                 # Señales, tamaño, SL/TP, TP dinámico (75% + 10%)
      risk.py                     # position sizing, RR 3:1, ATR SL opcional
      tp_manager.py               # lógica de trailing/step TP
      scheduler.py                # validación de ventana horaria
      news/
        __init__.py
        news_adapter.py           # interfaz/strategy pattern
        alphavantage_client.py    # implementación API ejemplo
        scoring.py                # score noticias -> acción (continuar/pausar/ajustar)
      backtest/
        __init__.py
        engine.py                 # simulación, fills, comisiones, slippage
        metrics.py                # KPIs: PnL, Sharpe, Calmar, hit rate, max DD, etc.
        report.py                 # ranking top-10 setups + tabla
  tests/
    test_strategy.py
    test_tp_manager.py
    test_scheduler.py
    test_news_scoring.py
    test_backtest_engine.py
```

---

### Configuración (ejemplo `config/settings.yaml`)

```yaml
symbol: "EURUSD"
timeframe: "M5"              # M1, M5, M15, M30, H1...
timezone: "Europe/London"
trading_window:
  start: "08:00"
  end: "16:00"
risk:
  rr_target: 3.0             # 3:1
  risk_per_trade: 0.005      # 0.5% de la cuenta
  sl_atr_mult: 1.5           # opcional
indicators:
  ema_fast: 20
  ema_slow: 50
  rsi_period: 14
  rsi_overbought: 70
  rsi_oversold: 30
tp_dynamic:
  enable: true
  trigger_progress: 0.75      # 75% hacia el TP inicial
  step_fraction: 0.10         # mueve 10% hacia el objetivo por cada avance adicional
news:
  enable: true
  provider: "alphavantage"
  min_score_to_trade: 0.1     # < 0.1 pausar nuevas entradas
  adjust_params_score: 0.4    # ≥ 0.4 endurecer filtros/horario/tamaño
  lookback_minutes: 90
  api_key_env: "ALPHAVANTAGE_API_KEY"
execution:
  mode: "live"                # live | paper | backtest
  mt5:
    login: 1234567
    server: "Broker-Server"
    path: "/ruta/al/terminal64.exe"  # o vacío si ya asociado
```

---

### Lógica de la **Estrategia de Tendencia** (detallada)

* **Tendencia**: operar **a favor** de la tendencia definida por cruce **EMA_fast vs EMA_slow** (parámetros configurables). Opcional: **RSI** como filtro (evitar entradas en sobrecompra/sobreventa si se desea).
* **Entrada Long**: EMA_fast > EMA_slow y (opcional) RSI > 50. **Short**: inverso.
* **Stop-Loss (SL)**: por **ATR** (multiplicador configurable) o distancia fija; calcular **TP inicial** con RR=3 (TP = SL * 3).
* **TP dinámico**: cuando el **profit no realizado** ≥ **75%** del TP inicial, activar **step trailing**: **mover el TP** en **pasos del 10%** del *remaining gap* hacia el objetivo a cada nuevo máximo/mínimo favorable (parámetros `trigger_progress` y `step_fraction`).
* **Horario**: validar `scheduler` antes de abrir **nuevas entradas**; permitir cerrar/gestionar posiciones fuera de horario (configurable).
* **Noticias (opcional)**:

  * Adaptador obtiene titulares recientes y sentimiento (provider plug-in).
  * `scoring.py` produce un **score ∈ [-1, 1]** por símbolo (ponderar polaridad, relevancia por *symbol*, recencia).
  * **Política**: si `score < min_score_to_trade` → **pausar nuevas entradas**; si `score ≥ adjust_params_score` → **endurecer** filtros (ej.: incrementar `ema_slow`, reducir `risk_per_trade` o aumentar `sl_atr_mult` temporalmente); si `score` negativo fuerte y hay posición abierta en contra → permitir **reducción parcial/close** (parametrizable).

---

### Backtesting & Optimización

* **Backtester**: simula tick/vela (OHLCV) con **fills realistas** (spread, slippage configurable) y **comisiones**. Reglas: una operación a la vez (parámetro) o múltiples; respeta `trading_window`.
* **Grid Search**: leer `config/params_grid.yaml` con rangos (ej. `ema_fast: [10,20,30]`, `ema_slow: [40,60,80]`, `sl_atr_mult: [1.0,1.5,2.0]`, `trigger_progress: [0.6,0.75,0.9]`, `step_fraction: [0.05,0.1,0.15]`, etc.). Evaluar **todas** las combinaciones.
* **KPIs**: PnL neto, **Sharpe**, **Calmar**, CAGR, **Max Drawdown**, **Hit Rate**, Profit Factor, Average Trade, Time in Market.
* **Reporte**: `backtest/report.py` genera tabla ordenada por métrica principal (p. ej., Calmar o Sharpe) y muestra **Top-10 setups** con parámetros y KPIs. Exporta **CSV y Markdown**.

Ejemplo `config/params_grid.yaml`:

```yaml
ema_fast: [10, 20, 30]
ema_slow: [40, 60, 80]
rsi_period: [14]
sl_atr_mult: [1.0, 1.5, 2.0]
trigger_progress: [0.6, 0.75, 0.9]
step_fraction: [0.05, 0.1, 0.15]
```

---

### Integración con MT5

* `mt5_adapter.py`:

  * `connect(login, password, server, path)` con *retry* y logs.
  * `get_rates(symbol, timeframe, start, count)` para OHLCV.
  * `place_order(symbol, side, volume, sl, tp)` y `modify_order(...)` para TP dinámico.
  * `position_info(symbol)` y `close_position(symbol)`.
* `broker_sim.py`: mismas firmas para backtest (polimórfico).

---

### CLI (en `src/trading_bot/main.py`)

Subcomandos:

* `run-live --config config/settings.yaml`
* `paper --config ...` (simula ejecución con feed en vivo sin enviar órdenes reales)
* `run-backtest --config ... --data data/EURUSD_M5.csv`
* `optimize --config ... --grid config/params_grid.yaml --data ... --top 10`

---

### Pruebas unitarias (pytest)

* `test_strategy.py`: señales long/short y validación de TP/SL inicial vs RR 3:1.
* `test_tp_manager.py`: activar TP dinámico al 75% y mover en pasos del 10% correctamente.
* `test_scheduler.py`: aceptar/rechazar entradas según ventana horaria y *timezone*.
* `test_news_scoring.py`: normalización de sentimiento → score y política (pausar/ajustar).
* `test_backtest_engine.py`: cálculo de PnL, DD, Sharpe, y ranking Top-10 determinista con *seed*.

Incluye **fixtures** y **mocks** para: datos OHLCV sintéticos, respuestas de API de noticias y adaptador de broker.

---

### README (instrucciones)

Debe cubrir:

* Requisitos e instalación (`pip install -e .`).
* Configuración por `settings.yaml` y variables de entorno (API keys).
* Cómo **conectarse a MT5** (instalación de terminal, *login/server/path*).
* Ejecución **live/paper** y **backtest/optimize** con ejemplos de comandos.
* Cómo **elegir proveedor de noticias** y activar/desactivar.
* Interpretación del **reporte Top-10** y selección de parámetros.
* Buenas prácticas: control de riesgo, validación fuera de muestra, *walk-forward* (breve).
* Descargos: fines educativos, no es recomendación de inversión.

---

### Criterios de aceptación

* El proyecto se ejecuta en **backtest** sin necesidad de MT5 (usa `broker_sim.py`).
* El **TP dinámico** respeta exactamente: activar al **75%** (por defecto) y **mover en pasos del 10%** hacia el objetivo.
* **RR 3:1** garantizado al calcular TP inicial vs SL.
* **Grid search** produce **Top-10** setups con CSV/Markdown.
* Integración de **noticias** parametrizable y con política de control (continuar/pausar/ajustar).
* **Tests pasan** (`pytest -q`) y cubren la lógica clave.

Entrega **todo el código** con rutas de archivo y bloques por archivo. No omitas nada esencial.