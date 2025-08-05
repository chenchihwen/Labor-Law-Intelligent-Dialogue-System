# API 参考文档

## 基础路径
`http://localhost:8000/api/v1`

## 端点列表

### 1. 法律问答
`POST /query`
- 功能：提交法律问题获取解答
- 请求示例：
```json
{
  "question": "劳动合同解除补偿标准",
  "model": "qwen3:1.7b"
}
```

### 2. 文档上传
`POST /upload_legal_document`
- 功能：上传新的法律文档
- 表单数据：
  - `file`: 法律文档文件(.docx)
  - `title`: 文档标题

### 3. 文档列表
`GET /documents`
- 功能：获取已加载的法律文档清单

## 响应格式
```json
{
  "status": "success",
  "data": {},
  "timestamp": "2025-08-05T12:00:00"
}
```