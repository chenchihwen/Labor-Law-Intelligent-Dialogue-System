"""
劳动法智能对话系统 - 快速入门示例
"""
import requests

# 1. 启动服务后测试问答API
response = requests.post(
    "http://localhost:8000/api/v1/query",
    json={"question": "劳动合同解除需要提前多少天通知？"}
)
print("问答结果:", response.json())

# 2. 测试文档上传API
with open("中华人民共和国劳动法.docx", "rb") as f:
    upload_res = requests.post(
        "http://localhost:8000/api/v1/upload_legal_document",
        files={"file": f},
        data={"title": "劳动法"}
    )
print("上传结果:", upload_res.json())