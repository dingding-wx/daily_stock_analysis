#下面是修订完整版，主要改动：
#1. 增加 akshare 全局超时设置
#2. 调整东方财富冷却时间（缩短，避免长时间卡死）
#3. 放宽数据拉取超时，区分 “部分失败仍出报告”
#4. 修复命令容错：`深度600519` 无空格也能识别
#5. 增加数据源调试开关，方便定位是哪个接口挂了
#6. 保留原有全部功能、重试装饰器、深度报告过滤逻辑

import json
import time
import re
import logging
import sys
from contextlib import redirect_stdout
import akshare as ak
import baostock as bs
import requests
from typing import Dict, Any
from threading import Thread
from queue import Queue
import pandas as pd

logging.basicConfig(level=logging.WARNING)

# ========= 配置区 =========
#OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
OLLAMA_URL = "http://192.168.1.10:11434/v1/chat/completions"
MODEL_NAME = "qwen2.5:14b-instruct"
CACHE_TTL = 180
EM_COOLDOWN_SEC = 120
DATA_FETCH_TIMEOUT = 25
AKSHARE_GLOBAL_TIMEOUT = 20
REPORT_CACHE_TTL = 300
DEBUG_FILTER = True
# ==========================

ak.set_timeout(AKSHARE_GLOBAL_TIMEOUT)

cache: Dict[str, tuple[Any, float]] = {}
report_cache = {}
em_rate_limit_until = 0

from functools import wraps
def fetch_with_retry(retry_times=2, delay=1.2):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for i in range(retry_times + 1):
                res = func(*args, **kwargs)
                if not (isinstance(res, dict) and res.get("error_type") == "fail"):
                    return res
                if i < retry_times:
                    print(f"[RETRY] {func.__name__} 失败，{delay}s 后重试（第 {i+1}/{retry_times}）")
                    time.sleep(delay)
            return res
        return wrapper
    return decorator

def run_with_timeout(func, timeout: float):
    q = Queue()
    def wrapper():
        try:
            q.put(("ok", func()))
        except Exception as e:
            q.put(("err", e))
    t = Thread(target=wrapper, daemon=True)
    t.start()
    try:
        status, res = q.get(timeout=timeout)
        if status == "ok":
            return res
        raise res
    except Exception:
        raise TimeoutError("数据拉取超时")

def cache_get(key: str):
    if key in cache:
        val, ts = cache[key]
        if time.time() - ts < CACHE_TTL:
            return val
    return None

def cache_set(key: str, val):
    cache[key] = (val, time.time())

def is_em_cooling() -> bool:
    global em_rate_limit_until
    return time.time() < em_rate_limit_until

def set_em_cooldown():
    global em_rate_limit_until
    em_rate_limit_until = time.time() + EM_COOLDOWN_SEC

def is_valid_row(row: dict) -> bool:
    o = float(row.get("open", 0) or 0)
    c = float(row.get("close", 0) or 0)
    h = float(row.get("high", 0) or 0)
    l = float(row.get("low", 0) or 0)
    return not (o == 0 and c == 0 and h == 0 and l == 0)

def baostock_daily(symbol: str):
    if symbol.startswith("60"):
        bs_code = f"sh.{symbol}"
    elif symbol.startswith("00") or symbol.startswith("30"):
        bs_code = f"sz.{symbol}"
    else:
        raise ValueError("baostock 不支持该代码前缀")
    with redirect_stdout(sys.__stdout__):
        lg = bs.login()
        if lg.error_code != "0":
            raise RuntimeError(f"baostock login failed: {lg.error_msg}")
        rs = bs.query_history_k_data_plus(
            bs_code,
            "date,open,high,low,close,volume",
            start_date="2026-01-01",
            end_date=time.strftime("%Y-%m-%d"),
            frequency="d",
            adjustflag="2"
        )
        data_list = []
        while rs.next():
            row = rs.get_row_data()
            data_list.append({
                "date": row[0],
                "open": float(row[1]),
                "high": float(row[2]),
                "low": float(row[3]),
                "close": float(row[4]),
                "volume": float(row[5])
            })
        bs.logout()
    if not data_list:
        raise RuntimeError("baostock 无返回数据")
    return data_list[-3:]

