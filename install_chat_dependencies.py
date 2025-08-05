#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
安装劳动法对话系统所需的依赖包
"""

import subprocess
import sys
import os

def install_package(package):
    """安装Python包"""
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", package])
        print(f"✅ {package} 安装成功")
        return True
    except subprocess.CalledProcessError:
        print(f"❌ {package} 安装失败")
        return False

def main():
    print("="*60)
    print("劳动法智能对话系统 - 依赖安装")
    print("="*60)
    
    # 需要安装的包
    packages = [
        "fastapi",
        "uvicorn[standard]",
        "requests",
        "pydantic",
        "python-multipart",
        "python-docx",
        "faiss-cpu",
        "numpy",
        "sentence-transformers"
    ]
    
    print("开始安装依赖包...")
    
    success_count = 0
    for package in packages:
        print(f"\n正在安装 {package}...")
        if install_package(package):
            success_count += 1
    
    print(f"\n{'='*60}")
    print(f"安装完成！成功安装 {success_count}/{len(packages)} 个包")
    
    if success_count == len(packages):
        print("✅ 所有依赖安装成功！")
        print("\n接下来的步骤：")
        print("1. 确保已运行 demo_vector_db.py 生成向量数据库")
        print("2. 确保 Ollama 服务正在运行 (http://localhost:11434)")
        print("3. 运行 python labor_law_chat_api.py 启动API服务")
        print("4. 在浏览器中打开 labor_law_frontend.html")
    else:
        print("⚠️ 部分依赖安装失败，请检查网络连接或手动安装")
    
    print("="*60)

if __name__ == "__main__":
    main()