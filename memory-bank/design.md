#  penguin-mate · 技术设计文档 v4.0

---

## 1. 整体架构概览

### 1.1 系统架构

```
┌─────────────────────────────────────────────────────────┐
│                     前端 (Vue3 + Vite)                   │
│                                                         │
│  ┌──────────────┐   ┌─────────────────────────────────┐ │
│  │  用户切换栏   │   │           主内容区               │ │
│  │              │   │  ┌─────────┐  ┌───────────────┐ │ │
│  │  👤 参赛者   │   │  │ 会话列表 │  │   聊天窗口    │ │ │
│  │  👑 主办方   │   │  │         │  │               │ │ │
│  │              │   │  │ 大赛群  │  │ 消息流        │ │ │
│  └──────────────┘   │  │ 小Q私信 │  │ 输入框        │ │ │
│                     │  └─────────┘  └───────────────┘ │ │
│                     └─────────────────────────────────┘ │
│                     知识库编辑器（主办方专属页面）          │
└─────────────────────────────────────────────────────────┘
                            │ HTTP/REST
┌───────────────────────────▼─────────────────────────────┐
│                    后端 (FastAPI)                         │
│                                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │                  API 路由层                       │   │
│  │  /api/chat/group      群聊消息收发               │   │
│  │  /api/chat/private    私信消息收发（含补充信息）  │   │
│  │  /api/pending         待回答问题列表             │   │
│  │  /api/init            初始化数据                 │   │
│  │  /api/knowledge       知识库读写                 │   │
│  └──────────────────────┬──────────────────────────┘   │
│                         │                               │
│  ┌──────────────────────▼──────────────────────────┐   │
│  │                 核心业务逻辑层                     │   │
│  │                                                  │   │
│  │  ┌────────────────────────────────────────────┐  │   │
│  │  │           消息处理流水线                     │  │   │
│  │  │                                            │  │   │
│  │  │  ① 读取 knowledge_base.txt 全文             │  │   │
│  │  │  ② 全文注入 GLM-5.1 System Prompt          │  │   │
│  │  │  ③ GLM 自主决策：ANSWER/PENDING/IGNORE     │  │   │
│  │  │  ④ 根据决策路由                             │  │   │
│  │  └────────────────────────────────────────────┘  │   │
│  │                                                  │   │
│  │  ┌──────────────┐  ┌──────────────────────────┐  │   │
│  │  │  私信解析器   │  │     通知调度器            │  │   │
│  │  │  补充信息识别 │  │  管理员私信推送           │  │   │
│  │  │  文件/文字   │  │  @用户群内回复            │  │   │
│  │  └──────────────┘  └──────────────────────────┘  │   │
│  └──────────────────────┬──────────────────────────┘   │
│                         │                               │
│  ┌──────────────────────▼──────────────────────────┐   │
│  │                    数据层                         │   │
│  │  ┌─────────────────┐   ┌───────────────────────┐ │   │
│  │  │  knowledge_base  │   │   内存状态 (运行时)    │ │   │
│  │  │  .txt（本地文件） │   │   群聊/私信消息记录    │ │   │
│  │  │  （持久化）       │   │   待回答问题队列       │ │   │
│  │  │                 │   │   (关闭后清空)         │ │   │
│  │  └─────────────────┘   └───────────────────────┘ │   │
│  └─────────────────────────────────────────────────┘   │
│                         │                               │
│  ┌──────────────────────▼──────────────────────────┐   │
│  │                  外部 API 层                      │   │
│  │         ┌──────────────────┐                    │   │
│  │         │  智谱 GLM-5.1    │                    │   │
│  │         │  决策/问答生成   │                    │   │
│  │         └──────────────────┘                    │   │
│  └─────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────┘
```

### 1.2 技术栈

| 层级 | 技术 | 选型理由 |
|------|------|----------|
| 前端 | Vue3 + Vite + Tailwind CSS | 状态驱动清晰，组件化适合模拟QQ界面 |
| 后端 | Python + FastAPI | AI/ML生态最佳，异步支持好 |
| 知识库存储 | 本地 TXT 文件 | 零依赖，主办方可直接编辑，无需数据库 |
| 运行时状态 | Python内存字典 | 聊天记录仅存内存，关闭自动清空 |
| 文档解析 | pandas + openpyxl | CSV/XLSX标准解析，稳定可靠 |
| LLM | 智谱 GLM-5.1 | 自主理解知识库文本，无需预设判断规则 |
| 部署 | Railway（后端）+ Vercel（前端）| 免费额度够用，评委可直接访问 |