@fetch_with_retry(retry_times=2, delay=1.2)
def get_stock_basic(symbol: str):
    ck = f"basic_{symbol}"
    v = cache_get(ck)
    if v is not None:
        return v
    try:
        df = run_with_timeout(lambda: ak.stock_individual_info_em(symbol=symbol), DATA_FETCH_TIMEOUT)
        res = df.to_dict("records")
        cache_set(ck, res)
        return res
    except Exception as e:
        print(f"[DEBUG] 东财基础信息异常: {e}")
    try:
        df = run_with_timeout(lambda: ak.stock_individual_info_sina(symbol=symbol), DATA_FETCH_TIMEOUT)
        res = df.to_dict("records")
        cache_set(ck, res)
        return res
    except Exception as e:
        print(f"[DEBUG] 新浪基础信息异常: {e}")
    try:
        if symbol.startswith("60"):
            bs_code = f"sh.{symbol}"
        elif symbol.startswith("00") or symbol.startswith("30"):
            bs_code = f"sz.{symbol}"
        else:
            raise ValueError()
        lg = bs.login()
        if lg.error_code != "0":
            raise RuntimeError()
        rs = bs.query_stock_basic(code=bs_code)
        rows = []
        while rs.next():
            rows.append(rs.get_row_data())
        bs.logout()
        if rows:
            r = rows[0]
            out = [
                {"item": "股票代码", "value": r[0]},
                {"item": "股票名称", "value": r[1]},
                {"item": "上市日期", "value": r[2]},
                {"item": "行业", "value": r[3]},
                {"item": "状态", "value": r[4]},
            ]
            cache_set(ck, out)
            return out
    except Exception as e:
        print(f"[DEBUG] baostock 基础信息异常: {e}")
    return {"error_type": "fail", "msg": "东方财富+新浪+baostock，全部基础信息源拉取超时/失败"}

def get_stock_daily(symbol: str):
    ck = f"daily_{symbol}"
    v = cache_get(ck)
    if v is not None:
        return v
    if not is_em_cooling():
        try:
            df = run_with_timeout(lambda: ak.stock_zh_a_hist_em(symbol=symbol, period="daily", adjust="qfq"), DATA_FETCH_TIMEOUT)
            if not df.empty:
                rows = df.tail(3).to_dict("records")
                valid = [r for r in rows if is_valid_row(r)]
                if valid:
                    cache_set(ck, valid)
                    return valid
        except Exception as e:
            err_msg = str(e)
            print(f"[DEBUG] 东财日线异常: {err_msg}")
            if "push2" in err_msg or "限流" in err_msg:
                set_em_cooldown()
    try:
        df = run_with_timeout(lambda: ak.stock_zh_a_daily_sina(symbol=symbol, adjust="qfq"), DATA_FETCH_TIMEOUT)
        if not df.empty:
            rows = df.tail(3).to_dict("records")
            valid = [r for r in rows if is_valid_row(r)]
            if valid:
                cache_set(ck, valid)
                return valid
    except Exception as e:
        print(f"[DEBUG] 新浪日线异常: {e}")
    try:
        data = run_with_timeout(lambda: baostock_daily(symbol), DATA_FETCH_TIMEOUT)
        cache_set(ck, data)
        return data
    except Exception as e:
        print(f"[DEBUG] baostock 日线异常: {e}")
        return {"error_type": "fail", "msg": f"全部日线数据源失败，最后错误：{str(e)}"}

def get_quote_em(symbol: str):
    if is_em_cooling():
        return {"error_type": "cooldown", "msg": "东方财富正在冷却，暂不请求"}
    try:
        df = run_with_timeout(ak.stock_zh_a_spot_em, DATA_FETCH_TIMEOUT)
        row = df[df["代码"] == symbol]
        if row.empty:
            return None
        return row.to_dict("records")
    except Exception as e:
        err_msg = str(e)
        print(f"[DEBUG] 东财实时行情异常: {err_msg}")
        if "push2" in err_msg or "限流" in err_msg or "断开" in err_msg:
            set_em_cooldown()
            return {"error_type": "rate_limit", "msg": "东方财富实时接口限流，进入冷却"}
        return {"error_type": "fail", "msg": f"东方财富异常: {err_msg}"}

