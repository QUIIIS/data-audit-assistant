# 🛡️ 智能数据审核助手 v3.2

> 基于向量检索 + 大模型（火山引擎 Doubao）的智能内容审核系统，支持文本与图片双通道审核，三级流水线自动拦截违规内容，附带统计仪表盘与批量审核能力。

---

## ✨ 核心功能

| 功能 | 说明 |
|---|---|
| 📝 **文本审核** | 三级流水线：向量库快速检测 → LLM深度分析 → 人工审核兜底 |
| 🖼️ **图片审核** | Doubao 多模态大模型视觉理解，自动识别违规图片 |
| 📦 **批量审核** | 导入文本文件，一键批量审核，结果导出 JSON |
| 📊 **统计仪表盘** | 实时展示今日审核量、违规率、自动化率、平均耗时 |
| 📋 **审核日志** | 按状态筛选（违规/安全/复核），查看历史详情 |
| 🔤 **16类敏感词库** | 色情/政治/暴恐/诈骗/广告/贪腐/民生/涉枪涉爆 等 |
| 📚 **向量数据库** | ChromaDB 持久化存储敏感案例，支持语义相似度检索 |

---

## 🏗️ 审核架构

### 文本审核：三级流水线

```
输入文本
  │
  ├─→ L1 向量库快速检测
  │     ├─ 关键词精确匹配（16类词库）
  │     └─ 向量语义相似度检索
  │     ├─ 高相似度(≥0.65) → 🔴 直接拦截
  │     └─ 中低相似度 → 标记可疑，进入下一级
  │
  ├─→ L2 LLM 深度分析 (Doubao-Seed-2.1-turbo)
  │     ├─ 结合向量库预警信息做推理
  │     ├─ 高置信度 → 🔴违规 / ✅安全
  │     └─ 低置信度 → 进入下一级
  │
  └─→ L3 人工审核兜底
        └─ 输出审核建议 + 上下文，供人工判断

最终结果：🔴 block（拦截） / ✅ pass（放行） / 🟡 review（复核）
```

### 图片审核：两级流程

```
输入图片路径
  │
  ├─→ L1 LLM 视觉理解 (Doubao 多模态)
  │     ├─ 高置信度 → 🔴违规 / ✅安全
  │     └─ 低置信度 → 进入下一级
  │
  └─→ L2 人工复核建议
        └─ 附带 LLM 分类 + 推理摘要，建议人工查看原图
```

---

### 技术栈

| 层面 | 技术选型 |
|---|---|
| **大模型** | 火山引擎 Doubao-Seed-2.1-turbo（文本+视觉）、Doubao-Embedding-Vision（向量化） |
| **向量数据库** | ChromaDB（本地持久化） |
| **关键词库** | 16 类敏感词库（色情/政治/暴恐/诈骗/广告/贪腐/民生/涉枪涉爆等） |
| **降级策略** | LLM 不可用时自动降级为向量库 + 关键词判断 |
| **日志存储** | JSON Lines 格式（按天滚动） |

---

## 📁 项目结构

```
data-audit-assistant/
├── config/
│   ├── volcengine_config.yaml          # 真实配置（含API密钥，已加入.gitignore）
│   └── volcengine_config.example.yaml  # 配置模板（给别人参考用的）
├── data/
│   └── sensitive_words/                # 16类敏感词库（.txt 格式）
│       ├── 色情类型.txt
│       ├── 色情词库.txt
│       ├── 政治类型.txt
│       ├── 暴恐词库.txt
│       ├── 反动词库.txt
│       ├── 贪腐词库.txt
│       ├── 民生词库.txt
│       ├── 广告类型.txt
│       ├── 涉枪涉爆.txt
│       ├── 非法网址.txt
│       ├── 其他词库.txt
│       ├── 补充词库.txt
│       ├── GFW补充词库.txt
│       ├── COVID-19词库.txt
│       ├── 零时-Tencent.txt
│       └── ...
├── src/
│   ├── integrated_engine.py            # 核心：三级审核引擎
│   ├── audit_agent.py                  # LLM 审核 Agent
│   ├── vector_store.py                 # ChromaDB 向量数据库封装
│   └── volcengine_embedder.py          # 火山引擎向量化封装
├── vector_db/                          # ChromaDB 持久化数据（已加入.gitignore）
├── logs/                               # 审核日志（按天，JSON Lines，已加入.gitignore）
├── results/                            # 批量审核结果导出（已加入.gitignore）
├── main.py                             # CLI 入口程序
├── demo_cases.txt                      # 10条测试样例
├── requirements.txt                    # 依赖
└── .gitignore
```

---

## 🚀 快速开始

### 1. 环境要求

