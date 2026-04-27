## 架构说明（截至 2026-04-27，SQLite 知识库 + LLM 直判版）

本文描述当前已落地代码结构与职责。本次关键调整是移除群聊阶段的 `Embedding`、向量检索和 `ChromaDB` 依赖，改为使用本地 `SQLite` 持久化知识库文本记录，并在群聊决策时把全量知识库直接注入 LLM prompt。

### 一、当前整体数据流
1. 前端启动调用 `GET /api/init`，加载群聊、私信、pending 快照。
2. 群聊消息发送调用 `POST /api/chat/group`：
   - 前端先插入“用户消息 + 小Q thinking 占位”；
   - 后端读取 SQLite 中的全部知识库记录；
   - 将全量知识库注入 LLM，由模型直接输出 `ANSWER/PENDING/IGNORE`；
   - 返回后前端将 thinking 替换为正式回复或移除。
3. 群消息分支行为：
   - LLM 决策 `IGNORE`：`xiaoq_reply=null`，前端移除 thinking；
   - LLM 决策 `ANSWER`：直接返回模型回答，前端展示小Q正常回复；
   - LLM 决策 `PENDING`：写入 pending，返回“已通知主办方确认”，前端展示小Q不确定回复；
   - AI 异常：返回固定文案“暂时无法回答，请稍后再试”。
4. 管理员私信调用 `POST /api/chat/private/admin`：
   - 当前主路径为纯文本补充；
   - 后端识别 `SUPPLEMENT/ANSWER/OTHER` 并返回小Q私信回复；
   - `SUPPLEMENT/ANSWER` 都会把文本内容直接写入 SQLite 知识库；
   - `ANSWER` 命中 pending 时，会由 LLM 基于“参赛者问题 + 主办方补充 + 全量知识库”生成面向参赛者的精简回复，再发送 `group_notification`。
5. 每次发送成功后，前端会静默再次拉取 `GET /api/init` 与 `GET /api/knowledge`，确保会话预览和知识库列表同步刷新。
6. 前端进入知识库栏目时调用 `GET /api/knowledge`，展示 SQLite 中已入库文档（预设 + 主办方补充）。

### 二、后端模块职责

#### 1) 应用与配置
- `backend/main.py`
  - FastAPI 入口、路由注册、CORS 配置。
  - `startup`：重置内存态 + 初始化服务容器。
  - `shutdown`：重置服务容器。
- `backend/core/config.py`
  - 统一读取/校验环境变量。
  - 关键配置：
    - SQLite：`SQLITE_DB_PATH`
    - preset：`PRESET_DATA_FILE`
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
    - 支持文本补充入库；
    - 保留 `multipart/form-data` 兼容逻辑，但当前主链路不依赖文件上传；
    - `SUPPLEMENT` 入库、`ANSWER` 闭环通知、`OTHER` 引导。
- `backend/routers/knowledge.py`
  - `GET /api/knowledge`，返回知识库记录列表（`id/document/source/filename/uploaded_at`）。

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
  - 保留 CSV/XLSX 解析能力，供后续文件补充扩展。
- `backend/services/knowledge_base.py`
  - 使用 `sqlite3` 管理 `knowledge_records` 表；
  - 提供 `count`、`is_empty`、`add_records`、`list_records`；
  - 数据默认按 `uploaded_at` 倒序读取。
- `backend/services/intent.py`
  - 管理员私信 `SUPPLEMENT/ANSWER/OTHER` 分类；
  - Provider：GLM（有 key）或规则降级（无 key）。
- `backend/services/llm.py`
  - 群聊决策生成：全量知识注入，输出 `ANSWER/PENDING/IGNORE`；
  - pending 闭环回答重写：把主办方补充改写为针对参赛者原问题的精简答复。
- `backend/services/pipeline.py`
  - 群消息流水线编排：读取全量知识库 -> LLM 决策 -> 路由。
- `backend/services/notifier.py`
  - 待确认问题私信模板；
  - 群内 @用户通知模板。
- `backend/services/runtime.py`
  - 服务容器初始化/获取/重置；
  - 初始化 PrivateIntent、GroupDecision(LLM)；
  - SQLite 知识库为空时导入 preset；
  - 外部 key 缺失时，群聊决策 provider 进入 unavailable 状态。

### 三、持久化边界
1. 知识库内容存放在本地 `SQLite`，只要没有人为删除或修改数据库文件，补充内容会一直保留。
2. 运行时聊天消息和 pending 队列仍然只存在内存中，服务重启后清空。
3. 不做旧 `ChromaDB` 数据迁移；现阶段仅使用新的 SQLite 知识库。

### 四、验证与测试资产
- 后端自动化测试：
  - `test_phase2_document_parser.py`
  - `test_phase2_rag_flow.py`（现已改为 SQLite 持久化与 preset 导入验证）
  - `test_phase3_pipeline.py`
  - `test_phase3_chat_route.py`
  - `test_phase4_private_intent.py`
  - `test_phase4_admin_private_route.py`
  - `test_phase6_knowledge_route.py`
- 本次改动后建议验证：
  - `python -m unittest tests.test_phase2_document_parser tests.test_phase2_rag_flow tests.test_phase3_pipeline tests.test_phase3_chat_route tests.test_phase4_private_intent tests.test_phase4_admin_private_route tests.test_phase6_knowledge_route`
  - `python -m py_compile main.py core/config.py routers/chat.py routers/knowledge.py services/knowledge_base.py services/llm.py services/pipeline.py services/runtime.py`

### 五、当前阶段边界
1. 当前优先保证纯文本补充链路；文件上传解析仍保留代码，但不是主验证目标。
2. 群聊相关性判断完全依赖 LLM 与全量知识库 prompt，不再走向量预筛选。
