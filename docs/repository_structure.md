# Repository structure

RansomChain is an ISA 562 software supply-chain security prototype. This tree is the integration scaffold. Detection algorithms, datasets, calibrated configs, and measured results are not included.

```text
ISA-562_PhishChain/
├── app.py                         # Streamlit entry point
├── requirements.txt               # Python dependencies
├── runtime.txt                    # Runtime note; select Python 3.11 in Cloud Advanced settings
├── README.md                      # Setup, deployment, and integration
├── .gitignore
├── .streamlit/
│   └── config.toml                # Dark theme and Cloud-friendly server settings
├── notebooks/                     # Reserved for offline analysis
├── modules/
│   ├── __init__.py
│   └── registry.py                # Loads future modules without crashing when they are absent
├── artifacts/                     # Reserved for module1/2/3_config.json
├── data/
│   ├── npm_metadata/              # Reserved for package metadata fixtures
│   ├── endpoint_logs/             # Reserved for authorized or simulated endpoint logs
│   └── installation_logs/         # Reserved for installation-context fixtures
├── dashboard/
│   ├── components.py              # Shared placeholder widgets
│   ├── theme.py
│   └── pages/                     # Overview, scanner, endpoint, incident, research
├── demo/                          # Reserved for a future guided walkthrough
├── results/                       # Reserved for offline evaluation exports
├── tests/
└── docs/
    ├── repository_structure.md
    └── module_contracts.md
```

Empty reserved directories contain `.gitkeep` so Git can track them. `artifacts/` does not ship `module1_config.json`, `module2_config.json`, or `module3_config.json`.

## What stays out of the app process

- Model training and threshold calibration belong in notebooks or offline scripts owned by each module author.
- Experimental datasets are not generated here.
- `results/evaluation_summary.json` is the only research-performance input the dashboard knows how to read, and only after someone produces it from a real evaluation.
