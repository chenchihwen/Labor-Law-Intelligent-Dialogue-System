# 系统架构

## 核心组件
```mermaid
graph TD
    A[前端] -->|HTTP| B(FastAPI)
    B -->|向量查询| C[FAISS DB]
    B -->|LLM调用| D[Ollama]
    C --> E[法律文档]
```

## 数据流
1. 用户提问通过前端提交
2. FastAPI 服务进行问题向量化
3. FAISS 数据库检索相关法律条文
4. Ollama 模型生成最终回答
5. 流式返回结果到前端

## 部署架构
- **开发环境**：Windows + Python 3.10
- **生产建议**：Docker 容器化部署
- **扩展性**：支持横向扩展 Ollama 服务