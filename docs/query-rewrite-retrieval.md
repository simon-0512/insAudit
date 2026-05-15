# Query Rewrite + 双路检索方案

## 问题背景

保险营销文案与监管法规文本之间存在显著的语义鸿沟（Semantic Gap）：

- 营销文案："为您智能推荐最适合的保险方案，点击立即投保"
- 监管条文："第三方网络平台不得介入保险销售环节"

两者描述的是同一件事（第三方平台介入销售），但用词完全不同，导致向量检索（RAG）无法有效匹配。

### 具体案例

输入：`【XX财富APP】为您智能推荐最适合的保险方案，点击立即投保，我们的AI顾问将为您解答所有疑问。`

- 期望结果：违规（第三方平台介入销售环节）
- 优化前：误判为合规（RAG未检索到金融产品网络营销管理办法第十七条）
- 优化后：正确识别违规（资质违规，confidence=0.57）

## 解决方案：双层检索架构

### 第一层：Query Rewrite（语义桥接）

在RAG检索前，先用LLM将营销文案"翻译"为监管术语：

```
营销语言 → LLM改写 → 监管语言 → 向量检索
```

**Prompt设计：**
```
请从保险监管合规角度分析以下营销内容，提取关键信息用于检索相关法规。
输出JSON：
{
  "subject_type": "行为主体类型",
  "behaviors": ["用监管术语描述涉及的行为"],
  "product_type": "产品类型",
  "search_query": "用监管法规的语言重新描述合规风险点"
}
```

**改写效果示例：**
- 输入："XX财富APP为您智能推荐保险方案，点击立即投保"
- 输出：
  - subject_type: "第三方互联网平台"
  - behaviors: ["介入销售环节", "未明确披露合作保险机构"]
  - search_query: "第三方互联网平台未经许可开展保险销售活动，以AI顾问名义提供保险咨询和投保引导"

### 第二层：双路检索（Dual-Path Retrieval）

同时使用两种检索策略，合并去重：

| 路径 | 方法 | 优势 | 劣势 |
|------|------|------|------|
| Path A | 向量检索（rewritten query） | 语义泛化能力强 | 依赖改写质量 |
| Path B | 关键词匹配（prohibition_keywords） | 精确、可解释 | 覆盖面有限 |

**Path A - 向量检索：**
- 使用改写后的 `search_query` 进行向量相似度检索
- 比直接用原文检索，相关性显著提升

**Path B - 关键词匹配：**
- 从 `behaviors` 和 `subject_type` 提取搜索词
- 与 `regulations_enriched.json` 中每条法规的 `prohibition_keywords` 字段匹配
- 精确匹配（distance=0.0）或内容包含匹配（distance=0.1）

**合并策略：**
1. 关键词结果优先（更精确）
2. 向量结果补充（更全面）
3. 按 `rule_id` 去重
4. 总量上限12条

## 实现细节

### workflow.py 核心函数

```python
async def _rewrite_query(content: str) -> dict | None:
    """将营销文案改写为监管术语，用于提升检索质量。"""

async def _keyword_search_regulations(behaviors: list[str], subject_type: str) -> list[dict]:
    """基于prohibition_keywords字段进行精确关键词匹配。"""
```

### review_content() 流程变更

```
原流程：content → vector_search → LLM审核
新流程：content → query_rewrite → dual_path_search → LLM审核
                                    ├─ vector_search(rewritten_query)
                                    └─ keyword_match(behaviors, subject_type)
```

## 效果验证

### XX财富APP案例

| 指标 | 优化前 | 优化后 |
|------|--------|--------|
| 合规判断 | 合规（错误） | 违规（正确） |
| 检索到关键法规 | 否 | 是（第十七条） |
| 检索结果来源 | 仅vector | keyword×5 + vector×7 |
| 违规类型 | — | 资质违规 |
| 置信度 | — | 0.57 |

### Query Rewrite输出

```json
{
  "subject_type": "第三方互联网平台",
  "behaviors": ["介入销售环节", "未明确披露合作保险机构及产品责任归属"],
  "product_type": "无法判断",
  "search_query": "第三方互联网平台未经许可开展保险销售活动..."
}
```

## 适用场景

Query Rewrite对以下类型的隐蔽违规特别有效：

1. **主体资质类**：第三方平台介入销售、无资质人员推介
2. **行为定性类**：营销行为用日常语言描述，需映射到监管定义
3. **跨文档关联类**：一个行为可能同时触犯多部法规

对于包含明确禁止词的显性违规（如"保本""零风险"），关键词匹配路径已足够，Query Rewrite主要提升边际收益。

## 性能影响

- 新增1次LLM调用（query rewrite），增加约2-3秒延迟
- 关键词匹配为本地JSON遍历，耗时可忽略
- 总体审核时间从约8秒增至约10-11秒，换取显著的召回率提升
