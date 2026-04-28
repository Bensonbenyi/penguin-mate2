## 架构说明（截至 2026-04-28，Demo 闭环稳定版）

本文描述当前已落地代码结构与职责。核心设计：使用本地 TXT 知识库 + LLM 直判群聊消息，在 Demo 中突出“群聊噪声识别、知识库可信回答、不确定问题升级主办方、主办方确认后群内回填”的 AI 原生闭环。

### 一、当前整体数据流

1. 前端启动调用 `GET /api/init`，加载群聊、私信、pending 快照。
2. 群聊消息发送调用 `POST /api/chat/group`：
   - 前端插入“用户消息 + 小Q thinking 占位”；
   - 后端读取 `data/knowledge_base.txt` 全量文本；
   - LLM 输出 `ANSWER/PENDING/IGNORE`；
   - 后端返回 `xiaoq_reply`，并附带 `answer_source` 来源标签。
3. 群消息分支行为：
   - `IGNORE`：`xiaoq_reply=null`，前端移除 thinking；
   - `ANSWER`：直接回答，`answer_source=knowledge_base`；
   - `PENDING`：创建 pending，私信主办方，群内显示“不确定，已升级主办方”，`answer_source=pending_required`；
   - AI 异常：返回固定兜底文案，`answer_source=ai_unavailable`。
4. 主办方处理 pending：
   - 主办方在群聊页看到“待确认问题”列表；
   - 点击某条 pending 后进入小Q私信回答模式；
   - 前端随私信发送 `pending_id`；
   - 后端按 `pending_id` 精确匹配问题，追加知识库，生成用户可读答复；
   - 群内通知携带 `answer_source=organizer_confirmed`，pending 记录写入 `answered_at/answer/source`。
5. 知识库查看/编辑：
   - `GET /api/knowledge` 返回 `content/updated_at/version`；
   - `PUT /api/knowledge` 接受 `content` 和可选 `version`，Demo 阶段展示更新时间，不强制冲突拦截；
   - 保存成功后前端显示“已保存于 HH:mm”，并提供“返回群聊测试”入口。

### 二、后端模块职责

#### 1) 应用与配置

- `backend/main.py`
  - FastAPI 入口、路由注册、CORS 配置；
  - `startup`：重置内存态 + 初始化服务容器；
  - `shutdown`：重置服务容器。
- `backend/core/config.py`
  - 读取/校验环境变量；
  - 关键配置：`KNOWLEDGE_BASE_FILE`、`ZHIPU_API_KEY`、`ZHIPU_MODEL`。
- `backend/core/security.py`
  - Demo 级权限校验；
  - 管理员写接口要求 `X-Demo-Role: admin`。

#### 2) 路由层

- `backend/routers/init.py`
  - `GET /api/init` 返回群聊、私信、pending 快照；
  - message 支持 `answer_source`，pending 支持 `answered_at/answer/source`。
- `backend/routers/pending.py`
  - `GET /api/pending` 返回 pending 列表，供可视化和调试使用。
- `backend/routers/chat.py`
  - `POST /api/chat/group`：写入用户群消息，调用 `group_pipeline`，返回带来源标签的小Q回复；
  - `POST /api/chat/private/admin`：需要 admin demo role，支持文本/文件补充、按 `pending_id` 回答待确认问题。
- `backend/routers/knowledge.py`
  - `GET /api/knowledge`：返回知识库文本、更新时间和版本；
  - `PUT /api/knowledge`：需要 admin demo role，整体覆写 TXT 文件并返回新元数据。

#### 3) 运行时状态

- `backend/state/memory.py`
  - 内存态：`group_messages` / `private_messages` / `pending_questions`；
  - pending 字段：`id/user_id/username/question/status/created_at/answered_at/answer/source`；
  - 支持按 id 查询 pending、按 id 标记已答复。

#### 4) 服务层

- `backend/services/knowledge_base.py`
  - 单一 TXT 文件读写；
  - API：`get_text()` / `set_text(content)` / `is_empty()` / `metadata()`。
- `backend/services/document_parser.py`
  - CSV/XLSX 解析，供主办方文件补充使用。
- `backend/services/intent.py`
  - 管理员私信 `SUPPLEMENT/ANSWER/OTHER` 分类；
  - 有 key 时用 GLM，无 key 时规则降级。
- `backend/services/llm.py`
  - 群聊决策：输出 `ANSWER/PENDING/IGNORE`；
  - pending 回填：把主办方补充改写为面向参赛者的精简答复。
- `backend/services/pipeline.py`
  - 编排群消息：读取知识库、调用 LLM、转换为带 `answer_source` 的回复计划。
- `backend/services/notifier.py`
  - 待确认问题私信模板；
  - 主办方确认后的群内 @用户通知模板。
- `backend/services/runtime.py`
  - 初始化/获取/重置服务容器；
  - 外部 key 缺失时，群聊决策 provider 进入 unavailable 状态。

### 三、前端模块职责

- `frontend/src/api/index.js`
  - Axios 请求封装；
  - 统一写入 `X-Demo-Role`；
  - 管理员私信支持 `pendingId`。
- `frontend/src/stores/chat.js`
  - 管理当前身份、会话、消息快照、pending 列表、知识库状态；
  - 维护 `selectedPending`，确保主办方回答时携带正确 `pending_id`。
- `frontend/src/components/ChatWindow.vue`
  - 聊天页；
  - 主办方群聊视角展示待确认问题列表。
- `frontend/src/components/MessageBubble.vue`
  - 展示消息气泡和来源标签。
- `frontend/src/components/KnowledgeEditor.vue`
  - 知识库编辑、保存反馈、返回群聊测试入口。

### 四、接口权限边界

Demo 阶段不做完整登录系统，但后端已设置轻量写权限：

- `POST /api/chat/private/admin`：要求 `X-Demo-Role: admin`；
- `PUT /api/knowledge`：要求 `X-Demo-Role: admin`；
- `GET /api/init`、`GET /api/pending`、`GET /api/knowledge`、`POST /api/chat/group` 保持开放，便于 Demo 展示。

### 五、生产化演进

当前实现服务于比赛 Demo，后续生产化建议：

- 数据持久化：将聊天记录、pending、审计记录从内存迁移到数据库。
- RAG：恢复向量索引、分块检索、引用片段展示和重排，避免长文本全量注入。
- 鉴权：用真实登录态、角色权限、服务端 session 或 OAuth 替代 `X-Demo-Role`。
- 审计：记录主办方补充、回答、知识库覆盖历史和回滚点。
- 多群管理：支持不同赛事群、不同知识库、不同主办方权限范围。
- 并发控制：知识库 `version` 进入强校验，冲突时要求刷新后重试。

### 六、验证命令

- 后端重点测试：
  - `python -m unittest tests.test_phase3_pipeline tests.test_phase3_chat_route tests.test_phase4_private_intent tests.test_phase4_admin_private_route tests.test_phase6_knowledge_route`
- 后端编译检查：
  - `python -m py_compile main.py core/config.py core/security.py routers/chat.py routers/knowledge.py routers/init.py routers/pending.py services/knowledge_base.py services/pipeline.py state/memory.py`
- 前端构建：
  - `npm run build`
