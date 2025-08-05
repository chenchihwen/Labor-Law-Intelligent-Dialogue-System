#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
劳动法智能对话API
结合FAISS向量数据库和Ollama本地LLM
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import requests
import json
import numpy as np
import faiss
import pickle
from typing import List, Dict, Optional
import os
import logging
import docx2vector_db # 导入 docx2vector_db 模块

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="劳动法智能对话系统", version="1.0.0")

# 允许跨域请求
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 请求模型
class ChatRequest(BaseModel):
    question: str
    model: str = "qwen3:1.7b"
    use_rag: bool = True
    top_k: int = 3
    stream: bool = False

class SearchRequest(BaseModel):
    query: str
    top_k: int = 5

# 响应模型
class ChatResponse(BaseModel):
    answer: str
    relevant_articles: List[Dict] = []
    model_used: str
    use_rag: bool

class SearchResponse(BaseModel):
    results: List[Dict]
    total: int

# 全局变量存储向量数据库
vector_db = None
metadata = None

@app.post("/upload_legal_document")
async def upload_legal_document(file: UploadFile = File(...)):
    if not file.filename.endswith('.docx'):
        raise HTTPException(status_code=400, detail="只支持 .docx 格式的文件")
    
    try:
        # 保存上传的文件
        upload_dir = "./uploaded_docs"
        os.makedirs(upload_dir, exist_ok=True)
        file_path = os.path.join(upload_dir, file.filename)
        with open(file_path, "wb") as buffer:
            buffer.write(await file.read())
        
        logger.info(f"文件 {file.filename} 上传成功，开始处理...")
        
        # 调用 docx2vector_db 的逻辑来处理文档并更新向量数据库
        # docx2vector_db.main() 函数包含了处理单个文档和追加到all_legal_faiss.index的逻辑
        # 但是 main 函数是交互式的，我们需要调用其内部的非交互式函数
        
        # 确保模型在处理前被初始化 (docx2vector_db 模块导入时会尝试初始化)
        if docx2vector_db.model is None:
            logger.error("嵌入模型未成功初始化，无法处理文档。")
            raise HTTPException(status_code=500, detail="嵌入模型未成功初始化，无法处理文档。")

        index, new_metadata = docx2vector_db.process_single_document(file_path)
        
        if index is None or new_metadata is None:
            raise HTTPException(status_code=500, detail=f"处理文档 {file.filename} 失败，未能生成向量数据库。")

        # 构造保存文件的名称
        all_index_file = "all_legal_faiss.index"
        all_metadata_file = "all_legal_metadata.pkl"

        # 尝试加载现有的索引和元数据
        existing_index = None
        existing_metadata = []

        if os.path.exists(all_index_file) and os.path.exists(all_metadata_file):
            try:
                existing_index = docx2vector_db.faiss.read_index(all_index_file)
                with open(all_metadata_file, 'rb') as f:
                    existing_metadata = docx2vector_db.pickle.load(f)
                logger.info(f"✓ 已加载现有数据库：{len(existing_metadata)} 条目")
            except Exception as e:
                logger.warning(f"❌ 加载现有数据库失败: {e}，将创建新数据库")
                existing_index = None
                existing_metadata = []

        # 合并新的数据
        if existing_index and existing_index.d == index.d: # 确保维度一致
            # 将新索引的向量添加到现有索引中
            # 注意：这里需要从 new_metadata 中提取文本并重新获取嵌入，因为 process_single_document 返回的 index 和 metadata 已经是处理过的
            # 这里的 index 和 new_metadata 是针对当前文档的，需要将其向量添加到 existing_index 中
            # 更好的做法是直接使用 docx2vector_db.save_database 的追加逻辑
            combined_index = existing_index
            combined_metadata = existing_metadata
            
            # 遍历新文档的元数据，将其文本向量添加到现有索引，并追加元数据
            for doc_entry in new_metadata:
                embedding = docx2vector_db.get_embedding(doc_entry['text'])
                if embedding is not None:
                    embedding_array = docx2vector_db.np.array([embedding], dtype=docx2vector_db.np.float32)
                    docx2vector_db.faiss.normalize_L2(embedding_array)
                    combined_index.add(embedding_array)
                    combined_metadata.append(doc_entry)
            logger.info(f"✓ 已将新文档追加到现有数据库，总条目数：{len(combined_metadata)}")
        else:
            # 如果没有现有索引，或者维度不匹配，则使用新创建的索引和元数据
            combined_index = index
            combined_metadata = new_metadata
            logger.info("✓ 未发现兼容的现有数据库，或维度不匹配，已创建新数据库。")

        # 保存合并后的数据库
        docx2vector_db.save_database(combined_index, combined_metadata, all_index_file, all_metadata_file)
        
        # 重新加载全局向量数据库实例以反映最新更改
        global vector_db
        vector_db = LaborLawVectorDB(index_file=all_index_file, metadata_file=all_metadata_file)
        
        return {"message": f"文件 {file.filename} 上传并处理成功，向量数据库已更新。"}
    except Exception as e:
        logger.error(f"文件上传或处理失败: {e}")
        raise HTTPException(status_code=500, detail=f"文件处理失败: {e}")

