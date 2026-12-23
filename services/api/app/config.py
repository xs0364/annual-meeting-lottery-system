import os
import socket
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "nianhui.db"


def _lan_ip() -> str:
    """Pick the venue/office LAN address, skipping proxy TUN, WSL and VirtualBox host-only NICs."""
    skip = ("127.", "169.254.", "198.18.", "198.19.", "192.168.56.")
    # 优先用默认路由所在网卡的真实地址（切换 WiFi 后立即反映，不依赖主机名解析缓存）
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            probe.connect(("8.8.8.8", 80))
            ip = probe.getsockname()[0]
        finally:
            probe.close()
        if ip and not ip.startswith(skip):
            return ip
    except OSError:
        pass
    try:
        infos = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
        ips: list[str] = []
        for info in infos:
            ip = info[4][0]
            if ip not in ips:
                ips.append(ip)
        usable = [ip for ip in ips if not ip.startswith(skip)]
        for prefix in ("192.168.", "10.", "172."):
            for ip in usable:
                if ip.startswith(prefix):
                    return ip
    except OSError:
        pass
    return "127.0.0.1"


def h5_base_url() -> str:
    """二维码/H5 地址每次实时计算，切换 WiFi 后刷新页面即可拿到新 IP，无需重启后端。"""
    override = os.getenv("H5_BASE_URL")
    if override:
        return override
    return f"http://{_lan_ip()}:{H5_PORT}"


EVENT_CODE = os.getenv("EVENT_CODE", "NH2027")
H5_PORT = int(os.getenv("H5_PORT", "15174"))
H5_BASE_URL = h5_base_url()

EVENT = {
    "code": EVENT_CODE,
    "name": os.getenv("EVENT_NAME", "2027 企业年会"),
    "companyName": os.getenv("COMPANY_NAME", "示例科技有限公司"),
    "slogans": ["祥羊献瑞", "灵羊启运", "羊气冲天"],
    "theme": os.getenv("EVENT_THEME", "丁未羊年"),
    "date": os.getenv("EVENT_DATE", "2027-01-23"),
}

# 预置国风小羊头像：色板由前后端共用，后续替换为插画素材时只改 key 映射
AVATARS = [
    {"key": "fuxi", "char": "福", "name": "福羊", "c1": "#a3231f", "c2": "#e8b45a"},
    {"key": "luxi", "char": "禄", "name": "禄羊", "c1": "#1f6f5c", "c2": "#d9b46c"},
    {"key": "shouxi", "char": "寿", "name": "寿羊", "c1": "#7a4e9e", "c2": "#e8c46a"},
    {"key": "xixi", "char": "喜", "name": "喜羊", "c1": "#b03a48", "c2": "#f0c987"},
    {"key": "caixi", "char": "财", "name": "财羊", "c1": "#a9761f", "c2": "#f2d49b"},
    {"key": "anxi", "char": "安", "name": "安羊", "c1": "#35607a", "c2": "#d9b46c"},
    {"key": "shunxi", "char": "顺", "name": "顺羊", "c1": "#4e7a63", "c2": "#ebcb86"},
    {"key": "wangxi", "char": "旺", "name": "旺羊", "c1": "#b5522b", "c2": "#f2c879"},
    {"key": "xiangxi", "char": "祥", "name": "祥羊", "c1": "#8e2a24", "c2": "#e8c46a"},
    {"key": "ruixi", "char": "瑞", "name": "瑞羊", "c1": "#6b4c8a", "c2": "#ebcb86"},
    {"key": "chunxi", "char": "春", "name": "春羊", "c1": "#557a46", "c2": "#f0d49a"},
    {"key": "nianxi", "char": "年", "name": "年羊", "c1": "#9d211c", "c2": "#f5d9a0"},
]

DEPTS = ["行政部", "财务部", "运营部", "市场部", "操作部", "销售部", "技术部"]

# 主持人 / 颁奖嘉宾对应的员工 ID（默认 host / presenter，可在导入花名册时使用这两个 ID，或用环境变量覆盖）
HOST_EMPLOYEE_IDS = {
    "host": os.getenv("HOST_ID", "host"),
    "presenter": os.getenv("PRESENTER_ID", "presenter"),
}
HOST_NAMES = {
    "host": os.getenv("HOST_NAME", "HOST"),
    "presenter": os.getenv("PRESENTER_NAME", "GUEST"),
}

# 抽奖短名：多词英文名取第一个单词大写，可在此按需配置别名（如 {"Zhang San": "ZHANG"}）
LOTTERY_ALIASES: dict[str, str] = {}

