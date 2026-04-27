## 进度记录

### 2026-04-27 里程碑：第二阶段（知识库与 RAG 预筛选）已完成并通过本地测试

对应 `memory-bank/plan.md` 第二阶段 11-17，当前状态：完成。

已完成事项（按计划项归并）：
1. 接入 ChromaDB 持久化目录与集合初始化，支持首次创建与二次复用。
2. 实现 CSV/XLSX 解析器，按“每行一条 chunk”规则转为知识文本。
3. 实现 Embedding 服务封装（DashScope provider + 统一错误处理），并提供无 key 的本地 deterministic fallback 便于开发测试。
4. 落地“知识库为空时自动导入 preset”启动逻辑；preset 缺失或解析失败时降级启动并记录告警日志。
5. 实现 RAG 检索能力：输入 query 返回 top-k chunk 与相似度分数（按分数降序）。
6. 将预筛选参数接入配置并生效：`top-k=1`、阈值 `0.4`。
7. 准备并固化相关/无关样本测试，验证预筛选通过与忽略趋势。

阶段2验证结果：
1. `python -m unittest discover -s tests -v`：8/8 通过。
2. 覆盖点包括：Chroma 复用、preset 自动导入、CSV/XLSX 解析、embedding 一致性、预筛选阈值行为。

当前阶段边界（保持不越界）：
1. 第三阶段（A/B/C 意图分类、RAG生成回答、置信度路由）尚未开始。
2. `POST /api/chat/group` 目前仅做到“写入消息 + 预筛选 + 第3阶段占位入口”，不返回真实小Q回答。

---

### 2026-04-24 里程碑：第一阶段（MVP）已完成并通过验证

对应 `memory-bank/plan.md` 第一阶段 1-10，当前状态：完成。

已完成事项（按计划项归并）：
1. 建立前后端最小可运行工程骨架（FastAPI + Vue3/Vite/Tailwind）。
2. 后端完成统一配置加载与必填项校验（`BACKEND_PORT`、`CORS_ORIGINS`、`ZHIPU_MODEL`）。
3. 完成内存运行态结构：`group_messages`、`private_messages`、`pending_questions`。
4. 实现启动时注入预设欢迎消息。
5. 完成 `GET /api/init`，返回三块初始数据结构。
6. 前端完成移动端单屏两页：会话列表页 / 聊天页，支持来回切换。
7. 完成顶部身份切换（参赛者/主办方），切换后消息历史不丢失。
8. 完成 `POST /api/chat/group` MVP链路：写入群消息并返回（当时暂不接 AI）。
9. 完成 `GET /api/pending` 基础版：稳定返回数组结构。
10. 完成第一阶段联调路径（初始化、切会话、切身份、群聊发送、pending 查询）。
