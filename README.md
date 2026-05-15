# 保险营销内容智能审核系统

基于大模型语义理解的保险营销合规审核工具。输入营销文案（文本或图片），输出合规判定、违规类型、引用条文、置信度评分。

## Quick Start

```bash
# 安装依赖
pip install -r requirements.txt

# 启动服务（首次启动自动构建向量索引，约30秒）
python -m uvicorn src.backend.main:app --host 0.0.0.0 --port 8000
```

访问 http://localhost:8000 即可使用审核工具。

## 页面入口

| 页面 | 地址 | 说明 |
|------|------|------|
| 审核工具 | http://localhost:8000 | 主功能，输入文案进行合规审核 |
| 技术方案 | http://localhost:8000/presentation/ | 系统设计思路演示 |
| 评测报告 | http://localhost:8000/eval.html | 评测结果与用例详情 |
| API文档 | http://localhost:8000/docs | FastAPI自动生成的接口文档 |

## API

```bash
# 文本审核
curl -X POST http://localhost:8000/api/review \
  -H "Content-Type: application/json" \
  -d '{"text": "这款产品保本保息，零风险，年化收益8%"}'

# 图片审核（base64）
curl -X POST http://localhost:8000/api/review \
  -H "Content-Type: application/json" \
  -d '{"image_base64": "..."}'
```

响应结构：

```json
{
  "compliant": false,
  "violations": [{
    "violation_type": "夸大收益/承诺保本",
    "rule_document": "金融产品网络营销管理办法",
    "rule_article": "第九条",
    "rule_content": "条款原文摘录",
    "confidence": 0.92,
    "explanation": "违规原因说明"
  }],
  "summary": "审核总结"
}
```

## 评测

```bash
# 确保服务已启动，然后运行评测（56条用例，约11分钟）
python scripts/run_evaluation.py
```

当前评测结果（56条用例）：Accuracy 92.9% / Precision 100% / Recall 87.9% / F1 93.6%

## 技术架构

```
输入 → OCR(图片) → Query Rewrite → 双路检索(向量+关键词) → LLM审核 → 快速分类 → 四路置信度 → 输出
```

核心模块：

| 模块 | 文件 | 职责 |
|------|------|------|
| 审核工作流 | `src/backend/workflow.py` | 编排完整审核流程，四路置信度计算 |
| RAG检索 | `src/backend/rag.py` | Query Rewrite + 向量/关键词双路检索 |
| Prompt | `src/backend/prompts.py` | 审核提示词、违规分类体系、Few-shot示例 |
| LLM调用 | `src/backend/llm.py` | 百炼API封装（qwen-max / vl-max） |
| 知识库 | `data/regulations_enriched.json` | 170条法规，含preconditions/exceptions元数据 |

## 项目结构

```
├── src/
│   ├── backend/             # FastAPI后端
│   │   ├── main.py          # 入口，路由，静态文件
│   │   ├── workflow.py      # 审核流程编排
│   │   ├── rag.py           # 检索模块
│   │   ├── llm.py           # 模型调用
│   │   ├── prompts.py       # Prompt模板
│   │   └── config.py        # 模型/路径配置
│   └── frontend/            # 审核工具前端 + 评测报告页
├── presentation/            # 技术方案演示页
├── data/
│   ├── regulations_enriched.json  # 法规知识库（enriched）
│   ├── chroma_db/                 # 向量索引持久化
│   ├── test_cases_full.json       # 评测用例（56条）
│   └── evaluation_report_full.json
├── scripts/
│   ├── build_knowledge_base.py    # 法规PDF→结构化JSON
│   ├── enrich_regulations.py      # LLM批处理提取元数据
│   └── run_evaluation.py          # 跑评测
├── docs/
│   └── system-report.md           # 完整技术文档
└── requirements.txt
```

## 技术栈

- **后端**: Python FastAPI
- **大模型**: 百炼 qwen-max（文本）/ qwen-vl-max（图片）/ text-embedding-v3
- **向量库**: ChromaDB
- **前端**: HTML + Tailwind CSS + Alpine.js（零构建）

## 监管依据

1. 《保险销售行为管理办法》（2024年3月施行）
2. 《金融产品网络营销管理办法》（征求意见稿）
3. 《互联网保险业务监管办法》（2021年2月施行）
