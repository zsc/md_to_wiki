from __future__ import annotations


def is_zh(lang: str) -> bool:
    return (lang or "").strip().lower().startswith("zh")


def ui_labels(lang: str) -> dict[str, str]:
    """
    Minimal UI label dictionary for templates.
    """
    if is_zh(lang):
        return {
            "navigation": "导航",
            "all_pages": "全部页面",
            "home": "首页",
            "topics": "主题",
            "tables": "表格",
            "disambiguation": "消歧",
            "search_placeholder": "搜索…",
            "contents": "目录",
            "source": "源文件",
            "links": "链接",
            "links_from": "本页链接到",
            "links_to": "链接到此页",
            "no_outgoing": "暂无出链。",
            "no_incoming": "暂无反向链接。",
            "core_pages": "核心页面",
            "build": "构建",
            "auto_links": "自动链接",
            "broken_links": "断链",
            "ambiguous_mentions": "歧义提及",
            "in_links": "入链",
            "out_links": "出链",
            "built_by": "由 mdwiki 构建。",
        }
    return {
        "navigation": "Navigation",
        "all_pages": "All pages",
        "home": "Home",
        "topics": "Topics",
        "tables": "Tables",
        "disambiguation": "Disambiguation",
        "search_placeholder": "Search...",
        "contents": "Contents",
        "source": "Source",
        "links": "Links",
        "links_from": "Links from this page",
        "links_to": "Linked to this page",
        "no_outgoing": "No outgoing links.",
        "no_incoming": "No pages link here yet.",
        "core_pages": "Core pages",
        "build": "Build",
        "auto_links": "Auto links",
        "broken_links": "Broken links",
        "ambiguous_mentions": "Ambiguous mentions",
        "in_links": "In",
        "out_links": "Out",
        "built_by": "Built by mdwiki.",
    }
