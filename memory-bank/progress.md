## 进度记录

### 2026-04-27 里程碑：第五阶段（前端完整交互与权限控制）已完成并通过本地验证

对应 `memory-bank/plan.md` 第五阶段 32-36，当前状态：完成。

已完成事项（按计划项归并）：
1. 完成消息气泡类型渲染与时间展示：
   - `MessageBubble.vue` 区分用户消息、小Q正常回复、小Q不确定回复；
   - 新增小Q thinking 三点动画样式；
   - 所有气泡统一展示 `HH:mm` 时间。
2. 完成发送期 thinking 占位与替换：
   - 群聊发送时先展示“用户消息 + 小Q thinking”，收到响应后替换为正式回复；
   - 管理员私信同样支持 thinking 占位与替换。
3. 完成私信权限控制与上传入口：
   - 参赛者在小Q私信页仅可读，输入控件隐藏；
   - 主办方在小Q私信页可发送文本并上传 CSV/XLSX；
   - 新增管理员群聊页头部“📎 补充信息”快捷入口跳转私信。
4. 完成会话列表预览与排序同步：
   - 会话预览展示最新消息内容；
   - 群聊/私聊有新消息时会话活跃度刷新，列表顺序即时更新。
5. 完成前端异常提示与重试引导：
   - 初始化失败、群聊发送失败、私信发送失败均给出可读错误提示；
   - 提供统一“重试”按钮，支持初始化重试与失败消息重发；
   - 对上传格式/大小、网络超时、服务异常做细分提示。
6. API 层扩展：
   - `src/api/index.js` 新增 `sendAdminPrivateMessage`，同时支持 JSON 文本与 multipart 文件上传。

阶段5验证结果：
1. `npm run build`（在 `frontend/` 目录）通过。
2. Vite 产物成功生成：`dist/index.html`、`dist/assets/*.css`、`dist/assets/*.js`。

当前阶段边界（保持不越界）：
1. 第六阶段（37-41）端到端回归清单、日志分级、部署前检查尚未开始。
2. 当前等待人工联调与验收，不进入下一阶段实现。

### 2026-04-27 里程碑：第四阶段（管理员私信链路）已完成并通过本地验证

对应 `memory-bank/plan.md` 第四阶段 26-31，当前状态：完成。

已完成事项（按计划项归并）：
1. 扩展管理员私信意图识别：
   - `services/intent.py` 新增 `SUPPLEMENT/ANSWER/OTHER` 分类能力；
   - 支持 GLM provider 与规则 fallback；
   - `services/runtime.py` 启动时注入 `private_intent_service`。
2. 完成管理员私信接口 `POST /api/chat/private/admin`：
   - 同时支持 JSON 文本与 multipart 文件上传；
   - 响应结构对齐设计：`xiaoq_reply + group_notification`。
3. 完成补充信息入库：
   - 纯文本补充可直接向量化入库（`source=supplement`）；
   - 文件补充支持 CSV/XLSX，复用行级 chunk 规则；
   - 静默更新知识库，不在群内自动广播。
4. 完成上传约束：
   - 文件大小上限 10MB；
   - 非 UTF-8 CSV、列名缺失、空文件、格式不支持返回明确错误；
   - 空行自动跳过，不做重复行去重。
5. 完成 pending 回答闭环：
   - ANSWER 自动匹配最近一条 `status=pending`；
   - 更新为 `answered`；
   - 群内新增 @提问用户通知消息；
   - 管理员收到“已通知参赛者”确认回复。
6. 扩展运行时消息能力（`state/memory.py`）：
   - 管理员与小Q私信双向落地；
   - pending 最近项查询与状态更新；
   - 小Q群通知消息写入。
7. 新增通知模板服务 `services/notifier.py`：
   - pending 推送给管理员模板；
   - 群内 @用户通知模板。
8. 补充第四阶段测试：
   - `test_phase4_private_intent.py`（补充/回答/闲聊/带文件分类）；
   - `test_phase4_admin_private_route.py`（文本补充、pending 闭环、上传约束）。

阶段4验证结果：
1. `python3 -m unittest discover -s tests -v`（在 `backend/` 目录）执行通过；受环境依赖影响的用例按既有策略 skip。
2. `python3 -m unittest -v tests.test_phase4_private_intent`：4/4 通过。
3. `python3 -m py_compile` 已对第四阶段新增与改动模块通过语法校验。

当前阶段边界（保持不越界）：
1. 第五阶段前端完整交互（thinking 动画、私信权限细化、上传入口）尚未开始。
2. 本阶段未推进第六阶段部署与发布准备。

### 2026-04-27 里程碑：第三阶段（群消息 AI 流水线）已完成并通过本地测试

对应 `memory-bank/plan.md` 第三阶段 18-25，当前状态：完成。

已完成事项（按计划项归并）：
1. 新增群消息 A/B/C 意图分类服务：`services/intent.py`，支持 GLM 与本地规则 fallback。
2. 新增 RAG 生成回答服务：`services/llm.py`，内部产出 0-1 置信度，并由 pipeline 映射为 `high/medium/low`。
3. 重构 `services/pipeline.py`，实现主链路：预筛选 -> 分类 -> 检索生成 -> 路由（A高/A中/A低转B/B/C）。
4. 接通低置信转 pending、B 入 pending、C 忽略、AI 异常固定文案（`暂时无法回答，请稍后再试`）。
5. 改造 `POST /api/chat/group`：
   - 对齐第3阶段响应结构；
   - `xiaoq_reply` 增加 `confidence`、`has_answer`、可选 `pending_id`；
   - pending 分支落库到内存态。
6. 扩展运行时状态 `state/memory.py`：
   - 新增小Q群消息写入能力；
   - 新增 pending 问题写入能力。
7. 增加第三阶段测试：
   - `test_phase3_pipeline.py`（覆盖所有路由分支）
   - `test_phase3_chat_route.py`（覆盖 pending_id 与忽略分支）

阶段3验证结果：
1. `python3 -m unittest discover -s tests -v`：通过（当前环境依赖缺失项以 skip 处理）。
2. 核心新增用例 `test_phase3_pipeline`：7/7 通过。
3. 关键源码 `py_compile` 校验通过（`pipeline/intent/llm/chat/memory/runtime/config`）。

当前阶段边界（保持不越界）：
1. 第四阶段管理员私信链路（SUPPLEMENT/ANSWER、文件上传、pending 回答闭环）尚未开始。
2. 第五阶段前端完整交互（thinking 动画、私信权限、上传入口）尚未开始。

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
