# Hardware & Resource Capability Report

**Audit Date:** 2026-12-06  
**Host OS:** `Windows-11-10.0.26300-SP0`  

---

## 1. Detected Hardware & Runtime Capabilities

| Component | Detected Value | Source / Verification |
| :--- | :--- | :--- |
| **Operating System** | Windows 11 (`Windows-11-10.0.26300-SP0`) | `platform.platform()` |
| **CPU Architecture** | `AMD64 Family 25 Model 117 Stepping 2, AuthenticAMD` | `platform.processor()` |
| **CPU Cores (Logical)** | `16` | `os.cpu_count()` |
| **System RAM** | `13.79 GB` total (`5.02 GB` available at inspection) | `psutil.virtual_memory()` |
| **GPU / CUDA (`nvidia-smi`)** | Not detected (`nvidia-smi` not recognized) | Command probe |
| **Available Disk Space** | `268.95 GB` free | `psutil.disk_usage('.')` |
| **Python Version** | `3.13.9` (`.venv-1`) | `.\.venv-1\Scripts\python.exe --version` |
| **Node.js / npm** | `v22.20.0` / `10.9.3` | `node --version`, `npm --version` |
| **Ollama CLI / Daemon** | Not on `PATH`; `http://localhost:11434/api/tags` unreachable in sandbox | Command probe & HTTP check |
| **Installed Ollama Models** | None verifiable from sandbox | `ollama` unavailable |
| **Docker CLI / Compose** | Not on `PATH` in sandbox | `docker --version` |

---

## 2. Resource-Appropriate Configuration Recommendations

### 2.1 Local LLM & Embedding Inference (CPU-Only / ~14 GB RAM Constraint)
With **13.79 GB total RAM** (typically 5–8 GB free alongside IDE/OS/DB processes) and **no dedicated NVIDIA GPU detected**, running 7B+ unquantized models will cause severe swapping or OOM failures. Recommended local Ollama configuration:
- **Chat / Coding Model:** `qwen2.5-coder:1.5b` (4-bit Q4_K_M quantization, ~1.0–1.5 GB RAM footprint) as primary default (already configured in `backend/config.py:25`), with optional `qwen2.5-coder:3b` (~2.2–2.8 GB RAM) only when free RAM exceeds 6 GB.
- **Embedding Model:** `nomic-embed-text:latest` (~274 MB RAM footprint, 768-d embeddings; already configured in `backend/config.py:26`) or `all-minilm` (~46 MB).
- **Concurrency & Timeouts:** Limit Ollama concurrent requests (`OLLAMA_NUM_PARALLEL=1`), keep `OLLAMA_KEEP_ALIVE=5m` so models unload when idle, and raise agent LLM timeouts from `8.0s` (`backend/agents/base.py:78`, `backend/learning/evaluator.py:242`) to `30.0s–60.0s` for CPU inference.

### 2.2 Machine Learning Training & Inference (Defect & Vulnerability Prediction)
CPU-friendly, deterministic, lightweight classical/gradient-boosted models are strongly preferred over heavy deep-learning transformers on this host:
- **Recommended Stack:** `scikit-learn`, `lightgbm` (or `xgboost` / `HistGradientBoostingClassifier`), `scipy`, `joblib` (model serialization), and `shap` or permutation/tree-feature-attribution for explainability.
- **Compute Budget:** 16 CPU threads with < 1 GB peak training RAM for tabular AST/code-metric/token-ngram feature matrices (10k–100k samples train in seconds to a few minutes).
- **Optional Code Embeddings / Fine-Tuning:** Avoid GPU-dependent LLM fine-tuning on this machine; rely on lightweight AST/static/TF-IDF/tree features for fast, calibrated, reproducible defect and vulnerability classifiers.
