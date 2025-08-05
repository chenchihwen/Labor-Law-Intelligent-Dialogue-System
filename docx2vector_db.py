#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
将法律文档（.docx）转换为FAISS向量数据库
"""

import os
import json
import re
import glob
import numpy as np
import faiss
import pickle
from datetime import datetime
from typing import List, Dict
from docx import Document
from sentence_transformers import SentenceTransformer

# --- 从 docx_to_json.py 复制的核心函数 ---

def get_document_info(file_path):
    """
    根据文件内容动态获取文档信息
    """
    doc_info = {
        "law_name": os.path.basename(file_path).replace('.docx', ''),
        "document_type": "法律文件",
        "effective_date": "未知",
        "last_modified": "未知",
        "authority": "未知",
        "id_prefix": "legal_doc"
    }

    try:
        doc = Document(file_path)
        # 尝试从文档标题或第一个段落提取法律名称
        if doc.core_properties.title:
            doc_info["law_name"] = doc.core_properties.title
        elif doc.paragraphs and doc.paragraphs[0].text.strip():
            doc_info["law_name"] = doc.paragraphs[0].text.strip()

        # 尝试从文档属性中提取其他信息
        if doc.core_properties.created:
            doc_info["effective_date"] = doc.core_properties.created.strftime("%Y年%m月%d日")
        if doc.core_properties.modified:
            doc_info["last_modified"] = doc.core_properties.modified.strftime("%Y年%m月%d日")
        if doc.core_properties.author:
            doc_info["authority"] = doc.core_properties.author

        # 根据文件名或内容尝试推断 document_type 和 id_prefix
        filename_lower = os.path.basename(file_path).lower()
        if "劳动法" in doc_info["law_name"] or "劳动法" in filename_lower:
            doc_info["document_type"] = "法律法规"
            doc_info["id_prefix"] = "labor_law"
        elif "劳动争议" in doc_info["law_name"] or "劳动争议" in filename_lower:
            doc_info["document_type"] = "法律法规"
            doc_info["id_prefix"] = "arbitration_law"
        elif "司法解释" in doc_info["law_name"] or "司法解释" in filename_lower or "法院" in doc_info["law_name"] or "法院" in filename_lower:
            doc_info["document_type"] = "司法解释"
            doc_info["id_prefix"] = "judicial_interpretation"

    except Exception as e:
        print(f"获取文档信息时发生错误: {e}")

    return doc_info

def extract_law_articles(file_path):
    """
    从Word文档中提取法律条文，并结构化为JSON格式
    
    Args:
        file_path (str): Word文档路径
    
    Returns:
        list: 包含所有条文的文档列表
    """
    try:
        doc = Document(file_path)
        documents = []
        current_chapter = ""
        current_chapter_num = ""
        article_id = 0
        
        # 获取文档信息
        doc_info = get_document_info(file_path)
        filename = os.path.basename(file_path)
        
        print(f"开始处理文档：{filename}")
        print(f"法律名称：{doc_info['law_name']}")
        
        for para in doc.paragraphs:
            text = para.text.strip()
            if not text:
                continue
            
            # 检测章节标题（如：第一章　总则）
            chapter_match = re.match(r'^第([一二三四五六七八九十]+)章\s*(.+)$', text)
            if chapter_match:
                current_chapter_num = chapter_match.group(1)
                current_chapter = chapter_match.group(2).strip()
                print(f"发现章节：第{current_chapter_num}章 {current_chapter}")
                continue
            
            # 检测条文（如：第一条　...）
            article_match = re.match(r'^第([一二三四五六七八九十百零]+)条\s*(.+)$', text)
            if article_match:
                article_id += 1
                article_num = article_match.group(1)
                article_content = article_match.group(2).strip()
                
                # 创建文档条目
                document = {
                    "id": f"{doc_info['id_prefix']}_article_{article_id}",
                    "text": text,  # 完整的条文文本
                    "metadata": {
                        "source": filename,
                        "law_name": doc_info['law_name'],
                        "article_number": article_num,
                        "article_id": article_id,
                        "chapter": current_chapter,
                        "chapter_number": current_chapter_num,
                        "category": "法律条文",
                        "document_type": doc_info['document_type'],
                        "effective_date": doc_info['effective_date'],
                        "last_modified": doc_info['last_modified'],
                        "authority": doc_info['authority'],
                        "created_at": datetime.now().isoformat()
                    }
                }
                documents.append(document)
                print(f"提取条文：第{article_num}条")
            
            # 检测司法解释的特殊格式（如：一、...）
            elif re.match(r'^[一二三四五六七八九十]+、', text):
                article_id += 1
                # 创建文档条目
                document = {
                    "id": f"{doc_info['id_prefix']}_item_{article_id}",
                    "text": text,
                    "metadata": {
                        "source": filename,
                        "law_name": doc_info['law_name'],
                        "item_number": text.split('、')[0],
                        "item_id": article_id,
                        "chapter": current_chapter,
                        "chapter_number": current_chapter_num,
                        "category": "解释条文",
                        "document_type": doc_info['document_type'],
                        "effective_date": doc_info['effective_date'],
                        "last_modified": doc_info['last_modified'],
                        "authority": doc_info['authority'],
                        "created_at": datetime.now().isoformat()
                    }
                }
                documents.append(document)
                print(f"提取解释条文：{text.split('、')[0]}")
                
        print(f"共提取了 {len(documents)} 个条文")
        return documents
        
    except Exception as e:
        print(f"处理文档时发生错误：{str(e)}")
        return []

def split_long_articles(documents, max_length=500):
    """
    将过长的条文分割成较小的段落，便于向量化
    
    Args:
        documents (list): 原始文档列表
        max_length (int): 最大文本长度
    
    Returns:
        list: 分割后的文档列表
    """
    split_documents = []
    
    for doc in documents:
        text = doc["text"]
        
        if len(text) <= max_length:
            split_documents.append(doc)
        else:
            # 按句号分割长条文
            sentences = re.split(r'[。；]', text)
            current_chunk = ""
            chunk_id = 1
            
            for sentence in sentences:
                sentence = sentence.strip()
                if not sentence:
                    continue
                    
                if len(current_chunk + sentence) <= max_length:
                    current_chunk += sentence + "。"
                else:
                    if current_chunk:
                        # 创建分割后的文档
                        split_doc = doc.copy()
                        split_doc["id"] = f"{doc['id']}_part_{chunk_id}"
                        split_doc["text"] = current_chunk.strip()
                        split_doc["metadata"] = doc["metadata"].copy()
                        split_doc["metadata"]["is_split"] = True
                        split_doc["metadata"]["part_number"] = chunk_id
                        split_doc["metadata"]["original_id"] = doc["id"]
                        
                        split_documents.append(split_doc)
                        chunk_id += 1
                    
                    current_chunk = sentence + "。"
            
            # 添加最后一个分块
            if current_chunk:
                split_doc = doc.copy()
                split_doc["id"] = f"{doc['id']}_part_{chunk_id}"
                split_doc["text"] = current_chunk.strip()
                split_doc["metadata"] = doc["metadata"].copy()
                split_doc["metadata"]["is_split"] = True
                split_doc["metadata"]["part_number"] = chunk_id
                split_doc["metadata"]["original_id"] = doc["id"]
                
                split_documents.append(split_doc)
    
    return split_documents

def add_document_overview(documents, file_path):
    """
    为每个文档添加概述信息
    """
    doc_info = get_document_info(file_path)
    filename_base = os.path.basename(file_path)

    # 动态生成概述信息
    overview_text = f"《{doc_info['law_name']}》是一份{doc_info['document_type']}，由{doc_info['authority']}发布。其生效日期为{doc_info['effective_date']}，最近修订日期为{doc_info['last_modified']}。"
    toc_text = f"《{doc_info['law_name']}》的主要内容和条文。具体章节和条文信息请参考文档内容。"

    # 添加基本信息
    basic_info = {
        "id": f"{doc_info['id_prefix']}_basic_info",
        "text": overview_text,
        "metadata": {
            "source": filename_base,
            "law_name": doc_info['law_name'],
            "category": "法律概述",
            "document_type": doc_info['document_type'],
            "effective_date": doc_info['effective_date'],
            "last_modified": doc_info['last_modified'],
            "authority": doc_info['authority'],
            "created_at": datetime.now().isoformat()
        }
    }

    # 添加目录信息
    toc_info = {
        "id": f"{doc_info['id_prefix']}_toc",
        "text": toc_text,
        "metadata": {
            "source": filename_base,
            "law_name": doc_info['law_name'],
            "category": "法律目录",
            "document_type": doc_info['document_type'],
            "effective_date": doc_info['effective_date'],
            "last_modified": doc_info['last_modified'],
            "authority": doc_info['authority'],
            "created_at": datetime.now().isoformat()
        }
    }
    print(basic_info)
    return [basic_info, toc_info] + documents

# --- 从 import_to_vector_db.py 复制的核心函数和模型初始化 ---

# 初始化本地嵌入模型
try:
    model_path = r"E:/A/models/Qwen/Qwen3-Embedding-0.6B"
    if not os.path.exists(model_path):
        print(f"❌ 错误：模型路径不存在或无法访问: {model_path}")
        print("尝试从Hugging Face Hub下载模型...")
        model = SentenceTransformer("Qwen/Qwen3-Embedding-0.6B")
    else:
        model = SentenceTransformer(model_path)
    print("✓ 本地嵌入模型初始化成功")
except Exception as e:
    print(f"❌ 初始化本地嵌入模型失败: {e}")
    print("请检查模型文件是否完整，路径是否正确，或尝试手动下载模型。")
    model = None # 确保model变量在出错时为None

def get_embedding(text: str) -> List[float]:
    """
    使用本地Qwen3模型获取文本向量
    
    Args:
        text (str): 要向量化的文本
    
    Returns:
        List[float]: 文本向量
    """
    global model # 明确使用全局model变量
    if model is None:
        print("❌ 嵌入模型未成功初始化，无法获取向量。")
        return None
    try:
        embedding = model.encode(text, convert_to_numpy=True).tolist()
        return embedding
    except Exception as e:
        print(f"获取向量时出错: {e}")
        return None

def create_vector_database(documents: List[Dict]) -> tuple:
    """
    创建FAISS向量数据库
    
    Args:
        documents (List[Dict]): 文档列表
    
    Returns:
        tuple: (faiss_index, document_metadata)
    """
    print("开始创建向量数据库...")
    
    embeddings = []
    metadata = []
    
    for i, doc in enumerate(documents):
        print(f"处理文档 {i+1}/{len(documents)}: {doc['id']}")
        
        # 获取文本向量
        embedding = get_embedding(doc['text'])
        if embedding is None:
            print(f"跳过文档 {doc['id']} (向量化失败)")
            continue
            
        embeddings.append(embedding)
        metadata.append({
            'id': doc['id'],
            'text': doc['text'],
            'metadata': doc['metadata']
        })
    
    if not embeddings:
        print("❌ 没有成功向量化的文档")
        return None, None
    
    # 转换为numpy数组
    embeddings_array = np.array(embeddings, dtype=np.float32)
    
    # 创建FAISS索引
    dimension = embeddings_array.shape[1]
    index = faiss.IndexFlatIP(dimension)  # 使用内积相似度
    
    # 标准化向量（用于余弦相似度）
    faiss.normalize_L2(embeddings_array)
    
    # 添加向量到索引
    index.add(embeddings_array)
    
    print(f"✓ 向量数据库创建完成")
    print(f"  - 向量维度: {dimension}")
    print(f"  - 文档数量: {len(metadata)}")
    
    return index, metadata

def save_database(index, metadata, index_file: str, metadata_file: str):
    """
    保存向量数据库到文件
    
    Args:
        index: FAISS索引
        metadata: 文档元数据
        index_file (str): 索引文件名
        metadata_file (str): 元数据文件名
    """
    try:
        # 保存FAISS索引
        faiss.write_index(index, index_file)
        
        # 保存元数据
        with open(metadata_file, 'wb') as f:
            pickle.dump(metadata, f)
        
        print(f"✓ 数据库已保存:")
        print(f"  - 索引文件: {index_file}")
        print(f"  - 元数据文件: {metadata_file}")
        
    except Exception as e:
        print(f"❌ 保存数据库失败: {e}")

def test_search(index, metadata, query: str, top_k: int = 3):
    """
    测试向量搜索功能
    
    Args:
        index: FAISS索引
        metadata: 文档元数据
        query (str): 查询文本
        top_k (int): 返回结果数量
    """
    print(f"\n测试搜索: '{query}'")
    print("-" * 50)
    
    # 获取查询向量
    query_embedding = get_embedding(query)
    if query_embedding is None:
        print("❌ 查询向量化失败")
        return
    
    # 转换为numpy数组并标准化
    query_vector = np.array([query_embedding], dtype=np.float32)
    faiss.normalize_L2(query_vector)
    
    # 搜索
    scores, indices = index.search(query_vector, top_k)
    
    # 显示结果
    for i, (score, idx) in enumerate(zip(scores[0], indices[0])):
        if idx == -1:  # FAISS返回-1表示没有更多结果
            break
            
        doc = metadata[idx]
        print(f"\n结果 {i+1} (相似度: {score:.4f}):")
        print(f"ID: {doc['id']}")
        print(f"章节: {doc['metadata'].get('chapter', 'N/A')}")
        print(f"条文: {doc['metadata'].get('article_number', 'N/A')}")
        print(f"内容: {doc['text'][:200]}...")

# --- 主函数和流程控制 ---

def process_single_document(file_path: str):
    """
    处理单个docx文件，提取内容并转换为向量数据库
    
    Args:
        file_path (str): docx文件路径
    
    Returns:
        tuple: (faiss_index, document_metadata) 如果成功，否则 (None, None)
    """
    print(f"\n{'='*60}")
    print(f"处理文档：{file_path}")
    print(f"{'='*60}")
    
    # 提取条文
    documents = extract_law_articles(file_path)
    
    if not documents:
        print(f"从 {file_path} 未能提取到任何内容")
        return None, None
    
    # 分割过长的条文
    print("正在分割过长的条文...")
    documents = split_long_articles(documents, max_length=500)
    
    # 添加文档概述
    print("正在添加文档概述信息...")
    documents = add_document_overview(documents, file_path)
    
    print(f"从 {file_path} 提取了 {len(documents)} 个条目")
    
    # 创建向量数据库
    index, metadata = create_vector_database(documents)
    
    if index is None:
        print("❌ 向量数据库创建失败")
        return None, None
        
    return index, metadata

def main():
    """
    主函数，处理用户输入的docx文件并构建向量数据库
    """
    print("="*60)
    print("法律文档转换与向量数据库构建工具")
    print("="*60)
    
    # 获取用户输入的docx文件路径
    docx_file_path = input("请输入要转换的docx文件路径（例如：./my_document.docx）：")
    
    if not os.path.exists(docx_file_path):
        print(f"❌ 错误：文件不存在或路径不正确: {docx_file_path}")
        return
    
    if not docx_file_path.lower().endswith('.docx'):
        print(f"❌ 错误：文件类型不是.docx: {docx_file_path}")
        return
        
    # 处理单个文档
    index, metadata = process_single_document(docx_file_path)
    
    if index is None:
        print("❌ 向量数据库构建流程中止。")
        return
        
    # 构造保存文件的名称
    # 将所有文档追加到all_legal_faiss.index和all_legal_metadata.pkl
    all_index_file = "all_legal_faiss.index"
    all_metadata_file = "all_legal_metadata.pkl"

    # 尝试加载现有的索引和元数据
    existing_index = None
    existing_metadata = []

    if os.path.exists(all_index_file) and os.path.exists(all_metadata_file):
        try:
            existing_index = faiss.read_index(all_index_file)
            with open(all_metadata_file, 'rb') as f:
                existing_metadata = pickle.load(f)
            print(f"✓ 已加载现有数据库：{len(existing_metadata)} 条目")
        except Exception as e:
            print(f"❌ 加载现有数据库失败: {e}，将创建新数据库")
            existing_index = None
            existing_metadata = []

    # 合并新的数据
    if existing_index and existing_index.d == index.d: # 确保维度一致
        # 将新索引的向量添加到现有索引中
        new_embeddings_array = np.array([get_embedding(doc['text']) for doc in metadata if get_embedding(doc['text']) is not None], dtype=np.float32)
        faiss.normalize_L2(new_embeddings_array)
        existing_index.add(new_embeddings_array)
        combined_index = existing_index
        combined_metadata = existing_metadata + metadata
        print(f"✓ 已将新文档追加到现有数据库，总条目数：{len(combined_metadata)}")
    else:
        # 如果没有现有索引，或者维度不匹配，则使用新创建的索引和元数据
        combined_index = index
        combined_metadata = metadata
        print("✓ 未发现兼容的现有数据库，或维度不匹配，已创建新数据库。")

    # 保存合并后的数据库
    save_database(combined_index, combined_metadata, all_index_file, all_metadata_file)
    
    # 测试搜索功能
    test_queries = [
        "劳动合同的期限",
        "工作时间规定", 
        "女职工保护",
        "工资支付标准",
        "劳动争议处理",
        "仲裁程序",
        "司法解释适用"
    ]
    
    print("\n" + "="*60)
    print("开始测试搜索功能...")
    print("="*60)
    for query in test_queries:
        test_search(index, metadata, query, top_k=2)
    
    print("\n" + "="*60)
    print("法律文档向量数据库构建和测试完成！")
    print(f"已为文件 '{docx_file_path}' 构建数据库。")
    print("="*60)

if __name__ == "__main__":
    main()