---

## 2. 核心业务逻辑

### 2.1 群消息处理流水线

```
收到群消息
      │
      ▼
读取 knowledge_base.txt 全量文本
      │
      ▼
构建 LLM 请求：
  System Prompt = 小Q角色说明 + 输出格式要求
  User Prompt   = 【知识库内容】 + 【参赛者消息】
      │
      ▼
GLM-5.1 自主决策（无预设规则）
      │
      ├─→ ANSWER  → 直接返回回答（high/medium/low confidence）
      ├─→ PENDING → 写入 pending，私信通知管理员，群内回"已通知"
      ├─→ IGNORE  → xiaoq_reply=null，前端移除 thinking 气泡
      └─→ 异常    → 返回固定文案"暂时无法回答，请稍后再试"
```

### 2.2 管理员私信处理流水线

```
收到管理员私信
      │
      ▼
GLM 判断私信意图：

① 补充信息类
   "在大赛群补充：报名截止5月1日"
   "在大赛群补充信息" + 附带文件
      │
      ▼
   解析补充内容（文字/CSV 文件）
   追加到 knowledge_base.txt 尾部
   私信回复管理员"已更新知识库～"
   （静默更新，不在群里公告）

② 回答待确认问题类
   管理员直接回复小Q之前推送的问题
      │
      ▼
   追加内容到 knowledge_base.txt
   更新 pending 状态为 answered
   GLM 基于「参赛者原问题 + 主办方补充 + 全量知识」重写答复
   群内 @提问用户 给出重写后的答复
   私信回复管理员"已通知参赛者～"
```

### 2.3 群消息决策 Prompt（System Prompt）

```
你是『小Q』，腾讯PCG AI大赛的官方群助手。
你会收到当前的【知识库内容】和参赛者发送的消息，
请凭借你自己对内容的理解，自主决定最合适的处理方式。

只输出一个 JSON 对象，不要其他任何内容：
{"action":"ANSWER|PENDING|IGNORE","content":"...","confidence":"high|medium|low"}

各字段说明：
- ANSWER：给出回答时使用，content 为回复正文（不超过80字）；
- PENDING：需要主办方确认时使用，content 固定为：这个问题我暂时没有确切答案，已经通知主办方确认，稍后会回复你～；
- IGNORE：无需回复时使用，content 为空字符串；
- confidence 只对 ANSWER 有意义（high/medium/low）。
```

### 2.4 路由执行规则

```
if action == ANSWER:
    直接返回 xiaoq_reply（high/medium/low 都可直接展示）

if action == PENDING:
    写入 pending_questions
    私信管理员待确认问题
    群内回复"这个问题我暂时没有确切答案，已经通知主办方确认，稍后会回复你～"

if action == IGNORE:
    xiaoq_reply = null（前端移除 thinking 气泡）
```

### 2.5 管理员私信推送模板

小Q发给管理员的待确认问题通知：
```
🐧 有个问题需要您确认一下～

参赛者「{username}」问：
「{question}」

我在现有文档里没找到相关信息，
请问您能补充一下吗？直接回复我就好啦！
```

---

## 3. API 接口定义

### GET `/api/init`

**Response：**
```json
{
  "group_messages": [...],
  "private_messages": { "admin_001": [], "user_001": [] },
  "pending": []
}
```

---

### POST `/api/chat/group`

**Request：**
```json
{
  "user_id": "user_001",
  "username": "参赛者",
  "content": "比赛作品提交截止时间是什么时候？"
}
```

**Response（有答案）：**
```json
{
  "user_message": { "...": "消息字段" },
  "xiaoq_reply": {
    "id": "msg_003",
    "username": "小Q",
    "content": "根据大赛规则，作品提交截止时间为5月6日，请注意不要错过！",
    "confidence": "high",
    "has_answer": true
  }
}
```

**Response（转pending）：**
```json
{
  "user_message": { "...": "消息字段" },
  "xiaoq_reply": {
    "id": "msg_005",
    "content": "这个问题我暂时没有确切答案，已经通知主办方确认，稍后会回复你～",
    "confidence": "low",
    "has_answer": false,
    "pending_id": "pq_20260428_001"
  }
}
```

