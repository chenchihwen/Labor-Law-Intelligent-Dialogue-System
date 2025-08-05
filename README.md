# Labor Law Intelligent Dialogue System

## Project Overview
A comprehensive labor law consultation system combining FAISS vector database with Ollama local LLM for accurate legal document retrieval and Q&A.

## Key Features
1. **Legal Document Processing**:
   - Supports .docx format legal documents (e.g., Labor Law, Labor Dispute Mediation Law)
   - Automatic vector database construction
2. **Intelligent Consultation**:
   - RAG-powered legal Q&A
   - Streaming response support
3. **Core Components**:
   - `docx2vector_db.py`: Document processing pipeline
   - Pre-loaded with 4 major labor law regulations
4. **Local Deployment**:
   - Ollama local LLM integration
   - Privacy-preserving architecture

## File Structure
| File | Description |
|------|-------------|
| `*.docx` | Source legal documents |
| `docx2vector_db.py` | Document processing script |
| `labor_law_chat_api.py` | FastAPI backend service |
| `labor_law_frontend.html` | Web interface |
| `all_legal_*.` | Generated vector database |

## Quick Start
```bash
# Install dependencies
python install_chat_dependencies.py

# Start service
python labor_law_chat_api.py

# Access:
# - API: http://localhost:8000/docs
# - Web: open labor_law_frontend.html
```

## Advanced Usage
- Add new laws: Upload .docx files via `/upload_legal_document` API
- Model selection: Specify LLM model in request (default: qwen3:1.7b)
- Debug mode: Set `logging.basicConfig(level=logging.DEBUG)`