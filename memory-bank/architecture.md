## 架构说明（截至 2026-04-27，第一阶段 + 第二阶段完成）

本文描述当前已落地代码结构与职责，覆盖 `plan.md` 第一阶段（1-10）与第二阶段（11-17）。

### 一、当前整体数据流
1. 前端启动调用 `GET /api/init`，获取群聊、私信、pending 初始化数据。
2. 群聊发言调用 `POST /api/chat/group`，后端先写入内存消息流。
3. 后端执行第二阶段预筛选：
   - 通过 Embedding 将消息向量化；
   - 在 ChromaDB 做 `top-k=1` 检索；
   - 按阈值 `0.4` 判断是否进入下一阶段。
4. 低于阈值：当前阶段直接忽略（`xiaoq_reply=null`）。
5. 高于阈值：进入“第3阶段占位入口”（仅记录日志，尚未做 A/B/C 分类）。
6. 管理员侧仍可通过 `GET /api/pending` 拉取待确认问题列表（目前仍为空或内存态）。

### 二、后端模块职责

#### 1) 应用与配置
- `backend/main.py`
  - FastAPI 入口、路由注册、CORS 配置。
  - `startup` 初始化：重置内存态 + 初始化第二阶段服务容器。
  - `shutdown` 重置服务容器。
- `backend/core/config.py`
  - 统一读取/校验环境变量。
  - 新增阶段2配置：
    - Chroma：`CHROMA_PERSIST_DIR`、`CHROMA_COLLECTION`
    - preset：`PRESET_DATA_FILE`
    - RAG：`RAG_PREFILTER_TOP_K`、`RAG_PREFILTER_THRESHOLD`、`RAG_RETRIEVAL_TOP_K`
    - Embedding：`DASHSCOPE_API_KEY`、`EMBEDDING_MODEL`
  - 提供 `chroma_persist_path`、`preset_data_path` 路径解析能力。

#### 2) 路由层
- `backend/routers/init.py`
  - `GET /api/init`，返回内存快照结构。
- `backend/routers/pending.py`
  - `GET /api/pending`，返回 `pending` 数组。
- `backend/routers/chat.py`
  - `POST /api/chat/group`：
    - 写入用户群消息；
    - 调用 `group_pipeline` 执行 RAG 预筛选；
    - 当前阶段只做“通过/忽略”分流，不生成小Q回复正文。

#### 3) 运行时状态
- `backend/state/memory.py`
  - 内存态 `group_messages` / `private_messages` / `pending_questions`。
  - 启动时注入欢迎消息。
  - 统一消息 `uuid4` 与 `HH:mm` 时间格式。

#### 4) 第二阶段服务层（新增）
- `backend/services/document_parser.py`
  - CSV/XLSX 解析；
  - 每行转 chunk：`col: value | col: value`；
  - 对缺失列名、非法文件类型、编码/解析异常做错误包装。
- `backend/services/embedding.py`
  - Embedding 服务统一封装；
  - DashScope Provider（优先）+ 本地 deterministic fallback provider（无 key 时开发兜底）；
  - 统一维度校验、错误包装。
- `backend/services/knowledge_base.py`
  - Chroma PersistentClient 与 collection 初始化；
  - `count/is_empty/upsert/query_by_embedding` 能力；
  - 检索结果转换为 `KnowledgeMatch`，并输出按分数降序结果。
- `backend/services/rag_engine.py`
  - 对外提供检索接口：输入 query，输出 top-k chunk+score。
  - 提供预筛选接口：返回 `passed/top_score/items`。
- `backend/services/pipeline.py`
  - 群聊第二阶段流水线：
    - 预筛选通过前停止；
    - 通过后进入第3阶段占位入口（当前仅日志）。
- `backend/services/runtime.py`
  - 第二阶段服务容器初始化/获取/重置；
  - 启动时“知识库为空则导入 preset”；
  - preset 缺失/解析失败/向量化失败时降级启动并记录告警日志。

#### 5) 数据与依赖
- `backend/data/preset/contest_info.csv`
  - 启动自动导入知识库的数据源。
- `backend/requirements.txt`
  - 新增阶段2依赖：`chromadb/pandas/openpyxl/dashscope`；
  - 固定 `numpy<2` 以兼容 `chromadb==0.5.0`。
- `backend/.env.example`
  - 增补阶段2配置项示例。

### 三、验证与测试资产（新增）
- `backend/tests/test_phase2_embedding.py`
  - 验证同文本 embedding 维度稳定与异常输入报错。
- `backend/tests/test_phase2_document_parser.py`
  - 验证 CSV/XLSX chunk 规则与缺失列名错误处理。
- `backend/tests/test_phase2_rag_flow.py`
  - 验证 Chroma collection 初始化/复用；
  - 验证 preset 空库自动导入与二次启动不重复导入；
  - 验证检索结果排序与预筛选阈值行为（相关通过、无关忽略）。

### 四、当前阶段边界（明确未实现）
1. 第三阶段 A/B/C 意图分类与回答生成尚未开始。
2. `POST /api/chat/group` 仍不会返回真实小Q文本回答。
3. 管理员私信补充信息、pending 答复链路尚未实现（第四阶段）。
4. 前端 thinking 动画、文件上传与细粒度权限控制尚未实现（第五阶段）。
