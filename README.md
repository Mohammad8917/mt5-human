mt5-human/
├── pyproject.toml
├── README.md
├── config/
│   └── application.yaml
├── src/
│   └── mt5_human/
│       ├── __init__.py
│       ├── main.py
│       ├── contracts/
│       │   ├── __init__.py
│       │   ├── observations.py
│       │   └── evidence.py
│       ├── core/
│       │   ├── __init__.py
│       │   └── application.py
│       ├── desktop/
│       │   ├── __init__.py
│       │   ├── window_manager.py
│       │   └── screen_capture.py
│       ├── vision/
│       │   ├── __init__.py
│       │   └── text_recognition.py
│       ├── charts/
│       │   ├── __init__.py
│       │   └── chart_reader.py
│       ├── interaction/
│       │   ├── __init__.py
│       │   └── permissions/
│       │       ├── __init__.py
│       │       ├── allowed_actions.py
│       │       └── interaction_guard.py
│       ├── manual_trading/
│       │   ├── __init__.py
│       │   └── trading_policy.py
│       └── intelligence/
│           ├── __init__.py
│           └── reasoning/
│               ├── __init__.py
│               └── analysis_report.py
├── tests/
│   ├── __init__.py
│   ├── test_contracts.py
│   ├── test_desktop.py
│   ├── test_vision.py
│   ├── test_charts.py
│   └── test_safety.py
├── data/
│   └── screenshots/
└── docs/
    └── ROADMAP.md
