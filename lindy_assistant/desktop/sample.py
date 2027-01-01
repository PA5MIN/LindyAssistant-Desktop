"""Fictional notebooks for the clearly marked sample workspace only."""
from __future__ import annotations

import json
from contextlib import closing
from datetime import datetime, timedelta, timezone

from ..store import open_store
from .workspace import Library

BOOKS = (
    ("摄影", "海岸光线观察", (
        ("蓝调时刻的曝光", "日落后先对天空的亮部测光，保留云层的颜色。固定机位，每隔两分钟拍一张，比较海面反光与岸边灯光的亮度。", "日落后 · 固定机位", "有移动主体时，优先缩短曝光时间"),
        ("留住水面的纹理", "短曝光保留浪花边缘，长曝光会把细节混合成雾状。先决定画面需要哪一种质感。"),
        ("逆光下的轮廓", "让最亮的天空靠近主体边缘，调整位置直到轮廓清晰。"),
        ("三脚架的低机位", "低机位能突出前景的石头，潮水上升时及时收起设备。"),
        ("晨雾与留白", "雾天适合用远近不同的山影分层。保留没有主体的浅色区域。"),
        ("海边的色温", "固定白平衡有助于比较同一机位在不同时间的颜色。"),
    )),
    ("植物观察", "阳台植物日志", (
        ("黄叶先查排水", "叶片发黄时，先看盆底是否积水，再检查根系与土壤透气性。", "室内盆栽", "水培植物需另行判断"),
        ("薄荷的侧芽", "在一对健康叶片上方摘心，留意之后两周的侧芽数量。"),
        ("记录新叶朝向", "每周同一时间拍下叶片，用窗框作为固定参照物。"),
        ("窗边的散射光", "比较东窗与北窗的光照变化时，给照片记上日期和天气。"),
        ("小盆换土", "换土前标记根系密度，方便几周后判断长势。"),
    )),
    ("阅读笔记", "读书与写作练习", (
        ("写下读完的疑问", "读完一章先合上书，写下一条仍然答不上来的问题。下一次阅读从这个问题开始。"),
        ("用自己的话复述", "保留原文出处，再写一段不看原文的复述。对照两段文字找出自己遗漏的条件。"),
        ("卡片之间的联系", "连接两张卡片时，说明一张支持、补充还是修正另一张。"),
        ("留一个反例", "记录观点时顺带写下它不成立的场景，复习时一起检查。"),
        ("隔天回看", "第二天只看标题复述内容，遗漏的细节单独标出。"),
        ("段落的节奏", "将初稿读出声，标记需要额外换气的长句，再试着拆开。"),
    )),
    ("手冲咖啡", "冲煮实验手册", (
        ("一次只改一个变量", "保留相同的水量、粉量和注水方式，只调整研磨度。等咖啡稍凉再比较两杯的风味。"),
        ("记录研磨刻度", "换豆时记下磨豆机刻度和冲煮时间，作为下一杯的起点。"),
        ("闷蒸的观察", "记下咖啡粉吸水后膨胀和气泡变化的时间。"),
        ("杯温与香气", "同一杯咖啡在不同温度下，香气和酸度的感受会变化。"),
        ("滤纸折边", "稳定滤纸位置再注水，避免折边改变水流。"),
    )),
    ("旅行灵感", "山海徒步札记", (
        ("海岸步道的节奏", "把海边路线分成短段，在每个转弯处停下来记录视野变化。"),
        ("用声音记路线", "选一处安静的休息点，记录风声、鸟鸣和脚步声的方向。"),
        ("轻装摄影清单", "短途散步只带一支定焦镜头，减少换镜头的时间。"),
        ("回程看风景", "反方向走同一条小路时，观察此前被树木遮挡的山峰。"),
        ("城市散步地图", "在地图上标出可以坐下写生的长椅和屋檐。"),
    )),
)
PENDING = {"晨雾与留白", "小盆换土", "滤纸折边"}


CONNECTIONS = {
    "轻装摄影清单": ("海岸光线观察", "沿海步行时只带一支轻便镜头，给三脚架留出空间。"),
    "窗边的散射光": ("海岸光线观察", "拍摄窗边植物时，要固定机位和白平衡再比较两处的光照。"),
    "海边的色温": ("读书与写作练习", "比较海边的几张照片，试着用一段话写出不同色温的感受。"),
    "隔天回看": ("阳台植物日志", "隔天凭记忆画一张新叶的轮廓，再去阳台对照。"),
    "一次只改一个变量": ("读书与写作练习", "把每杯咖啡的感受写下来，相邻两杯只改一个冲煮变量。"),
    "用声音记路线": ("冲煮实验手册", "在旅行手帐上加一段声音记录。沿路咖啡馆的磨豆声是一个路标。"),
}


def write_notes(graph):
    for _, book, entries in BOOKS:
        body = "\n\n".join("## " + row[0] + "\n\n" + "\n".join(row[1:]) for row in entries)
        for _, (source, note) in CONNECTIONS.items():
            if source == book:
                body += "\n\n" + note
        target = graph / "pages" / f"{book}.md"
        if not target.exists():
            target.write_text(f"# {book}\n\n{body}\n", encoding="utf-8")


def seed(lib: Library) -> None:
    if lib.key != "demo":
        raise ValueError("sample_workspace_only")
    now = datetime.now(timezone.utc)
    stamps = []
    fingerprints = {page: lib.command("read", "--read-only", f"--page={page}")["fingerprint"]
                    for _, page, _ in BOOKS}
    for group, (topic, page, entries) in enumerate(BOOKS):
        fp = fingerprints[page]
        for i, (title, body, *extra) in enumerate(entries):
            kind = "candidate" if title in PENDING else ("case" if i == 2 else "experience")
            options = ["--conditions", extra[0], "--exceptions", extra[1]] if extra else []
            if title in CONNECTIONS:
                source = CONNECTIONS[title][0]
                options.append("--evidence-json=" + json.dumps([{"page": source, "fp": fingerprints[source]}]))
            out = lib.command("ingest", "--agent=示例", f"--topic={topic}", f"--title={title}",
                              f"--kind={kind}", f"--content={body}", f"--source-page={page}",
                              f"--source-fp={fp}", *options)
            stamp = (now - timedelta(days=(i * 5 + group) // 2, hours=(group + i) % 6,
                                     minutes=i * 7 + group)).isoformat(timespec="seconds")
            stamps.append((stamp, stamp, out["result"]))
    with closing(open_store(lib.paths.state_db)) as conn:
        conn.executemany("UPDATE knowledge_items SET created_at=?, updated_at=? WHERE knowledge_id=?", stamps)
        conn.commit()
