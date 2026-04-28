## 架构说明（截至 2026-04-28，TXT 知识库 + LLM 直判版）

本文描述当前已落地代码结构与职责。核心设计：移除所有向量数据库与 Embedding 依赖，改为单一本地 TXT 文件持久化知识库，群聊决策时将全量文本直接注入 LLM prompt，由模型自主判断。

### 一、当前整体数据流
1. 前端启动调用 `GET /api/init`，加载群聊、私信、pending 快照。
2. 群聊消息发送调用 `POST /api/chat/group`：
   - 前端先插入"用户消息 + 小Q thinking 占位"；
   - 后端读取 `data/knowledge_base.txt` 全量文本；
   - 将全量文本作为单一 chunk 注入 LLM，由模型直接输出 `ANSWER/PENDING/IGNORE`；
   - 返回后前端将 thinking 替换为正式回复或移除。
3. 群消息分支行为：
   - LLM 决策 `IGNORE`：`xiaoq_reply=null`，前端移除 thinking；
   - LLM 决策 `ANSWER`：直接返回模型回答，前端展示小Q正常回复；
   - LLM 决策 `PENDING`：写入 pending，返回"已通知主办方确认"，前端展示小Q不确定回复；
   - AI 异常：返回固定文案"暂时无法回答，请稍后再试"。
4. 管理员私信调用 `POST /api/chat/private/admin`：
   - 后端识别 `SUPPLEMENT/ANSWER/OTHER` 并返回小Q私信回复；
   - `SUPPLEMENT`：把文本追加到 TXT 文件尾部；
   - `ANSWER`：追加到 TXT 文件，命中 pending 时由 LLM 重写答复并发送 `group_notification`。
5. 知识库查看/编辑：
   - `GET /api/knowledge` 返回 `{"content": "..."}` 纯文本；
   - `PUT /api/knowledge` 接受 `{"content": "..."}` 并整体覆写 TXT 文件；
   - 主办方在群聊界面右上角点击"📝 知识库"按钮，进入知识库编辑页面，可直接修改并点击"更新"保存。

### 二、后端模块职责

#### 1) 应用与配置
- `backend/main.py`
  - FastAPI 入口、路由注册、CORS 配置；
  - `startup`：重置内存态 + 初始化服务容器；
  - `shutdown`：重置服务容器。
- `backend/core/config.py`
  - 统一读取/校验环境变量；
  - 关键配置：`KNOWLEDGE_BASE_FILE`、`ZHIPU_API_KEY`、`ZHIPU_MODEL`。

#### 2) 路由层
- `backend/routers/init.py`
  - `GET /api/init`，返回群聊、私信、pending 快照。
- `backend/routers/pending.py`
  - `GET /api/pending`，返回 pending 列表。
- `backend/routers/chat.py`
  - `POST /api/chat/group`：写入用户群消息 → 调用 `group_pipeline` → 路由结果。
  - `POST /api/chat/private/admin`：文本/文件补充入库、pending 闭环通知。
- `backend/routers/knowledge.py`
  - `GET /api/knowledge`：返回 `{"content": "..."}` 纯文本；
  - `PUT /api/knowledge`：接受 `{"content": "..."}` 整体覆写 TXT 文件，返回新内容。

#### 3) 运行时状态
- `backend/state/memory.py`
  - 内存态：`group_messages` / `private_messages` / `pending_questions`；
  - 支持：注入欢迎消息、追加群/私信消息、新增/更新 pending。

#### 4) 服务层
- `backend/services/knowledge_base.py`
  - 单一 TXT 文件读写；
  - API：`get_text()` / `set_text(content)` / `is_empty()`。
- `backend/services/document_parser.py`
  - 保留 CSV/XLSX 解析能力，供文件补充扩展使用。
- `backend/services/intent.py`
  - 管理员私信 `SUPPLEMENT/ANSWER/OTHER` 分类；
  - Provider：GLM（有 key）或规则降级（无 key）。
- `backend/services/llm.py`
  - `ZhipuAnswerProvider`：调用 GLM-5.1，全量知识注入，输出 `ANSWER/PENDING/IGNORE`；
  - 同时提供 `compose_pending_resolution`：把主办方补充改写为针对参赛者原问题的精简答复；
  - `RagAnswerService`：包装 provider，负责参数清洗与异常转换。
- `backend/services/pipeline.py`
  - 群消息流水线编排：`get_text()` 获取知识库 → 构建 chunk → LLM 决策 → 路由。
- `backend/services/notifier.py`
  - 待确认问题私信模板；群内 @用户通知模板。
- `backend/services/runtime.py`
  - 服务容器初始化/获取/重置；
  - 初始化 `KnowledgeBase(file_path=settings.knowledge_base_path)`；
  - 无 preset 导入逻辑（TXT 文件由主办方直接编辑维护）；
  - 外部 key 缺失时，群聊决策 provider 进入 unavailable 状态。

### 三、持久化边界
1. 知识库内容存放在本地 `data/knowledge_base.txt`，服务重启后内容保留。
2. 运行时聊天消息和 pending 队列仅存在内存中，服务重启后清空。
3. 无 ChromaDB、SQLite 或 Embedding 依赖。

### 四、验证与测试资产
- 后端自动化测试：
  - `test_phase2_document_parser.py`
  - `test_phase3_pipeline.py`
  - `test_phase3_chat_route.py`
  - `test_phase4_private_intent.py`
  - `test_phase4_admin_private_route.py`
  - `test_phase6_knowledge_route.py`
- 建议验证命令：
  - `python -m unittest tests.test_phase2_document_parser tests.test_phase3_pipeline tests.test_phase3_chat_route tests.test_phase4_private_intent tests.test_phase4_admin_private_route tests.test_phase6_knowledge_route`
  - `python -m py_compile main.py core/config.py routers/chat.py routers/knowledge.py services/knowledge_base.py services/llm.py services/pipeline.py services/runtime.py`

### 五、当前阶段边界
1. 知识库为单一 TXT 文件，无结构化索引；全文注入 LLM，适合小规模知识场景。
2. 群聊相关性判断完全依赖 LLM 自主理解，无预设规则或向量预筛选。
3. 主办方可通过前端编辑器直接维护知识库内容，无需依赖文件上传。
