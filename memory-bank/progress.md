## 进度记录

更新时间：2026-04-28

### 里程碑 A：演示闭环稳定化

状态：已完成

- pending 数据结构保留 `id/user_id/username/question/status/created_at`，新增 `answered_at/answer/source`。
- 管理员回答支持显式 `pending_id`，不再只能回答最新一条 pending。
- 主办方群聊视角新增“待确认问题”横向列表，可点击某条进入回答模式。
- 回答后 pending 状态变为 `answered`，并记录主办方确认后的用户可读答案。

### 里程碑 B：可信回答与 AI 原生表达

状态：已完成

- 小Q群聊回复新增 `answer_source`：`knowledge_base`、`pending_required`、`organizer_confirmed`、`ai_unavailable`。
- 前端气泡展示中文来源标签：`依据：知识库`、`不确定，已升级主办方`、`主办方已确认`、`AI 暂不可用`。
- pending 分支和主办方确认回填分支在 UI 上可直接区分，便于展示 human-in-the-loop 闭环。
- 知识库保存成功后显示保存时间，并提供“返回群聊测试”入口。

### 里程碑 C：Demo 稳定性兜底

状态：已完成

- 已保留 AI 异常兜底分支，模型异常时返回 `ai_unavailable` 来源标签。
- `GET /api/knowledge` 返回 `content/updated_at/version`；`PUT /api/knowledge` 可携带 `version`，Demo 阶段先展示更新时间。
- 手机壳视觉仍保持 390px 宽，外层高度改为 `min(800px, calc(100vh - 32px))`，降低小屏和投屏裁切风险。

### 里程碑 D：轻量权限边界与文档包装

状态：已完成

- 管理员私信接口和知识库写接口增加 `X-Demo-Role: admin` 校验。
- 前端请求层统一带当前身份 header，普通用户直接调用管理员写接口会得到 403。
- `architecture.md` 已更新最终数据流、pending 显式关联、来源标签和生产化演进边界。
- 新增 `memory-bank/demo-checklist.md`，对齐评分维度整理 3-5 分钟演示路径。

### 验证记录

- `npm run build`：通过。
- `python -m py_compile main.py core/config.py core/security.py routers/chat.py routers/knowledge.py routers/init.py routers/pending.py services/knowledge_base.py services/pipeline.py state/memory.py`：通过。
- `python -m unittest tests.test_phase3_pipeline tests.test_phase3_chat_route tests.test_phase4_private_intent tests.test_phase4_admin_private_route tests.test_phase6_knowledge_route`：通过，12 个依赖缺失相关用例按原逻辑跳过。
- 完整测试命令包含 `test_phase2_document_parser` 时，本地环境因 `openpyxl==3.0.10` 低于 pandas 要求的 `3.1.0` 报错，未修改业务代码规避该环境问题。

### 2026-04-28 Bug 修复

- 输入框回车发送逻辑已兼容中文输入法 composition 状态：输入法候选确认时不发送，组合完成后再次回车才发送消息。
- 主办方回答待确认问题时，知识库追加内容改为结构化“问题 + 回答”片段，避免只沉淀答案导致后续检索缺少问题上下文。
- 验证：`npm run build` 通过；`python -m py_compile routers/chat.py` 通过；`python -m unittest tests.test_phase4_admin_private_route` 在系统 Python 和上级 `.venv` 中都因缺少 `fastapi` 全部跳过，未形成有效后端回归。

### 2026-04-28 主动 @ 与人工忽略

- 群聊支持参赛者通过 `@小Q` / `@小q` 主动触发小Q处理，前端输入 `@` 时会弹出 `@小Q` 候选并可点击补全。
- 后端识别 @ 小Q 后会去掉 mention 正文并强制处理；若 AI 判断应忽略或 AI 不可用，则转为 pending，保证问题被记录并通知主办方。
- 主办方待确认问题卡片新增“忽略”操作，点击后需在确认弹窗中确认丢弃；确认后 pending 状态变为 `ignored` 并从待确认列表移除。
- 验证：`npm run build` 通过；`python -m py_compile routers/chat.py routers/pending.py routers/init.py services/pipeline.py state/memory.py` 通过；`python -m unittest tests.test_phase3_pipeline tests.test_phase3_chat_route tests.test_pending_route` 通过，5 个 FastAPI 依赖缺失相关用例按原逻辑跳过。

### 2026-04-28 群聊连续提问

- 群聊发送不再被小Q思考状态锁住，参赛者和主办方发送问题后可立即继续输入下一条。
- 前端新增群聊 FIFO 发送队列：每条消息立即显示用户气泡和对应“小Q思考中”占位，后台按发送顺序逐条调用后端并替换对应占位。
- 队列完成后再同步后端快照；同步期间若有新消息入队，会保留本地乐观消息，避免快照覆盖用户刚输入的问题。
- 验证：`npm run build` 通过。

### 2026-04-28 评分说明文档

- 已根据 `standard.md` 的说明文档结构和评分标准，整理作品说明文档。
- 文档覆盖作品基础信息、用户洞察、产品方案、产品架构/功能图、交互流程、创新差异化、AI 原生能力、AI 技术方案、落地可行性、商业化思考和评分标准对齐说明。
- 暂不确定的参赛赛道题目、选手姓名、Demo 链接、正式截图和调研样本已留空。
- 输出文件：`小Q_作品说明文档.docx`。

### 2026-04-28 仅@小Q模式

- 群聊页新增默认关闭的“仅@小Q”开关。
- 开关开启后，未 @ 小Q 的群消息只进入聊天记录，不触发知识库读取、LLM 思考或小Q回复。
- 开关开启后，`@小Q` / `@小q` 消息仍会去掉 mention 正文并按原主动 @ 流程处理。
- 后端 `POST /api/chat/group` 新增 `only_mention_mode` 字段，避免只依赖前端过滤。
- 验证：`npm run build` 通过；`python -m py_compile routers/chat.py` 通过；补齐当前解释器缺失的 `fastapi` 和 `pydantic-settings` 后，`python -m unittest tests.test_phase3_chat_route tests.test_phase3_pipeline` 通过；Playwright 冒烟确认群聊页开关默认关闭、点击后开启，开启时未 @ 消息请求携带 `only_mention_mode=true` 且不显示小Q思考占位。
