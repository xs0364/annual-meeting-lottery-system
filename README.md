# 企业年会抽奖系统 · 祥羊献瑞

一套可直接用于企业年会的互动抽奖系统，包含 **大屏端**、**手机 H5 端**、**总控台** 与 **FastAPI 后端**。  
界面采用 2027 丁未羊年红金国风主题，支持多轮抽奖、现场签到墙、弹幕互动、小游戏与中奖者手机端全屏通知。

> 本仓库为开源通用版本：**不包含任何真实员工信息、公司名称或公司 Logo**。默认公司名、活动名、人员名单均为占位示例，可在配置或环境变量中替换为你自己的内容。

## 功能特性

- **大屏端（`apps/screen`，Vue 3 + Vite）**：1920×1080 自适应大屏，签到墙、动态弹幕、小羊赛跑、多轮抽奖动画、中奖庆祝与特等奖结算画面。
- **手机 H5 端（`apps/h5`，Vue 3 + Vite）**：扫码签到、选择小羊形象、发弹幕、查看中奖结果、中奖全屏通知。
- **总控台（`/control`）**：现场模式 / 测试沙盒切换、环节切换、后台补签与指定签到、抽奖开始与揭晓、中奖名单导出。
- **后端（`services/api`，FastAPI + SQLite + WebSocket）**：实时消息广播、加密随机抽奖、名单与中奖记录持久化、现场 / 测试双环境隔离。
- **五档奖项与多种开奖玩法**：
  - 二等奖：双列滚动 · 现抽现开 · 小羊捣乱演出
  - 一等奖：先连线后开盒 · 刮奖揭晓
  - 三等奖：小羊赛跑 · 动态前十榜单 · 观赛区助威
  - 特等奖：字母逐步揭晓 —— 4 种特效（假蓄力 → 钥匙开宝箱 → 羊羊福气洞 → 三只小羊背字乱窜，每关开始前有「待开始」画面由主持人点击/空格触发）；第 3 个字母后插入「2027 羊门」环节（主持人敲三下门 → 白色光晕 → 播放可选宣传片 → 过渡回归）；所有中奖字母与 3 个干扰字母落入右侧字母篮物理堆叠；第 2 关新增一只小羊叼走干扰字母，第 4 关三只小羊 15 秒内抓完（背上字母抓住才显示，未抓住的小羊原地停 1.5 秒后自动送篮子）；排序小羊按「中奖字母顺序正确 + 3 个干扰字母随机插入」排成一行，每隔 2.5 秒把中奖字母整块高亮成金色块，全部高亮后干扰字母淡出、中奖字母跃到屏幕正中，再进入特等奖结算画面。支持在 `config.py` 的 `SPECIAL_SURNAME_BY_EMPLOYEE` 配置「3 字母短名在特等奖环节补姓氏」（默认空表），保证四种特效全部出现。
  - 幸运奖：阳光普照 · 未中奖同事人人有份

## 目录结构

```text
.
├─ apps/
│  ├─ screen/        # 大屏端（Vue 3 + Vite）
│  └─ h5/            # 手机 H5 端（Vue 3 + Vite）
├─ services/
│  └─ api/
│     ├─ app/        # FastAPI 服务、抽奖逻辑、数据库、配置
│     ├─ scripts/    # 花名册导入脚本
│     ├─ data/       # 运行时数据（名单 / SQLite，已加入 .gitignore）
│     └─ requirements.txt
├─ package.json      # npm workspaces 脚本
├─ start-prod.bat    # Windows 生产预览启动脚本
└─ LICENSE
```

## 快速开始

### 环境要求

- Node.js 18+
- Python 3.10+

### 1. 安装依赖

```bash
npm install
python -m venv services/api/.venv
# Windows
services/api/.venv/Scripts/pip install -r services/api/requirements.txt
# macOS / Linux
# source services/api/.venv/bin/activate && pip install -r services/api/requirements.txt
```

### 2. 准备名单

仓库自带一份**虚构示例名单** `services/api/data/employees.example.json`，复制后即可本地体验：

```bash
cp services/api/data/employees.example.json services/api/data/employees.json
# Windows: copy services\api\data\employees.example.json services\api\data\employees.json
```