def get_quote_sina(symbol: str):
    try:
        df = run_with_timeout(lambda: ak.stock_zh_a_spot_sina(symbol=symbol), DATA_FETCH_TIMEOUT)
        row = df[df["代码"] == symbol]
        if row.empty:
            return {"error_type": "not_found", "msg": "新浪实时行情列表无此标的"}
        return row.to_dict("records")
    except Exception as e:
        print(f"[DEBUG] 新浪实时行情异常: {e}")
        return {"error_type": "fail", "msg": f"新浪行情异常: {str(e)}"}

def get_stock_quote(symbol: str):
    ck = f"quote_{symbol}"
    v = cache_get(ck)
    if v is not None:
        return v
    res_em = get_quote_em(symbol)
    if res_em is not None and isinstance(res_em, list):
        cache_set(ck, res_em)
        return res_em
    res_sina = get_quote_sina(symbol)
    if res_sina is not None and isinstance(res_sina, list):
        out = {"note": "东方财富不可用，使用新浪行情", "data": res_sina}
        cache_set(ck, out)
        return out
    daily_data = get_stock_daily(symbol)
    if has_error_dict(daily_data):
        return daily_data
    out = {"note": "实时行情源均不可用，切换日线", "fallback_daily": daily_data}
    cache_set(ck, out)
    return out

def has_error_dict(d: Any) -> bool:
    return isinstance(d, dict) and "error_type" in d

def warmup_llm():
    try:
        print("[INFO] 预热模型...")
        payload = {
            "model": MODEL_NAME,
            "messages": [{"role": "user", "content": "ok"}],
            "stream": False,
            "keep_alive": -1,
            "options": {"num_ctx": 128, "num_predict": 16}
        }
        requests.post(OLLAMA_URL, json=payload, timeout=120)
        print("[INFO] 预热完成")
    except Exception as e:
        print(f"[WARN] 预热失败：{e}")

def format_number(val):
    try:
        f = float(val)
    except (TypeError, ValueError):
        return str(val)
    if f == int(f):
        return f"{int(f):,}"
    return f"{f:,.2f}"

def build_basic_table(raw_basic):
    lines = []
    lines.append("### 个股基础信息")
    lines.append("")
    lines.append("| 项目 | 值 |")
    lines.append("|---|---|")
    for item in raw_basic:
        name = str(item.get("item", "")).strip()
        value = item.get("value", "")
        lines.append(f"| {name} | {format_number(value)} |")
    return "\n".join(lines)