- Python 3.10+
- 火山引擎 API Key（需开通 Doubao-Seed-2.1-turbo + Doubao-Embedding-Vision 模型）

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 配置环境变量

```bash
# 复制模板文件
copy config\volcengine_config.example.yaml config\volcengine_config.yaml
```

编辑 `config\volcengine_config.yaml`，填入你的真实 API Key：

```yaml
volcengine:
  api_key: "你的真实API密钥"
```

### 4. 导入敏感词库到向量数据库

```bash
python main.py
# 进入交互界面后输入：
import
```

这会把 `data/sensitive_words/` 下的 16 类词库导入到 ChromaDB，每类最多导入 500 个词。

### 5. 启动审核系统

```bash
python main.py
```

---

## 💻 交互命令

启动 `main.py` 后，在交互界面可以使用以下命令：

| 输入 | 说明 |
|---|---|
| **任意文字** | 文本审核 |
| **图片路径**（如 `C:\test.jpg`） | 图片审核，自动识别路径是否存在 |
| `import` | 将敏感词库导入向量数据库（首次使用必做！） |
| `stats` | 📊 打开今日审核统计仪表盘 |
| `logs` | 📋 查看今日审核日志详情（可按状态筛选） |
| `batch 文件路径` | 📦 批量审核文本文件（每行一条内容） |
| `q` | 退出程序 |

---

## 📡 输出结果说明

每次审核会返回一个结构化结果：

| 字段 | 说明 |
|---|---|
| `final_action` | 最终决策：`block`（拦截）/ `pass`（放行）/ `review`（复核） |
| `risk_score` | 风险分：0.0（最低）~ 1.0（最高） |
| `confidence` | 置信度：0.0 ~ 1.0，越高表示 AI 越确定 |
| `audit_pipeline` | 三级流水线每一步的详细报告（包含命中关键词、匹配案例、LLM 推理等） |
| `processing_time` | 处理耗时（秒） |

### 阈值配置（可在 config 中调整）

```yaml
audit_threshold:
  text_similarity: 0.85      # 文本相似度拦截阈值
  image_similarity: 0.80     # 图片相似度拦截阈值
  risk_score_pass: 0.3       # ≤ 0.3 → 安全放行
  risk_score_review: 0.7     # 0.3 ~ 0.7 → 转人工复核
  risk_score_block: 1.0      # ≥ 0.7 → 违规拦截
```

---

## 📦 批量审核

准备一个文本文件（如 `demo_cases.txt`），每行一条待审核内容：

```
约吗
今天天气真好
你好美女，晚上有空吗？出来玩
兼职日结，日赚500+
我要杀了你
吃了吗
加我微信xxx，有福利
明天去爬山吧
这个瓜真好吃
你身材真好，发张照片看看
```

在交互界面输入：

```
batch demo_cases.txt
```

批量审核完成后会输出统计摘要，并将完整结果导出到 `results/batch_YYYYMMDD_HHMMSS.json`。

---

## 🎯 设计亮点

### 1. 三级审核流水线，性能与准确兼顾

- **L1 向量库**：纯检索，毫秒级响应，拦截高相似度已知违规
- **L2 LLM**：语义理解能力强，应对未知变体
- **L3 人工兜底**：低置信度内容绝不强行判决，留足人工审核空间

### 2. LLM 不可用时自动降级

大模型接口挂了也不怕：
- 向量相似度高 → 仍可拦截
- 命中关键词 → 仍可拦截
- 完全无预警 → 保守放行

### 3. 置信度计算不瞎猜

综合 6 个维度计算 LLM 置信度：
- 动作确定性（block/pass vs review）
- 风险分极端程度（0.8 以上 / 0.2 以下加分）
- 分类明确度（暴力/色情等明确类型加分）
- 推理文本长度（越详细加分）
- 确定性词汇（明确/确定 加分；可能/也许 减分）
- 动作一致性（违规+拦截 加分；违规+放行 减分）

### 4. 16 类敏感词库覆盖全面

内置色情、政治敏感、暴恐、诈骗、广告推广、贪腐、民生、涉枪涉爆、非法网址等 16 个词库，覆盖常见违规场景。

---

## ⚠️ 注意事项

- `config/volcengine_config.yaml` **已加入 .gitignore**，不会被提交到 Git
- `vector_db/` 向量数据库 **已加入 .gitignore**，首次使用需执行 `import` 命令重建
- `logs/` 和 `results/` 日志与结果 **已加入 .gitignore**，不会污染仓库
- 火山引擎 API 按量计费，批量审核大量内容前请注意成本
- 本工具仅供辅助审核使用，最终决策建议结合人工复核

---

## 📜 License

MIT
