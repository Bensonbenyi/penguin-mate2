## 架构说明（截至 2026-04-27，第一阶段 + 第二阶段 + 第三阶段完成）

本文描述当前已落地代码结构与职责，覆盖 `plan.md` 第一阶段（1-10）、第二阶段（11-17）与第三阶段（18-25）。

### 一、当前整体数据流
1. 前端启动调用 `GET /api/init`，获取群聊、私信、pending 初始化数据。
2. 群聊发言调用 `POST /api/chat/group`，后端先写入用户群消息。
3. 后端执行群消息主流水线：
   - RAG 预筛选：Embedding + Chroma top-1，相似度阈值 `0.4`；
   - 意图分类：A/B/C（GLM 或本地规则降级）；
   - A 类进入 RAG 检索 + 回答生成（top-3），内部计算 0-1 置信度；
   - 按阈值路由：`>=0.75` 高置信直接答复，`0.5-0.75` 中置信答复+免责声明，`<0.5` 转 B 流程。
4. B 流程（含 A 低置信转入）会写入 `pending_questions`，并在群里回复“已通知主办方确认”。
5. C 流程直接忽略（`xiaoq_reply=null`，不写 pending）。
6. AI 服务异常时返回固定文案：`暂时无法回答，请稍后再试`，并记录日志。

### 二、后端模块职责

#### 1) 应用与配置
- `backend/main.py`
  - FastAPI 入口、路由注册、CORS 配置。
  - `startup` 初始化：重置内存态 + 初始化服务容器。
  - `shutdown` 重置服务容器。
- `backend/core/config.py`
  - 统一读取/校验环境变量。
  - 关键配置：
    - Chroma：`CHROMA_PERSIST_DIR`、`CHROMA_COLLECTION`
    - preset：`PRESET_DATA_FILE`
    - RAG：`RAG_PREFILTER_TOP_K`、`RAG_PREFILTER_THRESHOLD`、`RAG_RETRIEVAL_TOP_K`
    - 置信度路由：`RAG_CONFIDENCE_MEDIUM_THRESHOLD`、`RAG_CONFIDENCE_HIGH_THRESHOLD`
    - Embedding：`DASHSCOPE_API_KEY`、`EMBEDDING_MODEL`
    - LLM：`ZHIPU_API_KEY`、`ZHIPU_MODEL`
  - 路径解析：`chroma_persist_path`、`preset_data_path`。

#### 2) 路由层
- `backend/routers/init.py`
  - `GET /api/init`，返回内存快照结构（含小Q回复可选字段：`confidence/has_answer/pending_id`）。
- `backend/routers/pending.py`
  - `GET /api/pending`，返回 `pending` 数组。
- `backend/routers/chat.py`
  - `POST /api/chat/group`：
    - 写入用户群消息；
    - 调用 `group_pipeline` 获得路由决策；
    - 按决策决定是否新增 pending；
    - 生成并写入小Q群消息（含 `confidence` 枚举、`has_answer`、可选 `pending_id`）。

#### 3) 运行时状态
- `backend/state/memory.py`
  - 内存态：`group_messages` / `private_messages` / `pending_questions`。
  - 能力：
    - 启动注入欢迎消息；
    - 追加普通群消息；
    - 追加小Q群消息（`type=xiaoq` + 置信度字段）；
    - 新增 pending 问题（`uuid4` + `HH:mm` + `status=pending`）。

#### 4) 服务层
- `backend/services/document_parser.py`
  - CSV/XLSX 解析并按行 chunk 化。
- `backend/services/embedding.py`
  - Embedding 封装（DashScope + deterministic fallback）。
- `backend/services/knowledge_base.py`
  - Chroma collection 初始化、upsert、query 能力。
- `backend/services/rag_engine.py`
  - 检索与预筛选（返回 chunk + score）。
- `backend/services/intent.py`（第三阶段新增）
  - 群消息 A/B/C 分类服务。
  - Provider：GLM（有 key）或规则降级（无 key）。
- `backend/services/llm.py`（第三阶段新增）
  - RAG 回答生成服务。
  - Provider：GLM（有 key）或规则降级（无 key）。
  - 计算内部 0-1 置信度，供流水线路由使用。
- `backend/services/pipeline.py`
  - 群消息完整编排：
    - 预筛选拒绝 -> 忽略；
    - B -> pending 回复；
    - C -> 忽略；
    - A -> 回答生成 + 置信度分流（高/中/低转B）；
    - AI 异常 -> 固定兜底文案。
- `backend/services/runtime.py`
  - 服务容器初始化/获取/重置；
  - 启动时“知识库为空则导入 preset”；
  - 外部 key 缺失时启用本地 fallback 并记录日志。

### 三、接口行为（第三阶段）
1. `POST /api/chat/group` 响应包含：
   - `user_message`：用户原消息；
   - `xiaoq_reply`：可为空；不为空时包含
     - `confidence`: `high|medium|low`
     - `has_answer`: `true|false`
     - `pending_id`: 仅 pending 分支存在。
2. 时间戳统一为 `HH:mm`。
3. 对外不暴露 0-1 置信度，仅返回枚举。

### 四、验证与测试资产
- 既有第二阶段测试继续保留：
  - `backend/tests/test_phase2_embedding.py`
  - `backend/tests/test_phase2_document_parser.py`
  - `backend/tests/test_phase2_rag_flow.py`
- 第三阶段新增：
  - `backend/tests/test_phase3_pipeline.py`
    - 覆盖：预筛选拒绝、A高、A中、A低转B、B、C、AI异常兜底。
  - `backend/tests/test_phase3_chat_route.py`
    - 覆盖：pending 分支写入与 `pending_id` 返回、C 分支忽略。

### 五、当前阶段边界（明确未实现）
1. 第四阶段管理员私信链路（`SUPPLEMENT/ANSWER`、文件上传入库、pending 回答闭环）尚未实现。
2. 管理员私信推送通知器与群内 @用户通知尚未接入。
3. 第五阶段前端 thinking 动画、私信权限细化、文件上传交互尚未实现。
