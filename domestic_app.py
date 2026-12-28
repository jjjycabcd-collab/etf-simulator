import sys
import math
import pandas as pd
import re
import json
import datetime
import requests
import io
import yfinance as yf
import streamlit as st
import streamlit.components.v1 as components

# ==========================================
# 웹 페이지 기본 설정 및 모바일 반응형 스타일
# ==========================================
st.set_page_config(
    page_title="월배당 ETF 백테스트",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# 한국 표준시(KST) 기준 현재 연도 1월 ~ 현재월 기본값 생성
KST = datetime.timezone(datetime.timedelta(hours=9))
NOW_KST = datetime.datetime.now(KST)
DEFAULT_PERIOD = f"{NOW_KST.year}.1~{NOW_KST.year}.{NOW_KST.month}"

st.markdown("""
<style>
    /* 전체 레이아웃 여백 최적화 */
    .block-container {
        padding-top: 2rem;
        padding-bottom: 2.5rem;
        max-width: 1200px;
    }

    /* 터치 친화적 버튼 높이 및 스타일 */
    .stButton > button {
        min-height: 44px;
        border-radius: 10px;
        font-weight: 600;
        transition: all 0.15s ease;
    }

    /* 종목 삭제 칩 버튼 가로 정렬 유지 (모바일 세로 쌓임 방지) */
    [data-testid="stElementContainer"]:has(.mobile-chip-anchor) + [data-testid="stHorizontalBlock"],
    .element-container:has(.mobile-chip-anchor) + div [data-testid="stHorizontalBlock"],
    .element-container:has(.mobile-chip-anchor) + [data-testid="stHorizontalBlock"] {
        display: flex !important;
        flex-direction: row !important;
        flex-wrap: wrap !important;
        gap: 6px !important;
    }
    [data-testid="stElementContainer"]:has(.mobile-chip-anchor) + [data-testid="stHorizontalBlock"] > [data-testid="stColumn"],
    [data-testid="stElementContainer"]:has(.mobile-chip-anchor) + [data-testid="stHorizontalBlock"] > [data-testid="column"],
    .element-container:has(.mobile-chip-anchor) + div [data-testid="stHorizontalBlock"] > div {
        width: auto !important;
        flex: 0 0 auto !important;
        min-width: 0 !important;
    }
    [data-testid="stElementContainer"]:has(.mobile-chip-anchor) + [data-testid="stHorizontalBlock"] button,
    .element-container:has(.mobile-chip-anchor) + div [data-testid="stHorizontalBlock"] button {
        min-height: 32px !important;
        padding: 2px 10px !important;
        font-size: 12.5px !important;
        border-radius: 999px !important;
        background-color: #f1f5f9 !important;
        color: #334155 !important;
        border: 1px solid #cbd5e1 !important;
    }

    /* 결과 화면 상단 현재 조건 요약 바 */
    .cond-summary-bar {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        align-items: center;
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 8px 12px;
        margin-bottom: 8px;
        font-size: 13px;
        color: #475569;
    }
    .cond-pill {
        background: #ffffff;
        border: 1px solid #cbd5e1;
        border-radius: 6px;
        padding: 2px 8px;
        font-weight: 600;
        color: #1e293b;
        font-size: 12px;
    }
    .cond-pill.highlight {
        background: #fff7ed;
        border-color: #fed7aa;
        color: #c2410c;
    }

    /* 모바일 전용 최적화 (768px 이하) */
    @media (max-width: 768px) {
        .block-container {
            padding-top: 1.2rem !important;
            padding-left: 0.75rem !important;
            padding-right: 0.75rem !important;
            padding-bottom: 1.5rem !important;
        }
        h1 {
            font-size: 1.45rem !important;
            line-height: 1.3 !important;
            margin-bottom: 0.4rem !important;
        }
        h2, h3 {
            font-size: 1.1rem !important;
        }
        /* iOS Safari 입력창 터치 시 자동 화면 확대(Zoom-in) 방지: 최소 16px */
        input, textarea, select, [data-baseweb="input"] input, [data-baseweb="select"] {
            font-size: 16px !important;
        }
        /* 멀티셀렉트 태그 말줄임 처리 */
        [data-baseweb="tag"] {
            max-width: 100% !important;
        }
        /* 모바일에서 iframe 좌우 여백 밀착 */
        iframe {
            width: 100% !important;
        }
    }
</style>
""", unsafe_allow_html=True)

# ==========================================
# 상태 초기화
# ==========================================
if 'show_settings' not in st.session_state:
    st.session_state.show_settings = True
if 'run_clicked' not in st.session_state:
    st.session_state.run_clicked = False
if 'sim_result_data' not in st.session_state:
    st.session_state.sim_result_data = None
if 'do_run' not in st.session_state:
    st.session_state.do_run = False
if 'focus_search' not in st.session_state:
    st.session_state.focus_search = False

# --- 입력값 유지를 위한 세션 상태 초기화 (현재 연도 1월~현재월 자동 세팅) ---
if 'last_inputs' not in st.session_state:
    st.session_state.last_inputs = {
        'cash': "5,000,000",
        'period': DEFAULT_PERIOD,
        'div': "재투자",
        'etf': "498400, 472150, 498400 + 472150",
        'strat': ["거치식 (일괄 매수)"],
        'strat_wm': ["일괄 매수"],
        'rot': ["기본 (적용 안함)", "3% 수익", "5% 수익"]
    }

if 'saved_cash' not in st.session_state:
    st.session_state.saved_cash = st.session_state.last_inputs['cash']
if 'saved_period' not in st.session_state:
    st.session_state.saved_period = st.session_state.last_inputs['period']
if 'saved_div_action' not in st.session_state:
    st.session_state.saved_div_action = st.session_state.last_inputs['div']
if 'saved_etf' not in st.session_state:
    st.session_state.saved_etf = st.session_state.last_inputs['etf']
if 'saved_strategy' not in st.session_state:
    st.session_state.saved_strategy = st.session_state.last_inputs['strat']
if 'saved_strategy_wm' not in st.session_state:
    st.session_state.saved_strategy_wm = st.session_state.last_inputs['strat_wm']
if 'saved_rot' not in st.session_state:
    st.session_state.saved_rot = st.session_state.last_inputs['rot']

# ==========================================
# 종목 데이터 마스터 적재 (캐싱)
# ==========================================
@st.cache_data(ttl=86400)
def load_all_tickers():
    tickers = {}
    try:
        url = "http://kind.krx.co.kr/corpgeneral/corpList.do?method=download&searchType=13"
        headers = {'User-Agent': 'Mozilla/5.0'}
        res = requests.get(url, headers=headers, timeout=5)
        df_list = pd.read_html(io.StringIO(res.text), header=0)
        if df_list:
            df = df_list[0]
            for _, row in df.iterrows():
                code = str(row['종목코드']).zfill(6).upper()
                tickers[code] = row['회사명']
    except Exception:
        tickers.update({"005930": "삼성전자", "000660": "SK하이닉스"})

    try:
        headers = {'User-Agent': 'Mozilla/5.0'}
        res = requests.get("https://finance.naver.com/api/sise/etfItemList.nhn", headers=headers, timeout=5)
        if res.status_code == 200:
            try:
                data_json = res.json()
            except Exception:
                data_json = json.loads(res.content.decode('cp949', errors='replace'))
            for item in data_json.get('result', {}).get('etfItemList', []):
                tickers[str(item['itemcode']).strip().upper()] = item['itemname']
    except Exception:
        pass
    return tickers

ALL_TICKERS = load_all_tickers()

# 커버드콜 판별용 키워드 및 대표 종목코드
KNOWN_CC_TICKERS = {
    "498400", "475720", "472150", "0219E0", "441680", "441640", "458760",
    "476800", "480020", "480030", "483280", "483290", "486290", "490590",
    "491620", "493420", "494300", "289480", "166400",
    "JEPI", "JEPQ", "QYLD", "XYLD", "RYLD", "DIVO", "QDVO", "IDVO",
    "SVOL", "TLTW", "LQDW", "HYGW", "FEPI", "AIPI", "CEPI",
    "QDTE", "XDTE", "RDTE", "YMAX", "YMAG", "TSLY", "NVDY", "CONY",
    "MSTY", "AMZY", "APLY", "GOOY", "MSFO", "SPYI", "QQQI", "IWMI",
    "GPIQ", "GPIX", "ISPY", "IQQQ"
}

CC_KEYWORDS = (
    "커버드콜", "타겟위클리", "타겟데일리", "위클리커버드", "데일리커버드",
    "프리미엄인컴", "옵션인컴",
    "covered call", "covered", "buywrite", "buy-write",
    "option income", "premium income", "target weekly", "target daily", "yieldmax"
)

# ==========================================
# 함수 정의부 및 콜백
# ==========================================
def is_krx_ticker(code):
    if not code:
        return False
    c = code.strip().upper()
    return len(c) == 6 and c[0].isdigit() and c.isalnum()

@st.cache_data(ttl=86400)
def get_stock_info(code):
    if not code:
        return ""
    c = code.strip().upper()
    if c in ALL_TICKERS:
        return f"{ALL_TICKERS[c]}({c})"
    try:
        check_code = f"{c}.KS" if is_krx_ticker(c) else c
        ticker = yf.Ticker(check_code)
        name = ticker.info.get('shortName', None)
        if name is None and is_krx_ticker(c):
            check_code = f"{c}.KQ"
            ticker = yf.Ticker(check_code)
            name = ticker.info.get('shortName', c)
        return f"{name}({c})" if name else c
    except Exception:
        return c

@st.cache_data(ttl=86400)
def is_covered_call_ticker(code):
    if not code:
        return False
    c = code.strip().upper()
    if c in KNOWN_CC_TICKERS:
        return True
    if c in ALL_TICKERS:
        low_kr_name = ALL_TICKERS[c].lower()
        return any(kw in low_kr_name for kw in CC_KEYWORDS)
    info_str = get_stock_info(c).lower()
    if any(kw in info_str for kw in CC_KEYWORDS):
        return True
    try:
        check_code = f"{c}.KS" if is_krx_ticker(c) else c
        t_info = yf.Ticker(check_code).info
        full_nm = f"{t_info.get('shortName', '')} {t_info.get('longName', '')}".lower()
        if any(kw in full_nm for kw in CC_KEYWORDS):
            return True
    except Exception:
        pass
    return False

def is_covered_call_target(ticker_expr):
    parts = [tk.strip().upper() for tk in ticker_expr.split('+') if tk.strip()]
    return any(is_covered_call_ticker(tk) for tk in parts)

def parse_period_range(period_str):
    def parse_bound(s, is_end=False):
        s_clean = re.sub(r'[/\-]', '.', s.strip()).strip('.')
        parts = [p.strip() for p in s_clean.split('.') if p.strip()]
        if len(parts) == 1:
            yr = int(parts[0])
            return pd.Timestamp(year=yr, month=12, day=31) if is_end else pd.Timestamp(year=yr, month=1, day=1)
        elif len(parts) == 2:
            yr, mo = int(parts[0]), int(parts[1])
            dt = pd.Timestamp(year=yr, month=mo, day=1)
            return dt + pd.offsets.MonthEnd(0) if is_end else dt
        else:
            yr, mo, dy = int(parts[0]), int(parts[1]), int(parts[2])
            return pd.Timestamp(year=yr, month=mo, day=dy)

    if '~' in period_str:
        s_str, e_str = period_str.split('~', 1)
        start_dt = parse_bound(s_str, is_end=False)
        end_dt = parse_bound(e_str, is_end=True)
    else:
        start_dt = parse_bound(period_str, is_end=False)
        end_dt = parse_bound(period_str, is_end=True)

    if end_dt < start_dt:
        start_dt, end_dt = end_dt, start_dt
    return start_dt, end_dt

def fetch_prices_and_dividends(code, start_date, end_date):
    try:
        c = code.strip().upper()
        yf_end = end_date + pd.Timedelta(days=1)
        ticker_code = f"{c}.KS" if is_krx_ticker(c) else c
        ticker = yf.Ticker(ticker_code)
        df = ticker.history(start=start_date, end=yf_end, auto_adjust=False)
        if df.empty and is_krx_ticker(c):
            ticker_code = f"{c}.KQ"
            ticker = yf.Ticker(ticker_code)
            df = ticker.history(start=start_date, end=yf_end, auto_adjust=False)
        if df.empty:
            return pd.Series(dtype=float), pd.Series(dtype=float)
        df.index = pd.to_datetime(df.index).tz_localize(None)
        df = df[(df.index >= start_date) & (df.index <= end_date)]
        if df.empty:
            return pd.Series(dtype=float), pd.Series(dtype=float)
        return df['Close'].dropna(), df['Dividends'].replace(0, pd.NA).dropna()
    except Exception:
        return pd.Series(dtype=float), pd.Series(dtype=float)

def append_to_etf_input(code):
    current_str = st.session_state.saved_etf
    items = [i.strip() for i in current_str.split(',') if i.strip()]
    if len(items) >= 4:
        st.toast("⚠️ 최대 4종목까지만 추가할 수 있습니다.", icon="⚠️")
    else:
        st.session_state.saved_etf = current_str + f", {code}" if current_str.strip() else code
        st.toast(f"✅ {code} 종목이 추가되었습니다.")
    st.session_state.focus_search = True

def remove_etf_item(idx_to_remove):
    items = [i.strip() for i in st.session_state.saved_etf.split(',') if i.strip()]
    if 0 <= idx_to_remove < len(items):
        items.pop(idx_to_remove)
        st.session_state.saved_etf = ", ".join(items)

def clear_etf_input():
    st.session_state.saved_etf = ""

# ==========================================
# UI 영역
# ==========================================
if st.session_state.run_clicked and not st.session_state.show_settings:
    li = st.session_state.last_inputs
    ref_cc_badge = ""
    if st.session_state.sim_result_data and st.session_state.sim_result_data.get('ref_cc_label'):
        ref_cc_badge = f'<span class="cond-pill highlight">🔄 생활비 기준: {st.session_state.sim_result_data["ref_cc_label"]} (비교종목 2영업일 전 매도)</span>'
    st.markdown(
        f"""
        <div class="cond-summary-bar">
            <span>📊 <b>적용 조건</b></span>
            <span class="cond-pill">💰 {li.get('cash', '5,000,000')}원</span>
            <span class="cond-pill">📅 {li.get('period', DEFAULT_PERIOD)}</span>
            <span class="cond-pill">💵 배당 {li.get('div', '재투자')}</span>
            {ref_cc_badge}
        </div>
        """,
        unsafe_allow_html=True
    )
    if st.button("⚙️ 테스트 환경 다시 설정하기", use_container_width=True):
        st.session_state.show_settings = True
        st.rerun()

if st.session_state.show_settings:
    st.title("📈 월배당 ETF 백테스트")

    with st.expander("📚 사용 설명서 및 데이터 기준 (터치하여 열기)", expanded=False):
        st.markdown(f"""
        ### 🚀 월배당 ETF & 배당풍차 백테스트 가이드
        국내외 월배당 ETF와 **배당풍차(교차 매매)** 전략의 과거 성과를 분석하는 도구입니다.

        #### 1️⃣ 투자 환경 설정
        * **초기 총 투자금:** 시뮬레이션 시작 시점의 원금을 입력합니다.
        * **백테스트 기간:** `{DEFAULT_PERIOD}`, `{NOW_KST.year}`, 또는 `{NOW_KST.year}.1.1~{NOW_KST.year}.12.28` 형식으로 설정 가능합니다.
        * **배당금 처리:** **재투자**(입금 즉시 추가 매수) 또는 **인출(생활비)**(현금 수령) 중 선택합니다.
        * **일반 종목 생활비 비교(T+2 매도 반영):** 커버드콜과 일반 종목(삼성전자 등 개별주, KODEX 200 등 일반 ETF)을 함께 선택하고 **인출(생활비)**을 고르면, **첫 번째 커버드콜의 배당 수령일과 인출 금액을 기준**으로 주식 결제 주기(**매도 후 2영업일 뒤 현금 입금**)를 반영해 배당 수령 **2영업일 전에 주식을 미리 매도**하고 결제일에 맞춰 동일 생활비를 인출합니다.

        #### 2️⃣ 종목 및 매수 방식 선택
        * **종목 코드:** 최대 4개 비교 가능 (예: `498400`, `005930`, 풍차 전략은 `498400 + 472150`처럼 `+` 사용)
        * **단일 종목 방식:** 거치식(일괄), 일/주/월 적립식 동시 비교 가능
        * **배당풍차 방식:** 일괄 매수 또는 **4분할/6분할 매수** 테스트

        #### 3️⃣ 🎯 수익 회전(Swing) 전략 테스트
        * **목표 수익 도달 시 익일 재매수:** `기본(적용 안함)`, `3% 수익`, `5% 수익` 등을 복수 선택해 차트에서 동시 비교합니다.
        * **배당락일 방어:** 수익 조건에 도달하더라도 **배당락일 전후 5일 이내라면 매도하지 않고 배당 권리를 확보**합니다.
        * **분할 매수 초기화:** 분할 매수 중 목표 수익 도달로 전량 매도 시, 커진 금액을 기준으로 새롭게 분할을 세팅합니다.

        ---
        #### 💡 데이터 한계 및 계산 기준
        * **순수 종가 사용:** 수정주가가 아닌 **실제 거래된 일별 종가(Close)** 기준으로 계산합니다.
        * **배당 기준 시점:** 배당락일(Ex-Dividend Date)에 권리를 획득하며, **실제 현금 입금은 4일 뒤** 반영됩니다.
        * **일반 종목 매도 결제:** 매도 체결일로부터 **2영업일(T+2 거래일) 후** 매도대금이 현금잔고로 입금되어 인출에 사용됩니다.
        * **풍차 매도 시점:** 배당락일 다음 거래일에 전량 매도 후 다음 종목으로 교체합니다.
        """)

    with st.expander("🔍 종목 검색 및 자동 추가 (국내/해외)", expanded=False):
        st.caption("종목명이나 티커(예: QQQ, 삼성전자, KODEX 200, 미국배당)를 입력 후 엔터(완료)를 누르세요.")
        search_kw = st.text_input("종목 검색어 입력", key="search_input_kw", placeholder="예: 삼성전자, KODEX 200, QQQ, 타겟위클리")

        if search_kw:
            with st.spinner("검색 중..."):
                search_kw_clean = search_kw.replace(" ", "").lower()
                matches = []
                for code, name in ALL_TICKERS.items():
                    if search_kw_clean in name.replace(" ", "").lower() or search_kw_clean == code.lower():
                        matches.append((code, name))
                try:
                    yf_url = f"https://query2.finance.yahoo.com/v1/finance/search?q={search_kw}&quotesCount=5&newsCount=0"
                    yf_headers = {'User-Agent': 'Mozilla/5.0'}
                    yf_res = requests.get(yf_url, headers=yf_headers, timeout=3)
                    if yf_res.status_code == 200:
                        for quote in yf_res.json().get('quotes', []):
                            sym = quote.get('symbol')
                            sname = quote.get('shortname', sym)
                            if sym and not sym.endswith('.KS') and not sym.endswith('.KQ'):
                                matches.append((sym, f"[해외] {sname}"))
                except Exception:
                    pass

                def sort_key(x):
                    c, n = x
                    clean_n = n.replace(" ", "").replace("[해외]", "").strip().lower()
                    exact_match = 0 if clean_n == search_kw_clean or c.lower() == search_kw_clean else 1
                    return (exact_match, len(n), n)

                matches.sort(key=sort_key)
                final_results = matches[:7]

                if final_results:
                    st.caption("👇 항목을 터치하면 아래 종목 코드란에 바로 추가됩니다.")
                    for code, name in final_results:
                        st.button(
                            f"➕ {name} ({code})",
                            key=f"add_btn_{code}",
                            on_click=append_to_etf_input,
                            args=(code,),
                            use_container_width=True
                        )
                else:
                    st.warning("검색 결과가 없습니다.")

        if st.session_state.focus_search:
            # 모바일에서는 가상 키보드가 화면을 가리지 않도록 데스크톱 화면에서만 자동 포커스
            components.html(
                """
                <script>
                const doc = window.parent.document;
                if (window.parent.innerWidth > 768) {
                    setTimeout(() => {
                        const inputs = Array.from(doc.querySelectorAll('input'));
                        const searchInput = inputs.find(input => (input.getAttribute('aria-label') || '').includes('종목 검색어 입력'));
                        if (searchInput) searchInput.focus();
                    }, 250);
                }
                </script>
                """, height=0, width=0
            )
            st.session_state.focus_search = False

    with st.container(border=True):
        st.subheader("⚙️ 테스트 환경")

        col1, col2 = st.columns(2)
        with col1:
            cash_input = st.text_input("초기 총 투자금 (원)", key="saved_cash", placeholder="5,000,000")
            period_input = st.text_input(
                f"백테스트 기간 (예: {NOW_KST.year} 또는 {DEFAULT_PERIOD})",
                key="saved_period",
                placeholder=DEFAULT_PERIOD
            )
        with col2:
            etf_input = st.text_input("종목 코드 (최대 4개, 풍차는 + 연결)", key="saved_etf", placeholder="498400, 472150, 498400 + 472150")

            # 모바일 편의를 위한 입력 종목 원터치 개별 삭제 칩
            parsed_etfs = [i.strip() for i in etf_input.split(',') if i.strip()]
            if parsed_etfs:
                st.markdown('<div class="mobile-chip-anchor"></div>', unsafe_allow_html=True)
                chip_cols = st.columns(len(parsed_etfs) + 1)
                for idx, item in enumerate(parsed_etfs):
                    with chip_cols[idx]:
                        st.button(f"✕ {item}", key=f"del_etf_{idx}", on_click=remove_etf_item, args=(idx,))
                with chip_cols[-1]:
                    st.button("🗑️ 전체비움", key="clear_all_etf", on_click=clear_etf_input)

            div_action_input = st.radio("배당금 처리", ["재투자", "인출(생활비)"], horizontal=True, key="saved_div_action")

        st.divider()

        col3, col4 = st.columns(2)
        with col3:
            strategy_options = st.multiselect(
                "단일 종목 매수 방식 (복수 선택)",
                ["거치식 (일괄 매수)", "적립식 (매일)", "적립식 (매주)", "적립식 (매월)"],
                key="saved_strategy"
            )

        with col4:
            has_wm = '+' in etf_input
            strategy_options_wm = st.multiselect(
                "배당풍차 매수 방식 (+ 종목 포함 시 활성)",
                ["일괄 매수", "분할 매수 (4분할)", "분할 매수 (6분할)"],
                key="saved_strategy_wm",
                disabled=not has_wm
            )

        rot_options_input = st.multiselect(
            "🎯 목표 수익 달성 시 익일 재매수",
            ["기본 (적용 안함)", "3% 수익", "5% 수익", "10% 수익", "20% 수익", "30% 수익", "50% 수익"],
            key="saved_rot",
            help="복수 선택 시 차트에 동시 비교되며, 배당락일 전후 5일 이내에는 매도하지 않고 배당을 방어합니다."
        )
        st.caption("※ 복수 선택 시 차트에 동시 비교 · 배당락일 ±5일 자동 방어")

        run_btn = st.button("🚀 시뮬레이션 실행", type="primary", use_container_width=True)

        # 모바일 숫자 키패드(inputmode) 연동 및 데스크톱 엔터 단축키 바인딩
        components.html(
            """
            <script>
            const doc = window.parent.document;

            // 모바일에서 초기 총 투자금 터치 시 숫자 키패드 호출
            function applyMobileInputModes() {
                const inputs = Array.from(doc.querySelectorAll('input'));
                const cashEl = inputs.find(el => (el.getAttribute('aria-label') || '').includes('초기 총 투자금'));
                if (cashEl && cashEl.getAttribute('inputmode') !== 'numeric') {
                    cashEl.setAttribute('inputmode', 'numeric');
                }
            }
            applyMobileInputModes();
            setTimeout(applyMobileInputModes, 400);

            if (!doc.window_enter_bound) {
                doc.window_enter_bound = true;

                doc.addEventListener('keydown', function(e) {
                    if (e.key === 'Enter') {
                        const active = doc.activeElement;
                        if (active) {
                            const ariaLabel = active.getAttribute('aria-label') || "";
                            if (ariaLabel.includes('검색어')) return;
                            if (active.getAttribute('role') === 'combobox' || active.closest('[data-baseweb="select"]')) return;
                        }
                        const buttons = Array.from(doc.querySelectorAll('button'));
                        const runBtn = buttons.find(b => b.innerText && b.innerText.includes('시뮬레이션 실행'));
                        if (runBtn) setTimeout(() => { runBtn.click(); }, 150);
                    }
                });

                doc.addEventListener('click', function(e) {
                    if (window.parent.innerWidth <= 768) return;
                    let target = e.target;
                    while (target && target !== doc) {
                        if (target.tagName === 'SUMMARY' && target.innerText.includes('종목 검색 및 자동 추가')) {
                            setTimeout(() => {
                                const inputs = Array.from(doc.querySelectorAll('input'));
                                const searchInput = inputs.find(input => (input.getAttribute('aria-label') || '').includes('종목 검색어 입력'));
                                if (searchInput) searchInput.focus();
                            }, 200);
                            break;
                        }
                        target = target.parentNode;
                    }
                });
            }
            </script>
            """, height=0, width=0
        )

    if run_btn or st.session_state.do_run:
        st.session_state.do_run = False

        st.session_state.last_inputs = {
            'cash': cash_input, 'period': period_input, 'div': div_action_input,
            'etf': etf_input, 'strat': strategy_options, 'strat_wm': strategy_options_wm,
            'rot': rot_options_input
        }

        with st.spinner('데이터 통합 분석 중...'):
            safe_cash = cash_input if cash_input and cash_input.strip() else "5000000"
            clean_cash = re.sub(r'[^0-9.]', '', safe_cash)
            INITIAL_CASH = float(clean_cash) if clean_cash else 5000000.0

            safe_period = period_input if period_input and period_input.strip() else DEFAULT_PERIOD
            safe_etf = etf_input if etf_input and etf_input.strip() else "498400, 472150, 498400 + 472150"

            try:
                start_dt, end_dt = parse_period_range(safe_period)
            except Exception:
                start_dt = pd.Timestamp(year=NOW_KST.year, month=1, day=1)
                end_dt = pd.Timestamp(year=NOW_KST.year, month=NOW_KST.month, day=1) + pd.offsets.MonthEnd(0)

            raw_target_strs = [t.strip().upper() for t in safe_etf.split(',') if t.strip()][:4]
            targets = []
            compare_keys = []

            strats_single = strategy_options if strategy_options else ["거치식 (일괄 매수)"]
            strats_wm = strategy_options_wm if strategy_options_wm else ["일괄 매수"]
            rot_opts = rot_options_input if rot_options_input else ["기본 (적용 안함)"]

            for t in raw_target_strs:
                t_is_cc = is_covered_call_target(t)
                for rot in rot_opts:
                    pt_val = 0.0
                    pt_suffix = ""
                    if "3%" in rot: pt_val = 0.03; pt_suffix = " [3% 수익]"
                    elif "5%" in rot: pt_val = 0.05; pt_suffix = " [5% 수익]"
                    elif "10%" in rot: pt_val = 0.10; pt_suffix = " [10% 수익]"
                    elif "20%" in rot: pt_val = 0.20; pt_suffix = " [20% 수익]"
                    elif "30%" in rot: pt_val = 0.30; pt_suffix = " [30% 수익]"
                    elif "50%" in rot: pt_val = 0.50; pt_suffix = " [50% 수익]"

                    if '+' in t:
                        for strat in strats_wm:
                            key = f"{t}_{strat}_{pt_val}"
                            targets.append({
                                'key': key, 'ticker': t, 'strategy': strat, 'pt_val': pt_val,
                                'is_cc': t_is_cc, 'name': f"풍차({t}) - {strat}{pt_suffix}"
                            })
                            compare_keys.append(key)
                    else:
                        for strat in strats_single:
                            key = f"{t}_{strat}_{pt_val}"
                            targets.append({
                                'key': key, 'ticker': t, 'strategy': strat, 'pt_val': pt_val,
                                'is_cc': t_is_cc, 'name': f"{get_stock_info(t)} ({strat}){pt_suffix}"
                            })
                            compare_keys.append(key)

            all_tickers_needed = set()
            for target in targets:
                for tk in target['ticker'].split('+'):
                    all_tickers_needed.add(tk.strip())

            target_raw_data = {}
            for tk in all_tickers_needed:
                p, d = fetch_prices_and_dividends(tk, start_dt, end_dt)
                if not p.empty:
                    target_raw_data[tk] = (p, d)

            if not target_raw_data:
                st.error("종목 데이터를 불러올 수 없습니다.")
                st.stop()

            all_trading_dates = sorted(list(set(d for p, _ in target_raw_data.values() for d in p.index)))
            date_to_idx = {d: idx for idx, d in enumerate(all_trading_dates)}
            processed_data = {
                tk: (p.reindex(all_trading_dates).ffill(), d.reindex(all_trading_dates).fillna(0.0))
                for tk, (p, d) in target_raw_data.items()
            }

            # 유효 데이터가 존재하는 종목 기준으로 첫 번째 커버드콜 및 비커버드콜 동시 선택 여부 확인
            valid_raw_strs = [
                t for t in raw_target_strs
                if all(tk.strip() in processed_data for tk in t.split('+') if tk.strip())
            ]
            valid_cc_raws = [t for t in valid_raw_strs if is_covered_call_target(t)]
            valid_non_cc_raws = [t for t in valid_raw_strs if not is_covered_call_target(t)]

            use_cc_withdrawal_benchmark = (
                div_action_input == "인출(생활비)"
                and len(valid_raw_strs) >= 2
                and len(valid_cc_raws) >= 1
                and len(valid_non_cc_raws) >= 1
            )
            first_cc_raw = valid_cc_raws[0] if use_cc_withdrawal_benchmark else None
            ref_cc_display_label = (
                f"풍차({first_cc_raw})" if (first_cc_raw and '+' in first_cc_raw)
                else (get_stock_info(first_cc_raw) if first_cc_raw else "")
            )

            temp_s = pd.Series(index=all_trading_dates, data=range(len(all_trading_dates)))
            chart_labels = sorted([
                d.strftime('%Y/%m/%d')
                for d in temp_s.groupby([temp_s.index.isocalendar().year, temp_s.index.isocalendar().week]).tail(1).index
            ])

            all_sim_data = {}
            # (raw_ticker, strategy, pt_val) -> {payout_date: withdrawn_amount}
            cc_payout_schedules = {}
            first_cc_fallback_schedule = None

            # 커버드콜 종목을 먼저 시뮬레이션하여 배당 인출 스케줄을 확보한 뒤 비커버드콜 종목에 적용
            ordered_targets = (
                [tg for tg in targets if tg['is_cc']] + [tg for tg in targets if not tg['is_cc']]
                if use_cc_withdrawal_benchmark else targets
            )

            for target in ordered_targets:
                t_key = target['key']
                raw_expr = target['ticker']
                t_tickers = [tk.strip() for tk in raw_expr.split('+') if tk.strip()]
                is_windmill = len(t_tickers) > 1
                strat = target['strategy']
                pt_val = target.get('pt_val', 0.0)
                is_cc_item = target.get('is_cc', False)

                if any(tk not in processed_data for tk in t_tickers):
                    continue

                is_synthetic_withdraw = bool(use_cc_withdrawal_benchmark and not is_cc_item)
                ref_withdraw_schedule = {}
                if is_synthetic_withdraw and first_cc_raw:
                    ref_withdraw_schedule = (
                        cc_payout_schedules.get((first_cc_raw, strat, pt_val))
                        or cc_payout_schedules.get((first_cc_raw, strats_wm[0], pt_val))
                        or cc_payout_schedules.get((first_cc_raw, strats_single[0], pt_val))
                        or first_cc_fallback_schedule
                        or {}
                    )

                # T+2 결제 반영: 기준 커버드콜 배당 수령일보다 2영업일(거래일) 앞서 매도 스케줄 구성
                sell_plan_by_date = {}
                if is_synthetic_withdraw and ref_withdraw_schedule:
                    for p_date, w_amt in sorted(ref_withdraw_schedule.items()):
                        if w_amt <= 0 or p_date not in date_to_idx:
                            continue
                        p_idx = date_to_idx[p_date]
                        sell_idx = max(0, p_idx - 2)
                        settle_idx = min(len(all_trading_dates) - 1, sell_idx + 2)
                        w_idx = max(p_idx, settle_idx)

                        s_date = all_trading_dates[sell_idx]
                        stl_date = all_trading_dates[settle_idx]
                        w_date = all_trading_dates[w_idx]

                        sell_plan_by_date.setdefault(s_date, []).append({
                            'settle_date': stl_date,
                            'withdraw_date': w_date,
                            'target_amt': float(w_amt)
                        })

                is_windmill_split = is_windmill and strat in ["일괄 매수", "분할 매수 (4분할)", "분할 매수 (6분할)"]

                if is_windmill_split:
                    if "4분할" in strat: N_splits = 4
                    elif "6분할" in strat: N_splits = 6
                    else: N_splits = 1
                    invest_dates_set = set()
                else:
                    N_splits = 1
                    if strat == "거치식 (일괄 매수)":
                        invest_dates_set = {all_trading_dates[0]}
                    elif strat == "적립식 (매일)":
                        invest_dates_set = set(all_trading_dates)
                    elif strat == "적립식 (매주)":
                        invest_dates_set = set(temp_s.groupby([temp_s.index.isocalendar().year, temp_s.index.isocalendar().week]).head(1).index)
                    else:
                        invest_dates_set = set(temp_s.groupby([temp_s.index.year, temp_s.index.month]).head(1).index)

                reserve_cash, available_cash, staged_cash = (0.0, 0.0, INITIAL_CASH) if is_windmill_split else (INITIAL_CASH, 0.0, 0.0)
                unsettled_cash = 0.0
                total_shares, total_withdrawn, total_dividend = 0, 0.0, 0.0
                total_realized_profit = 0.0

                history, summary, asset_by_date, monthly_data = [], [], {}, {}
                recorded_payouts = {}
                pending_settlements = {}  # settle_date -> list of {'amount', 'ticker', 'price', 'shares'}
                pending_withdrawals = {}  # withdraw_date -> target_amount

                prev_asset = INITIAL_CASH
                reinvest_flag, windmill_swap_pending, pending_profit_reinvest = False, False, False
                current_idx = 0
                current_ticker = t_tickers[current_idx]
                pending_dividends, scheduled_buys = {}, {}

                avg_buy_price = 0.0

                def schedule_buys(amount, from_idx, target_tk, n_split):
                    if amount <= 0:
                        return
                    if n_split == 1:
                        scheduled_buys[all_trading_dates[from_idx]] = scheduled_buys.get(all_trading_dates[from_idx], 0.0) + amount
                        return
                    b_div_series = processed_data[target_tk][1]
                    from_date = all_trading_dates[from_idx]
                    future_div_dates = b_div_series[(b_div_series.index > from_date) & (b_div_series > 0)].index
                    if len(future_div_dates) > 0:
                        target_date = future_div_dates[0]
                        target_idx = date_to_idx[target_date]
                        end_idx = max(from_idx, target_idx - 1)
                    else:
                        end_idx = min(len(all_trading_dates) - 1, from_idx + 20)
                    if end_idx <= from_idx:
                        scheduled_buys[all_trading_dates[from_idx]] = scheduled_buys.get(all_trading_dates[from_idx], 0.0) + amount
                    else:
                        step = (end_idx - from_idx) / (n_split - 1)
                        cash_per = amount / n_split
                        for i in range(n_split):
                            idx = end_idx if i == n_split - 1 else from_idx + int(round(i * step))
                            buy_date = all_trading_dates[idx]
                            scheduled_buys[buy_date] = scheduled_buys.get(buy_date, 0.0) + cash_per

                if is_windmill_split:
                    schedule_buys(INITIAL_CASH, 0, current_ticker, N_splits)

                for d_idx, date in enumerate(all_trading_dates):
                    price = processed_data[current_ticker][0][date]
                    if pd.isna(price):
                        continue

                    month_str = date.strftime('%Y.%m')
                    if month_str not in monthly_data:
                        monthly_data[month_str] = {
                            'div_per_share': 0.0, 'div_total': 0.0,
                            'withdrawn_total': 0.0, 'sold_shares': 0,
                            'end_asset': 0.0, 'end_price': 0.0
                        }

                    # 1) T+2 매도 결제 대금 입금 처리 (2영업일 전 매도분 정산)
                    if date in pending_settlements:
                        for stl in pending_settlements.pop(date):
                            stl_amt = float(stl['amount'])
                            unsettled_cash = max(0.0, unsettled_cash - stl_amt)
                            available_cash += stl_amt
                            history.append({
                                '날짜': date.strftime('%Y/%m/%d'), '구분': '매도대금(입금)', '종목': stl['ticker'],
                                '단가': float(stl['price']), '수량': int(stl['shares']), '거래금액': stl_amt,
                                '현금잔고': float(reserve_cash + available_cash + staged_cash),
                                '미결제현금': float(unsettled_cash),
                                '총자산': float(reserve_cash + available_cash + staged_cash + unsettled_cash + (total_shares * price))
                            })

                    if windmill_swap_pending:
                        sell_amount = total_shares * price
                        realized_profit = sell_amount - (total_shares * avg_buy_price)
                        total_realized_profit += realized_profit

                        history.append({
                            '날짜': date.strftime('%Y/%m/%d'), '구분': '풍차매도', '종목': current_ticker,
                            '단가': float(price), '수량': int(total_shares), '거래금액': float(sell_amount),
                            '현금잔고': float(reserve_cash + available_cash + staged_cash + sell_amount),
                            '미결제현금': float(unsettled_cash),
                            '총자산': float(reserve_cash + available_cash + staged_cash + unsettled_cash + sell_amount)
                        })
                        total_shares = 0
                        avg_buy_price = 0.0
                        current_idx = (current_idx + 1) % len(t_tickers)
                        current_ticker = t_tickers[current_idx]
                        price = processed_data[current_ticker][0][date]

                        if is_windmill_split:
                            staged_cash += sell_amount
                            keys_to_remove = [k for k in scheduled_buys.keys() if k > date]
                            for k in keys_to_remove:
                                del scheduled_buys[k]
                            schedule_buys(staged_cash, d_idx, current_ticker, N_splits)
                        else:
                            available_cash += sell_amount
                            reinvest_flag = True
                        windmill_swap_pending = False

                    # 2) 배당락일 배당 권리 발생 확인 (실제 입금은 +4일 뒤)
                    div = processed_data[current_ticker][1][date]
                    if div > 0 and total_shares > 0:
                        div_amount = total_shares * float(div)
                        monthly_data[month_str]['div_per_share'] += float(div)
                        monthly_data[month_str]['div_total'] += div_amount
                        total_dividend += div_amount
                        target_payout_date = date + pd.Timedelta(days=4)
                        valid_dates = [d for d in all_trading_dates if d >= target_payout_date]
                        actual_payout_date = valid_dates[0] if valid_dates else all_trading_dates[-1]
                        if actual_payout_date not in pending_dividends:
                            pending_dividends[actual_payout_date] = []
                        pending_dividends[actual_payout_date].append({
                            'amount': div_amount, 'ticker': current_ticker, 'div_per_share': float(div), 'shares': int(total_shares)
                        })
                        if is_windmill:
                            windmill_swap_pending = True

                    # 3) 배당금 실제 입금 또는 인출 처리
                    if date in pending_dividends:
                        for p_div in pending_dividends[date]:
                            amt = float(p_div['amount'])
                            if div_action_input == "재투자":
                                action_gubun = '배당금(입금)'
                                if is_windmill_split:
                                    staged_cash += amt
                                    scheduled_buys[date] = scheduled_buys.get(date, 0.0) + amt
                                else:
                                    available_cash += amt
                                    reinvest_flag = True
                            elif is_synthetic_withdraw:
                                # 비커버드콜 비교 종목의 자체 분기/연배당은 계좌 현금으로 입금되어 생활비 인출 재원으로 활용
                                action_gubun = '배당금(입금)'
                                available_cash += amt
                            else:
                                action_gubun = '배당금(인출)'
                                total_withdrawn += amt
                                monthly_data[month_str]['withdrawn_total'] += amt
                                recorded_payouts[date] = recorded_payouts.get(date, 0.0) + amt

                            history.append({
                                '날짜': date.strftime('%Y/%m/%d'), '구분': action_gubun, '종목': p_div['ticker'],
                                '단가': p_div['div_per_share'], '수량': p_div['shares'], '거래금액': amt,
                                '현금잔고': float(reserve_cash + available_cash + staged_cash),
                                '미결제현금': float(unsettled_cash),
                                '총자산': float(reserve_cash + available_cash + staged_cash + unsettled_cash + (total_shares * price))
                            })

                    # 4) 당일 예정된 비커버드콜 비교 종목 생활비 인출 실행 (T+2 결제 완료 후 출금)
                    if is_synthetic_withdraw and date in pending_withdrawals:
                        target_w_today = float(pending_withdrawals.pop(date))
                        withdraw_amt = min(available_cash, target_w_today)
                        if withdraw_amt > 0:
                            available_cash -= withdraw_amt
                            total_withdrawn += withdraw_amt
                            monthly_data[month_str]['withdrawn_total'] += withdraw_amt
                            history.append({
                                '날짜': date.strftime('%Y/%m/%d'), '구분': '생활비(인출)', '종목': current_ticker,
                                '단가': float(price), '수량': int(total_shares), '거래금액': float(withdraw_amt),
                                '현금잔고': float(reserve_cash + available_cash + staged_cash),
                                '미결제현금': float(unsettled_cash),
                                '총자산': float(reserve_cash + available_cash + staged_cash + unsettled_cash + (total_shares * price))
                            })

                    # 5) 정기/일괄/분할 매수 실행 (예약된 생활비 인출용 현금은 보호)
                    if not is_windmill_split and date in invest_dates_set:
                        reserve_cash -= (INITIAL_CASH / len(invest_dates_set))
                        available_cash += (INITIAL_CASH / len(invest_dates_set))

                    if is_windmill_split and date in scheduled_buys:
                        buy_cash = min(scheduled_buys[date], staged_cash)
                        if buy_cash > 0 and not pd.isna(price):
                            shares_to_buy = int(buy_cash // price)
                            if shares_to_buy > 0:
                                cost = shares_to_buy * price
                                staged_cash -= cost
                                if total_shares == 0:
                                    avg_buy_price = price
                                else:
                                    avg_buy_price = ((total_shares * avg_buy_price) + cost) / (total_shares + shares_to_buy)
                                total_shares += shares_to_buy
                                gubun_text = f'매수({N_splits}분할)' if N_splits > 1 else '일괄매수'
                                history.append({
                                    '날짜': date.strftime('%Y/%m/%d'), '구분': gubun_text, '종목': current_ticker,
                                    '단가': float(price), '수량': shares_to_buy, '거래금액': float(cost),
                                    '현금잔고': float(reserve_cash + available_cash + staged_cash),
                                    '미결제현금': float(unsettled_cash),
                                    '총자산': float(reserve_cash + available_cash + staged_cash + unsettled_cash + (total_shares * price))
                                })

                    if not is_windmill_split:
                        earmarked_cash = 0.0
                        if is_synthetic_withdraw and pending_withdrawals:
                            earmarked_cash = max(0.0, sum(pending_withdrawals.values()) - unsettled_cash)
                        buyable_cash = max(0.0, available_cash - earmarked_cash)

                        if (date in invest_dates_set or reinvest_flag) and not pd.isna(price) and buyable_cash >= price:
                            shares_to_buy = int(buyable_cash // price)
                            if shares_to_buy > 0:
                                cost = shares_to_buy * price
                                available_cash -= cost
                                if total_shares == 0:
                                    avg_buy_price = price
                                else:
                                    avg_buy_price = ((total_shares * avg_buy_price) + cost) / (total_shares + shares_to_buy)
                                total_shares += shares_to_buy
                                gubun_text = '매수'
                                if reinvest_flag and date not in invest_dates_set:
                                    gubun_text = '배당재투자'
                                elif reinvest_flag and date in invest_dates_set:
                                    gubun_text = '매수+재투자'
                                history.append({
                                    '날짜': date.strftime('%Y/%m/%d'), '구분': gubun_text, '종목': current_ticker,
                                    '단가': float(price), '수량': shares_to_buy, '거래금액': float(cost),
                                    '현금잔고': float(reserve_cash + available_cash),
                                    '미결제현금': float(unsettled_cash),
                                    '총자산': float(reserve_cash + available_cash + unsettled_cash + (total_shares * price))
                                })
                        reinvest_flag = False

                    # 6) 비커버드콜 비교 종목 2영업일 전 선매도 실행 (D+2 입금 후 인출 예약)
                    if is_synthetic_withdraw and date in sell_plan_by_date and not pd.isna(price) and price > 0:
                        for plan in sell_plan_by_date[date]:
                            stl_date = plan['settle_date']
                            w_date = plan['withdraw_date']
                            target_w_amt = float(plan['target_amt'])

                            future_stl = sum(
                                item['amount']
                                for s_dt, items in pending_settlements.items()
                                if s_dt <= w_date
                                for item in items
                            )
                            future_own_div = sum(
                                item['amount']
                                for p_dt, items in pending_dividends.items()
                                if date < p_dt <= w_date
                                for item in items
                            )
                            future_w = sum(
                                amt
                                for pw_dt, amt in pending_withdrawals.items()
                                if pw_dt <= w_date
                            )
                            projected_cash = max(0.0, available_cash + future_stl + future_own_div - future_w)

                            if projected_cash < target_w_amt and total_shares > 0:
                                shortfall = target_w_amt - projected_cash
                                shares_to_sell = min(int(total_shares), int(math.ceil(shortfall / float(price))))
                                if shares_to_sell > 0:
                                    sell_amount = float(shares_to_sell * price)
                                    realized_profit = sell_amount - (shares_to_sell * avg_buy_price)
                                    total_realized_profit += realized_profit
                                    total_shares -= shares_to_sell
                                    if total_shares == 0:
                                        avg_buy_price = 0.0
                                    monthly_data[month_str]['sold_shares'] += shares_to_sell

                                    if stl_date > date:
                                        unsettled_cash += sell_amount
                                        pending_settlements.setdefault(stl_date, []).append({
                                            'amount': sell_amount,
                                            'ticker': current_ticker,
                                            'price': float(price),
                                            'shares': int(shares_to_sell)
                                        })
                                    else:
                                        available_cash += sell_amount

                                    history.append({
                                        '날짜': date.strftime('%Y/%m/%d'), '구분': '생활비매도', '종목': current_ticker,
                                        '단가': float(price), '수량': int(shares_to_sell), '거래금액': sell_amount,
                                        '현금잔고': float(reserve_cash + available_cash + staged_cash),
                                        '미결제현금': float(unsettled_cash),
                                        '총자산': float(reserve_cash + available_cash + staged_cash + unsettled_cash + (total_shares * price))
                                    })

                            if w_date > date:
                                pending_withdrawals[w_date] = pending_withdrawals.get(w_date, 0.0) + target_w_amt
                            else:
                                withdraw_amt = min(available_cash, target_w_amt)
                                if withdraw_amt > 0:
                                    available_cash -= withdraw_amt
                                    total_withdrawn += withdraw_amt
                                    monthly_data[month_str]['withdrawn_total'] += withdraw_amt
                                    history.append({
                                        '날짜': date.strftime('%Y/%m/%d'), '구분': '생활비(인출)', '종목': current_ticker,
                                        '단가': float(price), '수량': int(total_shares), '거래금액': float(withdraw_amt),
                                        '현금잔고': float(reserve_cash + available_cash + staged_cash),
                                        '미결제현금': float(unsettled_cash),
                                        '총자산': float(reserve_cash + available_cash + staged_cash + unsettled_cash + (total_shares * price))
                                    })

                    # 7) 수익확정 익일 재매수 (예약된 생활비 인출용 현금은 보호)
                    if pending_profit_reinvest and not pd.isna(price) and not is_windmill_split:
                        earmarked_cash = 0.0
                        if is_synthetic_withdraw and pending_withdrawals:
                            earmarked_cash = max(0.0, sum(pending_withdrawals.values()) - unsettled_cash)
                        buyable_cash = max(0.0, available_cash - earmarked_cash)

                        if buyable_cash >= price:
                            shares_to_buy = int(buyable_cash // price)
                            if shares_to_buy > 0:
                                cost = shares_to_buy * price
                                available_cash -= cost
                                if total_shares == 0:
                                    avg_buy_price = price
                                else:
                                    avg_buy_price = ((total_shares * avg_buy_price) + cost) / (total_shares + shares_to_buy)
                                total_shares += shares_to_buy
                                history.append({
                                    '날짜': date.strftime('%Y/%m/%d'), '구분': '🔄수익확정 재매수', '종목': current_ticker,
                                    '단가': float(price), '수량': shares_to_buy, '거래금액': float(cost),
                                    '현금잔고': float(reserve_cash + available_cash + staged_cash),
                                    '미결제현금': float(unsettled_cash),
                                    '총자산': float(reserve_cash + available_cash + staged_cash + unsettled_cash + (total_shares * price))
                                })
                        pending_profit_reinvest = False

                    # 8) 목표 수익 달성 시 수익실현 매도
                    if pt_val > 0.0:
                        if total_shares > 0 and avg_buy_price > 0:
                            current_return = (price - avg_buy_price) / avg_buy_price
                            if current_return >= pt_val:
                                b_div_series = processed_data[current_ticker][1]
                                div_dates = b_div_series[b_div_series > 0].index
                                min_diff = min([abs((d - date).days) for d in div_dates]) if len(div_dates) > 0 else 999

                                if min_diff >= 5:
                                    sell_amount = total_shares * price
                                    realized_profit = sell_amount - (total_shares * avg_buy_price)
                                    total_realized_profit += realized_profit

                                    pt_percent_str = f"{int(pt_val * 100)}%"
                                    history.append({
                                        '날짜': date.strftime('%Y/%m/%d'), '구분': f'🎯수익실현({pt_percent_str})', '종목': current_ticker,
                                        '단가': float(price), '수량': int(total_shares), '거래금액': float(sell_amount),
                                        '현금잔고': float(reserve_cash + available_cash + staged_cash + sell_amount),
                                        '미결제현금': float(unsettled_cash),
                                        '총자산': float(reserve_cash + available_cash + staged_cash + unsettled_cash + sell_amount)
                                    })

                                    if is_windmill_split:
                                        staged_cash += (available_cash + sell_amount)
                                        available_cash = 0.0
                                        total_shares = 0
                                        avg_buy_price = 0.0

                                        keys_to_remove = [k for k in scheduled_buys.keys() if k > date]
                                        for k in keys_to_remove:
                                            del scheduled_buys[k]

                                        if d_idx + 1 < len(all_trading_dates):
                                            schedule_buys(staged_cash, d_idx + 1, current_ticker, N_splits)
                                    else:
                                        available_cash += sell_amount
                                        total_shares = 0
                                        avg_buy_price = 0.0
                                        pending_profit_reinvest = True

                    cur_asset = float(reserve_cash + available_cash + staged_cash + unsettled_cash + (total_shares * price))
                    monthly_data[month_str]['end_asset'] = cur_asset
                    monthly_data[month_str]['end_price'] = float(price)
                    if date.strftime('%Y/%m/%d') in chart_labels:
                        asset_by_date[date.strftime('%Y/%m/%d')] = cur_asset
                        summary.append({
                            '기간': date.strftime('%Y/%m/%d'), '기말단가': float(price), '기말자산': cur_asset,
                            '증감': float(cur_asset - prev_asset), '수익률': float(((cur_asset / INITIAL_CASH) - 1) * 100)
                        })
                        prev_asset = cur_asset

                if use_cc_withdrawal_benchmark and raw_expr == first_cc_raw:
                    cc_payout_schedules[(raw_expr, strat, pt_val)] = recorded_payouts
                    if first_cc_fallback_schedule is None:
                        first_cc_fallback_schedule = recorded_payouts

                last_price = float(processed_data[current_ticker][0][all_trading_dates[-1]])
                last_eval_asset = float(reserve_cash + available_cash + staged_cash + unsettled_cash + (total_shares * last_price))
                history.append({
                    '날짜': all_trading_dates[-1].strftime('%Y/%m/%d'), '구분': '최종평가', '종목': current_ticker,
                    '단가': last_price, '수량': int(total_shares),
                    '거래금액': 0.0,
                    '현금잔고': float(reserve_cash + available_cash + staged_cash),
                    '미결제현금': float(unsettled_cash),
                    '총자산': last_eval_asset
                })

                monthly_list, prev_m_asset = [], INITIAL_CASH
                for m_str in sorted(monthly_data.keys()):
                    m_data = monthly_data[m_str]
                    div_yield = (m_data['div_per_share'] / m_data['end_price'] * 100) if m_data['end_price'] > 0 else 0.0
                    monthly_list.append({
                        '기간': m_str,
                        '주당배당': m_data['div_per_share'],
                        '배당률': div_yield,
                        '배당합계': m_data['div_total'],
                        '인출합계': m_data['withdrawn_total'],
                        '매도수량': int(m_data['sold_shares']),
                        '기말자산': m_data['end_asset'],
                        '증감': m_data['end_asset'] - prev_m_asset
                    })
                    prev_m_asset = m_data['end_asset']

                real_total_asset = last_eval_asset + total_withdrawn

                all_sim_data[t_key] = {
                    'name': target['name'],
                    'summary': summary,
                    'history': history,
                    'monthly_summary': monthly_list,
                    'chart_values': [asset_by_date.get(lbl, INITIAL_CASH) for lbl in chart_labels],
                    'final_asset': last_eval_asset,
                    'div_action': div_action_input,
                    'is_synthetic_withdraw': is_synthetic_withdraw,
                    'ref_cc_name': ref_cc_display_label if is_synthetic_withdraw else "",
                    'initial_cash': INITIAL_CASH,
                    'total_dividend': total_dividend,
                    'total_realized_profit': total_realized_profit,
                    'total_withdrawn': total_withdrawn,
                    'total_profit': real_total_asset - INITIAL_CASH,
                    'profit_rate': ((real_total_asset / INITIAL_CASH) - 1) * 100
                }

            st.session_state.sim_result_data = {
                'initial_cash': INITIAL_CASH,
                'compare_keys': [k for k in compare_keys if k in all_sim_data],
                'labels': chart_labels,
                'all_data': all_sim_data,
                'ref_cc_label': ref_cc_display_label if use_cc_withdrawal_benchmark else ""
            }
            st.session_state.run_clicked, st.session_state.show_settings = True, False
            st.rerun()

# ==========================================
# 결과 출력 영역 (모바일 최적화 인터랙션 UI)
# ==========================================
if st.session_state.run_clicked and not st.session_state.show_settings and st.session_state.sim_result_data:
    res = st.session_state.sim_result_data
    datasets = []
    colors = ['#C62828', '#1565C0', '#2E7D32', '#EF6C00', '#6A1B9A', '#00838F', '#AD1457', '#9E9D24', '#4527A0', '#00695C', '#D84315', '#0277BD', '#558B2F', '#4527A0', '#F9A825']
    for idx, k in enumerate(res['compare_keys']):
        d = res['all_data'][k]
        datasets.append({
            'label': d['name'],
            'data': d['chart_values'],
            'borderColor': colors[idx % len(colors)],
            'backgroundColor': colors[idx % len(colors)],
            'tension': 0.3,
            'fill': False,
            'borderWidth': 2.5,
            'pointRadius': 0,
            'pointHoverRadius': 5,
            'pointHitRadius': 14
        })

    html_template = """
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
        <style>
            * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
            body {
                font-family: -apple-system, BlinkMacSystemFont, "Pretendard", system-ui, Roboto, sans-serif;
                background: #f8fafc;
                padding: 8px;
                color: #1e293b;
                margin: 0;
                font-variant-numeric: tabular-nums;
            }

            /* 상단 차트 박스 & 가로 스크롤 범례 칩 */
            .chart-box {
                background: #ffffff;
                border-radius: 14px;
                padding: 12px;
                margin-bottom: 14px;
                box-shadow: 0 1px 4px rgba(15, 23, 42, 0.06);
                border: 1px solid #e2e8f0;
            }
            .pill-legend {
                display: flex;
                gap: 6px;
                overflow-x: auto;
                padding-bottom: 8px;
                margin-bottom: 6px;
                scrollbar-width: none;
                -webkit-overflow-scrolling: touch;
            }
            .pill-legend::-webkit-scrollbar { display: none; }
            .legend-chip {
                display: inline-flex;
                align-items: center;
                gap: 6px;
                padding: 5px 10px;
                border-radius: 999px;
                font-size: 12px;
                font-weight: 600;
                white-space: nowrap;
                cursor: pointer;
                border: 1.5px solid #e2e8f0;
                background: #f8fafc;
                color: #475569;
                transition: all 0.15s ease;
                flex: 0 0 auto;
            }
            .legend-chip.active {
                background: #ffffff;
                color: #0f172a;
                box-shadow: 0 2px 6px rgba(0, 0, 0, 0.08);
            }
            .legend-dot {
                width: 9px;
                height: 9px;
                border-radius: 50%;
                flex-shrink: 0;
            }
            .chart-canvas-wrap {
                position: relative;
                width: 100%;
                height: 320px;
            }

            /* 카드 상단 툴바 */
            .cards-toolbar {
                display: flex;
                justify-content: space-between;
                align-items: center;
                margin-bottom: 8px;
                padding: 0 2px;
            }
            .cards-hint {
                font-size: 12px;
                color: #64748b;
                font-weight: 500;
            }
            .mini-toggle-btn {
                display: none;
                padding: 5px 10px;
                font-size: 12px;
                font-weight: 600;
                color: #334155;
                background: #ffffff;
                border: 1px solid #cbd5e1;
                border-radius: 8px;
                cursor: pointer;
            }

            /* 전략 요약 카드 그리드 (PC: 그리드 / 모바일: 스와이프 캐러셀 기본) */
            .card-grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(235px, 1fr));
                gap: 12px;
                margin-bottom: 16px;
            }
            .card {
                background: #ffffff;
                padding: 14px;
                border-radius: 14px;
                border: 1px solid #e2e8f0;
                border-top: 4px solid #94a3b8;
                box-shadow: 0 2px 5px rgba(0, 0, 0, 0.04);
                transition: all 0.2s ease;
                cursor: pointer;
                position: relative;
            }
            .card.is-active {
                opacity: 1;
            }
            .card.is-inactive {
                opacity: 0.76;
                background: #fcfdff;
            }
            .card h3 {
                font-size: 13.5px;
                margin: 0 0 10px 0;
                color: #0f172a;
                font-weight: 700;
                padding-right: 28px;
                line-height: 1.35;
                word-break: keep-all;
            }
            .ref-note {
                font-size: 11px;
                color: #c2410c;
                background: #fff7ed;
                border: 1px solid #fed7aa;
                border-radius: 6px;
                padding: 3px 7px;
                margin: -4px 0 8px 0;
                font-weight: 600;
                line-height: 1.3;
            }
            .close-btn {
                position: absolute;
                top: 6px;
                right: 6px;
                width: 30px;
                height: 30px;
                display: flex;
                align-items: center;
                justify-content: center;
                font-size: 20px;
                font-weight: bold;
                color: #94a3b8;
                border-radius: 50%;
                cursor: pointer;
                line-height: 1;
            }
            .close-btn:hover, .close-btn:active {
                background: #fee2e2;
                color: #ef4444;
            }
            .card-row {
                display: flex;
                justify-content: space-between;
                align-items: center;
                font-size: 12.5px;
                margin-bottom: 5px;
                color: #475569;
            }
            .card-row:last-child { margin-bottom: 0; padding-top: 4px; border-top: 1px dashed #e2e8f0; margin-top: 6px; }

            /* 전략 선택 드롭다운 & 섹션 탭 */
            .selector-bar {
                display: flex;
                flex-wrap: wrap;
                gap: 8px;
                justify-content: space-between;
                align-items: center;
                margin-bottom: 14px;
            }
            .sort-select {
                padding: 8px 10px;
                border-radius: 10px;
                border: 1px solid #cbd5e1;
                font-size: 13.5px;
                background: #ffffff;
                font-weight: 600;
                color: #1e293b;
                outline: none;
                cursor: pointer;
                min-height: 38px;
            }
            #ticker-select {
                flex: 1 1 260px;
                max-width: 100%;
            }
            .section-tabs {
                display: flex;
                background: #e2e8f0;
                padding: 3px;
                border-radius: 10px;
                gap: 3px;
            }
            .sec-tab {
                border: none;
                background: transparent;
                padding: 6px 12px;
                border-radius: 8px;
                font-size: 12.5px;
                font-weight: 700;
                color: #475569;
                cursor: pointer;
                white-space: nowrap;
            }
            .sec-tab.active {
                background: #ffffff;
                color: #0f172a;
                box-shadow: 0 1px 3px rgba(0, 0, 0, 0.08);
            }

            /* 섹션 헤더 */
            .header-controls {
                display: flex;
                justify-content: space-between;
                align-items: center;
                margin: 16px 0 8px 0;
                gap: 8px;
                flex-wrap: wrap;
            }
            .section-icon {
                border-left: 3.5px solid #2563eb;
                padding-left: 8px;
                font-weight: 700;
                font-size: 15px;
                color: #0f172a;
                white-space: nowrap;
            }
            .right-controls {
                display: flex;
                align-items: center;
                gap: 6px;
            }
            .view-switch-btn {
                padding: 6px 10px;
                border-radius: 8px;
                border: 1px solid #cbd5e1;
                background: #ffffff;
                font-size: 12px;
                font-weight: 600;
                color: #334155;
                cursor: pointer;
                min-height: 34px;
            }

            /* 테이블 공통 */
            .table-wrapper {
                overflow-x: auto;
                background: #ffffff;
                border-radius: 12px;
                margin-bottom: 20px;
                border: 1px solid #e2e8f0;
                box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
                -webkit-overflow-scrolling: touch;
            }
            table {
                width: 100%;
                border-collapse: collapse;
                font-size: 13px;
            }
            #monthly-table { min-width: 100%; }
            #history-table { min-width: 580px; }
            th {
                background: #f8fafc;
                padding: 10px 8px;
                border-bottom: 1px solid #e2e8f0;
                color: #475569;
                font-weight: 600;
                white-space: nowrap;
            }
            td {
                padding: 9px 8px;
                border-bottom: 1px solid #f1f5f9;
                text-align: center;
                white-space: nowrap;
            }
            tbody tr:nth-child(even) { background-color: #fafcff; }
            #history-table th:first-child,
            #history-table td:first-child {
                position: sticky;
                left: 0;
                z-index: 1;
                background: inherit;
            }
            #history-table thead th:first-child { background: #f8fafc; z-index: 2; }
            #history-table tbody tr:nth-child(odd) td:first-child { background: #ffffff; }
            #history-table tbody tr:nth-child(even) td:first-child { background: #fafcff; }

            /* 고대비 배지 스타일 */
            .badge {
                padding: 3px 7px;
                border-radius: 6px;
                font-size: 11px;
                font-weight: 700;
                display: inline-block;
                text-align: center;
                white-space: nowrap;
            }
            .buy { background: #fee2e2; color: #b91c1c; }
            .sell { background: #dbeafe; color: #1d4ed8; }
            .div { background: #dcfce7; color: #15803d; }
            .withdraw { background: #ffedd5; color: #c2410c; }
            .reinvest { background: #ede9fe; color: #6d28d9; }
            .eval { background: #e2e8f0; color: #334155; }
            .eval-month { background: #f1f5f9; color: #475569; border: 1px solid #cbd5e1; }

            /* MTS 스타일 모바일 상세 거래 카드 리스트 */
            .history-cards {
                display: flex;
                flex-direction: column;
                gap: 8px;
                margin-bottom: 14px;
            }
            .h-card {
                background: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 12px;
                padding: 11px 13px;
                box-shadow: 0 1px 2px rgba(0, 0, 0, 0.03);
            }
            .h-top {
                display: flex;
                justify-content: space-between;
                align-items: center;
                margin-bottom: 6px;
            }
            .h-left {
                display: flex;
                align-items: center;
                gap: 6px;
            }
            .h-ticker {
                font-weight: 700;
                font-size: 13px;
                color: #0f172a;
            }
            .h-date {
                font-size: 12px;
                color: #64748b;
                font-weight: 500;
            }
            .h-mid {
                display: flex;
                justify-content: space-between;
                align-items: baseline;
                font-size: 13px;
                margin-bottom: 6px;
            }
            .h-unit { color: #475569; font-size: 12.5px; }
            .h-amt { font-weight: 700; font-size: 14px; color: #0f172a; }
            .h-foot {
                display: flex;
                justify-content: space-between;
                font-size: 11.5px;
                color: #64748b;
                background: #f8fafc;
                padding: 5px 8px;
                border-radius: 7px;
            }

            /* 더보기 페이징 버튼 */
            .more-btn-wrap {
                display: flex;
                gap: 8px;
                margin-bottom: 20px;
            }
            .more-btn {
                flex: 1;
                padding: 11px;
                border-radius: 10px;
                border: 1px solid #cbd5e1;
                background: #ffffff;
                color: #1e293b;
                font-size: 13px;
                font-weight: 700;
                cursor: pointer;
                min-height: 44px;
            }
            .more-btn:active { background: #f1f5f9; }

            /* 모바일 화면 전용 규칙 */
            @media (max-width: 768px) {
                body { padding: 4px 2px 12px 2px; }
                .chart-box { padding: 10px; margin-bottom: 10px; }
                .chart-canvas-wrap { height: 235px; }
                .mini-toggle-btn { display: inline-block; }

                /* 모바일 가로 스와이프 카드 모드 */
                .card-grid.mobile-carousel {
                    display: flex;
                    overflow-x: auto;
                    scroll-snap-type: x mandatory;
                    gap: 10px;
                    padding: 2px 2px 8px 2px;
                    scrollbar-width: none;
                    -webkit-overflow-scrolling: touch;
                }
                .card-grid.mobile-carousel::-webkit-scrollbar { display: none; }
                .card-grid.mobile-carousel .card {
                    flex: 0 0 84%;
                    scroll-snap-align: center;
                }
                .card-grid.mobile-carousel.single-card .card {
                    flex: 0 0 100%;
                }
                .card-grid.mobile-stack {
                    grid-template-columns: 1fr;
                    gap: 10px;
                }

                .selector-bar { flex-direction: column; align-items: stretch; }
                #ticker-select { flex: 1 1 auto; width: 100%; font-size: 15px; }
                .section-tabs { width: 100%; }
                .sec-tab { flex: 1; text-align: center; padding: 8px 6px; }

                /* 월별 요약 테이블 한 화면 압축 (무스크롤) */
                #monthly-table th, #monthly-table td {
                    font-size: 11.5px;
                    padding: 8px 3px;
                    letter-spacing: -0.3px;
                }
            }
        </style>
    </head>
    <body>
    <div id="sim-root">
        <div class="chart-box">
            <div class="pill-legend" id="chart-pills"></div>
            <div class="chart-canvas-wrap">
                <canvas id="assetChart"></canvas>
            </div>
        </div>

        <div class="cards-toolbar">
            <span class="cards-hint" id="cards-count-hint">전략 카드를 터치하면 상세 내역이 전환됩니다</span>
            <button type="button" class="mini-toggle-btn" id="card-layout-btn" onclick="toggleCardLayout()">📋 전체 펼쳐보기</button>
        </div>
        <div class="card-grid mobile-carousel" id="stat-cards"></div>

        <div class="selector-bar">
            <select id="ticker-select" class="sort-select" onchange="onDropdownChange()"></select>
            <div class="section-tabs">
                <button type="button" class="sec-tab" id="tab-monthly" onclick="setSectionTab('monthly')">🗓️ 월별 요약</button>
                <button type="button" class="sec-tab" id="tab-history" onclick="setSectionTab('history')">🔍 상세 내역</button>
                <button type="button" class="sec-tab" id="tab-all" onclick="setSectionTab('all')">전체</button>
            </div>
        </div>

        <div id="section-monthly">
            <div class="header-controls">
                <span class="section-icon">🗓️ 월별 요약</span>
                <select id="sort-select-monthly" class="sort-select" onchange="renderTablesOnly()">
                    <option value="asc">과거순</option>
                    <option value="desc">최신순</option>
                </select>
            </div>
            <div class="table-wrapper">
                <table id="monthly-table">
                    <thead id="monthly-thead">
                        <tr><th>기간</th><th>주당배당</th><th>배당률</th><th>배당합계</th><th>기말자산</th><th>증감</th></tr>
                    </thead>
                    <tbody id="monthly-tbody"></tbody>
                </table>
            </div>
        </div>

        <div id="section-history">
            <div class="header-controls">
                <span class="section-icon">🔍 상세 거래 내역</span>
                <div class="right-controls">
                    <button type="button" class="view-switch-btn" id="history-view-btn" onclick="toggleHistoryView()">📊 표로 보기</button>
                    <select id="sort-select-history" class="sort-select" onchange="resetLimitAndRender()">
                        <option value="desc">최신순</option>
                        <option value="asc">과거순</option>
                    </select>
                </div>
            </div>

            <div id="history-cards-wrap" class="history-cards" style="display:none;"></div>

            <div id="history-table-wrap" class="table-wrapper">
                <table id="history-table">
                    <thead>
                        <tr><th>날짜</th><th>구분</th><th>종목</th><th>단가/분배금</th><th>수량</th><th>금액</th><th>현금잔고</th><th>총자산</th></tr>
                    </thead>
                    <tbody id="tbody"></tbody>
                </table>
            </div>

            <div id="history-more-wrap" class="more-btn-wrap" style="display:none;">
                <button type="button" class="more-btn" id="btn-load-more" onclick="loadMoreHistory(40)">더보기</button>
                <button type="button" class="more-btn" style="flex:0 0 auto; padding:11px 14px;" onclick="loadMoreHistory(999999)">전체 펼치기</button>
            </div>
        </div>
    </div>

    <script>
        const data = __ALL_DATA__;
        const keys = __COMPARE_KEYS__;
        const labels = __LABELS__;
        const colors = __COLORS__;
        const origDatasets = __ORIG_DATASETS__;

        const isMobileInit = window.innerWidth <= 768;
        let chartInstance = null;
        let currentIndex = 0;
        let activeKeys = [...keys];
        let activeDatasets = [...origDatasets];

        let cardCarouselMode = true;
        let sectionTab = isMobileInit ? 'monthly' : 'all';
        let historyCardMode = isMobileInit;
        let historyLimit = 40;

        function resizeIframe() {
            requestAnimationFrame(() => {
                try {
                    const root = document.getElementById('sim-root');
                    if (window.frameElement && root) {
                        const h = Math.ceil(root.getBoundingClientRect().height) + 24;
                        window.frameElement.style.height = Math.max(h, 420) + 'px';
                        document.documentElement.style.overflowY = 'hidden';
                        document.body.style.overflowY = 'hidden';
                    }
                } catch (e) {}
            });
        }

        function renderPills() {
            const wrap = document.getElementById('chart-pills');
            if (activeKeys.length === 0) {
                wrap.innerHTML = '';
                return;
            }
            wrap.innerHTML = activeKeys.map((key, i) => {
                const origIdx = keys.indexOf(key);
                const c = colors[origIdx % colors.length];
                const isAct = i === currentIndex;
                return `<div class="legend-chip ${isAct ? 'active' : ''}" id="pill-${i}" onclick="selectItem(${i})" style="${isAct ? 'border-color:' + c : ''}">
                    <span class="legend-dot" style="background:${c}"></span>
                    <span>${data[key].name}</span>
                </div>`;
            }).join('');
        }

        function toggleCardLayout() {
            cardCarouselMode = !cardCarouselMode;
            const grid = document.getElementById('stat-cards');
            const btn = document.getElementById('card-layout-btn');
            if (cardCarouselMode) {
                grid.classList.remove('mobile-stack');
                grid.classList.add('mobile-carousel');
                btn.innerText = '📋 전체 펼쳐보기';
            } else {
                grid.classList.remove('mobile-carousel');
                grid.classList.add('mobile-stack');
                btn.innerText = '↔️ 슬라이드 보기';
            }
            resizeIframe();
        }

        function setSectionTab(tab) {
            sectionTab = tab;
            ['monthly', 'history', 'all'].forEach(t => {
                const btn = document.getElementById('tab-' + t);
                if (btn) btn.classList.toggle('active', t === tab);
            });
            document.getElementById('section-monthly').style.display = (tab === 'monthly' || tab === 'all') ? 'block' : 'none';
            document.getElementById('section-history').style.display = (tab === 'history' || tab === 'all') ? 'block' : 'none';
            resizeIframe();
        }

        function toggleHistoryView() {
            historyCardMode = !historyCardMode;
            updateHistoryViewUI();
            renderTablesOnly();
        }

        function updateHistoryViewUI() {
            const btn = document.getElementById('history-view-btn');
            const cardWrap = document.getElementById('history-cards-wrap');
            const tableWrap = document.getElementById('history-table-wrap');
            if (historyCardMode) {
                btn.innerText = '📊 표로 보기';
                cardWrap.style.display = 'flex';
                tableWrap.style.display = 'none';
            } else {
                btn.innerText = '📱 카드로 보기';
                cardWrap.style.display = 'none';
                tableWrap.style.display = 'block';
            }
        }

        function resetLimitAndRender() {
            historyLimit = 40;
            renderTablesOnly();
        }

        function loadMoreHistory(step) {
            historyLimit += step;
            renderTablesOnly();
        }

        function renderCards() {
            const grid = document.getElementById('stat-cards');
            const hint = document.getElementById('cards-count-hint');
            if (activeKeys.length === 0) {
                grid.classList.remove('single-card');
                hint.innerText = '표시할 전략이 없습니다';
                grid.innerHTML = '<div style="grid-column: 1 / -1; width: 100%; padding: 24px; text-align: center; color: #64748b; font-weight: 600; background: #fff; border-radius: 12px; border: 1px solid #e2e8f0;">모든 결과가 삭제되었습니다. 상단 버튼을 눌러 다시 시뮬레이션 해주세요.</div>';
                resizeIframe();
                return;
            }
            grid.classList.toggle('single-card', activeKeys.length === 1);
            hint.innerText = `비교 전략 ${activeKeys.length}개 · 카드를 터치해 선택`;

            grid.innerHTML = activeKeys.map((key, i) => {
                const item = data[key];
                const isWithdrawal = item.div_action === '인출(생활비)';
                const origIndex = keys.indexOf(key);
                const c = colors[origIndex % colors.length];

                const realizedColor = item.total_realized_profit > 0 ? '#dc2626' : (item.total_realized_profit < 0 ? '#2563eb' : '#475569');
                const realizedSign = item.total_realized_profit > 0 ? '+' : '';
                const refNoteHtml = (item.is_synthetic_withdraw && item.ref_cc_name)
                    ? `<div class="ref-note">🔄 ${item.ref_cc_name} 인출 기준 (2영업일 전 매도·결제 반영)</div>`
                    : '';
                const withdrawnRowHtml = isWithdrawal
                    ? `<div class="card-row"><span>총 인출금</span><span style="color:#c2410c; font-weight:700;">${fmt(item.total_withdrawn)}</span></div>`
                    : '';

                return `<div class="card" id="card-${i}" onclick="selectItem(${i})" style="border-top-color: ${c};">
                    <span class="close-btn" title="전략 제외" onclick="removeCard(${i}, event)">&times;</span>
                    <h3>${item.name}</h3>
                    ${refNoteHtml}
                    <div class="card-row"><span>초기 투자금</span><strong>${fmt(item.initial_cash)}</strong></div>
                    <div class="card-row"><span>총 배당금</span><span style="color:#d97706; font-weight:700;">+${fmt(item.total_dividend)}</span></div>
                    <div class="card-row"><span>총 매매차익</span><span style="color:${realizedColor}; font-weight:700;">${realizedSign}${fmt(item.total_realized_profit)}</span></div>
                    ${withdrawnRowHtml}
                    <div class="card-row"><span>${isWithdrawal ? '평가 자산' : '최종 자산'}</span><strong>${fmt(item.final_asset)}</strong></div>
                    <div class="card-row"><span>총 수익금</span><span style="color:${item.total_profit >= 0 ? '#dc2626' : '#2563eb'}; font-weight:700;">${item.total_profit >= 0 ? '+' : ''}${fmt(item.total_profit)} (${item.profit_rate.toFixed(2)}%)</span></div>
                </div>`;
            }).join('');
        }

        function renderDropdown() {
            const sel = document.getElementById('ticker-select');
            sel.innerHTML = '';
            if (activeKeys.length === 0) return;
            activeKeys.forEach(k => sel.add(new Option(data[k].name, k)));
            sel.value = activeKeys[currentIndex];
        }

        function removeCard(index, event) {
            event.stopPropagation();
            activeKeys.splice(index, 1);
            activeDatasets.splice(index, 1);

            if (activeKeys.length === 0) {
                chartInstance.data.datasets = [];
                chartInstance.update();
                document.getElementById('monthly-tbody').innerHTML = '';
                document.getElementById('tbody').innerHTML = '';
                document.getElementById('history-cards-wrap').innerHTML = '';
                document.getElementById('history-more-wrap').style.display = 'none';
                renderPills();
                renderCards();
                renderDropdown();
                return;
            }

            if (currentIndex === index) {
                currentIndex = Math.min(currentIndex, activeKeys.length - 1);
            } else if (currentIndex > index) {
                currentIndex--;
            }

            chartInstance.data.datasets = activeDatasets;
            chartInstance.update();
            renderCards();
            renderDropdown();
            selectItem(currentIndex);
        }

        function fmtAxisY(v) {
            if (v === 0) return '0';
            const absV = Math.abs(v);
            const sign = v < 0 ? '-' : '';
            if (absV >= 100000000) {
                const eok = absV / 100000000;
                return sign + (Number.isInteger(eok) ? eok : eok.toFixed(1)) + '억';
            }
            if (absV >= 10000) {
                return sign + Math.round(absV / 10000).toLocaleString() + '만';
            }
            return sign + Math.round(absV).toLocaleString();
        }

        function init() {
            document.getElementById('sort-select-history').value = isMobileInit ? 'desc' : 'asc';
            setSectionTab(sectionTab);
            updateHistoryViewUI();
            renderCards();
            renderDropdown();
            renderPills();

            chartInstance = new Chart(document.getElementById('assetChart'), {
                type: 'line',
                data: { labels: labels, datasets: activeDatasets },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    interaction: { mode: 'nearest', axis: 'x', intersect: false },
                    plugins: {
                        legend: { display: false },
                        tooltip: {
                            padding: 9,
                            titleFont: { size: 12 },
                            bodyFont: { size: 12, weight: '600' },
                            callbacks: {
                                label: function(ctx) {
                                    const key = activeKeys[ctx.datasetIndex];
                                    const item = data[key];
                                    const val = ctx.parsed.y;
                                    if (!item) return fmt(val);
                                    const rate = ((val / item.initial_cash) - 1) * 100;
                                    const sign = rate >= 0 ? '+' : '';
                                    const maxLen = window.innerWidth <= 768 ? 18 : 34;
                                    const nm = item.name.length > maxLen ? item.name.slice(0, maxLen) + '…' : item.name;
                                    return ` ${nm}: ${fmt(val)} (${sign}${rate.toFixed(1)}%)`;
                                }
                            }
                        }
                    },
                    onClick: (e, elements, chart) => {
                        const points = chart.getElementsAtEventForMode(e, 'nearest', { intersect: false }, true);
                        if (points.length > 0) selectItem(points[0].datasetIndex);
                    },
                    scales: {
                        x: {
                            ticks: {
                                maxRotation: 0,
                                autoSkip: true,
                                maxTicksLimit: window.innerWidth <= 768 ? 5 : 10,
                                font: { size: window.innerWidth <= 768 ? 10.5 : 12 },
                                callback: function(val) {
                                    const lbl = this.getLabelForValue(val);
                                    if (!lbl) return '';
                                    if (window.innerWidth <= 768) {
                                        const p = lbl.split('/');
                                        if (p.length === 3) {
                                            return labels.length <= 14 ? `${p[0].slice(2)}.${p[1]}.${p[2]}` : `${p[0].slice(2)}.${p[1]}`;
                                        }
                                    }
                                    return lbl;
                                }
                            },
                            grid: { display: false }
                        },
                        y: {
                            ticks: {
                                font: { size: window.innerWidth <= 768 ? 11 : 12 },
                                callback: fmtAxisY
                            }
                        }
                    }
                }
            });

            if (activeKeys.length > 0) selectItem(0);

            if (typeof ResizeObserver !== 'undefined') {
                const ro = new ResizeObserver(() => resizeIframe());
                ro.observe(document.getElementById('sim-root'));
            }
            window.addEventListener('resize', resizeIframe);
            resizeIframe();
        }

        function selectItem(index) {
            if (activeKeys.length === 0) return;
            currentIndex = index;
            historyLimit = 40;
            document.getElementById('ticker-select').value = activeKeys[index];

            renderPills();

            const pillBar = document.getElementById('chart-pills');
            const activePill = document.getElementById(`pill-${index}`);
            if (pillBar && activePill) {
                const pLeft = activePill.offsetLeft - (pillBar.clientWidth - activePill.offsetWidth) / 2;
                pillBar.scrollTo({ left: Math.max(0, pLeft), behavior: 'smooth' });
            }

            activeKeys.forEach((k, i) => {
                const card = document.getElementById(`card-${i}`);
                if (card) {
                    const origIndex = keys.indexOf(k);
                    const c = colors[origIndex % colors.length];
                    if (i === index) {
                        card.classList.add('is-active');
                        card.classList.remove('is-inactive');
                        card.style.boxShadow = `0 0 0 2px ${c}, 0 8px 14px -3px rgba(15, 23, 42, 0.12)`;
                    } else {
                        card.classList.remove('is-active');
                        card.classList.add('is-inactive');
                        card.style.boxShadow = '0 2px 5px rgba(0, 0, 0, 0.04)';
                    }
                }
            });

            const grid = document.getElementById('stat-cards');
            const activeCard = document.getElementById(`card-${index}`);
            if (grid && grid.classList.contains('mobile-carousel') && activeCard) {
                const cLeft = activeCard.offsetLeft - (grid.clientWidth - activeCard.offsetWidth) / 2;
                grid.scrollTo({ left: Math.max(0, cLeft), behavior: 'smooth' });
            }

            chartInstance.data.datasets.forEach((ds, i) => {
                const origIndex = keys.indexOf(activeKeys[i]);
                ds.borderWidth = (i === index) ? 3.8 : 1.5;
                ds.borderColor = colors[origIndex % colors.length] + (i === index ? '' : '40');
            });
            chartInstance.update();
            renderTablesOnly();
        }

        function onDropdownChange() {
            const idx = activeKeys.indexOf(document.getElementById('ticker-select').value);
            if (idx >= 0) selectItem(idx);
        }

        function fmtPeriodMobile(p) {
            if (window.innerWidth <= 768 && p && p.length === 7 && p.includes('.')) {
                return p.slice(2);
            }
            return p;
        }

        function renderTablesOnly() {
            if (activeKeys.length === 0) return;
            const d = data[activeKeys[currentIndex]];

            const monthlyThead = document.getElementById('monthly-thead');
            if (d.is_synthetic_withdraw) {
                monthlyThead.innerHTML = '<tr><th>기간</th><th>주당배당</th><th>매도수량</th><th>인출합계</th><th>기말자산</th><th>증감</th></tr>';
            } else {
                monthlyThead.innerHTML = '<tr><th>기간</th><th>주당배당</th><th>배당률</th><th>배당합계</th><th>기말자산</th><th>증감</th></tr>';
            }

            let monthlyData = d.monthly_summary.slice();
            if (document.getElementById('sort-select-monthly').value === 'desc') monthlyData.reverse();

            document.getElementById('monthly-tbody').innerHTML = monthlyData.map(m => {
                const diffColor = m.증감 > 0 ? '#dc2626' : (m.증감 < 0 ? '#2563eb' : '#334155');
                const diffSign = m.증감 > 0 ? '+' : '';
                const perShare = m.주당배당 > 0 ? Math.floor(m.주당배당).toLocaleString() : '-';

                if (d.is_synthetic_withdraw) {
                    const soldText = (m.매도수량 && m.매도수량 > 0) ? `${m.매도수량.toLocaleString()}주` : '-';
                    const withdrawText = (m.인출합계 && m.인출합계 > 0) ? fmtMan(m.인출합계) : '-';
                    return `<tr>
                        <td style="font-weight:600;">${fmtPeriodMobile(m.기간)}</td>
                        <td>${perShare}</td>
                        <td style="color:#1d4ed8; font-weight:600;">${soldText}</td>
                        <td style="color:#c2410c; font-weight:700;">${withdrawText}</td>
                        <td style="font-weight:700;">${fmtMan(m.기말자산)}</td>
                        <td style="color:${diffColor}; font-weight:700;">${diffSign}${fmtMan(m.증감)}</td>
                    </tr>`;
                }

                return `<tr>
                    <td style="font-weight:600;">${fmtPeriodMobile(m.기간)}</td>
                    <td>${perShare}</td>
                    <td style="color:#d97706; font-weight:600;">${m.배당률.toFixed(2)}%</td>
                    <td>${m.배당합계 > 0 ? fmtMan(m.배당합계) : '-'}</td>
                    <td style="font-weight:700;">${fmtMan(m.기말자산)}</td>
                    <td style="color:${diffColor}; font-weight:700;">${diffSign}${fmtMan(m.증감)}</td>
                </tr>`;
            }).join('');

            let historyData = d.history.slice();
            if (document.getElementById('sort-select-history').value === 'desc') historyData.reverse();

            const totalCount = historyData.length;
            const visibleHistory = historyData.slice(0, historyLimit);
            const remainCount = totalCount - visibleHistory.length;

            const moreWrap = document.getElementById('history-more-wrap');
            if (remainCount > 0) {
                moreWrap.style.display = 'flex';
                document.getElementById('btn-load-more').innerText = `🔽 더보기 (+${Math.min(40, remainCount)}건 / 남은 ${remainCount}건)`;
            } else {
                moreWrap.style.display = 'none';
            }

            if (historyCardMode) {
                document.getElementById('history-cards-wrap').innerHTML = visibleHistory.map(h => {
                    const bClass = getBadgeClass(h.구분);
                    const isDiv = h.구분.includes('배당금');
                    const isEval = h.구분.includes('최종평가');
                    const isLivingSell = h.구분 === '생활비매도';
                    const isSettleDeposit = h.구분 === '매도대금(입금)';
                    const isLivingWithdraw = h.구분 === '생활비(인출)';
                    const unsettled = h.미결제현금 || 0;

                    let unitText = '';
                    let amtText = '';
                    let amtColor = '#0f172a';

                    if (isLivingWithdraw) {
                        unitText = `기준 배당 매칭 인출 (잔여 ${h.수량.toLocaleString()}주)`;
                        amtText = `-${fmt(h.거래금액)}`;
                        amtColor = '#c2410c';
                    } else if (isLivingSell) {
                        unitText = `단가 ${fmt(h.단가)} × ${h.수량.toLocaleString()}주 (2영업일 후 입금)`;
                        amtText = fmt(h.거래금액);
                        amtColor = '#1d4ed8';
                    } else if (isSettleDeposit) {
                        unitText = `T+2 결제 입금 (${fmt(h.단가)} × ${h.수량.toLocaleString()}주)`;
                        amtText = `+${fmt(h.거래금액)}`;
                        amtColor = '#15803d';
                    } else {
                        const unitLabel = isDiv ? '주당 분배금' : (isEval ? '평가단가' : '단가');
                        unitText = `${unitLabel} ${fmt(h.단가)} × ${h.수량.toLocaleString()}주`;
                        amtText = h.거래금액 > 0 ? ((isDiv ? '+' : '') + fmt(h.거래금액)) : '보유 평가';
                        amtColor = isDiv ? '#d97706' : (h.구분.includes('수익실현') || h.구분.includes('매도') ? '#1d4ed8' : '#0f172a');
                    }

                    const cashFootText = unsettled > 0
                        ? `현금 ${fmt(h.현금잔고)} (미결제 +${fmt(unsettled)})`
                        : `현금 ${fmt(h.현금잔고)}`;

                    return `<div class="h-card">
                        <div class="h-top">
                            <div class="h-left">
                                <span class="badge ${bClass}">${h.구분}</span>
                                <span class="h-ticker">${h.종목}</span>
                            </div>
                            <span class="h-date">${h.날짜}</span>
                        </div>
                        <div class="h-mid">
                            <span class="h-unit">${unitText}</span>
                            <span class="h-amt" style="color:${amtColor};">${amtText}</span>
                        </div>
                        <div class="h-foot">
                            <span>${cashFootText}</span>
                            <span>총자산 <strong style="color:#0f172a;">${fmt(h.총자산)}</strong></span>
                        </div>
                    </div>`;
                }).join('');
            } else {
                document.getElementById('tbody').innerHTML = visibleHistory.map(h => {
                    const isLivingWithdraw = h.구분 === '생활비(인출)';
                    const isSettleDeposit = h.구분 === '매도대금(입금)';
                    const unsettled = h.미결제현금 || 0;

                    const unitCol = isLivingWithdraw ? '-' : fmt(h.단가);
                    const qtyCol = isLivingWithdraw ? `잔여 ${h.수량.toLocaleString()}` : h.수량.toLocaleString();
                    let amtCol = h.거래금액 > 0 ? fmt(h.거래금액) : '-';
                    if (isLivingWithdraw) {
                        amtCol = `<span style="color:#c2410c;">-${fmt(h.거래금액)}</span>`;
                    } else if (isSettleDeposit) {
                        amtCol = `<span style="color:#15803d;">+${fmt(h.거래금액)}</span>`;
                    }

                    const cashCol = unsettled > 0
                        ? `${fmt(h.현금잔고)} <span style="font-size:11px; color:#64748b;">(+미결제 ${fmt(unsettled)})</span>`
                        : fmt(h.현금잔고);

                    return `<tr>
                        <td>${h.날짜}</td>
                        <td><span class="badge ${getBadgeClass(h.구분)}">${h.구분}</span></td>
                        <td style="color:#475569; font-weight:600;">${h.종목}</td>
                        <td>${unitCol}</td>
                        <td>${qtyCol}</td>
                        <td style="font-weight:600;">${amtCol}</td>
                        <td>${cashCol}</td>
                        <td><strong>${fmt(h.총자산)}</strong></td>
                    </tr>`;
                }).join('');
            }

            resizeIframe();
        }

        function fmt(v) {
            return Math.floor(v).toLocaleString() + "원";
        }

        function fmtMan(v) {
            if (v === 0) return "0";
            const isNeg = v < 0;
            let absV = Math.abs(v);
            if (absV < 10000) return (isNeg ? "-" : "") + Math.floor(absV).toLocaleString() + "원";
            if (absV >= 100000000) {
                const eok = absV / 100000000;
                return (isNeg ? "-" : "") + eok.toFixed(2) + "억";
            }
            return (isNeg ? "-" : "") + Math.floor(absV / 10000).toLocaleString() + "만";
        }

        function getBadgeClass(type) {
            if (type.includes('풍차매도') || type.includes('수익실현') || type.includes('생활비매도')) return 'sell';
            if (type.includes('배당재투자') || type.includes('재매수')) return 'reinvest';
            if (type.includes('월말평가')) return 'eval-month';
            if (type.includes('배당금(인출)') || type.includes('생활비(인출)')) return 'withdraw';
            if (type.includes('배당금(입금)') || type.includes('매도대금(입금)')) return 'div';
            if (type.includes('최종평가')) return 'eval';
            return 'buy';
        }

        init();
    </script>
    </body>
    </html>
    """

    def safe_json(obj):
        return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")

    html_code = (
        html_template
        .replace("__ALL_DATA__", safe_json(res['all_data']))
        .replace("__COMPARE_KEYS__", safe_json(res['compare_keys']))
        .replace("__LABELS__", safe_json(res['labels']))
        .replace("__COLORS__", safe_json(colors))
        .replace("__ORIG_DATASETS__", safe_json(datasets))
    )

    components.html(html_code, height=950, scrolling=True)