# 可签到、可参赛，但不参与任何奖品抽奖的人员（按工号小写 / 英文名 / 抽奖短名 / 中文名匹配）
# 默认排除主持人和颁奖嘉宾；可用环境变量 LOTTERY_EXCLUDED 追加逗号分隔的 ID 或姓名
LOTTERY_EXCLUDED = (
    {v.lower() for v in HOST_EMPLOYEE_IDS.values()}
    | {v.lower() for v in HOST_NAMES.values()}
    | {x.strip().lower() for x in os.getenv("LOTTERY_EXCLUDED", "").split(",") if x.strip()}
)


# 特等奖展示名补姓氏：抽奖短名只有 3 个字母时，可在特等奖环节补上姓氏拼音（按员工 ID 小写映射，
# 例如 {"alex": "LI"} 显示为 "ALEX LI"），保证字母数 ≥ 4、四种揭晓特效全部出现。
# 仅用于特等奖大屏揭晓、结算页和本人手机中奖页，不改签到名单、其他奖项或导出记录。
SPECIAL_SURNAME_BY_EMPLOYEE: dict[str, str] = {}


def special_display_name(employee_id: str, lottery: str) -> str:
    """特等奖显示名：抽奖短名为 3 个字母时补上姓氏，如 ALEX -> ALEX LI；其他名字原样返回。"""
    name = (lottery or "").strip()
    if len(name) != 3:
        return name
    surname = SPECIAL_SURNAME_BY_EMPLOYEE.get((employee_id or "").strip().lower(), "")
    return f"{name} {surname}" if surname else name


def lottery_name(english_name: str) -> str:
    name = (english_name or "").strip()
    if name in LOTTERY_ALIASES:
        return LOTTERY_ALIASES[name]
    return name.split()[0].upper() if name else ""


PRIZES = [
    {
        "key": "special",
        "name": "特等奖",
        "count": 1,
        "method": "letters",
        "items": [
            {"name": "大疆 Pocket 4", "qty": 1, "price": 2900},
        ],
    },
    {
        "key": "first",
        "name": "一等奖",
        "count": 4,
        "method": "connect",
        "items": [
            {"name": "Apple Watch SE 3", "qty": 1, "price": 1700},
            {"name": "美的扫地机器人", "qty": 1, "price": 1100},
            {"name": "小米内衣洗衣机", "qty": 1, "price": 1200},
            {"name": "马歇尔 WILLEN II 蓝牙音箱", "qty": 1, "price": 950},
        ],
    },
    {
        "key": "second",
        "name": "二等奖",
        "count": 8,
        "method": "reels",
        "items": [
            {"name": "富士 mini13 拍立得（套餐3）", "qty": 1, "price": 800},
            {"name": "华为 WATCH FIT 5", "qty": 1, "price": 810},
            {"name": "小米智能除湿机", "qty": 2, "price": 690},
            {"name": "徕芬吹风机 Swift4", "qty": 2, "price": 580},
            {"name": "小米 BUDS 6", "qty": 2, "price": 500},
        ],
    },
    {
        "key": "third",
        "name": "三等奖",
        "count": 22,
        "method": "race",
        "items": [
            {"name": "Lululemon 健身包", "qty": 1, "price": 0, "sponsored": True},
            {"name": "机械键盘 VGN V98PRO V4", "qty": 3, "price": 400},
            {"name": "米家制冰机", "qty": 3, "price": 380},
            {"name": "米家胶囊咖啡机", "qty": 3, "price": 410},
            {"name": "图拉斯充电宝（小贝壳款）", "qty": 3, "price": 360},
            {"name": "华为手环 11 PRO", "qty": 3, "price": 300},
            {"name": "徕芬扫振电动牙刷 SE", "qty": 3, "price": 230},
            {"name": "米家除螨仪 2", "qty": 3, "price": 190},
        ],
    },
    {
        "key": "lucky",
        "name": "幸运奖",
        "count": 0,  # 阳光普照：数量动态 = 尚未中奖的人数（见 lottery._lucky_effective_count）
        "method": "sunshine",
        "items": [
            {"name": "便携小风扇", "qty": 35, "price": 70},
        ],
    },
]

# 开奖顺序：二等奖 → 一等奖 → 三等奖 → 特等奖 → 幸运奖
PRIZES.sort(key=lambda p: ["second", "first", "third", "special", "lucky"].index(p["key"]))

BOT_NAMES = [
    "云朵", "咩咩", "青草", "铃铛", "福宝", "元宝",
    "小满", "初一", "谷雨", "春分", "月牙", "铜钱",
]
