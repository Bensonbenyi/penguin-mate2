## 架构说明（截至 2026-04-24，第一阶段完成）

本文描述当前已落地代码结构与每个文件职责，仅覆盖 `plan.md` 第一阶段实现范围。

### 一、整体数据流（当前实现）
1. 前端启动后调用 `GET /api/init` 获取初始化状态。
2. 用户在群聊发送消息时，前端调用 `POST /api/chat/group`。
3. 后端将用户消息写入内存态 `group_messages` 并返回 `user_message`（当前 `xiaoq_reply=null`）。
4. 前端将返回消息追加到本地状态并渲染。
5. 管理员侧可调用 `GET /api/pending` 查看待确认问题（第一阶段通常为空）。

### 二、后端文件职责

#### `backend/main.py`
- FastAPI 入口。
- 创建应用、注册 CORS 中间件、注册路由。
- 在 `startup` 时重置内存运行态，保证“重启即清空”。
- 提供基础健康检查 `/health`。

#### `backend/core/config.py`
- 统一加载环境变量配置。
- 对必填项进行校验与错误包装：
  - `BACKEND_PORT`（1-65535）
  - `CORS_ORIGINS`（至少一个 origin）
  - `ZHIPU_MODEL`（非空，占位用于后续阶段）
- 暴露 `get_settings()` 供应用初始化使用。

#### `backend/state/memory.py`
- 维护运行时内存状态容器 `MemoryState`。
- 定义并注入预设欢迎消息。
- 提供状态快照读取、群消息追加、pending 列表读取能力。
- 统一生成群消息 `uuid4` 与 `HH:mm` 时间戳。

#### `backend/routers/init.py`
- 实现 `GET /api/init`。
- 以响应模型约束返回结构：`group_messages`、`private_messages`、`pending`。

#### `backend/routers/chat.py`
- 实现 `POST /api/chat/group`。
- 校验用户输入，按用户身份映射头像。
- 调用内存态追加群消息并返回标准结构：`user_message` + `xiaoq_reply`（当前为空）。

#### `backend/routers/pending.py`
- 实现 `GET /api/pending`。
- 返回内存中的 `pending` 数组（当前阶段用于打通接口契约）。

#### `backend/requirements.txt`
- 第一阶段后端依赖定义（FastAPI、Uvicorn、Pydantic Settings 等）。

#### `backend/.env.example`
- 环境变量示例模板。
- 标注第一阶段必填项与后续阶段预留项。

#### `backend/data/preset/contest_info.csv`
- 预置示例赛事数据文件。
- 第一阶段尚未入库，仅作为后续 Chroma 导入与联调样本。

#### `backend/core/__init__.py` / `backend/routers/__init__.py` / `backend/state/__init__.py`
- 包初始化文件，确保模块导入路径稳定。

### 三、前端文件职责

#### `frontend/src/main.js`
- Vue 应用入口。
- 挂载 Pinia 与根组件。

#### `frontend/src/App.vue`
- 页面壳层。
- 组织移动端 390x800 容器、顶部身份切换区、会话列表页与聊天页切换。
- 负责初始化加载与发送事件透传。

#### `frontend/src/stores/chat.js`
- 第一阶段核心状态管理（Pinia）：
  - 当前身份（参赛者/主办方）
  - 当前页面（会话列表/聊天页）
  - 当前会话（群聊/私聊）
  - 群聊消息、私信消息、pending
- 封装初始化、切换身份、切换会话、群聊发送动作。
- 维护会话预览文案与第一阶段权限提示。

#### `frontend/src/api/index.js`
- 后端请求封装：`fetchInitData`、`sendGroupMessage`、`fetchPending`。
- 从 `VITE_API_BASE_URL` 读取服务地址。

#### `frontend/src/components/UserSwitcher.vue`
- 顶部身份切换组件（👤参赛者 / 👑主办方）。

#### `frontend/src/components/SessionList.vue`
- 会话列表页组件。
- 渲染群聊与小Q私聊两个入口及最新预览。

#### `frontend/src/components/ChatWindow.vue`
- 聊天页容器组件。
- 包含顶部返回、消息区、输入区组合。

#### `frontend/src/components/MessageBubble.vue`
- 消息气泡组件。
- 根据“自己/他人/小Q”区分基础样式。

#### `frontend/src/components/InputBar.vue`
- 底部输入组件。
- 支持禁用态与发送触发（按钮 / 回车）。

#### `frontend/src/style.css`
- 全局样式与 Tailwind 指令。
- 设置页面背景与应用容器基础视觉。

#### `frontend/index.html`
- Vite HTML 模板，挂载 `#app`。

#### `frontend/package.json`
- 前端依赖与脚本定义（dev/build/preview）。

#### `frontend/vite.config.js`
- Vite 配置（Vue 插件与开发服务器端口）。

#### `frontend/tailwind.config.js` / `frontend/postcss.config.js`
- Tailwind 与 PostCSS 构建配置。

#### `frontend/.env.example`
- 前端环境变量示例（后端地址）。

### 四、阶段边界与后续扩展点
1. 当前未接入任何 AI/RAG 路由分支，`POST /api/chat/group` 仅做消息写入。
2. `ZHIPU_MODEL` 已进入统一配置体系，后续可直接挂接意图分类与问答服务。
3. `backend/data/preset/contest_info.csv` 与 `pending` 接口已预留，后续可无缝进入第二、三、四阶段实现。