**Response（消息被忽略）：**
```json
{
  "user_message": { "...": "正常记录消息" },
  "xiaoq_reply": null
}
```

---

### POST `/api/chat/private/admin`

**Request（纯文字补充）：**
```json
{ "content": "在大赛群补充：一等奖奖金10000元，二等奖5000元，三等奖2000元。" }
```

**Response（补充信息类）：**
```json
{
  "xiaoq_reply": { "content": "收到！知识库已更新 ✅" },
  "group_notification": null
}
```

---

### GET `/api/knowledge`

**Response：**
```json
{ "content": "这是知识库。\n\n比赛5月6号截止" }
```

---

### PUT `/api/knowledge`

**Request：**
```json
{ "content": "这是知识库。\n\n比赛5月6号截止\n\n奖金：一等奖10000元" }
```

**Response：**
```json
{ "content": "这是知识库。\n\n比赛5月6号截止\n\n奖金：一等奖10000元" }
```

---

### GET `/api/pending`

**Response：**
```json
{
  "pending": [
    {
      "id": "pq_20260428_001",
      "username": "参赛者",
      "question": "奖品是什么？",
      "created_at": "10:25",
      "status": "pending"
    }
  ]
}
```

---

## 4. 数据设计

### 4.1 知识库文件（持久化）

**文件路径：** `backend/data/knowledge_base.txt`

- 纯文本，UTF-8 编码；
- 服务重启后内容保留；
- 主办方可通过前端编辑器直接修改；
- 管理员私信补充时内容追加到文件尾部；
- 全量文本在每次群聊请求时直接注入 LLM prompt。

### 4.2 内存运行时状态（关闭清空）

```python
state = {
    "group_messages": [...],   # 群聊消息流（启动时注入预设欢迎消息）
    "private_messages": {
        "admin_001": [],        # 管理员与小Q私信（双向）
        "user_001": []          # 普通用户（仅存小Q主动推送）
    },
    "pending_questions": []     # 待回答问题队列
}
```

---

## 5. 前端设计

### 5.1 整体布局

```
┌──────────────────────────────────────────────────────────┐
│  [ 👤 参赛者 ]  [ 👑 主办方 ]        ← 顶部用户切换栏    │
├──────────────────────────────────────────────────────────┤
│  ┌──────────────┐  ┌──────────────────────────────────┐  │
│  │   会话列表    │  │           聊天窗口                │  │
│  │              │  │  顶部栏：群名 / 对方昵称  [📎][📝]│  │
│  │  🏆 大赛群   │  ├──────────────────────────────────┤  │
│  │  🐧 小Q      │  │           消息流区域               │  │
│  └──────────────┘  ├──────────────────────────────────┤  │
│                    │  [ 输入消息...  ]        [发送]   │  │
│                    └──────────────────────────────────┘  │
└──────────────────────────────────────────────────────────┘
整体宽度：390px（手机屏幕宽度），居中展示

主办方群聊界面右上角按钮：
  📎 补充信息（打开补充信息侧边栏）
  📝 知识库（跳转至知识库编辑器页面）
```

### 5.2 视图状态

App.vue 维护三种视图：
- `sessions`：左侧会话列表 + 右侧知识库面板；
- `chat`：进入某个会话的聊天窗口；
- `knowledge-editor`：主办方全屏知识库编辑器。

### 5.3 知识库编辑器

- 仅在主办方身份下可见入口；
- 进入后展示全量 TXT 内容，可自由编辑；
- 点击"更新"调用 `PUT /api/knowledge`，成功后返回聊天界面；
- 保存状态（保存中.../错误提示）由父组件通过 props 传入。

---

## 6. 项目结构

