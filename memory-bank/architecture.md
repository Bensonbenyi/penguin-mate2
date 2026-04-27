## 架构说明（截至 2026-04-27，System Prompt 注入版群聊流程）

本文描述当前已落地代码结构与职责，覆盖 `plan.md` 第一阶段（1-10）到第五阶段（32-36），并记录本次关键调整：群聊主决策由“意图分类 + RAG回答”切换为“RAG预筛选 + 全量知识注入 System Prompt 决策”。

### 一、当前整体数据流
1. 前端启动调用 `GET /api/init`，加载群聊、私信、pending 快照。
2. 群聊消息发送调用 `POST /api/chat/group`：
   - 前端先插入“用户消息 + 小Q thinking 占位”；
   - 后端执行 RAG 预筛选 -> 读取知识库全量条目 -> 注入 LLM System Prompt，直接产出 `ANSWER/PENDING/IGNORE`；
   - 返回后前端将 thinking 替换为正式回复（或移除）。
3. 群消息分支行为：
   - 预筛选不通过或 LLM 决策 `IGNORE`：`xiaoq_reply=null`，前端移除 thinking；
   - LLM 决策 `ANSWER`：直接返回模型回答（`high|medium|low` 均可），前端展示小Q正常回复；
   - LLM 决策 `PENDING`：写入 pending，返回“已通知主办方确认”，前端展示小Q不确定回复；
   - AI 异常：返回固定文案“暂时无法回答，请稍后再试”。
4. 管理员私信调用 `POST /api/chat/private/admin`：
   - 前端支持文本或 CSV/XLSX 上传；
   - 前端先插入“主办方消息 + 小Q thinking 占位”；
   - 后端识别 `SUPPLEMENT/ANSWER/OTHER` 并返回小Q私信回复；
   - ANSWER 命中 pending 时，会先由 LLM 基于“参赛者问题 + 主办方补充 + 全量知识库”生成面向参赛者的精简回复，再发送 `group_notification`。
5. 每次发送成功后，前端会静默再次拉取 `GET /api/init` 做快照同步，确保会话预览与排序实时刷新。
6. 前端进入知识库栏目时调用 `GET /api/knowledge`，展示 ChromaDB 中已入库文档（预设 + 主办方补充）。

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
    - RAG：`RAG_PREFILTER_TOP_K`、`RAG_PREFILTER_THRESHOLD`（保留第一层预筛选）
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
    - 支持 `application/json` 与 `multipart/form-data`；
    - 文件上传限制：仅 CSV/XLSX、最大 10MB；
    - `SUPPLEMENT` 入库、`ANSWER` 闭环通知、`OTHER` 引导。
- `backend/routers/knowledge.py`
  - `GET /api/knowledge`，返回知识库记录列表（`id/document/source/filename/uploaded_at`），供前端“知识库”栏目浏览。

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
  - Chroma collection 初始化、upsert、query、list_records（按 `uploaded_at` 倒序读取）。
- `backend/services/rag_engine.py`
  - 向量检索与预筛选（当前群聊仅使用预筛选门控）。
- `backend/services/intent.py`
  - 管理员私信 `SUPPLEMENT/ANSWER/OTHER` 分类；
  - Provider：GLM（有 key）或规则降级（无 key）。
- `backend/services/llm.py`
  - 群聊决策生成（System Prompt 注入全量知识，输出 `ANSWER/PENDING/IGNORE`）；
  - pending 闭环回答重写（把主办方补充改写为针对参赛者原问题的精简答复）；
  - 私信流程继续沿用专用私信意图逻辑（在 `intent.py`）。
- `backend/services/pipeline.py`
  - 群消息流水线编排：预筛选 -> 全量知识注入 -> LLM 决策 -> 路由。
- `backend/services/notifier.py`
  - 待确认问题私信模板；
  - 群内 @用户通知模板。
- `backend/services/runtime.py`
  - 服务容器初始化/获取/重置；
  - 初始化 PrivateIntent、GroupDecision(LLM)、RagEngine；
  - 知识库为空时导入 preset；
  - 外部 key 缺失时，群聊决策 provider 进入 unavailable 状态（不再使用规则兜底）。

