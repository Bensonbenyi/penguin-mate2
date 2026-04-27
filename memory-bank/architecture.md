## 架构说明（截至 2026-04-27，第一至第四阶段完成）

本文描述当前已落地代码结构与职责，覆盖 `plan.md` 第一阶段（1-10）、第二阶段（11-17）、第三阶段（18-25）与第四阶段（26-31）。

### 一、当前整体数据流
1. 前端启动调用 `GET /api/init`，获取群聊、私信、pending 初始化数据。
2. 群聊发言调用 `POST /api/chat/group`，后端先写入用户群消息。
3. 群消息主流水线：
   - RAG 预筛选（top-1，阈值 `0.4`）；
   - A/B/C 意图分类（GLM 或规则降级）；
   - A 类进入 RAG 检索生成（top-3）并做置信度分流：
     - `>=0.75` 直接回复；
     - `0.5-0.75` 回复 + 免责声明；
     - `<0.5` 转 pending。
4. B 分支与 A 低置信分支会写入 `pending_questions`，群里回复“已通知主办方确认”，并向管理员私信推送待确认问题。
5. C 分支忽略（`xiaoq_reply=null`）。
6. 管理员私信调用 `POST /api/chat/private/admin`：
   - 识别 `SUPPLEMENT/ANSWER/OTHER`；
   - `SUPPLEMENT`：文本或文件补充入库（静默，不群发）；
   - `ANSWER`：自动匹配最近一条 `pending`，更新为 `answered`，并群内 @提问用户通知；
   - `OTHER`：返回引导文案。
7. AI 服务异常时返回固定文案：`暂时无法回答，请稍后再试`，并记录日志。

### 二、后端模块职责

#### 1) 应用与配置
- `backend/main.py`
  - FastAPI 入口、路由注册、CORS 配置。
  - `startup`：重置内存态 + 初始化服务容器。
  - `shutdown`：重置服务容器。
- `backend/core/config.py`
  - 统一读取/校验环境变量。
  - 关键配置：
    - Chroma：`CHROMA_PERSIST_DIR`、`CHROMA_COLLECTION`
    - preset：`PRESET_DATA_FILE`
    - RAG：`RAG_PREFILTER_TOP_K`、`RAG_PREFILTER_THRESHOLD`、`RAG_RETRIEVAL_TOP_K`
    - 置信度：`RAG_CONFIDENCE_MEDIUM_THRESHOLD`、`RAG_CONFIDENCE_HIGH_THRESHOLD`
    - Embedding：`DASHSCOPE_API_KEY`、`EMBEDDING_MODEL`
    - LLM：`ZHIPU_API_KEY`、`ZHIPU_MODEL`

#### 2) 路由层
- `backend/routers/init.py`
  - `GET /api/init`，返回群聊、私信、pending 快照。
- `backend/routers/pending.py`
  - `GET /api/pending`，返回 `pending` 列表。
- `backend/routers/chat.py`
  - `POST /api/chat/group`
    - 写入用户群消息；
    - 调用 `group_pipeline`；
    - pending 分支写入待确认问题并私信通知管理员；
    - 写入小Q群回复（含 `confidence/has_answer/pending_id`）。
  - `POST /api/chat/private/admin`
    - 同时支持 `application/json` 与 `multipart/form-data`；
    - 文件上传限制：仅 CSV/XLSX、最大 10MB；
    - 调用管理员私信意图识别与入库逻辑；
    - `ANSWER` 场景写入群通知对象并返回。

#### 3) 运行时状态
- `backend/state/memory.py`
  - 内存态：`group_messages` / `private_messages` / `pending_questions`。
  - 能力：
    - 注入欢迎消息；
    - 追加群消息（用户/小Q）；
    - 追加私信消息（管理员、小Q、对参赛者主动通知）；
    - 新增 pending；
    - 获取最近一条 `status=pending`；
    - 更新 pending 为 `answered`。

#### 4) 服务层
- `backend/services/document_parser.py`
  - CSV/XLSX 解析并按行 chunk 化（空行自动跳过，列名缺失报错）。
- `backend/services/embedding.py`
  - Embedding 封装（DashScope + deterministic fallback）。
- `backend/services/knowledge_base.py`
  - Chroma collection 初始化、upsert、query。
- `backend/services/rag_engine.py`
  - 检索与预筛选。
- `backend/services/intent.py`
  - 群消息 A/B/C 分类；
  - 管理员私信 `SUPPLEMENT/ANSWER/OTHER` 分类；
  - Provider：GLM（有 key）或规则降级（无 key）。
- `backend/services/llm.py`
  - RAG 回答生成与内部 0-1 置信度估计。
- `backend/services/pipeline.py`
  - 群消息流水线编排与分支路由。
- `backend/services/notifier.py`（第四阶段新增）
  - 待确认问题私信模板；
  - 群内 @用户通知模板。
- `backend/services/runtime.py`
  - 服务容器初始化/获取/重置；
  - 初始化 GroupIntent、PrivateIntent、RagAnswer、RagEngine；
  - 知识库为空时导入 preset；
  - 外部 key 缺失时回落本地 provider。

### 三、接口行为（截至第四阶段）
1. `POST /api/chat/group`
   - `xiaoq_reply` 可能为空；
   - 非空时包含 `confidence`（`high|medium|low`）、`has_answer`、可选 `pending_id`。
2. `POST /api/chat/private/admin`
   - 返回：
     - `xiaoq_reply.sender/content/timestamp`
     - `group_notification`（仅 ANSWER 且命中 pending 时非空）
   - 文本补充返回“收到！知识库已更新 ✅”；
   - 回答 pending 返回“已通知参赛者”。
3. 时间戳统一 `HH:mm`。
4. 对外不暴露内部 0-1 置信度。

### 四、验证与测试资产
- 第二阶段：
  - `backend/tests/test_phase2_embedding.py`
  - `backend/tests/test_phase2_document_parser.py`
  - `backend/tests/test_phase2_rag_flow.py`
- 第三阶段：
  - `backend/tests/test_phase3_pipeline.py`
  - `backend/tests/test_phase3_chat_route.py`
- 第四阶段新增：
  - `backend/tests/test_phase4_private_intent.py`
    - 覆盖补充/回答/闲聊/带文件分类。
  - `backend/tests/test_phase4_admin_private_route.py`
    - 覆盖文本补充、pending 答复闭环、上传限制（10MB/UTF-8/列名）。

### 五、当前阶段边界（明确未实现）
1. 第五阶段前端完整交互尚未实现：thinking 动画、私信输入权限与上传入口、会话预览同步。
2. 前端异常提示与重试引导（含 AI 不可用提示）尚未完整实现。
