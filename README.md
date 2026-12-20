# AI Research Assistant (Local & Lightweight)

A lightweight, privacy-focused autonomous AI Research Assistant that runs **100% locally** using **Ollama** (`llama3.2:3b`), **LangGraph**, **DuckDuckGo**, **BeautifulSoup**, **SQLite**, and **Streamlit** — with **no paid APIs or API keys required**.

## Features

- **Autonomous LangGraph Workflow**:
  `Research Topic Analyzer → Research Planner → Web Search (DuckDuckGo) → Content Extraction (BeautifulSoup) → Information Analyzer → Source Quality Evaluator → (up to 2 iterative follow-up searches if needed) → Report Generator → Final Research Report`
- **Research Depth Presets**:
  - **Quick Research**: Up to 3 sources, 0 follow-up searches
  - **Standard Research**: Up to 5 sources, up to 1 follow-up search
  - **Detailed Research**: Up to 5 sources, up to 2 follow-up searches
- **Source Quality & Accuracy Controls**:
  - Processes webpages individually to keep RAM usage low
  - Sanitizes untrusted webpage text to mitigate prompt injection
  - Evaluates source credibility and substance
  - Clearly distinguishes verified facts, contradictions, and information gaps
- **Markdown & PDF Export**: Download reports in `.md` and `.pdf` formats (also saved in `reports/`).
- **SQLite Research History**: Automatically saves sessions to `database/research_history.db` so you can view or delete past research.

## Project Structure

```text
Local AI Research Assistant/
├── app.py                     # Streamlit web interface
├── main.py                    # Launcher & CLI entry point
├── requirements.txt           # Minimal Python dependencies
├── .env.example               # Optional environment configuration
├── .streamlit/config.toml     # Clean light theme configuration
├── agents/
│   ├── research_agent.py      # LangGraph state machine & workflow
│   ├── research_planner.py    # Topic analyzer & research planner
│   ├── information_analyzer.py# Individual source analyzer & synthesis
│   └── report_generator.py    # Structured Markdown report writer
├── tools/
│   ├── web_search.py          # DuckDuckGo search with deduplication
│   ├── webpage_reader.py      # BeautifulSoup HTML text extractor
│   └── source_evaluator.py    # Source quality scoring & ranking
├── database/
│   ├── db.py                  # SQLite persistence layer
│   └── research_history.db    # Local SQLite database (auto-created)
├── prompts/
│   ├── planner_prompt.py
│   ├── analyzer_prompt.py
│   └── report_prompt.py
├── utils/
│   ├── config.py              # Environment & depth preset settings
│   ├── helpers.py             # Validation, sanitization, Ollama checks
│   └── export_report.py       # Markdown & PDF export
└── reports/                   # Exported reports directory
```

## Prerequisites

1. **Python 3.10+**
2. **Ollama** installed and running ([https://ollama.com](https://ollama.com))
3. Pull the default lightweight model (`llama3.2:3b`):
   ```bash
   ollama pull llama3.2:3b
   ```

## Installation

1. Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```
2. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
3. (Optional) Copy `.env.example` to `.env` to customize settings:
   ```powershell
   Copy-Item .env.example .env
   ```

## Running the Application

### Web Interface (Streamlit)

```powershell
.venv\Scripts\streamlit.exe run app.py
```
Or via the launcher:
```powershell
.venv\Scripts\python.exe main.py
```

### Headless CLI Mode

```powershell
.venv\Scripts\python.exe main.py --topic "Edge AI adoption in 2025" --depth "Quick Research"
```

## Troubleshooting

- **Ollama not running**: Start Ollama with `ollama serve` or launch the Ollama desktop app.
- **Model not found**: Run `ollama pull llama3.2:3b`.
- **No internet connection**: Web search requires internet access, while local Ollama inference works offline once the model is downloaded.