### 三、前端模块职责（交互补充后）
- `frontend/src/stores/chat.js`
  - 状态管理：用户身份、会话页/聊天页、群聊与私信消息、pending、知识库列表。
  - 发送编排：群聊与管理员私信统一入口。
  - thinking 机制：发送时插入占位消息，收到响应后替换。
  - 权限控制：参赛者私信只读、主办方私信可发文本+上传文件。
  - 会话预览与排序：按最新活跃会话实时刷新。
  - 会话主页底部栏目：`会话` / `知识库` 双栏目切换。
  - 异常处理：错误提示与“重试”动作绑定（初始化/发送均支持）。
- `frontend/src/components/MessageBubble.vue`
  - 区分渲染：用户消息、小Q正常回复、小Q不确定回复、小Q thinking 动画。
  - 展示可读时间戳（`HH:mm`）。
- `frontend/src/components/InputBar.vue`
  - 群聊发送；
  - 管理员私信发送与 CSV/XLSX 上传入口；
  - 发送中状态防抖。
- `frontend/src/components/ChatWindow.vue`
  - 聊天头部（返回、管理员群聊快捷“📎 补充信息”）；
  - 自动滚动到底部；
  - 消息区容器补齐 `min-h-0` 与 `overflow-y-auto` 高度链路，支持上下滚动查看历史消息。
  - 只读场景隐藏输入控件。
- `frontend/src/components/KnowledgePanel.vue`
  - 展示知识库记录列表；
  - 展示来源（预设/补充）、文件名、入库时间与 chunk 内容；
  - 列表区支持滚动浏览。
- `frontend/src/api/index.js`
  - `fetchInitData` / `sendGroupMessage` / `sendAdminPrivateMessage` / `fetchKnowledgeBase` 封装。
- `frontend/src/App.vue`
  - 会话页新增底部栏目切换（会话/知识库）。

### 四、接口行为（交互补充后）
1. `POST /api/chat/group`
   - `xiaoq_reply` 可能为空；
   - 非空时包含 `confidence`（`high|medium|low`）、`has_answer`、可选 `pending_id`。
2. `POST /api/chat/private/admin`
   - `SUPPLEMENT`：返回“收到！知识库已更新 ✅”；
   - `ANSWER`：返回“已通知参赛者”并携带 `group_notification`。
3. 前端对 `detail`/超时/断网错误统一转可读提示，并提供重试。
4. AI 服务不可用时，群聊中显示固定文案：`暂时无法回答，请稍后再试`。
5. `GET /api/knowledge`
   - 默认返回最多 200 条知识库记录；
   - 前端用于“知识库”栏目全员可见浏览。

### 五、验证与测试资产
- 后端自动化测试：
  - 第二阶段：`test_phase2_embedding.py`、`test_phase2_document_parser.py`、`test_phase2_rag_flow.py`
  - 第三阶段：`test_phase3_pipeline.py`、`test_phase3_chat_route.py`
  - 第四阶段：`test_phase4_private_intent.py`、`test_phase4_admin_private_route.py`
  - 交互补充迭代：`test_phase6_knowledge_route.py`（接口形状校验，依赖 fastapi 测试栈）
- 第五阶段前端验证：
  - `frontend` 执行 `npm run build` 通过（Vite 构建成功）。
- 本次补充改动校验：
  - `backend` 执行 `python -m unittest tests.test_phase2_document_parser tests.test_phase2_embedding tests.test_phase2_rag_flow tests.test_phase3_pipeline tests.test_phase3_chat_route tests.test_phase4_private_intent tests.test_phase4_admin_private_route tests.test_phase6_knowledge_route` 通过。
  - `backend` 执行 `python -m py_compile main.py core/config.py routers/chat.py services/llm.py services/pipeline.py services/runtime.py services/intent.py` 通过。

### 六、当前阶段边界（明确未实现）
1. 第六阶段端到端演示脚本回归与发布清单（37-41）尚未开始。
2. 前端尚未引入自动化 UI 测试（当前以构建验证 + 手工联调为主）。