也可以从 Excel 花名册导入（`.xls`，列顺序：办公地、部门、组别、岗位、英文名、中文名、邮箱、电话、备注；邮箱和电话会被丢弃）：

```bash
services/api/.venv/Scripts/python services/api/scripts/import_roster.py "path/to/roster.xls"
```

导入生成的 `services/api/data/employees.json` 与数据库文件均已加入 `.gitignore`，不会被提交到仓库。  
如需在总控台显示主持人 / 颁奖嘉宾头像与姓名，可在名单中加入员工 ID 为 `host`、`presenter` 的两条记录；也可通过环境变量修改这两个 ID。

### 3. 启动开发环境

分别在三个终端运行：

```bash
npm run dev:api      # 后端 http://localhost:18100
npm run dev:screen   # 大屏 http://localhost:15173
npm run dev:h5       # 手机端 http://localhost:15174
```

访问地址：

- 大屏：`http://localhost:15173/`
- 总控台：`http://localhost:15173/control`
- 手机端：`http://localhost:15174/?e=NH2027`（活动代码默认 `NH2027`）

> 局域网其它设备访问时，把 `localhost` 换成电脑的局域网 IP；H5 配置中的地址可参考 README 下方环境变量。

### 4. 生产构建与预览

```bash
npm run build
npm run preview:screen   # http://localhost:15173
npm run preview:h5       # http://localhost:15174
```

Windows 下也可以运行 `start-prod.bat` 一次性启动 API、大屏与手机端预览。

## 配置说明

主要配置位于 `services/api/app/config.py`，支持以下环境变量覆盖：

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `EVENT_CODE` | `NH2027` | 活动代码，测试沙盒自动使用 `${EVENT_CODE}_TEST` |
| `COMPANY_NAME` | `示例科技有限公司` | 顶栏 / 手机端显示的公司名称 |
| `EVENT_NAME` | `2027 企业年会` | 活动名称 |
| `EVENT_THEME` | `丁未羊年` | 活动主题 |
| `EVENT_DATE` | `2027-01-23` | 活动日期 |
| `HOST_ID` / `PRESENTER_ID` | `host` / `presenter` | 主持人 / 颁奖嘉宾在花名册中的员工 ID |
| `HOST_NAME` / `PRESENTER_NAME` | `HOST` / `GUEST` | 未匹配到名单时的主持人 / 颁奖嘉宾显示名 |
| `LOTTERY_EXCLUDED` | 空 | 不参与抽奖的额外人员（逗号分隔，支持工号 / 英文名 / 中文名） |
| `H5_PORT` / `H5_BASE_URL` | `15174` / 自动局域网地址 | 手机端端口与二维码地址 |

奖项、数量、奖品清单、头像与小羊主题色也都在 `services/api/app/config.py` 中调整，可直接改成自己的年会奖品。

### 特等奖可选媒体素材

以下素材**不在仓库中提供**（体积较大或涉及第三方版权），需要时自行放入 `apps/screen/public/media/`：

| 文件 | 用途 | 缺失时行为 |
| --- | --- | --- |
| `pocket4_promo_last14s.mp4` | 「2027 羊门」敲三下门后播放的宣传片（建议 1920×1080，约 14 秒，带声音） | 羊门环节自动跳过视频，白场过渡后继续第 4 关 |
| `pocket4_product.png` | 特等奖结算画面奖品牌匾右侧的产品图片（建议透明底 PNG） | 图片自动隐藏，仅显示文字奖品 |

如需调整特等奖短名补姓氏映射，编辑 `services/api/app/config.py` 中的 `SPECIAL_SURNAME_BY_EMPLOYEE = {"<员工ID小写>": "<姓氏拼音大写>"}` 即可（只影响特等奖大屏揭晓/结算与本人手机中奖页，不改签到名单、其他奖项或导出记录）。

## 数据与隐私

以下文件属于运行时私有数据，已在 `.gitignore` 中忽略：

- `services/api/data/employees.json`：真实员工花名册
- `services/api/data/*.db`：SQLite 数据库（签到与中奖记录）
- `*.log`、`.env`、`.cache/`

请不要把真实员工名单、中奖记录或公司资料提交到公开仓库；部署到自己的服务器后，只在本机 / 内网保留这些文件即可。

## License

[MIT](./LICENSE)