class LaborLawVectorDB:
    """劳动法向量数据库管理类"""
    
    def __init__(self, index_file="all_legal_faiss.index", metadata_file="all_legal_metadata.pkl"):
        self.index = None
        self.metadata = None
        self.index_file = index_file
        self.metadata_file = metadata_file
        self.load_database()
    
    def load_database(self):
        """加载向量数据库"""
        try:
            if os.path.exists(self.index_file) and os.path.exists(self.metadata_file):
                # 加载FAISS索引
                self.index = faiss.read_index(self.index_file)
                
                # 加载元数据
                with open(self.metadata_file, 'rb') as f:
                    self.metadata = pickle.load(f)
                
                logger.info(f"成功加载向量数据库，包含 {len(self.metadata)} 个文档")
            else:
                logger.warning(f"向量数据库文件不存在: {self.index_file} 或 {self.metadata_file}，请先生成数据库")
                
        except Exception as e:
            logger.error(f"加载向量数据库失败: {e}")
    
    def create_mock_embedding(self, text: str, dimension: int = 384) -> np.ndarray:
        """创建模拟向量（与demo_vector_db.py保持一致）"""
        # 尝试使用真实的 get_embedding 函数，如果失败则回退到模拟
        if docx2vector_db.model is not None:
            try:
                embedding = docx2vector_db.get_embedding(text)
                if embedding is not None:
                    return docx2vector_db.np.array(embedding, dtype=docx2vector_db.np.float32)
            except Exception as e:
                logger.warning(f"使用真实嵌入模型失败: {e}，回退到模拟嵌入。")

        # 模拟嵌入逻辑
        np.random.seed(hash(text) % 2**32)
        base_vector = np.random.normal(0, 1, dimension)
        
        # 根据文本特征调整向量
        if "劳动合同" in text:
            base_vector[:50] += 2.0
        if "工资" in text:
            base_vector[50:100] += 2.0
        if "争议" in text:
            base_vector[100:150] += 2.0
        if "仲裁" in text:
            base_vector[150:200] += 2.0
        if "女职工" in text:
            base_vector[200:250] += 2.0
        if "工作时间" in text:
            base_vector[250:300] += 2.0
        
        return base_vector.astype(np.float32)
    
    def search(self, query: str, top_k: int = 5) -> List[Dict]:
        """搜索相关法律条文"""
        if not self.index or not self.metadata:
            return []
        
        try:
            # 创建查询向量
            query_embedding = self.create_mock_embedding(query)
            query_vector = np.array([query_embedding], dtype=np.float32)
            faiss.normalize_L2(query_vector)
            
            # 执行搜索
            scores, indices = self.index.search(query_vector, top_k)
            
            results = []
            for score, idx in zip(scores[0], indices[0]):
                if idx != -1 and idx < len(self.metadata):
                    doc = self.metadata[idx]
                    results.append({
                        'score': float(score),
                        'law_name': doc['metadata'].get('law_name', ''),
                        'article_number': doc['metadata'].get('article_number', ''),
                        'chapter': doc['metadata'].get('chapter', ''),
                        'content': doc['text'],
                        'category': doc['metadata'].get('category', ''),
                        'source': doc['metadata'].get('source', '')
                    })
            
            return results
            
        except Exception as e:
            logger.error(f"搜索失败: {e}")
            return []

class OllamaClient:
    """Ollama客户端"""
    
    def __init__(self, base_url="http://localhost:11434"):
        self.base_url = base_url
    
    def generate(self, prompt: str, model: str = "qwen3:1.7b", stream: bool = False):
        """调用Ollama生成回答"""
        try:
            url = f"{self.base_url}/api/generate"
            data = {
                "model": model,
                "prompt": prompt,
                "stream": stream,
                "options": {
                    "temperature": 0.7,
                    "top_p": 0.9,
                    "max_tokens": 1000
                }
            }
            
            response = requests.post(url, json=data, timeout=60, stream=stream)
            
            if response.status_code == 200:
                if stream:
                    return response  # 返回流式响应对象
                else:
                    result = response.json()
                    return result.get("response", "抱歉，无法生成回答。")
            else:
                logger.error(f"Ollama请求失败: {response.status_code}")
                return "抱歉，服务暂时不可用。"
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Ollama连接失败: {e}")
            return "抱歉，无法连接到语言模型服务。"
        except Exception as e:
            logger.error(f"生成回答时出错: {e}")
            return "抱歉，处理您的问题时出现错误。"
    
    def generate_stream(self, prompt: str, model: str = "qwen3:1.7b"):
        """流式生成回答"""
        response = self.generate(prompt, model, stream=True)
        
        if isinstance(response, str):  # 错误情况
            yield f"data: {json.dumps({'content': response, 'done': True})}\n\n"
            return
        
        try:
            for line in response.iter_lines():
                if line:
                    try:
                        data = json.loads(line.decode('utf-8'))
                        content = data.get('response', '')
                        done = data.get('done', False)
                        
                        yield f"data: {json.dumps({'content': content, 'done': done})}\n\n"
                        
                        if done:
                            break
                    except json.JSONDecodeError:
                        continue
        except Exception as e:
            logger.error(f"流式生成出错: {e}")
            yield f"data: {json.dumps({'content': '生成过程中出现错误', 'done': True})}\n\n"