```
penguin-mate2/
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── UserSwitcher.vue        # 顶部用户切换
│   │   │   ├── SessionList.vue         # 左侧会话列表
│   │   │   ├── ChatWindow.vue          # 聊天窗口（群聊/私信复用）
│   │   │   ├── MessageBubble.vue       # 消息气泡组件
│   │   │   ├── InputBar.vue            # 底部输入框
│   │   │   ├── KnowledgePanel.vue      # 知识库内容展示面板
│   │   │   ├── KnowledgeEditor.vue     # 主办方知识库全屏编辑器
│   │   │   └── SupplementPanel.vue     # 管理员补充信息侧边栏
│   │   ├── stores/
│   │   │   └── chat.js                 # Pinia 状态管理
│   │   ├── api/
│   │   │   └── index.js                # API 请求封装
│   │   ├── App.vue
│   │   └── main.js
│   ├── package.json
│   └── vite.config.js
│
├── backend/
│   ├── main.py                         # 入口，启动初始化
│   ├── core/
│   │   └── config.py                   # 环境变量读取与路径解析
│   ├── routers/
│   │   ├── chat.py                     # 群聊/私信接口
│   │   ├── pending.py                  # 待回答问题接口
│   │   ├── init.py                     # 初始化数据接口
│   │   └── knowledge.py                # 知识库读写接口
│   ├── services/
│   │   ├── knowledge_base.py           # TXT 文件读写（get_text/set_text）
│   │   ├── pipeline.py                 # 群消息处理主流水线
│   │   ├── intent.py                   # 私信意图分类（SUPPLEMENT/ANSWER/OTHER）
│   │   ├── llm.py                      # GLM-5.1 决策与回答生成
│   │   ├── document_parser.py          # CSV/XLSX 解析
│   │   ├── notifier.py                 # 群内通知/私信推送模板
│   │   └── runtime.py                  # 服务容器初始化/获取/重置
│   ├── state/
│   │   └── memory.py                   # 运行时内存状态
│   ├── tests/
│   │   ├── test_phase2_document_parser.py
│   │   ├── test_phase3_pipeline.py
│   │   ├── test_phase3_chat_route.py
│   │   ├── test_phase4_private_intent.py
│   │   ├── test_phase4_admin_private_route.py
│   │   └── test_phase6_knowledge_route.py
│   ├── data/
│   │   └── knowledge_base.txt          # 知识库持久化文件
│   ├── requirements.txt
│   └── .env
│
└── memory-bank/
    ├── architecture.md
    ├── design.md
    ├── plan.md
    └── progress.md
```

---

## 7. 环境配置

### `.env`

```bash
# 服务配置
BACKEND_PORT=8000
CORS_ORIGINS=http://localhost:5173

# 智谱GLM
ZHIPU_API_KEY=your_zhipu_api_key
ZHIPU_MODEL=glm-5.1

# 知识库文件路径（相对于 backend 目录）
KNOWLEDGE_BASE_FILE=data/knowledge_base.txt
```

### `requirements.txt`（关键依赖）

```
fastapi
uvicorn
python-multipart
pandas
openpyxl
zhipuai
python-dotenv
```

---

## 8. 启动初始化流程

```
服务启动
    │
    ▼
① 初始化服务容器（KnowledgeBase、LLM providers）
    ├── knowledge_base.txt 已存在 → 直接使用
    └── 不存在 → 自动创建空文件（write_text 时 parent.mkdir）
    │
    ▼
② 初始化内存 state{}
   注入预设群消息（主办方欢迎语）
    │
    ▼
③ 服务就绪
```

---

## 9. 部署方案

| 服务 | 平台 | 配置 |
|------|------|------|
| 后端 | Railway | 挂载 Volume 持久化 `data/` 目录 |
| 前端 | Vercel | 配置 `VITE_API_BASE_URL` 指向 Railway 地址 |

---

## 10. Demo 演示脚本

第一段：参赛者视角（约2分钟）

1. 切换到「参赛者」身份，进入大赛群；
2. 输入「比赛什么时候截止？」→ 小Q thinking → 准确回复（知识库有答案）；
3. 输入「今天天气怎么样？」→ 小Q无回应（模型自主判断无关内容，静默忽略）；
4. 输入「奖品是什么？」→ 小Q thinking → 回复"暂时没有确切答案，已通知主办方"。

第二段：主办方视角（约2分钟）

1. 切换到「主办方」身份，进入小Q私信；
2. 看到小Q推送的待确认问题，直接回复答案；
3. 小Q回复"已更新，已通知参赛者"；
4. 切回群聊，展示小Q在群内回复参赛者。

第三段：知识库编辑（约1分钟）

1. 点击群聊界面右上角「📝 知识库」按钮；
2. 进入全屏编辑器，直接修改知识库内容；
3. 点击"更新"保存，返回聊天界面；
4. 再次提问，展示新内容已生效。
