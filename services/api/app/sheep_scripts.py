"""三等奖「小羊送礼」人设脚本库。

22 位中奖人对应 22 件奖品，共 20 套脚本（充电宝 3 位共用 1 套三人同台脚本）：
- 爱拒绝的 3 套：2 套拒 1 次 + 1 套拒 2 次
- 直接送 10 套（9 套单人 + 1 套充电宝三人同台）
- 其他 7 套：各有 1 个诱饵被挡掉

每行台词：
  who    : 'sheep'（小羊）/ 'winner'（中奖人）/ 'all'（三人同台时三人齐答）
  sheep  : 第几只羊（1/2/3），默认 1
  slot   : 三人同台脚本中对应第几位中奖人（0/1/2）
  gift   : 这一句正在递出的奖品名（用于舞台上的礼物卡）
  decoy  : True 表示这是诱饵（纯演出道具，不扣库存、不落库）
  accept : True 表示中奖人收下（触发真奖品锁定/高亮）
"""


def _line(who: str, text: str, **kw) -> dict:
    d: dict = {"who": who, "text": text}
    d.update(kw)
    return d


SHEEP_SCRIPTS: list[dict] = [
    # ---------------- A. 爱拒绝的（3 套） ----------------
    {
        "id": "refuse1_keyboard",
        "persona": "爱拒绝的·假客气",
        "kind": "refuse",
        "prize": "机械键盘 VGN V98PRO V4",
        "count": 1,
        "refuse": 1,
        "decoys": ["米家制冰机"],
        "lines": [
            _line("sheep", "咩～这位同学，爱喝冰的吗？送你一台制冰机，羊年快乐，不用感谢！", sheep=1, gift="米家制冰机", decoy=True),
            _line("winner", "不要不要，冰块太凉啦。"),
            _line("sheep", "真的不要？夏天加冰快乐水哦～", sheep=1),
            _line("winner", "不要不要，我只要键盘！"),
            _line("sheep", "咩！那就送你个键盘，敲起来哒哒响，羊年快乐！", sheep=2, gift="机械键盘 VGN V98PRO V4"),
            _line("winner", "这个我要！", accept=True),
        ],
    },
    {
        "id": "refuse1_mite",
        "persona": "爱拒绝的·真不要",
        "kind": "refuse",
        "prize": "米家除螨仪 2",
        "count": 1,
        "refuse": 1,
        "decoys": ["机械键盘 VGN V98PRO V4"],
        "lines": [
            _line("sheep", "咩～送你个机械键盘！", sheep=1, gift="机械键盘 VGN V98PRO V4", decoy=True),
            _line("winner", "键帽缝里容易藏灰，我过敏，不敢要。"),
            _line("sheep", "咩～那这台米家除螨仪 2，专治灰尘螨虫，放心！", sheep=2, gift="米家除螨仪 2"),
            _line("winner", "这个我需要，收下！", accept=True),
        ],
    },
    {
        "id": "refuse2_icemaker",
        "persona": "爱拒绝的·坚持到底",
        "kind": "refuse",
        "prize": "米家制冰机",
        "count": 1,
        "refuse": 2,
        "decoys": ["米家除螨仪 2", "徕芬扫振电动牙刷 SE"],
        "lines": [
            _line("sheep", "咩～送你台除螨仪，除螨又除灰？", sheep=1, gift="米家除螨仪 2", decoy=True),
            _line("winner", "不要不要，太麻烦。"),
            _line("sheep", "那……电动牙刷呢？牙齿白白亮亮！", sheep=2, gift="徕芬扫振电动牙刷 SE", decoy=True),
            _line("winner", "也不要也不要，我刷牙很快的。"),
            _line("sheep", "咩……那到底要什么呀？", sheep=1),
            _line("winner", "夏天快到了……有没有更冰爽的？"),
            _line("sheep", "咩！那这台制冰机你一定喜欢，冰咖啡冰可乐管够，羊年快乐！", sheep=3, gift="米家制冰机"),
            _line("winner", "嘿嘿，这个我要了！", accept=True),
        ],
    },
    # ---------------- B. 直接送（9 套单人 + 1 套三人同台） ----------------
    {
        "id": "direct_fitness",
        "persona": "爱锻炼的",
        "kind": "direct",
        "prize": "Lululemon 健身包",
        "count": 1,
        "decoys": [],
        "lines": [
            _line("sheep", "咩～爱健身吗？送你个健身包，羊年快乐，不用感谢！", sheep=1, gift="Lululemon 健身包"),
            _line("winner", "爱！这就背上！", accept=True),
        ],
    },
    {
        "id": "direct_keyboard",
        "persona": "键盘侠",
        "kind": "direct",
        "prize": "机械键盘 VGN V98PRO V4",
        "count": 1,
        "decoys": [],
        "lines": [
            _line("sheep", "咩～手速这么快，送你个机械键盘 VGN V98PRO V4！", sheep=1, gift="机械键盘 VGN V98PRO V4"),
            _line("winner", "哒哒哒——正好配我！"),
            _line("sheep", "码字打游戏都带风～羊年快乐！", sheep=1),
            _line("winner", "收下了！", accept=True),
        ],
    },
    {
        "id": "direct_icemaker",
        "persona": "爱冰饮的",
        "kind": "direct",
        "prize": "米家制冰机",
        "count": 1,
        "decoys": [],
        "lines": [
            _line("sheep", "咩～爱喝冰的吗？送你台米家制冰机，冰美式冰阔落自由！", sheep=1, gift="米家制冰机"),
            _line("winner", "爱！可我一天要喝三杯冰的哦？"),
            _line("sheep", "咩咩，管够！羊年快乐！", sheep=1),
            _line("winner", "夏天就靠它了，收下！", accept=True),
        ],
    },
    {
        "id": "direct_coffee",
        "persona": "早八咖啡党",
        "kind": "direct",
        "prize": "米家胶囊咖啡机",
        "count": 1,
        "decoys": [],
        "lines": [
            _line("sheep", "咩～早八困不困？送你台米家胶囊咖啡机，一杯回魂！", sheep=1, gift="米家胶囊咖啡机"),
            _line("winner", "太需要了，收下！", accept=True),
        ],
    },
    {
        "id": "direct_band_sport",
        "persona": "爱运动的",
        "kind": "direct",
        "prize": "华为手环 11 PRO",
        "count": 1,
        "decoys": [],
        "lines": [
            _line("sheep", "咩～爱运动吗？送你个华为手环 11 PRO！", sheep=1, gift="华为手环 11 PRO"),
            _line("winner", "爱！每天五公里！"),
            _line("sheep", "心率、步数、睡眠全记录～", sheep=1),
            _line("winner", "那我跑完步它能提醒我喝水吗？"),
            _line("sheep", "咩～闹钟一响就提醒，羊年快乐！", sheep=1),
            _line("winner", "这就戴上！", accept=True),
        ],
    },
    {
        "id": "direct_toothbrush_smile",
        "persona": "爱笑的",
        "kind": "direct",
        "prize": "徕芬扫振电动牙刷 SE",
        "count": 1,
        "decoys": [],
        "lines": [
            _line("sheep", "咩～笑得这么好看，送你支徕芬扫振电动牙刷 SE，牙齿更白笑得更亮！", sheep=1, gift="徕芬扫振电动牙刷 SE"),
            _line("winner", "哈哈，收下啦！", accept=True),
        ],
    },
    {
        "id": "direct_toothbrush_sweet",
        "persona": "爱吃甜食的",
        "kind": "direct",
        "prize": "徕芬扫振电动牙刷 SE",
        "count": 1,
        "decoys": [],
        "lines": [
            _line("sheep", "咩～看你嘴角还沾着糖霜，爱吃甜的？", sheep=1),
            _line("winner", "被你发现了……"),
            _line("sheep", "送你支徕芬扫振电动牙刷 SE，甜归甜，牙要护好！", sheep=1, gift="徕芬扫振电动牙刷 SE"),
            _line("winner", "说得对，收下！", accept=True),
        ],
    },
    {
        "id": "direct_mite_clean",
        "persona": "爱干净的",
        "kind": "direct",
        "prize": "米家除螨仪 2",
        "count": 1,
        "decoys": [],
        "lines": [
            _line("sheep", "咩～爱干净吗？送你台米家除螨仪 2！", sheep=1, gift="米家除螨仪 2"),
            _line("winner", "爱！可我家床单两周才洗一次耶。"),
            _line("sheep", "两周？那更要有它了，吸一吸清清爽爽，羊年快乐！", sheep=1),
            _line("winner", "太好了，收下！", accept=True),
        ],
    },
    {
        "id": "direct_band_health",
        "persona": "养生达人",
        "kind": "direct",
        "prize": "华为手环 11 PRO",
        "count": 1,
        "decoys": [],
        "lines": [
            _line("sheep", "咩～养生达人，送你个华为手环 11 PRO！", sheep=1, gift="华为手环 11 PRO"),
            _line("winner", "能看睡眠吗？我昨晚只睡了五个钟。"),
            _line("sheep", "睡眠、心率、血氧都盯着，今晚早点睡～", sheep=1),
            _line("winner", "贴心，收下了！", accept=True),
        ],
    },
    {
        "id": "trio_powerbank",
        "persona": "充电宝·一羊问三人答",
        "kind": "trio",
        "prize": "图拉斯充电宝（小贝壳款）",
        "count": 3,
        "decoys": [],
        "lines": [
            _line("sheep", "咩～图拉斯小贝壳充电宝，好看又顶用，谁要呀？", sheep=1, gift="图拉斯充电宝（小贝壳款）"),
            _line("winner", "我要！手机天天没电！", slot=0),
            _line("winner", "我也要！小贝壳太好看了！", slot=1),
            _line("winner", "还有我！算我一个，答应！", slot=2),
            _line("sheep", "咩咩咩～三位都有份，羊年快乐！", sheep=1),
            _line("all", "谢谢羊！", accept=True),
        ],
    },
    # ---------------- C. 其他（7 套，各 1 个诱饵被挡掉） ----------------
    {
        "id": "other_coffee_helpful",
        "persona": "乐于助人的",
        "kind": "other",
        "prize": "米家胶囊咖啡机",
        "count": 1,
        "decoys": ["米家除螨仪 2"],
        "lines": [
            _line("sheep", "咩～送你台除螨仪吧，不用感谢！", sheep=1, gift="米家除螨仪 2", decoy=True),
            _line("winner", "给更需要的人吧，我帮您问问别人～"),
            _line("sheep", "咩？那……你帮了我，我也得谢谢你呀。", sheep=1),
            _line("winner", "不用不用，举手之劳。"),
            _line("sheep", "咩咩，你人真好！这杯必须你喝，送你台胶囊咖啡机！", sheep=2, gift="米家胶囊咖啡机"),
            _line("winner", "真的给我的？"),
            _line("sheep", "咩！羊年快乐！", sheep=2),
            _line("winner", "那我就不客气啦！", accept=True),
        ],
    },
    {
        "id": "other_keyboard_ignore",
        "persona": "装没听见的",
        "kind": "other",
        "prize": "机械键盘 VGN V98PRO V4",
        "count": 1,
        "decoys": ["米家除螨仪 2"],
        "lines": [
            _line("sheep", "咩～送你台除螨仪！", sheep=1, gift="米家除螨仪 2", decoy=True),
            _line("winner", "……（装作没听见，继续低头看手机）"),
            _line("sheep", "咩咩咩！那这个机械键盘呢？", sheep=2, gift="机械键盘 VGN V98PRO V4"),
            _line("winner", "嗯？键盘！听见了听见了，收下！", accept=True),
        ],
    },
    {
        "id": "other_icemaker_bargain",
        "persona": "爱砍价的",
        "kind": "other",
        "prize": "米家制冰机",
        "count": 1,
        "decoys": ["米家胶囊咖啡机"],
        "lines": [
            _line("sheep", "咩～送你台胶囊咖啡机！", sheep=1, gift="米家胶囊咖啡机", decoy=True),
            _line("winner", "能换一个吗？"),
            _line("sheep", "咩？送的东西还要还价呀？", sheep=1),
            _line("winner", "有没有更冰爽的？最好能砍个价。"),
            _line("sheep", "咩！换！送你台米家制冰机，够冰爽了吧，不用钱！", sheep=2, gift="米家制冰机"),
            _line("winner", "成交！", accept=True),
        ],
    },
    {
        "id": "other_coffee_slow",
        "persona": "慢半拍的",
        "kind": "other",
        "prize": "米家胶囊咖啡机",
        "count": 1,
        "decoys": ["徕芬扫振电动牙刷 SE"],
        "lines": [
            _line("sheep", "咩～送你支电动牙刷……", sheep=1, gift="徕芬扫振电动牙刷 SE", decoy=True),
            _line("winner", "啊？什么？"),
            _line("sheep", "咩～那换这个，胶囊咖啡机，慢慢想～", sheep=2, gift="米家胶囊咖啡机"),
            _line("winner", "哦！咖啡机！这个好，收下！", accept=True),
        ],
    },
    {
        "id": "other_band_vain",
        "persona": "爱臭美的",
        "kind": "other",
        "prize": "华为手环 11 PRO",
        "count": 1,
        "decoys": ["徕芬扫振电动牙刷 SE"],
        "lines": [
            _line("sheep", "咩～送你支电动牙刷！", sheep=1, gift="徕芬扫振电动牙刷 SE", decoy=True),
            _line("winner", "我牙齿已经很白啦，先不要先不要～"),
            _line("sheep", "咩……那什么才配得上你？", sheep=1),
            _line("winner", "得显气质的那种！"),
            _line("sheep", "咩～那手环戴上，更显气质！", sheep=2, gift="华为手环 11 PRO"),
            _line("winner", "这个衬我，收下！", accept=True),
        ],
    },
    {
        "id": "other_toothbrush_lazy",
        "persona": "嫌麻烦的",
        "kind": "other",
        "prize": "徕芬扫振电动牙刷 SE",
        "count": 1,
        "decoys": ["米家除螨仪 2"],
        "lines": [
            _line("sheep", "咩～送你台除螨仪！", sheep=1, gift="米家除螨仪 2", decoy=True),
            _line("winner", "换滤网倒尘盒太麻烦了，不要不要。"),
            _line("sheep", "那这支徕芬扫振电动牙刷 SE，放上去就自己刷，不麻烦！", sheep=2, gift="徕芬扫振电动牙刷 SE"),
            _line("winner", "这才对嘛，收下！", accept=True),
        ],
    },
    {
        "id": "other_mite_thrifty",
        "persona": "精打细算的",
        "kind": "other",
        "prize": "米家除螨仪 2",
        "count": 1,
        "decoys": ["米家胶囊咖啡机"],
        "lines": [
            _line("sheep", "咩～送你台胶囊咖啡机！", sheep=1, gift="米家胶囊咖啡机", decoy=True),
            _line("winner", "胶囊一颗颗买，太费钱啦，不要。"),
            _line("sheep", "咩……那什么才不费钱？", sheep=1),
            _line("winner", "一次到位、能用好几年的那种。"),
            _line("sheep", "咩！那这台米家除螨仪 2，一次到位不用再花钱！", sheep=2, gift="米家除螨仪 2"),
            _line("winner", "划算，收下！", accept=True),
        ],
    },
]

SCRIPT_MAP = {s["id"]: s for s in SHEEP_SCRIPTS}