# 初始化组件
vector_db = LaborLawVectorDB()
ollama_client = OllamaClient()

def build_rag_prompt(question: str, relevant_articles: List[Dict]) -> str:
    """构建RAG提示词"""
    context = ""
    if relevant_articles:
        context = "以下是相关的法律条文：\n\n"
        for i, article in enumerate(relevant_articles[:3], 1):
            context += f"{i}. 【{article['law_name']}】\n"
            if article['chapter']:
                context += f"   章节：{article['chapter']}\n"
            if article['article_number']:
                context += f"   条文：第{article['article_number']}条\n"
            context += f"   内容：{article['content']}\n\n"
    
    prompt = f"""你是一个专业的劳动法律顾问。请基于提供的法律条文回答用户的问题。

{context}

用户问题：{question}

请根据上述法律条文，给出专业、准确的回答。如果法律条文中没有直接相关的内容，请说明并给出一般性的建议。回答要：
1. 准确引用相关法律条文
2. 解释清楚法律规定
3. 给出实用的建议
4. 语言通俗易懂

回答："""
    
    return prompt

@app.on_event("startup")
async def startup_event():
    """启动时检查服务状态"""
    logger.info("劳动法智能对话系统启动中...")
    
    # 检查向量数据库
    if vector_db.index is None:
        logger.warning("向量数据库未加载，RAG功能将不可用")
    
    # 检查Ollama服务
    try:
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        if response.status_code == 200:
            models = response.json().get("models", [])
            logger.info(f"Ollama服务正常，可用模型: {[m['name'] for m in models]}")
        else:
            logger.warning("Ollama服务状态异常")
    except:
        logger.warning("无法连接到Ollama服务")

@app.get("/")
async def root():
    """根路径"""
    return {
        "message": "劳动法智能对话系统",
        "version": "1.0.0",
        "endpoints": {
            "chat": "/api/chat",
            "search": "/api/search",
            "health": "/api/health"
        }
    }

@app.get("/api/health")
async def health_check():
    """健康检查"""
    status = {
        "status": "healthy",
        "vector_db": vector_db.index is not None,
        "ollama": False
    }
    
    # 检查Ollama
    try:
        response = requests.get("http://localhost:11434/api/tags", timeout=3)
        status["ollama"] = response.status_code == 200
    except:
        pass
    
    return status

@app.post("/api/search", response_model=SearchResponse)
async def search_articles(request: SearchRequest):
    """搜索相关法律条文"""
    if not vector_db.index:
        raise HTTPException(status_code=503, detail="向量数据库未加载")
    
    results = vector_db.search(request.query, request.top_k)
    
    return SearchResponse(
        results=results,
        total=len(results)
    )

@app.post("/api/chat")
async def chat(request: ChatRequest):
    """智能对话接口"""
    try:
        relevant_articles = []
        
        # 如果启用RAG，先搜索相关条文
        if request.use_rag and vector_db.index:
            relevant_articles = vector_db.search(request.question, request.top_k)
            logger.info(f"找到 {len(relevant_articles)} 个相关条文")
        
        # 构建提示词
        if request.use_rag and relevant_articles:
            prompt = build_rag_prompt(request.question, relevant_articles)
        else:
            prompt = f"""你是一个专业的劳动法律顾问。请回答以下问题：

{request.question}

请给出专业、准确的回答，并尽可能引用相关的法律条文。回答请使用Markdown格式，包括：
- 使用**粗体**强调重点
- 使用`代码块`标注法律条文
- 使用列表组织内容
- 使用标题分层次"""
        
        if request.stream:
            # 流式响应
            def generate():
                yield "data: " + json.dumps({
                    "type": "articles",
                    "content": relevant_articles
                }) + "\n\n"
                
                for chunk in ollama_client.generate_stream(prompt, request.model):
                    yield chunk
            
            return StreamingResponse(
                generate(),
                media_type="text/plain",
                headers={
                    "Cache-Control": "no-cache",
                    "Connection": "keep-alive",
                    "Content-Type": "text/event-stream"
                }
            )
        else:
            # 非流式响应
            answer = ollama_client.generate(prompt, request.model)
            
            return ChatResponse(
                answer=answer,
                relevant_articles=relevant_articles,
                model_used=request.model,
                use_rag=request.use_rag
            )
        
    except Exception as e:
        logger.error(f"对话处理失败: {e}")
        raise HTTPException(status_code=500, detail=f"处理请求时出错: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    
    print("启动劳动法智能对话系统...")
    print("API文档: http://localhost:8000/docs")
    print("健康检查: http://localhost:8000/api/health")
    
    uvicorn.run(
        app, 
        host="0.0.0.0", 
        port=8000,
        log_level="info"
    )