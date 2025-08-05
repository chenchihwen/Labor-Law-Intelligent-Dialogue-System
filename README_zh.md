# 劳动法智能对话系统

## 项目简介
集成FAISS向量数据库与Ollama本地大模型的专业劳动法咨询系统，提供精准法律条文检索与智能问答服务。

## 核心功能
1. **法律文档处理**:
   - 支持.docx格式法律文档（含劳动法、劳动争议调解仲裁法等）
   - 自动构建向量数据库
2. **智能咨询**:
   - 基于RAG技术的法律问答
   - 支持流式响应
3. **核心组件**:
   - `docx2vector_db.py`: 文档处理流水线
   - 预置4部主要劳动法规
4. **本地化部署**:
   - Ollama本地大模型集成
   - 隐私保护架构

## 文件结构
| 文件 | 说明 |
|------|------|
| `*.docx` | 原始法律文档 |
| `docx2vector_db.py` | 文档处理脚本 |
| `labor_law_chat_api.py` | FastAPI后端服务 |
| `labor_law_frontend.html` | 网页界面 |
| `all_legal_*.` | 生成的向量数据库 |

## 快速开始
```bash
# 安装依赖
python install_chat_dependencies.py

# 启动服务
python labor_law_chat_api.py

# 访问方式:
# - API文档: http://localhost:8000/docs
# - 网页端: 打开labor_law_frontend.html
```

## 高级功能
- 添加新法规: 通过`/upload_legal_document`接口上传.docx文件
- 模型选择: 请求中指定LLM模型（默认qwen3:1.7b）
- 调试模式: 设置`logging.basicConfig(level=logging.DEBUG)`

## 预置法律文档
1. 女职工劳动保护特别规定
2. 中华人民共和国劳动法
3. 中华人民共和国劳动争议调解仲裁法
4. 最高人民法院劳动争议司法解释