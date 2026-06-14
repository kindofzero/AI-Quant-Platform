from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any


class LayerHelpController:
    """Training setup and AI layer explanatory dialogs."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _training_setup_help_texts(self) -> dict[str, str]:
        return {
            "train_start": (
                "Train start\n\n"
                "Що це: перша дата, з якої бот бере історичні дані для навчання моделі.\n\n"
                "Як користуватись: став дату достатньо далеко в минуле, щоб модель побачила різні фази ринку. "
                "Для золота M15 практично корисно мати багато місяців або кілька років, якщо дані доступні.\n\n"
                "Важливо: backtest у Strict Forward Mode має починатися після Train end, інакше це буде тест на даних, які модель уже бачила."
            ),
            "train_end": (
                "Train end\n\n"
                "Що це: остання дата, яку модель має право бачити під час навчання.\n\n"
                "Як користуватись: після цієї дати запускай backtest/forward test. Наприклад: train до 2026-01-01, "
                "а backtest з 2026-02-01.\n\n"
                "Важливо: якщо змінюєш train period, модель потрібно тренувати заново."
            ),
            "stack_family": (
                "Stack family\n\n"
                "Що це: головна сім'я моделі, тобто архітектурний напрямок, у який будуть збережені артефакти.\n\n"
                "Опції:\n"
                "- current: старіший базовий стек, корисний як baseline.\n"
                "- next_gen: експериментальний next-gen стек з foundation context.\n"
                "- mamba_style: research-гілка з Mamba-style director, яку ми залишили для порівнянь.\n"
                "- xlstm_chronos_lab: нова Windows-friendly гілка xLSTM + foundation-моделі.\n\n"
                "Що головніше: спочатку вибирай Scenario, потім перевір Stack family. Scenario часто сам виставляє правильну сім'ю."
            ),
            "device": (
                "Device\n\n"
                "Що це: на чому тренувати deep/sequence частину.\n\n"
                "Опції:\n"
                "- auto: програма сама вибирає CUDA, якщо відеокарта доступна, інакше CPU.\n"
                "- cpu: тренування тільки на процесорі. Стабільніше, але повільніше.\n"
                "- cuda: тренування на NVIDIA GPU. Швидше, але залежить від драйверів/CUDA/пам'яті.\n\n"
                "Для live inference CPU часто достатньо. Для тренування великих стеків краще auto або cuda."
            ),
            "advanced_router": (
                "Advanced router\n\n"
                "Що це: логіка, яка допомагає director-стеку адаптувати сигнал під режим ринку.\n\n"
                "Опції:\n"
                "- heuristic: простий стабільний режим, хороший baseline.\n"
                "- trend_strength: більше уваги силі тренду.\n"
                "- volatility_balance: балансує сигнал з урахуванням волатильності.\n"
                "- disabled: вимкнути router-контекст.\n\n"
                "Після зміни router краще тренувати нову версію моделі й порівнювати її в backtest."
            ),
            "foundation_mode": (
                "Foundation mode\n\n"
                "Що це: які foundation/forecasting моделі додають прогнозний контекст у стек.\n\n"
                "Опції:\n"
                "- all: TimesFM + Chronos + Moirai.\n"
                "- timesfm_only: тільки TimesFM.\n"
                "- chronos_only: тільки Chronos-Bolt / legacy Chronos.\n"
                "- chronos2_only: тільки Chronos-2.\n"
                "- moirai_only: тільки Moirai.\n"
                "- timesfm_chronos: TimesFM + Chronos.\n"
                "- timesfm_chronos2: TimesFM + Chronos-2.\n"
                "- timesfm_moirai: TimesFM + Moirai.\n"
                "- chronos_moirai: Chronos + Moirai.\n"
                "- chronos2_moirai: Chronos-2 + Moirai.\n"
                "- disabled: без foundation-контексту.\n\n"
                "Саме для цього я додав versioning: тренуй різні foundation mode як окремі version і порівнюй їх у backtest."
            ),
            "foundation_windows": (
                "Foundation windows\n\n"
                "Що це: максимальна кількість rolling windows, які foundation-модель використовує для побудови прогнозних ознак.\n\n"
                "Більше значення дає більше foundation-контексту і може покращити якість, але довше рахується та потребує більше пам'яті.\n"
                "96 підходить для швидких тестів. 384 краще для full-quality тренування за рецептом сильної next_gen моделі."
            ),
            "external_runtime": (
                "External runtime\n\n"
                "Що це: зовнішнє середовище/обгортка для додаткових forecasting-моделей, які лежать у `.model_envs`.\n\n"
                "Типові опції: disabled, kronos, chronosx, fincast_tsfm, moirai_moe, sundial, timemoe, tirex.\n\n"
                "disabled означає, що зовнішній runtime не використовується. Якщо вмикаєш runtime, перевір, що шлях до моделей правильний, "
                "і обов'язково роби окрему версію моделі для backtest-порівняння."
            ),
            "strict_risk_gate": (
                "Strict risk gate\n\n"
                "Що це: додатковий risk-фільтр у next_gen/mamba2/xLSTM-стеках.\n\n"
                "ON: модель обережніше пропускає сигнали в поганих режимах, високій волатильності або слабкій впевненості.\n"
                "OFF: більше свободи для сигналів, але потенційно більше просадок.\n\n"
                "Для live зазвичай краще ON. Для research можна порівняти ON/OFF через backtest."
            ),
            "quality_preset": (
                "Quality preset\n\n"
                "Що це: загальний режим якості тренування, який застосовується перед запуском stack training.\n\n"
                "fast: коротка перевірка пайплайна.\n"
                "standard: збалансований режим.\n"
                "full_quality: довге якісне навчання з більшими cap/window/epochs/model size і quality gate.\n"
                "top_replay: режим для повторення налаштувань сильних моделей із топових артефактів.\n\n"
                "За замовчуванням варто тримати full_quality, якщо мета - якість, а не швидка діагностика."
            ),
            "clean_retrain": (
                "Clean retrain\n\n"
                "Що це: режим чистого перенавчання для нової model version.\n\n"
                "ON: програма створює нову версію, не спирається на старі артефакти як джерело contract, перебудовує feature contract "
                "з поточних налаштувань і не промотує модель, якщо quality gates не пройдені.\n\n"
                "OFF: звичайне тренування/repair може використовувати resume-manifest або сумісність зі старим contract, якщо це дозволено режимом."
            ),
            "epochs": (
                "Epochs\n\n"
                "Що це: скільки проходів deep-модель робить по тренувальних даних.\n\n"
                "Більше epochs може покращити навчання, але також збільшує ризик перенавчання і час тренування.\n"
                "Типово 8-20 достатньо для швидких практичних тестів."
            ),
            "batch": (
                "Batch\n\n"
                "Що це: загальний розмір пакета прикладів для sequence training.\n\n"
                "Більший batch швидший на GPU, але потребує більше пам'яті. Менший batch стабільніший на слабшому ПК."
            ),
            "gpu_batch": (
                "GPU batch\n\n"
                "Що це: batch size, який використовується, коли training йде на CUDA/NVIDIA GPU.\n\n"
                "Якщо ловиш out-of-memory або підвисання, зменш GPU batch. Якщо GPU має багато пам'яті, можна підвищувати."
            ),
            "cpu_batch": (
                "CPU batch\n\n"
                "Що це: batch size для процесора.\n\n"
                "На CPU краще не ставити надто велике значення. Якщо програма підвисає або ПК важко дихає, зменшуй CPU batch."
            ),
            "sequence_length": (
                "Seq length\n\n"
                "Що це: скільки минулих барів бачить sequence-модель за один приклад.\n\n"
                "Наприклад, 48 на M15 означає приблизно 12 годин контексту. Більше значення дає довшу пам'ять, але повільніше тренується."
            ),
            "min_samples": (
                "Min samples\n\n"
                "Що це: мінімальна кількість прикладів, потрібна для тренування sequence-компонентів.\n\n"
                "Якщо даних мало, deep-компоненти можуть перейти у fallback/skip. Для серйозного train краще мати значно більше мінімуму."
            ),
            "hidden_size": (
                "Hidden size\n\n"
                "Що це: внутрішній розмір нейронного представлення в sequence-моделі.\n\n"
                "Більше hidden size = потенційно сильніша модель, але повільніше і важче для пам'яті. 32-64 часто хороший практичний діапазон."
            ),
            "deep_tfs": (
                "Deep TFs\n\n"
                "Що це: таймфрейми, які deep/director stack використовує як multi-timeframe context.\n\n"
                "Приклад: M15, M30, H1, H4, D1. Більше TF дає ширший контекст, але тренування стає важчим.\n\n"
                "Важливо: якщо додаєш/прибираєш TF, модель потрібно тренувати заново."
            ),
            "amp": (
                "Use AMP\n\n"
                "Що це: mixed precision training для GPU.\n\n"
                "ON: швидше і менше пам'яті на CUDA, якщо все стабільно.\n"
                "OFF: повільніше, але іноді стабільніше, особливо при дивних CUDA/driver помилках.\n\n"
                "На CPU AMP практично не дає користі."
            ),
        }

    def _show_training_setup_help(self, key: str) -> None:
        text = self._training_setup_help_texts().get(key, "Опис для цієї опції ще не доданий.")
        title = text.split("\n", 1)[0].strip() or "Training setup"
        messagebox.showinfo(title, text)

    def _build_training_setup_label(
        self,
        parent: ttk.Frame,
        *,
        text: str,
        help_key: str,
        row: int,
        column: int,
        columnspan: int = 1,
        padx: tuple[int, int] | int = (0, 0),
        pady: tuple[int, int] | int = (0, 6),
    ) -> ttk.Label:
        label = ttk.Label(parent, text=f"{text} ?", style="Body.TLabel", cursor="hand2")
        label.grid(row=row, column=column, columnspan=columnspan, sticky="w", padx=padx, pady=pady)
        label.bind("<Button-1>", lambda _event, key=help_key: self._show_training_setup_help(key))
        return label

    def _layer_help_catalog(self) -> dict[str, dict[str, str]]:
        def item(
            rating: str,
            risk: str,
            retrain: str,
            best_with: str,
            summary: str,
            use: str,
            avoid: str,
            combine: str,
            affects: str,
            affected_by: str,
            sources: str,
            accent: str = "#1769e0",
        ) -> dict[str, str]:
            return {
                "rating": rating,
                "risk": risk,
                "retrain": retrain,
                "best_with": best_with,
                "summary": summary,
                "use": use,
                "avoid": avoid,
                "combine": combine,
                "affects": affects,
                "affected_by": affected_by,
                "sources": sources,
                "accent": accent,
                "border": "#d8e1ec",
            }

        internal = "Внутрішня архітектура AI Quant Platform / BOT_GUIDE.md"
        return {
            "use_legacy_signal_pipeline": item(
                "78/100",
                "low",
                "Так",
                "baseline",
                "Старий стабільний контур сигналів. Він потрібен як контрольна лінія, щоб нові AI-layer-и не ламали робочий шлях.",
                "Для baseline, practical live-first режиму, швидкої перевірки брокера/MT5 і порівняння старого проти нового стеку.",
                "Для чистого research-тесту, де треба повністю ізолювати нову архітектуру без legacy впливу.",
                "Modular Feature Pipeline, Triple Barrier, Meta-labeling, XGBoost Stacker.",
                "Початковий signal path, кількість угод, стабільність порівняння backtest/live.",
                "Scenario, Layer preset, Calculation Selector, threshold/confidence, risk gate.",
                internal,
                "#61748a",
            ),
            "enable_feature_pipeline": item(
                "96/100",
                "low-medium",
                "Так",
                "CatBoost/XGB",
                "Модульний feature engine: тренд, волатильність, сесії, SMC/order-flow proxy, Gann/cycles і статистика.",
                "Майже завжди у сучасних стеках, бо ML без якісних ознак бачить тільки сирий шум.",
                "Тільки для дуже простого baseline або якщо треба перевірити, чи проблема саме у feature engineering.",
                "Triple Barrier, Sample Weighting, XGBoost Stacker, Sequence Models, Regime layers.",
                "Feature columns, training dataset, model compatibility, signal confidence, leaderboard parity.",
                "Calculation Selector, symbol/timeframe, bars, scenario, feature group toggles.",
                internal,
                "#0f9f6e",
            ),
            "enable_gann_layer": item(
                "62/100",
                "medium-high",
                "Бажано",
                "research only",
                "Research-блок Gann/cycles: кути, цикли, Bartels/Hurst/SSA/EMD/Wavelet/Consensus-style ідеї як додаткові ознаки або standalone тест.",
                "Для окремих Gann backtest, циклічних гіпотез і порівняння rule-based підходу з ML.",
                "Для звичайного live-first режиму без доведеної переваги на твоєму інструменті.",
                "Feature Pipeline, Unsupervised Regime, XGBoost Stacker; не вмикати разом з усіма research-layer-ами без A/B.",
                "Gann feature columns, standalone Gann test, stacked features, regime/context signals.",
                "Gann settings у лівій панелі, calculation inputs, period/timeframe, selected symbol.",
                f"{internal}; Law of Vibration indicator code supplied by user",
                "#d98e04",
            ),
            "enable_triple_barrier_labeling": item(
                "94/100",
                "low-medium",
                "Так",
                "labels",
                "Маркування через take-profit, stop-loss і time-out. Дає трейдингові labels, ближчі до реальної угоди, ніж простий up/down.",
                "Для більшості чесних training/backtest сценаріїв, особливо коли важливі SL/TP і holding time.",
                "Коли тестуєш іншу схему label-ів або простий direction-only baseline.",
                "Meta-labeling, Sample Weighting, AI Exit, Strict risk gate.",
                "Target labels, win/loss definition, class balance, модельний edge.",
                "SL/TP ATR multipliers, horizon/timeframe, spread, volatility, forward mode.",
                "Marcos Lopez de Prado, Advances in Financial Machine Learning; internal implementation",
                "#0f9f6e",
            ),
            "enable_meta_labeling": item(
                "93/100",
                "low-medium",
                "Так",
                "entry filter",
                "Другий рівень, який вирішує не тільки напрямок, а чи варто брати сигнал. Це фільтр якості входу.",
                "Коли треба менше слабких угод і більш практичний live/filtering режим.",
                "Коли потрібен сирий baseline без додаткового відсікання сигналів.",
                "Triple Barrier, Sample Weighting, AI Exit, XGBoost Stacker.",
                "Entry permission, trade frequency, win rate, missed-trade risk.",
                "Primary model probability, confidence threshold, labels, class balance.",
                "Marcos Lopez de Prado meta-labeling concept; internal implementation",
                "#0f9f6e",
            ),
            "enable_sample_weighting": item(
                "86/100",
                "low",
                "Так",
                "labels",
                "Дає різну вагу прикладам: сильніші/надійніші сетапи впливають більше, шумові менше.",
                "Коли є дисбаланс класів, різні режими волатильності або треба стабілізувати training.",
                "Для максимально простого baseline без додаткової статистичної складності.",
                "Triple Barrier, Meta-labeling, CatBoost/XGBoost, Regime filters.",
                "Loss function, training importance, probability calibration.",
                "Class distribution, volatility, label quality, sample uniqueness.",
                "Internal model training design; gradient boosting weighted samples support",
                "#0f9f6e",
            ),
            "enable_model_registry": item(
                "90/100",
                "low",
                "Бажано",
                "export/import",
                "Реєстр моделей: metadata, статуси, шляхи артефактів, layer toggles, reports і переносимість між ПК.",
                "Майже завжди, особливо якщо тренуєш багато scenario/foundation/layer комбінацій.",
                "Тільки для одноразового локального експерименту, який не треба зберігати.",
                "Training Workspace, Export/Import, Leaderboard, Research Supervisor.",
                "Trained Models table, model bundle, lineage, reproducibility.",
                "Training settings, selected scenario, paths, model env root.",
                internal,
                "#61748a",
            ),
            "enable_sequence_models": item(
                "92/100",
                "medium",
                "Так",
                "xLSTM/TCN",
                "Загальний temporal layer, який бачить послідовність барів, а не тільки один рядок features.",
                "Для M15/H1 і будь-якого стеку, де контекст попередніх барів важливий для direction/confidence.",
                "Для легкого CPU-only baseline або коли треба максимально швидкий backtest.",
                "xLSTM, TCN, PatchTST, TFT, GRU, Mamba, XGBoost Stacker.",
                "Sequence score, deep stack features, inference latency, training duration.",
                "Sequence backend, bars/lookback, device CPU/GPU, selected layer preset.",
                "Bai et al. TCN paper; PatchTST/TFT/xLSTM/Mamba papers",
                "#1769e0",
            ),
            "enable_xlstm_layer": item(
                "91/100",
                "medium",
                "Так",
                "Chronos",
                "xLSTM-style temporal core. Сучасне розширення LSTM-ідеї для довших залежностей і кращої пам'яті послідовності.",
                "Як практичний Windows-friendly deep sequence блок у `xlstm_chronos_lab`, `chronos_safe`, `chronos_balanced`.",
                "Коли потрібен дуже швидкий CPU-only режим або чистий non-neural baseline.",
                "Chronos/TimesFM foundation, TCN, XGBoost Stacker, AI Exit.",
                "Deep sequence probability, training time, GPU/CPU load, final blended score.",
                "Sequence backend, device, bars/lookback, model envs, foundation mode.",
                "xLSTM: Extended Long Short-Term Memory, arXiv:2405.04517",
                "#1769e0",
            ),
            "enable_tcn_layer": item(
                "84/100",
                "medium",
                "Так",
                "xLSTM A/B",
                "Temporal Convolutional Network: dilated causal convolutions для швидкого пошуку локальних і середніх часових патернів.",
                "Для A/B проти xLSTM/GRU, fast sequence modeling, скальперських або trend-continuation патернів.",
                "Якщо baseline ще нестабільний або даних замало для ще одного neural голосу.",
                "xLSTM, PatchTST, XGBoost Stacker, Regime filter.",
                "Temporal score, training time, sequence backend output, final stack vote.",
                "Lookback, convolution window, selected backend, feature quality.",
                "Bai, Kolter, Koltun, TCN evaluation, arXiv:1803.01271",
                "#1769e0",
            ),
            "enable_patchtst_layer": item(
                "88/100",
                "medium",
                "Так",
                "TFT",
                "PatchTST ріже time series на patch-токени, тому може бачити довший контекст дешевше за звичайний attention.",
                "Для M15/H1, довшого контексту, Transformer time-series порівнянь і scenario `patchtst_tft_live`.",
                "Для ultra-fast scalping без достатньої історії або коли runtime зависає від важких моделей.",
                "TFT, XGBoost Stacker, Unsupervised Regime, AI Exit.",
                "Long-context temporal score, inference latency, memory usage.",
                "Bars/lookback, sequence backend, device, feature pipeline, foundation mode.",
                "PatchTST, A Time Series is Worth 64 Words, arXiv:2211.14730",
                "#5b5bd6",
            ),
            "enable_tft_layer": item(
                "86/100",
                "medium",
                "Так",
                "PatchTST",
                "Temporal Fusion Transformer-style блок: variable selection + temporal fusion + attention-like context для багатьох covariates.",
                "Коли багато ознак і треба context-aware змішування, особливо поруч із PatchTST.",
                "Коли ознак мало, даних мало або потрібен максимально легкий runtime.",
                "PatchTST, Feature Pipeline, XGBoost Stacker, Sentiment/Regime covariates.",
                "Variable/context score, feature importance-like behavior, final blend.",
                "Feature groups, covariates, sequence backend, device/runtime.",
                "Temporal Fusion Transformers, arXiv:1912.09363",
                "#5b5bd6",
            ),
            "enable_timesnet_layer": item(
                "87/100",
                "medium",
                "Так",
                "PatchTST/TFT",
                "TimesNet-style multi-period temporal block: шукає повторювані цикли, імпульси, стискання/розширення волатильності та regime shifts через кілька часових періодів.",
                "Для M15/H1 і research/live A/B, коли ринок має хвилі, повторювані періоди або складні сезонні/циклічні структури.",
                "Для ultra-low-latency scalping без достатніх даних або коли вже ввімкнено забагато важких sequence-layer-ів.",
                "PatchTST, TFT, xLSTM, XGBoost Stacker, Unsupervised Regime, AI Exit.",
                "TimesNet probability у HUD, deep-stack vote, training duration, final stack confidence.",
                "Sequence length, bars/lookback, feature quality, selected scenario, CPU/GPU device.",
                "TimesNet: Temporal 2D-Variation Modeling for General Time Series Analysis, arXiv:2210.02186; internal lightweight implementation",
                "#5b5bd6",
            ),
            "enable_orderflow_tick_ai_layer": item(
                "89/100",
                "high",
                "Так",
                "Scalper",
                "CNN + Transformer Hybrid для tick/order-flow proxy: tick speed, delta, imbalance, spread, microstructure і liquidity pressure.",
                "Для XAUUSD, індексів, швидких входів, скальпера і scenario `orderflow_tick_ai_lab`.",
                "Якщо немає якісних tick/book даних, spread нестабільний або broker feed поганий.",
                "AI Scalper, Regime, RL Risk, Spread Filter, XGBoost Stacker.",
                "Microstructure features, entry timing, spread filter, trade frequency.",
                "Tick collector, MT5 feed quality, spread, session, liquidity, selected symbol.",
                "Internal microstructure design; Transformer/CNN sequence modeling practice",
                "#00a6a6",
            ),
            "enable_ai_scalper_layer": item(
                "87/100",
                "high",
                "Так",
                "Order Flow",
                "Окремий scalper-контур: regime -> liquidity sweep -> displacement -> FVG retest -> AI confidence -> constrained execution.",
                "Для окремого AI Scalper Workspace, малих SL, session logic London/NY і швидких XAUUSD тестів.",
                "Коли spread високий, ліквідність тонка, rollover/news хаос або модель ще не пройшла walk-forward.",
                "Order Flow/Tick AI, TCN/PatchTST/TFT, RL Risk, ATR dynamic SL, spread filter.",
                "Scalper features, entry permission, timing, position sizing constraints.",
                "Session, spread, volatility compression, confidence, regime state.",
                "Internal Adaptive AI Scalping System design",
                "#00a6a6",
            ),
            "enable_gru_layer": item(
                "76/100",
                "medium",
                "Так",
                "benchmark",
                "GRU temporal block: легший recurrent голос для порівняння з xLSTM/TCN/Mamba.",
                "Для comparative research, коли треба ще один простий neural sequence голос.",
                "Як дефолтний live-core, якщо xLSTM/TCN/PatchTST уже дають кращий результат.",
                "xLSTM, XGBoost Stacker, Sequence Models.",
                "Temporal score, ensemble diversity, training/inference load.",
                "Lookback, backend, device, feature quality.",
                "GRU original architecture; internal implementation",
                "#61748a",
            ),
            "enable_mamba_layer": item(
                "82/100",
                "medium-high",
                "Так",
                "research",
                "Mamba-style selective SSM/diagonal SSM block. У Windows-боті це practical approximation, не Linux-only CUDA Mamba-2 SSD.",
                "Для `mamba_style` порівнянь і research, де потрібен state-space temporal голос.",
                "Як гарантовано кращий live-layer без окремого backtest доказу.",
                "xLSTM, GRU, XGBoost Stacker, Regime; не змішувати без A/B з усіма heavy layers.",
                "Temporal score, stack diversity, training complexity.",
                "Backend availability, device, sequence length, installed deps.",
                "Mamba selective state spaces, arXiv:2312.00752",
                "#5b5bd6",
            ),
            "enable_xgboost_stacker": item(
                "94/100",
                "medium",
                "Так",
                "deep stack",
                "Стекер, який розумно агрегує CatBoost/sequence/foundation голоси через gradient boosting замість простого average.",
                "Для більшості сильних стеків, коли є кілька моделей/голосів і треба навчити їхню вагу.",
                "Для чистого baseline або коли дуже мало даних і стекер може переадаптуватись.",
                "Sequence Models, xLSTM/TCN/PatchTST/TFT, Meta-labeling, Ensemble.",
                "Final probability, confidence, feature importances, model report.",
                "Quality of sub-model scores, labels, sample weighting, train/test split.",
                "XGBoost scalable tree boosting, arXiv:1603.02754",
                "#0f9f6e",
            ),
            "enable_regime_ml": item(
                "84/100",
                "medium",
                "Так",
                "context",
                "Supervised regime classifier: тренд, флет, high-vol тощо. Дає керований context-layer.",
                "Коли є labeled або добре виведені regime-мітки і треба стабілізувати поведінку сигналу.",
                "Якщо вже тестуєш Unsupervised Regime і не хочеш змішувати два regime-джерела одночасно.",
                "Unsupervised Regime, Feature Pipeline, AI Exit, RL Risk.",
                "Trade filters, thresholds, volatility/risk decisions, scenario behavior.",
                "Feature quality, regime labels, timeframe, volatility state.",
                "Internal regime classifier; scikit-learn model family",
                "#d98e04",
            ),
            "enable_ai_exit_layer": item(
                "90/100",
                "medium",
                "Так",
                "risk/live",
                "AI hold/exit фільтр: може не пустити слабкий вхід або закрити слабку позицію раніше.",
                "Для practical live/backtest, коли треба зменшити слабкі входи і контролювати просадку.",
                "Коли він занадто строгий і дає нуль угод: тоді тимчасово OFF для діагностики.",
                "Meta-labeling, Triple Barrier, RL Risk, ATR SL/TP, trailing/management.",
                "Entry gate, exit timing, number of trades, win rate, drawdown.",
                "Thresholds, model calibration, volatility, confidence, management settings.",
                "Internal AI exit model design",
                "#d5475f",
            ),
            "enable_sentiment_service": item(
                "78/100",
                "medium-high",
                "Так",
                "news ingest",
                "NLP sentiment layer: читає фінансові новини і видає direction/confidence/volatility-impact vector.",
                "Для XAUUSD, USD pairs, новинних вікон, macro-sensitive режимів і risk-off/risk-on контексту.",
                "Якщо news ingest не налаштований, feed запізнюється або backtest не має історичних новин.",
                "Regime, RL Risk, TFT covariates, AI Exit; не давати йому самому відкривати угоди.",
                "Extra sentiment features, volatility expectation, risk gate/context.",
                "News feed quality, timestamp alignment, language/model runtime, macro calendar.",
                "FinBERT financial sentiment, arXiv:1908.10063",
                "#5b5bd6",
            ),
            "enable_unsupervised_regime_service": item(
                "88/100",
                "medium",
                "Бажано",
                "risk/context",
                "Unsupervised detector ринкового стану: trend, mean reversion, volatility expansion, accumulation, manipulation, news regime.",
                "Коли треба контекст без ручних labels: GMM/KMeans/HDBSCAN/HMM можуть знайти режими за volatility/returns/features.",
                "Якщо regime постійно скаче, даних мало або кластеризація відносить більшість точок у noise.",
                "Feature Pipeline, RL Risk, AI Exit, Portfolio Optimization, Scalper.",
                "Regime feature, filters, risk multiplier, scenario behavior.",
                "Feature scaling, lookback, number of states, chosen method, volatility.",
                "HDBSCAN docs; scikit-learn Gaussian Mixture docs; hmmlearn docs",
                "#d98e04",
            ),
            "enable_rl_risk_service": item(
                "82/100",
                "high",
                "Так",
                "risk sizing",
                "RL risk/execution service: PPO/SAC/TD3/Dreamer-style ідея для risk fraction і execution style, але під rule constraints.",
                "Для adaptive risk sizing, коли direction уже дає ML-ядро, а RL лише керує агресивністю.",
                "Якщо немає стабільного simulator/backtest середовища або хочеш простий deterministic risk.",
                "Regime, AI Exit, Portfolio Optimization, Scalper constraints, Strict risk gate.",
                "Risk %, lot sizing, execution style, drawdown control.",
                "Balance, volatility, commission/spread, confidence, regime, max DD/profit-lock.",
                "PPO arXiv:1707.06347; SAC arXiv:1801.01290; TD3 arXiv:1802.09477; DreamerV3 arXiv:2301.04104",
                "#d5475f",
            ),
            "enable_portfolio_optimization_layer": item(
                "86/100",
                "medium",
                "Не завжди",
                "multi-symbol",
                "Volatility-targeted portfolio risk budget. Не вирішує BUY/SELL, а масштабує ризик угоди.",
                "Для multi-symbol, high-vol control, XAUUSD під різними режимами і порівняння risk-adjusted результатів.",
                "Якщо торгуєш один символ і хочеш бачити чисту модель без portfolio multiplier.",
                "RL Risk, Unsupervised Regime, max DD, profit-lock, scanner/leaderboard.",
                "Risk multiplier, lot size, drawdown, exposure, future portfolio allocation.",
                "Realized volatility, target volatility, correlation, active positions.",
                "Internal volatility parity baseline; portfolio risk budgeting practice",
                "#0f9f6e",
            ),
            "enable_ensemble_layer": item(
                "83/100",
                "medium",
                "Так",
                "A/B only",
                "Ensemble змішує CatBoost, XGBoost, RandomForest або інші табличні голоси для стабільнішого рішення.",
                "Коли базовий стек уже працює і треба перевірити, чи ensemble зменшить variance/drawdown.",
                "Коли ще не зрозуміло, яка модель дає edge: ensemble може замаскувати проблему.",
                "XGBoost Stacker, Sample Weighting, Meta-labeling, AI Exit.",
                "Final score, calibration, stability, model size/training time.",
                "Submodel quality, labels, feature pipeline, train/test split.",
                "Internal ensemble layer; gradient boosting/random forest practice",
                "#61748a",
            ),
            "enable_finrl_layer": item(
                "70/100",
                "high",
                "Так",
                "research",
                "Optional FinRL/SB3 policy score. Це research-policy голос, не основний двигун відкриття угод.",
                "Для окремого RL research порівняння після стабільного supervised/deep baseline.",
                "Для practical live без довгої валідації: RL легко переадаптовується.",
                "RL Risk, Regime, AI Exit, Strict risk gate.",
                "Policy score, confidence blend, experimental execution ideas.",
                "Simulator quality, reward function, transaction costs, market regime.",
                "Stable-Baselines3 docs; FinRL/SB3 integration direction",
                "#d5475f",
            ),
            "enable_onnx_inference": item(
                "72/100",
                "medium",
                "Залежить",
                "deployment",
                "ONNX Runtime path для швидкого/портативного inference, якщо модель експортована в ONNX.",
                "Для deployment, переносимості, CPU inference, майбутнього server/VPS packaging.",
                "Якщо модель не експортована або ONNX parity з Python inference ще не перевірена.",
                "Model Registry, Export/Import, CPU/GPU device switch, server deployment.",
                "Inference runtime, model loading, packaging, possible numeric parity.",
                "ONNX export quality, opset support, runtime provider, model architecture.",
                "ONNX Runtime official docs, https://onnxruntime.ai/docs/",
                "#61748a",
            ),
        }

    def _format_layer_help_text(self, layer_key: str, title: str, details: dict[str, str]) -> str:
        return (
            f"{title}\n"
            f"Layer key: {layer_key}\n\n"
            f"Загальний рейтинг: {details.get('rating', 'n/a')} | Ризик: {details.get('risk', 'n/a')} | Retrain: {details.get('retrain', 'перевірити')}\n\n"
            f"Що робить:\n{details.get('summary', '-')}\n\n"
            f"Де застосовувати:\n{details.get('use', '-')}\n\n"
            f"Де краще НЕ застосовувати:\n{details.get('avoid', '-')}\n\n"
            f"З чим суміщати:\n{details.get('combine', '-')}\n\n"
            f"На які функції або опції впливає:\n{details.get('affects', '-')}\n\n"
            f"Що впливає на цей layer:\n{details.get('affected_by', '-')}\n\n"
            f"Джерела / основа:\n{details.get('sources', '-')}"
        )

    def _layer_help_texts(self) -> dict[str, str]:
        catalog = self._layer_help_catalog()
        titles = {
            "use_legacy_signal_pipeline": "Legacy Signal Pipeline",
            "enable_feature_pipeline": "Modular Feature Pipeline",
            "enable_gann_layer": "Gann Research Layer",
            "enable_triple_barrier_labeling": "Triple Barrier",
            "enable_meta_labeling": "Meta-labeling",
            "enable_sample_weighting": "Sample Weighting",
            "enable_model_registry": "Model Registry",
            "enable_sequence_models": "Sequence Models",
            "enable_xlstm_layer": "xLSTM Layer",
            "enable_tcn_layer": "TCN Layer",
            "enable_patchtst_layer": "PatchTST Layer",
            "enable_tft_layer": "TFT Layer",
            "enable_timesnet_layer": "TimesNet Layer",
            "enable_orderflow_tick_ai_layer": "Order Flow / Tick AI",
            "enable_ai_scalper_layer": "AI Scalper Layer",
            "enable_gru_layer": "GRU Layer",
            "enable_mamba_layer": "Mamba Layer",
            "enable_xgboost_stacker": "XGBoost Stacker",
            "enable_regime_ml": "Regime ML",
            "enable_ai_exit_layer": "AI Exit Layer",
            "enable_sentiment_service": "NLP Sentiment Service",
            "enable_unsupervised_regime_service": "Unsupervised Regime",
            "enable_rl_risk_service": "RL Risk Service",
            "enable_portfolio_optimization_layer": "Portfolio Optimization",
            "enable_ensemble_layer": "Ensemble Layer",
            "enable_finrl_layer": "FinRL Layer",
            "enable_onnx_inference": "ONNX Inference",
        }
        return {
            key: self._format_layer_help_text(key, titles.get(key, key), details)
            for key, details in catalog.items()
        }
        return {
            "use_legacy_signal_pipeline": (
                "Legacy Signal Pipeline\n\n"
                "Що це:\n"
                "Це старий стабільний контур сигналів, на якому бот довго працював як базова логіка.\n\n"
                "Для чого потрібен:\n"
                "- дає перевірений baseline\n"
                "- дозволяє не ламати робочий шлях, поки ти вмикаєш нові layer-и\n"
                "- корисний для порівняння старого і нового стеку\n\n"
                "Коли вмикати:\n"
                "- майже завжди, якщо хочеш обережний practical режим\n"
                "- коли робиш baseline backtest\n\n"
                "Коли вимикати:\n"
                "- лише для дуже чистих research-тестів, якщо свідомо хочеш відійти від legacy path\n\n"
                "Чи треба retrain після зміни:\n"
                "- так, бо це впливає на сам контур формування сигналу."
            ),
            "enable_feature_pipeline": (
                "Modular Feature Pipeline\n\n"
                "Що це:\n"
                "Це модульний шар engineered-features: трендові, волатильні, сесійні, структурні та інші ознаки ринку.\n\n"
                "Для чого потрібен:\n"
                "- дає моделям змістовні числові ознаки\n"
                "- підсилює CatBoost, XGBoost і sequence stack контекстом\n"
                "- робить сигнал не тільки \"по ціні\", а по структурі ринку\n\n"
                "Коли вмикати:\n"
                "- майже завжди в сучасних стеках\n"
                "- особливо для `next_gen`, `mamba_style`, `xlstm_chronos_lab`\n\n"
                "Коли вимикати:\n"
                "- лише для дуже простих baseline-перевірок\n\n"
                "Чи треба retrain після зміни:\n"
                "- так, обов'язково, бо змінюється сам набір вхідних ознак."
            ),
            "enable_gann_layer": (
                "Gann Research Layer\n\n"
                "Що це:\n"
                "Це окремий research-блок для ідей Gann: часові/кутові/структурні правила, які можна тестувати окремо або в стеку.\n\n"
                "Для чого потрібен:\n"
                "- для дослідницьких режимів\n"
                "- для окремих Gann standalone tests\n"
                "- для порівняння rule-based Gann-підходу з ML-ядром\n\n"
                "Коли вмикати:\n"
                "- коли свідомо тестуєш Gann-напрямок\n\n"
                "Коли не треба:\n"
                "- для звичайного live-first режиму\n\n"
                "Чи треба retrain після зміни:\n"
                "- бажано так, якщо використовуєш stacked-режим разом з ML-стеком."
            ),
            "enable_triple_barrier_labeling": (
                "Triple Barrier\n\n"
                "Що це:\n"
                "Це спосіб маркування прикладів через три бар'єри: верхній тейк, нижній стоп і часовий вихід.\n\n"
                "Для чого потрібен:\n"
                "- дає більш чесні training labels\n"
                "- краще відображає реальну поведінку угоди, а не просто \"свічка вгору/вниз\"\n"
                "- добре підходить для трейдингових задач\n\n"
                "Коли вмикати:\n"
                "- майже завжди в сучасному тренуванні\n\n"
                "Коли вимикати:\n"
                "- тільки для дуже специфічних експериментів з іншою схемою label-ів\n\n"
                "Чи треба retrain після зміни:\n"
                "- так, обов'язково."
            ),
            "enable_meta_labeling": (
                "Meta-labeling\n\n"
                "Що це:\n"
                "Це другий рівень моделі, який оцінює не просто напрямок, а чи взагалі варто брати цей сигнал.\n\n"
                "Для чого потрібен:\n"
                "- відсікає слабкі входи\n"
                "- зменшує кількість поганих угод\n"
                "- покращує якість trade selection\n\n"
                "Коли вмикати:\n"
                "- коли хочеш practical і більш дорослий стек\n"
                "- особливо корисно для live\n\n"
                "Коли вимикати:\n"
                "- для простого baseline-порівняння\n\n"
                "Чи треба retrain після зміни:\n"
                "- так."
            ),
            "enable_sample_weighting": (
                "Sample Weighting\n\n"
                "Що це:\n"
                "Це механізм ваг для тренувальних прикладів: не всі приклади вчаться однаково важливими.\n\n"
                "Для чого потрібен:\n"
                "- сильніші/цінніші приклади впливають більше\n"
                "- шумові або менш надійні приклади впливають менше\n"
                "- часто покращує стабільність моделі\n\n"
                "Коли вмикати:\n"
                "- у більшості modern preset-ів\n\n"
                "Коли вимикати:\n"
                "- якщо хочеш дуже чистий baseline без додаткової складності\n\n"
                "Чи треба retrain після зміни:\n"
                "- так."
            ),
            "enable_model_registry": (
                "Model Registry\n\n"
                "Що це:\n"
                "Це реєстр метаданих моделей: статуси, шляхи артефактів, звіти, часові мітки, стан компонентів.\n\n"
                "Для чого потрібен:\n"
                "- зручно переносити й відстежувати натреновані стеки\n"
                "- допомагає `Trained Models`, export/import і status panels\n"
                "- зменшує хаос у файловій структурі\n\n"
                "Коли вмикати:\n"
                "- майже завжди в сучасних стеках\n\n"
                "Коли вимикати:\n"
                "- лише якщо робиш дуже простий локальний експеримент\n\n"
                "Чи треба retrain після зміни:\n"
                "- бажано так, щоб артефакти були збережені в узгодженому форматі."
            ),
            "enable_sequence_models": (
                "Sequence Models\n\n"
                "Що це:\n"
                "Це загальний перемикач temporal-нейромережевого шару, який дивиться на послідовність барів, а не тільки на поточний рядок features.\n\n"
                "Для чого потрібен:\n"
                "- дає часовий контекст\n"
                "- дозволяє використовувати xLSTM, TCN, GRU, Mamba\n"
                "- підсилює фінальний direction/core signal\n\n"
                "Коли вмикати:\n"
                "- майже у всіх сучасних стеках\n\n"
                "Коли вимикати:\n"
                "- для легкого baseline\n\n"
                "Чи треба retrain після зміни:\n"
                "- так, обов'язково."
            ),
            "enable_xlstm_layer": (
                "xLSTM Layer\n\n"
                "Що це:\n"
                "Це головний сучасний sequence-block у нових стеках. Він аналізує часові послідовності барів і шукає корисні патерни у русі ціни.\n\n"
                "Для чого потрібен:\n"
                "- сильний temporal core\n"
                "- хороший Windows-friendly варіант\n"
                "- основа для `chronos_safe`, `chronos_balanced`, `microservice_alpha`\n\n"
                "Коли вмикати:\n"
                "- майже завжди у `xlstm_chronos_lab`\n\n"
                "Коли вимикати:\n"
                "- тільки для дуже специфічного benchmark-а інших temporal layer-ів\n\n"
                "Чи треба retrain після зміни:\n"
                "- так."
            ),
            "enable_tcn_layer": (
                "TCN Layer\n\n"
                "Що це:\n"
                "TCN = Temporal Convolutional Network. Це sequence-модель для часових рядів, яка дивиться на патерни через часові convolution-фільтри.\n\n"
                "Для чого потрібен:\n"
                "- добре ловить локальні часові структури\n"
                "- може бути швидшим і стабільнішим за RNN у деяких режимах\n"
                "- корисний для `tcn_benchmark` і `tcn_live`\n\n"
                "Коли вмикати:\n"
                "- коли свідомо тестуєш користь TCN\n"
                "- коли робиш A/B тест проти чистого xLSTM\n\n"
                "Коли не треба:\n"
                "- якщо ти ще не стабілізував базовий сценарій\n\n"
                "Чи треба retrain після зміни:\n"
                "- так."
            ),
            "enable_patchtst_layer": (
                "PatchTST Layer\n\n"
                "Що це:\n"
                "PatchTST — Transformer для time-series, який ріже історію ціни на часові patch-блоки і шукає повторювані структури тренду, імпульсу та розвороту.\n\n"
                "Для чого потрібен:\n"
                "- краще бачить довші послідовності, ніж простий LSTM/GRU\n"
                "- добре підходить для M15/H1, де важливий контекст кількох десятків барів\n"
                "- корисний для сценарію `transformer_timeseries_lab`\n\n"
                "Коли вмикати:\n"
                "- для A/B тесту проти xLSTM, TCN і Mamba-style\n"
                "- коли хочеш перевірити, чи Transformer дає кращий direction/confidence\n\n"
                "Чи треба retrain після зміни:\n"
                "- так."
            ),
            "enable_tft_layer": (
                "TFT Layer\n\n"
                "Що це:\n"
                "TFT = Temporal Fusion Transformer. У боті це легкий TFT-style block: variable selection, LSTM-context і attention fusion.\n\n"
                "Для чого потрібен:\n"
                "- змішує багато ознак і часовий контекст\n"
                "- допомагає оцінювати, які фактори зараз важливіші\n"
                "- добре працює як contextual голос поруч із PatchTST\n\n"
                "Коли вмикати:\n"
                "- разом із PatchTST у `transformer_timeseries_lab` або `patchtst_tft_live`\n\n"
                "Чи треба retrain після зміни:\n"
                "- так."
            ),
            "enable_orderflow_tick_ai_layer": (
                "Order Flow / Tick AI\n\n"
                "Що це:\n"
                "Це спеціальний AI-шар для дуже близького до ринку контексту: стакан, тики, microstructure, delta та imbalance. "
                "У deep stack він додає CNN + Transformer Hybrid: CNN ловить короткі локальні імпульси, а Transformer дивиться, як ці імпульси складаються у послідовність.\n\n"
                "Що саме обробляє:\n"
                "- spread і його розширення\n"
                "- tick rule і напрямок останніх змін ціни\n"
                "- signed volume / delta\n"
                "- cumulative delta pressure\n"
                "- buy/sell imbalance\n"
                "- microprice proxy\n"
                "- liquidity sweep score\n\n"
                "Як це працює в backtest:\n"
                "- якщо є тільки M15/OHLCV, бот будує bar-proxy ознаки order flow з volume, spread, candle pressure і range\n"
                "- якщо окремо буде доступна tick/book історія, модуль уже має функції для реальних tick/book features\n\n"
                "Коли вмикати:\n"
                "- для XAUUSD, індексів і швидких інструментів, де spread/delta/imbalance можуть пояснювати вхід\n"
                "- для сценарію `orderflow_tick_ai_lab`\n\n"
                "Важливо:\n"
                "- після ввімкнення треба тренувати нову модель, бо змінюється набір ознак і deep architecture\n"
                "- live-ефект буде найкращий, якщо брокер/MT5 дає якісні тики і market book."
            ),
            "enable_ai_scalper_layer": (
                "AI Scalper Layer\n\n"
                "Що це:\n"
                "Окремий scalper-контур, який не замінює весь бот, а додає дуже строгий короткостроковий фільтр входу.\n\n"
                "Логіка входу:\n"
                "1. Regime detection\n"
                "2. Liquidity sweep / liquidity grab\n"
                "3. Displacement candle\n"
                "4. FVG retest\n"
                "5. AI confidence scoring\n"
                "6. Execution через rule-constrained RL\n\n"
                "Які features використовує:\n"
                "- tick speed\n"
                "- delta acceleration\n"
                "- liquidity grab\n"
                "- volatility compression\n"
                "- London/NY session logic\n"
                "- spread pressure\n\n"
                "Які AI підходять:\n"
                "- LightGBM-capable tree ensemble для direction\n"
                "- PatchTST/TFT для time-series context\n"
                "- CNN + Transformer для order-flow/tick patterns\n"
                "- PPO/SAC/TD3 для execution/risk, але тільки під rule constraints\n\n"
                "Важливо:\n"
                "- після ввімкнення треба тренувати окрему модель/версію\n"
                "- для live бажано малий risk і Dry Run test\n"
                "- spread filter критичний: при високому spread скальпер має мовчати."
            ),
            "enable_gru_layer": (
                "GRU Layer\n\n"
                "Що це:\n"
                "GRU — рекурентний temporal block, простіший за LSTM, але теж добре працює для часових рядів.\n\n"
                "Для чого потрібен:\n"
                "- ще один голос у deep stack\n"
                "- корисний для порівняння temporal архітектур\n"
                "- іноді дає більш згладжену реакцію на короткі серії барів\n\n"
                "Коли вмикати:\n"
                "- у comparative research preset-ах\n"
                "- коли тестуєш `mamba_gru_xgb` або `xlstm_gru_xgb`\n\n"
                "Коли не треба:\n"
                "- якщо хочеш простіший практичний стек без зайвого змішування\n\n"
                "Чи треба retrain після зміни:\n"
                "- так."
            ),
            "enable_mamba_layer": (
                "Mamba Layer\n\n"
                "Що це:\n"
                "Це Mamba-style sequence block у поточній архітектурі бота. Він використовується як окремий temporal компонент у research-напрямках.\n\n"
                "Для чого потрібен:\n"
                "- дає ще один temporal погляд на послідовність\n"
                "- корисний для `mamba_style` і порівнянь із xLSTM/GRU\n\n"
                "Важливий нюанс:\n"
                "- це не означає автоматично кращий результат\n"
                "- його краще сприймати як research-layer, а не як дефолтний live-layer\n\n"
                "Чи треба retrain після зміни:\n"
                "- так."
            ),
            "enable_xgboost_stacker": (
                "XGBoost Stacker\n\n"
                "Що це:\n"
                "Це стекер, який агрегує виходи sequence-компонентів і табличних сигналів через XGBoost, а не простим середнім.\n\n"
                "Для чого потрібен:\n"
                "- розумніше зводить кілька джерел сигналу\n"
                "- може підвищити якість direction/confidence\n"
                "- дуже корисний у deep stack preset-ах\n\n"
                "Коли вмикати:\n"
                "- майже завжди у сильніших стеках\n\n"
                "Коли вимикати:\n"
                "- для дуже чистих, простих baseline-тестів\n\n"
                "Чи треба retrain після зміни:\n"
                "- так."
            ),
            "enable_regime_ml": (
                "Regime ML\n\n"
                "Що це:\n"
                "Це supervised ML-класифікатор ринкового режиму: тренд, флет, ризиковий режим тощо.\n\n"
                "Для чого потрібен:\n"
                "- допомагає згладити або скоригувати поведінку сигналу\n"
                "- корисний, якщо хочеш більш керований regime-context\n\n"
                "Коли вмикати:\n"
                "- коли свідомо тестуєш supervised regime-модель\n\n"
                "Коли не треба:\n"
                "- якщо ти вже використовуєш `Unsupervised Regime` і не хочеш змішувати два підходи одразу\n\n"
                "Чи треба retrain після зміни:\n"
                "- так."
            ),
            "enable_ai_exit_layer": (
                "AI Exit Layer\n\n"
                "Що це:\n"
                "Це AI-шар виходу, який вирішує, чи варто взагалі пускати слабкий сигнал і чи не пора закрити позицію раніше.\n\n"
                "Для чого потрібен:\n"
                "- відсікає слабкі входи\n"
                "- може раніше закривати погані або втрачені угоди\n"
                "- часто це один із найкорисніших практичних layer-ів\n\n"
                "Коли вмикати:\n"
                "- майже завжди у modern practical стеках\n\n"
                "Коли вимикати:\n"
                "- якщо хочеш подивитися на \"чистий\" вхід без AI exit-фільтра\n\n"
                "Чи треба retrain після зміни:\n"
                "- так."
            ),
            "enable_sentiment_service": (
                "NLP Sentiment Service\n\n"
                "Що це:\n"
                "Це новинний/NLP layer, який читає фінансові новини й будує sentiment-вектор: напрямок, впевненість і очікуваний вплив на волатильність.\n\n"
                "Для чого потрібен:\n"
                "- додає контекст подій і макро-новин\n"
                "- особливо корисний для `XAUUSD`, `USDJPY`, новинних вікон\n\n"
                "Коли вмикати:\n"
                "- якщо в тебе реально працює news ingest\n"
                "- якщо є готовий `FinBERT` або інший sentiment runtime\n\n"
                "Коли не треба:\n"
                "- якщо новинний feed не налаштований\n"
                "- якщо хочеш незалежний від новин стек\n\n"
                "Чи треба retrain після зміни:\n"
                "- так, якщо хочеш чесно оцінити його вплив у backtest/live."
            ),
            "enable_unsupervised_regime_service": (
                "Unsupervised Regime\n\n"
                "Що це:\n"
                "Це unsupervised detector ринкового стану: він без явних label-ів шукає режими на кшталт тренду, флету, mean-reversion або panic/high-vol.\n\n"
                "Для чого потрібен:\n"
                "- дає контекст ринку без жорстко заданих правил\n"
                "- допомагає AI-ядру зрозуміти, у якому середовищі воно зараз працює\n\n"
                "Які режими визначає:\n"
                "- trend\n"
                "- mean reversion\n"
                "- volatility expansion\n"
                "- accumulation\n"
                "- manipulation\n"
                "- news regime\n\n"
                "Методи:\n"
                "- GMM: базовий Gaussian Mixture режим\n"
                "- Bayesian Switching: Bayesian Gaussian Mixture для м'яких переходів\n"
                "- KMeans / Clustering: швидкий кластерний baseline\n"
                "- HMM: Hidden Markov Models, якщо встановлений `hmmlearn`\n"
                "- HDBSCAN: density clustering, якщо встановлений `hdbscan`\n\n"
                "Коли вмикати:\n"
                "- у більшості нових стеків це корисний practical layer\n\n"
                "Коли вимикати:\n"
                "- для дуже чистого benchmark-а без regime-контексту\n\n"
                "Чи треба retrain після зміни:\n"
                "- так, бажано."
            ),
            "enable_rl_risk_service": (
                "RL Risk Service\n\n"
                "Що це:\n"
                "Це reinforcement-learning шар ризику. Він не вирішує напрямок, а каже, яким відсотком ризику варто входити і наскільки агресивно діяти.\n\n"
                "Для чого потрібен:\n"
                "- підлаштовує risk fraction під силу сигналу і режим ринку\n"
                "- допомагає робити sizing розумнішим\n\n"
                "Алгоритми:\n"
                "- PPO: базовий і найстабільніший варіант\n"
                "- SAC: continuous-control підхід для більш плавного sizing\n"
                "- TD3: conservative actor-critic для порівняння з SAC\n"
                "- DreamerV3: experimental через Ray RLlib; у desktop-версії зараз безпечний fallback, щоб не ламати live\n\n"
                "Runtime:\n"
                "- Stable-Baselines3: реально підключений для PPO/SAC/TD3\n"
                "- Ray RLlib: зарезервований для окремого важчого research-service\n\n"
                "Коли вмикати:\n"
                "- у сильніших balanced/research сценаріях\n"
                "- коли хочеш перевіряти adaptive risk sizing\n\n"
                "Коли не треба:\n"
                "- для найпростішого обережного baseline\n\n"
                "Чи треба retrain після зміни:\n"
                "- так."
            ),
            "enable_portfolio_optimization_layer": (
                "Portfolio Optimization\n\n"
                "Що це:\n"
                "Це risk-budget шар, який не вирішує BUY/SELL, а керує тим, скільки ризику дозволити угоді з погляду портфеля, волатильності та стабільності інструмента.\n\n"
                "Як працює зараз:\n"
                "- оцінює realized volatility по останніх барах\n"
                "- порівнює її з цільовою волатильністю портфеля\n"
                "- створює `portfolio_risk_multiplier`\n"
                "- у backtest цей multiplier множиться на risk sizing разом із RL risk fraction\n\n"
                "Для чого потрібен:\n"
                "- не давати боту надто агресивно входити під час різкого розширення волатильності\n"
                "- дозволяти трохи більше бюджету в спокійнішому, контрольованому режимі\n"
                "- підготувати архітектуру до multi-symbol portfolio allocation\n\n"
                "Поточний метод:\n"
                "- `volatility_parity`: безпечний volatility-targeting baseline\n\n"
                "Коли вмикати:\n"
                "- у scenario `hybrid_quant_smc_lab`\n"
                "- коли порівнюєш ризик/прибуток не тільки однієї угоди, а всієї системи\n\n"
                "Чи треба retrain після зміни:\n"
                "- для самого sizing layer не обов'язково, але для чесного порівняння краще робити окремий backtest preset."
            ),
            "enable_ensemble_layer": (
                "Ensemble Layer\n\n"
                "Що це:\n"
                "Це шар змішування кількох табличних моделей: CatBoost, XGBoost, RandomForest.\n\n"
                "Для чого потрібен:\n"
                "- може підвищити стабільність і зменшити залежність від однієї моделі\n"
                "- іноді знижує drawdown, але іноді розмиває edge\n\n"
                "Коли вмикати:\n"
                "- тільки як окремий A/B тест після того, як базовий стек уже стабільний\n\n"
                "Коли не треба:\n"
                "- коли ти ще не розумієш, що саме працює в основному стеку\n\n"
                "Чи треба retrain після зміни:\n"
                "- так."
            ),
            "enable_finrl_layer": (
                "FinRL Layer\n\n"
                "Що це:\n"
                "Це optional RL policy layer із FinRL/SB3-напрямку, який домішує policy score у фінальну оцінку сигналу.\n\n"
                "Для чого потрібен:\n"
                "- це research-додаток до основної supervised/deep логіки\n"
                "- може дати додатковий policy-style погляд на ринок\n\n"
                "Коли вмикати:\n"
                "- лише у research-порівняннях\n\n"
                "Коли не треба:\n"
                "- для звичайного practical live-first режиму\n\n"
                "Чи треба retrain після зміни:\n"
                "- так."
            ),
            "enable_onnx_inference": (
                "ONNX Inference\n\n"
                "Що це:\n"
                "Це резервний inference-шар для ONNX runtime.\n\n"
                "Для чого потрібен:\n"
                "- для експорту/запуску окремих моделей через ONNX\n"
                "- як технічний deployment-напрямок\n\n"
                "Коли вмикати:\n"
                "- лише якщо ти свідомо тестуєш ONNX path\n\n"
                "Коли не треба:\n"
                "- у більшості звичайних сценаріїв його краще лишити вимкненим\n\n"
                "Чи треба retrain після зміни:\n"
                "- зазвичай так, якщо хочеш повністю узгоджений ONNX-прохід."
            ),
        }

    def _show_layer_help(self, layer_key: str, layer_title: str) -> None:
        catalog = self._layer_help_catalog()
        details = catalog.get(layer_key, {})
        help_text = self._layer_help_texts().get(
            layer_key,
            f"{layer_title}\n\nДля цього layer-а поки немає окремого детального пояснення.",
        )
        existing = getattr(self, "layer_info_window", None)
        try:
            if existing is not None and existing.winfo_exists():
                if getattr(self, "_layer_info_window_key", None) == layer_key:
                    self._raise_auxiliary_window(existing)
                    return
                existing.destroy()
        except tk.TclError:
            pass

        window = tk.Toplevel(self.root)
        self.layer_info_window = window
        self._layer_info_window_key = layer_key
        window.title(f"Пояснення: {layer_title}")
        window.geometry("940x740")
        window.minsize(760, 560)
        window.configure(bg="#f4f7fb")
        self._mark_auxiliary_window(window)

        shell = tk.Frame(window, bg="#f4f7fb", padx=18, pady=18)
        shell.pack(fill="both", expand=True)
        shell.grid_columnconfigure(0, weight=1)
        shell.grid_rowconfigure(2, weight=1)

        accent = str(details.get("accent", "#1769e0"))
        hero = tk.Frame(shell, bg="#ffffff", padx=18, pady=16, highlightbackground="#d8e1ec", highlightthickness=1)
        hero.grid(row=0, column=0, sticky="ew")
        hero.grid_columnconfigure(0, weight=1)
        tk.Frame(hero, bg=accent, height=4).grid(row=0, column=0, columnspan=4, sticky="ew", pady=(0, 12))
        tk.Label(
            hero,
            text=layer_title,
            bg="#ffffff",
            fg="#102033",
            font=("Segoe UI Semibold", 22),
            anchor="w",
        ).grid(row=1, column=0, sticky="w")
        badge_specs = [
            ("Rating", details.get("rating", "n/a"), "#eef4fb", "#23415f"),
            ("Risk", details.get("risk", "n/a"), "#fff6df", "#8a5b00"),
            ("Retrain", details.get("retrain", "перевірити"), "#eaf8f1", "#0b6848"),
        ]
        for index, (label, value, bg_color, fg_color) in enumerate(badge_specs, start=1):
            tk.Label(
                hero,
                text=f"{label}: {value}",
                bg=bg_color,
                fg=fg_color,
                font=("Segoe UI Semibold", 9),
                padx=10,
                pady=5,
            ).grid(row=1, column=index, sticky="e", padx=(8, 0))
        tk.Label(
            hero,
            text=f"Найкраще суміщати: {details.get('best_with', 'scenario + backtest')}",
            bg="#ffffff",
            fg="#61748a",
            font=("Segoe UI", 10),
            wraplength=820,
            justify="left",
            anchor="w",
        ).grid(row=2, column=0, columnspan=4, sticky="ew", pady=(10, 0))

        hint = tk.Label(
            shell,
            text="Порада: якщо layer змінює features, labels або model stack, чесне порівняння роби через новий backtest і нову trained model version.",
            bg="#f4f7fb",
            fg="#4f6278",
            font=("Segoe UI", 9),
            anchor="w",
            justify="left",
            wraplength=880,
        )
        hint.grid(row=1, column=0, sticky="ew", pady=(10, 8))

        body_card = tk.Frame(shell, bg="#ffffff", highlightbackground="#d8e1ec", highlightthickness=1)
        body_card.grid(row=2, column=0, sticky="nsew")
        body_card.grid_columnconfigure(0, weight=1)
        body_card.grid_rowconfigure(0, weight=1)

        text = tk.Text(
            body_card,
            wrap="word",
            bg="#ffffff",
            fg="#203040",
            relief="flat",
            font=("Segoe UI", 11),
            padx=22,
            pady=20,
            borderwidth=0,
            highlightthickness=0,
        )
        scroll = ttk.Scrollbar(body_card, orient="vertical", command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        text.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        text.insert("1.0", help_text)
        text.tag_configure("section", foreground="#102033", font=("Segoe UI Semibold", 11))
        for section in [
            "Що робить:",
            "Де застосовувати:",
            "Де краще НЕ застосовувати:",
            "З чим суміщати:",
            "На які функції або опції впливає:",
            "Що впливає на цей layer:",
            "Джерела / основа:",
        ]:
            start = "1.0"
            while True:
                pos = text.search(section, start, stopindex="end")
                if not pos:
                    break
                end = f"{pos}+{len(section)}c"
                text.tag_add("section", pos, end)
                start = end
        text.configure(state="disabled")
        self._bind_text_actions(text, f"layer help {layer_key}")

        buttons = ttk.Frame(shell, style="Root.TFrame")
        buttons.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        ttk.Button(buttons, text=self._with_icon("×", "Закрити"), style="Accent.TButton", command=window.destroy).pack(side="right")
        self._raise_auxiliary_window(window)