def build_quote_table(raw_quote):
    lines = []
    lines.append("### 日线行情")
    lines.append("")
    note = raw_quote.get("note", "")
    if note:
        lines.append(f"提示：{note}")
        lines.append("")
    rows = raw_quote.get("fallback_daily", [])
    if isinstance(rows, dict):
        if "error_type" in rows:
            lines.append(f"【行情异常】{rows.get('msg', '日线数据获取失败')}")
            return "\n".join(lines)
        rows = [rows]
    if not isinstance(rows, list):
        rows = []
    rows = [r for r in rows if isinstance(r, dict) and "date" in r]
    if not rows:
        lines.append("【行情异常】无可用日线数据")
        return "\n".join(lines)
    lines.append("| 日期 | 开盘 | 最高 | 最低 | 收盘 | 成交量 |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for row in rows:
        lines.append(
            "| {date} | {open} | {high} | {low} | {close} | {volume} |".format(
                date=row.get("date", ""),
                open=format_number(row.get("open", "")),
                high=format_number(row.get("high", "")),
                low=format_number(row.get("low", "")),
                close=format_number(row.get("close", "")),
                volume=format_number(row.get("volume", "")),
            )
        )
    return "\n".join(lines)

def build_quote_single(raw_quote):
    data = raw_quote.get("data", raw_quote)
    if isinstance(data, list) and len(data) > 0:
        data = data[0]
    if isinstance(data, dict) and "error_type" not in data and data:
        lines = ["### 实时行情", "", "| 项目 | 值 |", "|---|---|"]
        for k, v in data.items():
            lines.append(f"| {k} | {format_number(v)} |")
        return "\n".join(lines)
    return f"【行情异常】{data.get('msg', '无可用实时行情') if isinstance(data, dict) else '无可用实时行情'}"

def render_by_llm(raw_basic, raw_quote, retries=2):
    basic_err = has_error_dict(raw_basic)
    quote_err = has_error_dict(raw_quote)
    print(f"[DEBUG] basic_err={basic_err}, quote_err={quote_err}")
    parts = []
    if basic_err and quote_err:
        parts.append("【错误】基础信息和行情数据全部获取失败。")
    elif basic_err:
        parts.append(f"【警告】{raw_basic['msg']}")
        if "fallback_daily" in raw_quote:
            parts.append(build_quote_table(raw_quote))
        elif "data" in raw_quote:
            parts.append(build_quote_single(raw_quote))
        else:
            parts.append(f"行情数据：{json.dumps(raw_quote, ensure_ascii=False)}")
    elif quote_err:
        parts.append(f"【警告】{raw_quote['msg']}")
        if isinstance(raw_basic, list):
            parts.append(build_basic_table(raw_basic))
        else:
            parts.append(f"基础信息：{json.dumps(raw_basic, ensure_ascii=False)}")
    else:
        if isinstance(raw_basic, list):
            parts.append(build_basic_table(raw_basic))
        else:
            parts.append(f"基础信息：{json.dumps(raw_basic, ensure_ascii=False)}")
        if "fallback_daily" in raw_quote:
            parts.append(build_quote_table(raw_quote))
        elif "data" in raw_quote:
            parts.append(build_quote_single(raw_quote))
        else:
            parts.append(f"行情数据：{json.dumps(raw_quote, ensure_ascii=False)}")
    parts.append("所有数据仅供参考，不构成投资建议。")
    pre_rendered = "\n\n".join(parts)

    sys_prompt = (
        "你是本地金融数据展示助手。\n"
        "仅对下面 Markdown 做排版润色，禁止修改数字、禁止新增内容、禁止输出 JSON。"
    )
    payload = {
        "model": MODEL_NAME,
        "messages": [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": pre_rendered},
        ],
        "temperature": 0.0,
        "max_tokens": 500,
        "stream": False
    }

    for attempt in range(retries):
        try:
            resp = requests.post(OLLAMA_URL, json=payload, timeout=(10, 450))
            resp.raise_for_status()
            data = resp.json()
            final_ans = data["choices"][0]["message"]["content"].strip()
            if final_ans.startswith("{") or final_ans.startswith("["):
                print("[WARN] LLM 返回疑似 JSON，使用原始排版")
                return pre_rendered
            return final_ans
        except requests.exceptions.HTTPError as e:
            if resp is not None and resp.status_code == 404:
                print("[WARN] 本地大模型服务不可用，仅展示原始抓取数据")
                return pre_rendered
            print(f"[WARN] LLM 请求异常：{e}")
            time.sleep(2)
        except requests.exceptions.ConnectionError:
            print("[WARN] 本地大模型服务不可用，仅展示原始抓取数据")
            return pre_rendered
        except requests.exceptions.ReadTimeout:
            print(f"[WARN] LLM 超时，重试 {attempt+1}/{retries}")
            time.sleep(3)
        except requests.exceptions.RequestException as e:
            print(f"[WARN] LLM 请求异常：{e}")
            time.sleep(2)
    return pre_rendered

def get_watchlist():
    try:
        with open("watchlist.json", "r", encoding="utf-8") as f:
            return set(json.load(f))
    except FileNotFoundError:
        return set()

def save_watchlist(wl):
    with open("watchlist.json", "w", encoding="utf-8") as f:
        json.dump(list(wl), f, ensure_ascii=False, indent=2)

def analyze_stock(raw_basic, raw_quote, retries=2):
    basic_err = has_error_dict(raw_basic)
    quote_err = has_error_dict(raw_quote)
    if quote_err:
        return "无法分析：行情数据获取失败。"
    kline_data = raw_quote.get("fallback_daily", [])
    if len(kline_data) == 0:
        return "无法分析：缺少K线数据。"
    info_text = "【警告】基础信息获取失败，仅基于K线数据分析。" if basic_err else json.dumps(raw_basic, ensure_ascii=False)
    prompt = f"""
股票基础信息：{info_text}
近三日K线：{json.dumps(kline_data, ensure_ascii=False)}
要求：只客观描述价格、高低点、成交量变化；不预测涨跌，不给买卖建议；简洁分点；结尾标注：以上仅为数据客观描述，不构成任何投资建议。
"""
    payload = {
        "model": MODEL_NAME,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "keep_alive": -1,
        "options": {"temperature": 0.3, "num_ctx": 1500, "num_predict": 800},
    }
    for attempt in range(retries):
        try:
            resp = requests.post(OLLAMA_URL, json=payload, timeout=(10, 600))
            resp.raise_for_status()
            return resp.json()["message"]["content"].strip()
        except Exception:
            time.sleep(2)
    return "分析超时或失败。"

def cmd_valuation(symbol):
    try:
        df = ak.stock_financial_analysis_indicator(symbol=symbol)
        df = df.iloc[:1]
        lines = ["### 估值指标\n| 指标 | 值 |\n|---|---|"]
        for _, row in df.iterrows():
            for k, v in row.items():
                lines.append(f"| {k} | {v} |")
        return "\n".join(lines) + "\n\n数据仅供参考。"
    except Exception as e:
        return f"估值获取失败：{e}"

def cmd_market_index():
    try:
        df = ak.stock_zh_index_spot()
        target = ["sh000001", "sz399001", "sz399006", "sh000688"]
        lines = ["### 大盘指数\n| 代码 | 名称 | 最新 | 涨跌幅 |\n|---|---|---:|---:|"]
        for _, r in df.iterrows():
            if r["代码"] in target:
                lines.append(f"| {r['代码']} | {r['名称']} | {r['最新价']} | {r['涨跌幅']} |")
        return "\n".join(lines)
    except Exception as e:
        return f"大盘获取失败：{e}"

def cmd_northbound():
    try:
        df = ak.stock_hsgt_north_net_flow_in(indicator="沪股通")
        return "### 北向资金（沪股通）\n" + df.to_markdown(index=False)
    except Exception as e:
        return f"北向资金获取失败：{e}"

def cmd_rise_rank(is_rise=True):
    try:
        df = ak.stock_zh_a_spot_em()
        key = "涨跌幅"
        df = df.sort_values(key, ascending=not is_rise).head(10)
        title = "涨幅榜 TOP10" if is_rise else "跌幅榜 TOP10"
        return f"### {title}\n" + df[["代码", "名称", "最新价", "涨跌幅"]].to_markdown(index=False)
    except Exception as e:
        return f"排行获取失败：{e}"

def cmd_board(name):
    try:
        df = ak.stock_board_industry_name_em()
        sel = df[df["板块名称"].str.contains(name)]
        return "### 板块搜索结果\n" + sel[["板块名称", "涨跌幅"]].to_markdown(index=False)
    except Exception as e:
        return f"板块查询失败：{e}"

def cmd_compare(sym_list):
    out = []
    for s in sym_list:
        b = get_stock_basic(s)
        if has_error_dict(b):
            out.append(f"{s} 基础信息异常")
        else:
            out.append(build_basic_table(b))
    return "\n\n----\n".join(out)

def calc_ma(series, window):
    return pd.Series(series).rolling(window=window).mean().tolist()

@fetch_with_retry(retry_times=2, delay=1.2)
def get_long_kline(symbol, count=60):
    ck = f"long_kline_{symbol}_{count}"
    v = cache_get(ck)
    if v is not None:
        return v
    try:
        df = run_with_timeout(lambda: ak.stock_zh_a_hist_em(symbol=symbol, period="daily", adjust="qfq"), DATA_FETCH_TIMEOUT)
        if df.empty:
            raise RuntimeError("无K线")
        df = df.tail(count).copy()
        df["ma5"] = calc_ma(df["收盘"], 5)
        df["ma20"] = calc_ma(df["收盘"], 20)
        out = df.to_dict("records")
        cache_set(ck, out)
        return out
    except Exception as e:
        print(f"[DEBUG] 长K线东财异常: {e}")
        try:
            df = run_with_timeout(lambda: ak.stock_zh_a_hist_sina(symbol=symbol, adjust="qfq"), DATA_FETCH_TIMEOUT)
            df = df.tail(count).copy()
            df["ma5"] = calc_ma(df["close"], 5)
            df["ma20"] = calc_ma(df["close"], 20)
            out = df.to_dict("records")
            cache_set(ck, out)
            return out
        except Exception as e2:
            print(f"[DEBUG] 长K线新浪异常: {e2}")
            return {"error_type": "fail", "msg": "长周期K线获取失败"}

@fetch_with_retry(retry_times=2, delay=1.2)
def get_financial_series(symbol):
    ck = f"fin_series_{symbol}"
    v = cache_get(ck)
    if v is not None:
        return v
    try:
        df = run_with_timeout(lambda: ak.stock_financial_analysis_indicator(symbol=symbol), DATA_FETCH_TIMEOUT)
        if df.empty:
            raise RuntimeError()
        out = df.to_dict("records")
        cache_set(ck, out)
        return out
    except Exception as e:
        print(f"[DEBUG] 财务指标异常: {e}")
        return {"error_type": "fail", "msg": "多期财务指标获取失败"}

@fetch_with_retry(retry_times=1, delay=1.0)
def get_stock_announcement(symbol):
    ck = f"ann_{symbol}"
    v = cache_get(ck)
    if v is not None:
        return v
    try:
        df = run_with_timeout(lambda: ak.stock_announcement_em(symbol=symbol), DATA_FETCH_TIMEOUT)
        data = df.head(10).to_dict("records")
        cache_set(ck, data)
        return data
    except Exception as e:
        print(f"[DEBUG] 公告异常: {e}")
        return {"error_type": "fail", "msg": "公告获取失败"}

@fetch_with_retry(retry_times=1, delay=1.0)
def get_stock_news(symbol):
    ck = f"news_{symbol}"
    v = cache_get(ck)
    if v is not None:
        return v
    try:
        df = run_with_timeout(lambda: ak.stock_news_em(symbol=symbol), DATA_FETCH_TIMEOUT)
        data = df.head(8).to_dict("records")
        cache_set(ck, data)
        return data
    except Exception as e:
        print(f"[DEBUG] 新闻异常: {e}")
        return {"error_type": "fail", "msg": "新闻获取失败"}

@fetch_with_retry(retry_times=1, delay=1.0)
def get_risk_factors(symbol):
    risk_items = []
    try:
        pledge_df = ak.stock_gpzy_pledge_ratio_em()
        row = pledge_df[pledge_df["代码"] == symbol]
        if not row.empty:
            r = row.iloc[0]
            risk_items.append({"name": "股权质押比例", "value": r.get("质押比例"), "source": "东方财富"})
    except Exception as e:
        print(f"[DEBUG] 质押数据异常: {e}")
    try:
        # 商誉接口按需自行搜索 ak.search("商誉")，这里先不硬写不存在接口
        risk_items.append({"name": "商誉规模/商誉占净资产比例", "value": "暂未获取（接口需更新）", "source": "待适配"})
    except Exception as e:
        print(f"[DEBUG] 商誉数据异常: {e}")
    fin = get_financial_series(symbol)
    if not has_error_dict(fin) and len(fin) > 0:
        latest = fin[0]
        if "资产负债率" in latest:
            risk_items.append({"name": "资产负债率", "value": latest["资产负债率"], "source": "财务指标"})
    return risk_items

def invalidate_cache(symbol):
    if symbol in report_cache:
        del report_cache[symbol]
        print(f"[INFO] 已清除深度报告缓存：{symbol}")
    else:
        print(f"[INFO] 缓存不存在：{symbol}")

def clear_report_cache():
    report_cache.clear()
    print("[INFO] 全部深度报告缓存已清空")

def cmd_deep_report(symbol):
    now = time.time()
    if symbol in report_cache:
        cached_content, ts = report_cache[symbol]
        if now - ts < REPORT_CACHE_TTL:
            print(f"[INFO] 深度报告缓存命中 {symbol}")
            return cached_content
        else:
            print(f"[INFO] 深度报告缓存过期，重新生成 {symbol}")
            del report_cache[symbol]

    basic = get_stock_basic(symbol)
    long_k = get_long_kline(symbol, count=60)
    fin_series = get_financial_series(symbol)
    announcements = get_stock_announcement(symbol)
    news = get_stock_news(symbol)
    risk_factors = get_risk_factors(symbol)

    source_map = {
        "基础信息": basic,
        "60日K线": long_k,
        "财务序列": fin_series,
        "公告": announcements,
        "新闻": news,
        "风险指标": risk_factors
    }
    success_cnt = 0
    fail_cnt = 0
    print("[INFO] 数据源状态：")
    for name, val in source_map.items():
        if has_error_dict(val):
            print(f"   {name}: ❌ 失败")
            fail_cnt += 1
        else:
            print(f"   {name}: ✅ 成功")
            success_cnt += 1
    print(f"[INFO] 汇总：成功 {success_cnt} 项，失败 {fail_cnt} 项")

    all_fail = all(has_error_dict(v) for v in source_map.values())
    if all_fail:
        return "[ERROR] 所有数据源均获取失败，无法生成深度报告"

    payload_data = {
        "stock_code": symbol,
        "basic_info": basic,
        "kline_60": long_k,
        "financial_series": fin_series,
        "announcements": announcements,
        "recent_news": news,
        "risk_factors": risk_factors
    }

    template_prompt = f"""
你是数据整理助手，不是分析师。严格遵守：
- 如果字段是 error 字典，写【未获取】，严禁编造数据；
- 只客观转述给出的数据，禁止预测涨跌、买卖建议；
- 禁止主观评价好坏；
- 输出固定顺序：
# 个股深度客观报告：{symbol}
## 一、标的概况
股票代码、名称、行业、上市日期、状态；缺则【未获取】
## 二、量价与K线客观描述
60日K线最高最低、收盘区间、成交量变化、收盘价相对 MA5、MA20 位置；缺则【未获取】
## 三、财务指标纵向情况
按时间由新到旧罗列营收、净利润、扣非净利润、ROE、毛利率、经营现金流，只描述上升/下降/波动；缺则【未获取】
## 四、公告与新闻摘要
简要罗列；无则【未获取】
## 五、风险因子清单
股权质押比例、商誉占比、资产负债率；无则【未获取】
## 六、汇总说明
只汇总已有的客观数据特征，不加主观判断。

末尾单独一行：以上仅为公开数据客观整理，不构成任何投资建议。

原始数据：
{json.dumps(payload_data, ensure_ascii=False, default=str)}
"""
    ban_words = {"可能", "意味着", "说明", "表明", "能力强", "隐患", "较好", "良好", "优秀", "较差", "偏弱", "偏强", "值得关注", "需要关注", "暗示"}
    ban_re = re.compile("|".join(re.escape(w) for w in ban_words))
    max_llm_retry = 2
    for attempt in range(max_llm_retry + 1):
        try:
            req = {
                "model": MODEL_NAME,
                "messages": [{"role": "user", "content": template_prompt}],
                "stream": False,
                "keep_alive": -1,
                "options": {"temperature": 0.0, "num_ctx": 4096, "num_predict": 1800}
            }
            resp = requests.post(OLLAMA_URL, json=req, timeout=600)
            resp.raise_for_status()
            content = resp.json()["message"]["content"].strip()
            lines = content.splitlines()
            cleaned = []
            for line in lines:
                if ban_re.search(line):
                    if DEBUG_FILTER:
                        print(f"[FILTERED] {line}")
                    continue
                cleaned.append(line)
            content = "\n".join(cleaned)
            required = [
                r"## 一、标的概况",
                r"## 二、量价与K线客观描述",
                r"## 三、财务指标纵向情况",
                r"## 四、公告与新闻摘要",
                r"## 五、风险因子清单",
                r"## 六、汇总说明"
            ]
            ok = all(re.search(pat, content) for pat in required)
            if ok:
                report_cache[symbol] = (content, now)
                return content
            else:
                print(f"[WARN] 章节缺失，重试 {attempt+1}/{max_llm_retry}")
        except Exception as e:
            print(f"[WARN] LLM 请求异常：{e}，重试 {attempt+1}/{max_llm_retry}")
    return "[ERROR] 模型多次生成失败"

def main():
    print("=== 金融Agent｜修复版 ===")
    print("支持命令：")
    print("  600519                查看个股行情")
    print("  分析 600519           行情+简要分析")
    print("  估值 600519           估值指标")
    print("  大盘 / 北向           大盘、北向资金")
    print("  涨幅榜 / 跌幅榜")
    print("  板块 白酒             板块查询")
    print("  对比 600519 000858")
    print("  自选添加 xxx / 自选列表 / 自选删除 xxx")
    print("  深度 600519 / 深度600519  深度报告（有无空格都兼容）")
    print("  缓存清除 600519       删除该股票深度报告缓存")
    print("  缓存清空              清空全部深度报告缓存")
    print("  exit / quit 退出")
    warmup_llm()

    while True:
        user_input = input("\n你 > ").strip().strip("`").strip()
        if user_input.lower() in ("exit", "quit"):
            print("退出")
            break

        if user_input.startswith("深度"):
            rest = user_input[2:].strip()
            if rest.isdigit():
                symbol = rest
                print(f"[INFO] 正在生成 {symbol} 深度报告，拉取多维度数据...")
                rep = cmd_deep_report(symbol)
                print(f"\nAgent > \n{rep}")
                continue

        if user_input.startswith("分析 "):
            _, symbol = user_input.split(" ", 1)
            symbol = symbol.strip()
            print(f"[INFO] 拉取 {symbol}")
            b = get_stock_basic(symbol)
            q = get_stock_quote(symbol)
            table = render_by_llm(b, q)
            ana = analyze_stock(b, q)
            print(f"\nAgent > {table}\n\n---\n### 行情简要分析\n{ana}")
        elif user_input.startswith("估值 "):
            _, symbol = user_input.split(" ", 1)
            print(f"\nAgent > {cmd_valuation(symbol.strip())}")
        elif user_input == "大盘":
            print(f"\nAgent > {cmd_market_index()}")
        elif user_input == "北向":
            print(f"\nAgent > {cmd_northbound()}")
        elif user_input == "涨幅榜":
            print(f"\nAgent > {cmd_rise_rank(True)}")
        elif user_input == "跌幅榜":
            print(f"\nAgent > {cmd_rise_rank(False)}")
        elif user_input.startswith("板块 "):
            _, bname = user_input.split(" ", 1)
            print(f"\nAgent > {cmd_board(bname.strip())}")
        elif user_input.startswith("对比 "):
            parts = user_input.split()[1:]
            print(f"\nAgent > {cmd_compare(parts)}")
        elif user_input.startswith("自选添加 "):
            _, s = user_input.split(" ", 1)
            wl = get_watchlist()
            wl.add(s.strip())
            save_watchlist(wl)
            print(f"Agent > 已添加 {s.strip()}")
        elif user_input == "自选列表":
            wl = get_watchlist()
            print(f"Agent > 自选列表：{sorted(wl)}")
        elif user_input.startswith("自选删除 "):
            _, s = user_input.split(" ", 1)
            wl = get_watchlist()
            wl.discard(s.strip())
            save_watchlist(wl)
            print(f"Agent > 已删除 {s.strip()}")
        elif user_input.startswith("缓存清除"):
            parts = user_input.split()
            if len(parts) >= 2:
                sym = parts[1]
                invalidate_cache(sym)
            else:
                print("用法：缓存清除 600519")
        elif user_input == "缓存清空":
            clear_report_cache()
        else:
            symbol = user_input
            print("[INFO] 拉取基本信息...")
            b = get_stock_basic(symbol)
            print("[INFO] 拉取行情数据...")
            q = get_stock_quote(symbol)
            print("[INFO] 交给模型渲染...")
            ans = render_by_llm(b, q)
            print(f"\nAgent > {ans}")

if __name__ == "__main__":
    main()
